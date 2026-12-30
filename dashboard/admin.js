/* Administration: services, models, measured evaluation, data provenance and audit.
   Original dataset names belong here, next to the evidence they describe. */
import {bindForm, byId, el, empty, FAILURES, factList, facts, guarded, link, moment, number, onShow, post, rate, request, say, source, state, table, tag, VISUAL_CLASSES, whole, recordName} from "./core.js";
import {lineChart, SERIES} from "./chart.js";
import {showMonitoring} from "./monitoring.js";

const ALGORITHMS = {logistic: "Régression logistique", forest: "Forêt aléatoire", extra_trees: "Arbres extrêmement aléatoires", boosting: "Boosting par histogrammes"};
const algorithm = (code) => (ALGORITHMS[Object.keys(ALGORITHMS).find(name => code.startsWith(name))] || code) +
  (code.includes("balanced") ? ", classes équilibrées" : "") + (code.endsWith("physical") ? ", avec grandeurs physiques" : code.endsWith("raw") ? ", mesures brutes" : "");

const MODELS = {ai4i_modes: ["Diagnostic industriel", "Quatre défaillances prédites séparément. La cinquième n'a pas de modèle", "manufacturing"],
  vision_defects: ["Analyse d'image", "Anomalie visible sur une photo", "inspection"],
  scania_c1: ["Score de risque de la flotte", "Réparation enregistrée sous 48 pas", "fleet"],
  scania_survival: ["Survie de la flotte", "Courbe de survie et temps avant réparation enregistrée", "fleet"]};
const ESTIMATORS = {cox_ph: "Cox PH", weibull_aft: "Weibull AFT", kaplan_meier: "Kaplan-Meier, sans capteurs"};
const digest = (value) => el("span", value, "digest");
let list = [];

const serviceGroup = (title, rows) => el("section", [
  el("h3", title),
  el("ul", rows.map(([name, status, ...notes]) => el("li", [el("div", [el("strong", name), ...notes.filter(Boolean).map(note => el("p", note))]), status])), "service-list"),
], "service-group");

/* Groq: the state comes from the last real reply since the server started, never from the settings alone. */
const REMOTE = {agent: ["Agent de maintenance", "Comprend la question et rédige à partir des résultats vérifiés. Accord valable pour une conversation."],
  documents: ["Réponses sur les données de flotte", "Rédige à partir des extraits publics, avec citation vérifiée. Accord demandé pour chaque question."],
  vision: ["Observation d'image", "Décrit ce qui est visible, sans diagnostic. Accord demandé pour chaque image."]};
const REMOTE_STATES = {OPERATIONAL: ["Opérationnel", "ok"], CONFIGURED: ["Configuré, pas encore vérifié", "warn"], FAILING: ["En échec", "warn"],
  CREDENTIALS_MISSING: ["Clé absente"], FREE_PLAN_NOT_CONFIRMED: ["Plan gratuit non confirmé", "warn"], MODEL_NOT_CONFIGURED: ["Aucun modèle choisi"],
  MODEL_NOT_AVAILABLE_TO_ACCOUNT: ["Modèle absent du compte", "warn"], PROVIDER_UNAVAILABLE: ["Groq injoignable au démarrage", "warn"], NOT_ALLOWED: ["Désactivé"]};
function showGroq(services) {
  const rows = Object.entries(REMOTE).map(([use, [name, role]]) => [name, services[use], role]), ready = rows.some(([, row]) => "answers" in row);
  byId("groq-view").replaceChildren(serviceGroup("Services en ligne, Groq gratuit", rows.map(([name, row, role]) => [name, tag(...REMOTE_STATES[row.state]), role,
    row.answers === undefined ? null : row.model + (row.replied_utc ? ". Dernière réponse : " + moment(row.replied_utc) + ". Demandes servies : " + whole.format(row.answers) + "." : ". Pas encore utilisé depuis le démarrage."),
    row.problem || row.detail])));
  const left = new Map(rows.filter(([, row]) => row.limits?.["x-ratelimit-limit-requests"]).map(([, row]) =>
    [row.model, row.model + " : " + whole.format(row.limits["x-ratelimit-remaining-requests"] ?? 0) + " demandes restantes sur " + whole.format(row.limits["x-ratelimit-limit-requests"])]));
  byId("groq-quota").textContent = left.size ? "Quota du jour annoncé par Groq. " + [...left.values()].join(". ") + "." : "";
  byId("groq-form").hidden = !ready || !state.account;
  byId("groq-note").textContent = !ready ? "Non configuré. L'application fonctionne sans Groq. Pour l'activer, suivez le guide de configuration de Groq."
    : state.account ? "La vérification envoie un petit calcul et un carré de couleur, sans aucune de vos données. Elle utilise deux demandes du quota gratuit."
      : "Connectez-vous pour lancer une vérification réelle.";
}
bindForm("groq", async () => {
  showGroq((await post("/api/groq/check", {})).groq);
  return "Vérification terminée. L'état ci-dessus vient des réponses reçues.";
}, "Vérification auprès de Groq…");

/* System state */
async function showHealth() {
  const [{monitoring, operations}, agent, {groq}] = await Promise.all([request("/api/platform"), request("/api/agent/status"), request("/api/health")]);
  const counted = (values, labels = {}) => Object.entries(values).map(([key, count]) => (labels[key] || say(key)).toLowerCase() + " : " + count).join(", ") || "Rien pour l'instant";
  byId("health-view").replaceChildren(serviceGroup("Services locaux", [
    ...list.map(([name, up, role]) => [name, up ? tag("Disponible", "ok") : tag("Non installé", "warn"), role]),
    ["Agent de maintenance", agent.mode ? tag(say(agent.mode), agent.mode === "DEGRADED" ? "warn" : "ok") : tag("Non installé"), "Il consulte les services sans approuver d’intervention."]]));
  showGroq(groq);
  facts(byId("activity-view"), [["Analyses", counted(monitoring.predictions)], ["Résultats des diagnostics", counted(monitoring.manufacturing_outcomes)],
    ["Résultats de la flotte", counted(monitoring.fleet_levels)], ["Propositions", counted(monitoring.proposals)], ["Décisions humaines", counted(monitoring.decisions)],
    ["Ordres de travail", counted(monitoring.work_orders)], ["Demandes à l'agent", counted(monitoring.agent_runs, {ANSWERED: "Réponse complète"})], ["Modes de l'agent", counted(monitoring.agent_modes)], ["Comptes", String(monitoring.users)]]);
  showOperations(operations);
}

/* Software figures only: no question, reading or vehicle is stored with them. */
function showOperations({requests, refused, errors, routes, limits_ms: limit, since, abstention, pending_requests: pending}) {
  const queued = pending ? el("p", whole.format(pending) + " mesure(s) en attente d’écriture dans le registre local.", "hint") : null;
  if (!requests) {
    byId("operations-view").replaceChildren(queued || empty("Aucune requête mesurée pour l'instant."));
    return;
  }
  byId("operations-view").replaceChildren(factList([["Requêtes depuis le " + new Date(since).toLocaleDateString("fr"), whole.format(requests)],
    ["Refusées ou modèle absent", whole.format(refused)], ["Erreurs du serveur", whole.format(errors)],
    ["Diagnostics sans réponse ferme", abstention.rate === null ? "Aucun diagnostic" : abstention.without_firm_answer + " sur " + abstention.diagnoses + ", soit " + rate(abstention.rate)],
    ["Mesures hors du domaine", String(abstention.out_of_distribution)]]),
  table("Les adresses les plus demandées", ["Adresse", "Requêtes", "Refus", "Erreurs", "Moyenne", "Maximum", "Plus de " + number(limit[1]) + " ms"],
    routes.slice(0, 12).map(row => [row.route, whole.format(row.requests), String(row.refused), String(row.errors), number(row.mean_ms, 1) + " ms",
      number(row.max_ms, 0) + " ms", String(row.buckets.slice(2).reduce((sum, count) => sum + count, 0))])));
  if (queued) byId("operations-view").append(queued);
}

/* MLflow runs, read from the file its import script exported */
const STAGES = {EXPERIMENTAL: ["Expérimental", ""], VALIDATED_IN_DEVELOPMENT: ["Validé en développement", "ok"],
  RELEASE_BLOCKED: ["Mise en service bloquée", "warn"], ARCHIVED: ["Archivé", ""]};
const ORIGINS = {HISTORICAL_IMPORT: "Import historique", MEASURED_HERE: "Mesuré sur cet ordinateur"};
async function showExperiments() {
  const data = await request("/api/experiments"), stage = code => tag(...(STAGES[code] || [code]));
  if (data.status === "NOT_IMPORTED") {
    byId("experiments-view").replaceChildren(empty("Le suivi n'est pas encore importé. Lancez scripts\\start_mlflow.ps1 -Import."));
    return;
  }
  byId("experiments-view").replaceChildren(panel("Serveur MLflow", el("p", [tag(data.server_running ? "En marche" : "Arrêté", data.server_running ? "ok" : ""), " ",
    data.server_running ? link("Ouvrir MLflow", data.address) : "Lancez scripts\\start_mlflow.ps1 pour l'ouvrir."]), el("p", "Résumé exporté le " + moment(data.exported) + ".", "hint")),
  panel("Modèles et statuts", table("Aucun modèle n'est promu automatiquement", ["Modèle", "Version", "Statut", "Raison", "SHA-256"],
    data.models.map(row => [row.name, row.version, stage(row.stage), row.reason, digest(row.sha256)]))),
  ...data.experiments.map(item => panel(item.name, table("", ["Exécution", "Origine", "Statut", "Mesures", "Preuve"], item.runs.map(row => [row.name, ORIGINS[row.origin] || row.origin,
    stage(row.stage), Object.entries(row.metrics).map(([name, value]) => name + " " + number(value, 4)).join(", "), row.evidence])))));
}

/* Loaded models, with the limits measured for each */
function limits(name) {
  const service = state.status?.platform?.[MODELS[name][2]] || {};
  if (name === "ai4i_modes" && service.validation) {
    return "Données simulées. L'usure de l'outil est mal prédite (F1 " + number(service.validation.per_mode.TWF.f1, 2) + "), la défaillance aléatoire n'a pas de modèle.";
  }
  if (name === "vision_defects" && service.test) return "Exactitude à cinq classes : " + rate(service.test.accuracy) + ". Étiquettes et droits non vérifiés. Aucune localisation.";
  if (name === "scania_c1" && service.policy) return "Précision " + rate(service.policy.evaluation.precision) + " et rappel " + rate(service.policy.evaluation.recall) + " à la règle de revue.";
  if (name === "scania_survival" && service.survival) return "Aucun des 4 modèles comparés n'a passé le contrôle de calibration. Mise en service bloquée.";
  return "Modèle non chargé.";
}
async function showModels() {
  const {models} = await request("/api/platform");
  byId("models-view").replaceChildren(...models.map((row) => {
    const [name, task] = MODELS[row.name];
    return el("section", [el("div", [el("h2", name), row.loaded ? tag("Chargé, empreinte vérifiée", "ok") : tag("Non installé", "warn")], "panel-head"),
      factList([["Tâche", task], ["Version", row.path.split("/").at(-1)], ["Données d'origine", row.datasets.join(", ")],
        ["Limites mesurées", limits(row.name)]]),
      el("details", [el("summary", "Traçabilité du modèle"),
        factList([["Entraînement", digest(row.train)], ["SHA-256", digest(row.sha256)]])])], "panel");
  }));
}

/* Measured results only, read from the committed evaluation files */
const between = (pair, format = rate) => pair ? format(pair[0]) + " à " + format(pair[1]) : "—";
function panel(title, ...nodes) {
  const node = el("article", undefined, "panel table-wrap");
  node.append(el("h2", title), ...nodes.filter(Boolean));
  return node;
}

/* One hue for a size, one small group for each failure. */
function importancePanel(shares) {
  const groups = Object.entries(shares.modes).map(([mode, row]) => el("div", [el("h3", FAILURES[mode][0]), el("div", Object.values(row.loss).map((item) => {
    const bar = Object.assign(el("progress"), {max: 1, value: Math.max(item.mean, 0)});
    bar.setAttribute("aria-label", item.label + " : " + number(item.mean, 2));
    return el("div", [el("span", item.label), bar, el("span", number(item.mean, 2) + " ± " + number(item.sd, 2))]);
  }), "bars wide-label"), el("p", "Précision moyenne de départ " + number(row.average_precision, 2) + ", " + row.positives + " cas.", "hint")]));
  return panel("Diagnostic industriel : importance globale des mesures", el("p", "Perte de précision moyenne quand une mesure est mélangée au hasard, sur " + whole.format(shares.rows) +
    " lignes de validation, 20 répétitions. Une barre vide signifie que le modèle n'utilise pas cette mesure pour cette défaillance."), el("div", groups, "importance"),
  el("p", "Des mesures liées entre elles, comme la vitesse et le couple, se partagent leur importance. Pour l'usure de l'outil, le score de départ est déjà très faible : ses barres n'expliquent pas une bonne prédiction.", "minor"));
}

/* Which failures are covered, and how far each result can be trusted. The states come from the measures below. */
function coveragePanel({validation: checked, unsupported_modes: absent}) {
  const rows = Object.entries(FAILURES).map(([code, [name]]) => {
    const row = checked.per_mode[code], none = absent[code];
    if (!row) return [name + " (" + code + ")", tag("Sans modèle"), none ? none.train_positives + (none.train_positives > 1 ? " exemples" : " exemple") + " à l'entraînement : trop peu pour apprendre ou évaluer. Jamais prédite, jamais exclue." : "Non évaluée."];
    const caught = row.confusion.tp, missed = row.confusion.fn, wrong = row.confusion.fp, weak = row.f1 < .7;
    return [name + " (" + code + ")", tag(weak ? "Fiabilité faible" : "Évaluée", weak ? "warn" : "ok"),
      caught + " cas sur " + (caught + missed) + " retrouvés, " + wrong + (wrong > 1 ? " alertes fausses" : " alerte fausse") + " sur " + (caught + wrong) + "."];
  });
  return panel("Diagnostic industriel : couverture et fiabilité des catégories", table("Validation, " + whole.format(checked.rows) + " lignes", ["Catégorie", "État", "Mesuré"], rows),
    el("p", "Un résultat faible reste affiché avec la mention « À confirmer ». Une catégorie sans modèle est signalée « Prédiction indisponible ».", "minor"));
}

function ai4iPanels({comparison, status, importance}) {
  const checked = status.validation, nodes = [coveragePanel(status), panel("Diagnostic industriel : défaillances (AI4I 2020)", table(
    "Validation, " + whole.format(checked.rows) + " lignes", ["Mode", "Cas", "Précision (IC 95 %)", "Rappel (IC 95 %)", "F1", "AP", "ROC-AUC"],
    Object.entries(checked.per_mode).map(([mode, row]) => [FAILURES[mode][0] + " (" + mode + ")", String(row.positives),
      rate(row.precision) + " (" + between(row.precision_95ci) + ")", rate(row.recall) + " (" + between(row.recall_95ci) + ")",
      number(row.f1, 2), number(row.pr_auc, 2), number(row.roc_auc, 3)])),
    el("p", "F1 macro " + number(checked.macro_f1, 3) + ", F1 micro " + number(checked.micro_f1, 3) + ", perte de Hamming " +
      number(checked.hamming_loss, 4) + ". Lignes en panne entièrement correctes : " + rate(checked.exact_match_ratio_failed_rows) + ". " +
      "Sans aucun modèle, prédire « aucune panne » donne déjà " + rate(checked.all_negative_exact_match_baseline) + " de lignes exactes.", "message"),
    el("p", "HDF, PWF et OSF suivent des formules publiées que le modèle retrouve.", "minor"))];
  if (importance) nodes.push(importancePanel(importance));
  if (comparison) {
    const rows = Object.entries(comparison.comparison.candidates).sort((a, b) => b[1].macro_oof_pr_auc - a[1].macro_oof_pr_auc);
    nodes.push(panel("Diagnostic industriel : modèles comparés", table("Précision moyenne hors pli, entraînement seulement",
      ["Modèle", "Moyenne", "TWF", "HDF", "PWF", "OSF"], rows.map(([name, row]) => [algorithm(name) +
        (name === comparison.comparison.served ? " (retenu)" : ""), number(row.macro_oof_pr_auc, 3),
        ...["TWF", "HDF", "PWF", "OSF"].map(mode => number(row.oof_pr_auc[mode], 3))])),
      el("p", "Les règles publiées obtiennent un F1 de 1 sur HDF, PWF et OSF : ces scores mesurent une formule retrouvée, pas une compétence industrielle.", "minor")));
  }
  return nodes;
}

function visionPanel(test) {
  return panel("Analyse d'image (collection Kaggle)", table(test.images + " images réservées", ["Classe", "Images", "Précision", "Rappel", "F1"],
    Object.entries(test.per_class).map(([name, row]) => [VISUAL_CLASSES[name] || name, String(row.images), rate(row.precision), rate(row.recall), number(row.f1, 2)])),
    el("p", "Exactitude à cinq classes : " + rate(test.accuracy) + " (" + between(test.accuracy_95ci) + "), contre " + rate(test.majority_baseline_accuracy) +
      " pour la classe la plus fréquente. Rappel des anomalies : " + rate(test.anomaly_vs_normal.recall) + ".", "message"),
    el("p", "Droits et étiquettes de ces images non vérifiés par un expert.", "minor"));
}

const EDITS = {mirrored: "Image retournée", jpeg_quality_60: "Compression JPEG 60", three_quarter_size: "Taille réduite à 75 %",
  "15_percent_darker": "15 % plus sombre", "15_percent_brighter": "15 % plus claire", "5_percent_border_cropped": "Bords rognés de 5 %"};

function visionValidationPanel(data) {
  const {procedure, file_properties_only: files, stability_of_served_package: stability} = data;
  const cell = row => rate(row.mean) + " (" + between(row["95ci"]) + ")";
  return panel("Analyse d'image : validation répétée", table(data.pictures + " images, " + data.repeats + " répétitions de " + data.outer_folds + " parties",
    ["Mesure (IC 95 %)", "Modèle", "Propriétés du fichier seules"], [["Exactitude à cinq classes", "accuracy"], ["Anomalies signalées", "anomaly_flagged"],
      ["Images normales confirmées", "normal_cleared"], ["Type juste quand il est affiché", "type_right_when_shown"]].map(([label, key]) => [label, cell(procedure[key]), cell(files[key])])),
    el("p", "Cette mesure porte sur la méthode d'entraînement, pas sur le modèle installé. La colonne de droite vérifie si le format, la taille ou la netteté suffisent à deviner la classe.", "message"),
    table("Même réponse après une modification légère, " + stability.pictures + " images réservées", ["Modification", "Même réponse", "Anomalie inversée", "Même type"],
      Object.entries(stability.edits).map(([name, row]) => [EDITS[name] || name, String(row.same_answer), String(row.anomaly_reversed), String(row.same_type)])));
}

/* Photographs the model had never seen. Their captions are the only known truth. */
function unseenPanel(data) {
  return panel("Analyse d'image : photos inédites", table(data.pictures + " photos de manuels publics, " + data.duplicates + " doublon parmi les " + data.corpus_pictures + " images du corpus",
    ["Composant", "Page", "Légende imprimée", "Réponse du modèle", "Score", "Plus proche image"], data.rows.map(row => [row.component, row.manual + ", p. " + row.page,
      row.truth === "DAMAGE_NAMED_IN_THE_CAPTION" ? "Dommage nommé" : "État non précisé", say(row.result.status), row.result.anomaly_score === null ? "—" : number(row.result.anomaly_score, 3), number(row.closest_corpus_picture.cosine, 2)])),
  el("p", "Anomalie signalée sur " + data.damage_named_and_flagged + " des " + data.damage_named + " dommages nommés, mais aussi sur " + ((data.answers.VISIBLE_ANOMALY || 0) - data.damage_named_and_flagged) +
    " photos dont la légende ne précise pas l'état." + (data.answers.NO_VISIBLE_ANOMALY ? "" : " Aucune n'a reçu la réponse « aucune anomalie »."), "message"),
  el("p", "Trop peu de photos pour un taux. Aucune légende ne certifie une pièce saine.", "minor"));
}

function fleetPanels({c1, survival}) {
  const curve = el("div"), ranking = c1.ranking;
  const nodes = [panel("Flotte : score de risque à 48 pas (SCANIA)", table(whole.format(c1.vehicles) + " véhicules réservés", ["Modèle", "AP (IC 95 %)", "ROC-AUC (IC 95 %)"],
    [["Score de risque", ranking.c1], ["Âge du véhicule seul", ranking.age_only]].map(([name, row]) => [name,
      number(row.vehicle_ap.value, 3) + " (" + between(row.vehicle_ap["95ci"], v => number(v, 3)) + ")",
      number(row.vehicle_roc_auc.value, 3) + " (" + between(row.vehicle_roc_auc["95ci"], v => number(v, 3)) + ")"])
      .concat([["Sans aucune donnée", number(ranking.no_feature_ap, 3), "0,5"]])), el("p", "Précision selon le rappel :", "message"), curve),
  panel("Flotte : charge de revue", table("Un relevé par véhicule, " + c1.review_capacity.c1[0].repairs_total + " réparations connues",
    ["Part revue", "Véhicules", "Issue inconnue", "Réparations trouvées (IC 95 %)", "Précision", "Avec l'âge seul"],
    c1.review_capacity.c1.map((row, i) => [rate(row.reviewed_share), String(row.vehicles_reviewed), String(row.outcome_unknown),
      row.repairs_found + ", soit " + rate(row.capture) + " (" + between(row.capture_95ci) + ")", rate(row.precision_known),
      String(c1.review_capacity.age_only[i].repairs_found)])),
    el("p", "Les véhicules censurés avant 48 pas n'ont pas d'issue connue : ils comptent dans la charge, pas dans la précision.", "minor"))];
  lineChart(curve, {x: c1.precision_recall_curve.recall.slice(1), label: "Courbe précision-rappel du score de risque",
    series: [{name: "Précision", color: SERIES[0], values: c1.precision_recall_curve.precision.slice(1)}], format: rate, xFormat: rate, top: .5, xLabel: "Rappel", tipLabel: "Rappel"});
  const models = Object.entries(survival.models);
  nodes.push(panel("Flotte : modèles de survie", table(whole.format(survival.vehicles) + " véhicules réservés, " + survival.events + " réparations",
    ["Modèle", "Indice C (IC 95 %)", "Brier intégré", "Vraisemblance négative"], models.map(([name, row]) => [ESTIMATORS[name],
      number(row.c_index.value, 3) + (row.c_index["95ci"] ? " (" + between(row.c_index["95ci"], v => number(v, 3)) + ")" : ""),
      number(row.integrated_brier_score, 4), number(row.grouped_nll, 4)])),
    el("p", "Le gain de vraisemblance sur Kaplan-Meier n'est pas démontré : son intervalle contient zéro.", "message"),
    table("Discrimination et calibration de Cox selon l'horizon", ["Pas", "AUC dynamique (IC 95 %)", "Prédit", "Observé", "Groupe le plus à risque"],
      survival.models.cox_ph.by_horizon.map(row => [String(row.horizon), number(row.dynamic_auc, 3) + " (" + between(row.dynamic_auc_95ci, v => number(v, 3)) + ")",
        rate(row.mean_predicted), rate(row.observed), rate(row.risk_groups.at(-1).predicted) + " prédit, " + rate(row.risk_groups.at(-1).observed) + " observé"])),
    el("p", "Contrôle de calibration : 0 modèle accepté sur 4. Le Test officiel reste fermé.", "minor")));
  return nodes;
}

const SETS = {development: "Réglage", fresh: "Neuf, lu une fois", development_fr: "Réglage", fresh_fr: "Deuxième jeu, vu ensuite", independent_fr: "Troisième jeu, vu ensuite",
  control_fr: "Quatrième jeu, vu ensuite", final_fr: "Jamais vu : chiffre à retenir"};
function documentPanel({sets}, language, warning) {
  return panel("Assistant : documents industriels, questions en " + language, table("Questions écrites à l'avance", ["Jeu", "Page attendue en 1er", "Dans les 5 premiers", "Hors sujet refusés", "Extraits conformes à la page"],
    Object.entries(sets).map(([name, row]) => [SETS[name] || name, rate(row.retrieval.hit_at_1), rate(row.retrieval.hit_at_5),
      row.retrieval.unsupported_correctly_refused + " sur " + row.retrieval.unsupported_questions,
      row.citations.excerpts_found_on_cited_page + " sur " + row.citations.excerpts_checked])),
    ...(warning ? [el("p", warning, "message")] : []), el("p", "Petit jeu écrit par le développeur, sans panel d'experts.", "minor"));
}

async function showEvaluation() {
  byId("admin-message").textContent = "Chargement des mesures…";
  const data = await request("/api/evaluations"), nodes = [];
  if (data.ai4i) nodes.push(...ai4iPanels(data.ai4i));
  if (data.vision) nodes.push(visionPanel(data.vision));
  if (data.vision_validation) nodes.push(visionValidationPanel(data.vision_validation));
  if (data.vision_unseen) nodes.push(unseenPanel(data.vision_unseen));
  if (data.scania) nodes.push(...fleetPanels(data.scania));
  if (data.documents) nodes.push(documentPanel(data.documents, "anglais"));
  if (data.documents_fr) nodes.push(documentPanel(data.documents_fr, "français", "Les manuels sont en anglais. Un petit vocabulaire écrit à la main traduit la question : il ne suffit pas pour des questions nouvelles. En cas d'échec, posez la question en anglais."));
  byId("evaluation-view").replaceChildren(...(nodes.length ? nodes : [empty("Aucun modèle évalué n'est installé sur cet ordinateur.")]));
  byId("admin-message").textContent = "";
}

/* Data quality and provenance */
function showData() {
  const {status} = state;
  if (!status) return;
  const modes = status.platform?.manufacturing.data, pictures = status.platform?.inspection.data, fleet = status.platform?.fleet.fleet, audit = status.scania.training_audit;
  const original = (text, href) => source({source_reference: href}, text);
  byId("sources-view").replaceChildren(table("Chaque activité garde ses propres données", ["Activité", "Jeu de données d'origine", "Usage ici", "Limites"], [
    ["Diagnostic industriel", original("AI4I 2020, Mendeley Data, DOI " + status.ai4i.source_identity.doi, "https://data.mendeley.com/datasets/5ww3zv87y7/1"),
      modes ? whole.format(modes.splits.train.rows) + " lignes d'entraînement, " + whole.format(modes.splits.validation.rows) + " de validation" : "Modèle non chargé",
      "Banc d'essai simulé" + (modes ? ". " + modes.excluded_label_disagreements + " lignes aux étiquettes contradictoires écartées. Test protégé jamais ouvert." : "")],
    ["Analyse d'image", original("Kaggle, zara2099, Industrial Machinery Fault Image Dataset", "https://www.kaggle.com/datasets/zara2099/industrial-machinery-fault-image-dataset"),
      pictures ? pictures.used_images + " images retenues" : "Modèle non chargé", "Images du web. Droits de réutilisation et étiquettes non vérifiés par un expert."],
    ["Surveillance de flotte", original("SCANIA Component X, version 2, DOI 10.5878/jvb5-d390", "https://researchdata.se/en/catalogue/dataset/2024-34/2"),
      fleet ? whole.format(fleet.vehicles) + " véhicules rejoués, " + whole.format(fleet.readouts) + " relevés" : "Modèle non chargé",
      "Véhicules réels, capteurs et temps anonymisés. Relecture historique. Test officiel jamais ouvert."]]),
    ...(modes ? [el("p", ["SHA-256 du fichier AI4I : ", digest(modes.csv_sha256)], "hint")] : []));
  byId("censoring-note").textContent = "Part des " + whole.format(audit.vehicles) + " véhicules d'entraînement SCANIA dont le suivi s'arrête avant chaque horizon. Leur issue reste inconnue.";
  byId("censoring-chart").replaceChildren(...audit.horizons.map((row) => {
    const bar = Object.assign(el("progress"), {max: audit.vehicles, value: row.unknown}), share = rate(row.unknown / audit.vehicles);
    bar.setAttribute("aria-label", "Pas " + row.step + " : " + share + " d'issues inconnues");
    return el("div", [el("span", "Pas " + row.step), bar, el("span", share)]);
  }));
  byId("censoring-table").replaceChildren(table("", ["Pas", "Réparés avant ce pas", "Issue inconnue"], audit.horizons.map(row => [String(row.step), whole.format(row.repairs), whole.format(row.unknown)])));
  const documents = [...(status.platform?.manufacturing_documents.documents || []).map(row => ["Équipements industriels", row]), ...(status.rag.documents || []).map(row => ["Données de flotte", row])];
  byId("documents-view").replaceChildren(documents.length ? table("", ["Document", "Fonds", "Auteur", "Licence", "SHA-256"],
    documents.map(([name, row]) => [source(row, row.title), name, row.source_owner, row.license, digest(row.content_sha256)])) : empty("Aucun index documentaire n'est construit sur cet ordinateur."));
}

async function showAudit() {
  const {audit} = await request("/api/platform");
  byId("audit-view").replaceChildren(el("p", [tag(audit.chain_intact ? "Chaîne d'empreintes intacte" : "Chaîne d'empreintes rompue", audit.chain_intact ? "ok" : "bad"),
    " " + whole.format(audit.events) + " événements enregistrés." + (audit.chain_intact ? "" : " Un enregistrement a été modifié.")]),
  audit.latest.length ? table("Les " + audit.latest.length + " derniers événements", ["Date", "Personne", "Événement", "Enregistrement"],
    audit.latest.map(row => [moment(row.created), row.actor, say(row.action), recordName(row.object)])) : empty(audit.events ? "Connectez-vous pour lire le détail des événements." : "Rien n'est encore enregistré."));
}

const VIEWS = {health: showHealth, models: showModels, experiments: showExperiments, evaluation: showEvaluation, monitoring: showMonitoring, data: showData, audit: showAudit};
onShow.admin = guarded(async (view) => {
  byId("admin-message").textContent = "";
  await VIEWS[view]?.();
}, "admin-message");
export function startAdmin(services) {
  list = services;
}
