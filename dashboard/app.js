"use strict";

const byId = (id) => document.getElementById(id);
const pages = {
  overview: "Accueil", ai4i: "Modèle AI4I binaire", scania: "Recherche sur la survie",
  vision: "Catalogue d'images", rag: "Documents SCANIA", review: "Comparaison des coûts",
  provenance: "Provenance des données", diagnosis: "Diagnostic", manuals: "Documentation technique",
  fleet: "Véhicules", decisions: "Centre de décision", platform: "Modèles et suivi", "evaluation-page": "Évaluation scientifique",
};
const contexts = {
  diagnosis: "Industrie", manuals: "Industrie", vision: "Industrie", ai4i: "Industrie",
  fleet: "Flotte SCANIA", decisions: "Flotte SCANIA", scania: "Flotte SCANIA", rag: "Flotte SCANIA",
};
const onShow = {};
const onStatus = [];
const labels = {
  ACADEMIC_INFERENCE_AVAILABLE: "Modèle de recherche prêt",
  MODEL_PACKAGE_UNAVAILABLE: "Modèle non installé",
  RELEASE_BLOCKED: "Mise en service bloquée",
  CATALOG_METADATA_ONLY: "Références seulement",
  DOCUMENT_INDEX_UNAVAILABLE: "Index à construire",
  DOCUMENT_RETRIEVAL_AVAILABLE: "PDF indexés",
  DOCUMENT_ASSISTANT_AVAILABLE: "Groq disponible",
  HUMAN_REVIEW_ONLY: "Revue humaine uniquement",
  UNOPENED_FOR_MODEL_EVALUATION: "Jamais ouvert pour évaluer un modèle",
  NO_BENCHMARK_ALERT: "Aucune alerte",
  REVIEW_REQUIRED: "Revue requise",
  INSUFFICIENT_EVIDENCE: "Preuves insuffisantes",
  VERIFIED_REFERENCE_ANSWER: "Réponse de référence vérifiée",
  EVIDENCE_ONLY: "Extraits trouvés",
  ANSWERED: "Réponse Groq citée",
};
const whole = new Intl.NumberFormat("fr");
const percent = new Intl.NumberFormat("fr", {style: "percent", maximumFractionDigits: 1});
let visionStatus = {};
const el = (tag, text, className) => {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
};

function navigate(focus) {
  const requested = location.hash.slice(1);
  const key = Object.hasOwn(pages, requested) ? requested : "overview";
  for (const name of Object.keys(pages)) {
    byId(name).hidden = name !== key;
    const link = document.querySelector("nav a[href='#" + name + "']");
    if (name === key) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  byId("location").textContent = pages[key];
  byId("context-name").textContent = contexts[key] || "Commun";
  onShow[key]?.();
  document.title = pages[key] + " · Maintenance Lab";
  if (focus) {
    byId(key + "-title").focus({preventScroll: true});
    window.scrollTo(0, 0);
  }
}
history.scrollRestoration = "manual";
document.addEventListener("click", (event) => {
  const link = event.target.closest("a[href^='#']");
  if (!link || !Object.hasOwn(pages, link.hash.slice(1)) || event.ctrlKey || event.metaKey ||
      event.altKey || event.shiftKey || event.button !== 0) return;
  event.preventDefault();
  if (location.hash !== link.hash) history.pushState(null, "", link.hash);
  navigate(true);
});
window.addEventListener("hashchange", () => {
  if (location.hash !== "#workspace") navigate(true);
});
byId("service-retry").addEventListener("click", () => window.location.reload());
navigate(false);

function badge(id, status, ready = false) {
  const node = byId(id);
  node.textContent = labels[status] || status;
  node.classList.toggle("ready", ready);
}

function result(id, entries) {
  const node = byId(id + "-result");
  node.replaceChildren(...entries.map(([label, value]) => {
    const wrapper = el("div");
    wrapper.append(el("dt", label), el("dd", value));
    return wrapper;
  }));
  node.hidden = entries.length === 0;
}

async function request(path, options) {
  let response, data;
  try {
    response = await fetch(path, options);
    data = await response.json();
  } catch {
    byId("service-down").hidden = false;
    byId("connection").textContent = "Service local indisponible";
    byId("connection").classList.remove("online");
    throw new Error("Le service local ne répond pas. Aucun résultat n'a été calculé.");
  }
  if (!response.ok) {
    const status = data.status === "REFERENCE_NOT_FOUND" ? "Cette image est absente du catalogue." : labels[data.status];
    throw new Error(data.error || status || "La demande locale a échoué.");
  }
  return data;
}

function post(path, payload) {
  return request(path, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload),
  });
}

function sourceLink(row, label) {
  const link = el("a", label);
  const url = new URL(row.source_reference);
  if (url.protocol === "https:" && url.hostname === "scania.open.care.snd.se") {
    if (row.page) url.hash = "page=" + row.page;
    link.href = url.href;
    link.target = "_blank";
    link.rel = "noreferrer";
  }
  return link;
}

function showScania(source) {
  const audit = source.training_audit;
  byId("vehicle-count").textContent = whole.format(audit.vehicles);
  byId("gate-count").textContent = source.release_check.passing_candidates + " / " + source.release_check.compared_candidates;
  for (const row of audit.horizons) {
    const ratio = row.unknown / audit.vehicles;
    const bar = el("progress");
    bar.max = audit.vehicles;
    bar.value = row.unknown;
    bar.setAttribute("aria-label", "Pas " + row.step + " : " + percent.format(ratio) + " inconnus");
    const line = el("div", undefined, "bar-row");
    line.append(el("span", "Pas " + row.step), bar, el("span", percent.format(ratio)));
    byId("scan-chart").append(line);
    const tr = el("tr");
    const heading = el("th", row.step);
    heading.scope = "row";
    tr.append(heading, el("td", whole.format(row.repairs)), el("td", whole.format(row.unknown)));
    byId("scan-data").append(tr);
  }
  result("scania", [
    ["Horizons", source.horizons.join(", ") + " pas anonymisés"],
    ["Incertitude", source.uncertainty],
    ["Test officiel", labels[source.protected_test]],
    ["SHA-256 du rapport de faisabilité", audit.report_sha256],
    ["Document de référence", audit.provenance],
  ]);
  const inference = source.research_inference;
  badge("scania-inference-state", inference ? "Recherche uniquement" : "Données non configurées", Boolean(inference));
  byId("scania-inference-controls").disabled = !inference;
  if (!inference) byId("scania-inference-message").textContent = "Lancez le tableau de bord avec le dossier d'entraînement SCANIA version 2.";
  for (const context of inference?.cases || []) {
    const option = el("option", "Cas réservé · " + context.split("-").at(-1));
    option.value = context;
    byId("scania-case").append(option);
  }
}

function showCorpus(rag) {
  const available = Boolean(rag.documents?.length);
  badge("rag-state", rag.status, available);
  badge("rag-mode", rag.status, available);
  byId("rag-controls").disabled = !available;
  byId("document-count").textContent = available ? whole.format(rag.document_count) : "—";
  byId("document-pages").textContent = available ? rag.page_count + " pages vérifiées et indexées" : "Index local absent";
  byId("corpus-note").textContent = available
    ? (rag.model ? "Groq · " + rag.model : "Recherche lexicale et extraits de pages, sans modèle de langage.")
    : "Construisez l'index PDF SCANIA approuvé pour activer la recherche.";
  byId("provenance-empty").hidden = available;
  for (const row of rag.documents || []) {
    const item = el("li");
    item.append(sourceLink(row, row.title), el("small", row.pages + " pages · " + row.license));
    byId("corpus").append(item);
    const record = el("li");
    record.append(sourceLink(row, row.title), el("small", row.source_owner + " · " + row.document_version),
      el("small", row.license + " · SHA-256 " + row.content_sha256));
    byId("provenance-docs").append(record);
  }
  if (available) {
    const samples = el("div", undefined, "samples");
    for (const question of ["Comment le dernier relevé est-il choisi au hasard en validation ?", "What are the class time windows before failure?"]) {
      const button = el("button", question);
      button.type = "button";
      button.addEventListener("click", () => {
        byId("question").value = question;
        byId("question").focus();
      });
      samples.append(button);
    }
    byId("rag-empty").after(samples);
  }
}

async function loadStatus() {
  try {
    const data = await request("/api/status");
    const ai4iReady = data.ai4i.status === "ACADEMIC_INFERENCE_AVAILABLE";
    badge("ai4i-state", data.ai4i.status, ai4iReady);
    badge("scania-state", data.scania.status);
    visionStatus = data.vision;
    badge("vision-state", data.vision.catalog_preview ? "Archive locale prête" : data.vision.status, true);
    byId("upload-controls").disabled = !data.vision.upload_preview;
    badge("vision-groq", data.vision.groq_upload_analysis ? "Groq · " + data.vision.model : "Analyse Groq inactive",
      data.vision.groq_upload_analysis);
    byId("ai4i-controls").disabled = !ai4iReady;
    byId("vision-controls").disabled = false;
    byId("connection").textContent = "Service local connecté";
    byId("connection").classList.add("online");
    byId("prov-ai4i").textContent = data.ai4i.model + " · Mendeley DOI " + data.ai4i.source_identity.doi +
      " · SHA-256 du CSV " + data.ai4i.source_identity.csv_sha256 + " · Évaluation protégée G2 en attente" +
      (ai4iReady ? " · SHA-256 du paquet " + data.ai4i.integrity_sha256 : " · Paquet H1 absent");
    const providerStates = data.groq || {};
    byId("prov-groq").textContent = ["text", "vision"].map(kind => {
      const config = providerStates[kind];
      return (kind === "text" ? "texte" : "images") + " : " + (config?.model || "modèle non défini") + " · " +
        (config?.state === "MODEL_AVAILABLE" ? "disponible" : "inactif");
    }).join(" / ");
    if (!ai4iReady) byId("ai4i-message").textContent = "Le paquet vérifié AI4I H1 n'est pas installé. Utilisez la page Diagnostic.";
    showScania(data.scania);
    showCorpus(data.rag);
    for (const show of onStatus) show(data.platform);
  } catch {
    byId("connection").textContent = "Service local indisponible";
    for (const id of ["ai4i-state", "scania-state", "vision-state", "rag-state", "rag-mode"]) badge(id, "Indisponible");
  }
}

function bindForm(id, callback) {
  const form = byId(id + "-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const fields = new FormData(form);
    const button = form.querySelector("button[type=submit]");
    const message = byId(id + "-message");
    button.disabled = true;
    form.setAttribute("aria-busy", "true");
    message.textContent = "Calcul en cours…";
    try {
      message.textContent = await callback(fields);
    } catch (error) {
      message.textContent = error.message;
    } finally {
      button.disabled = false;
      form.removeAttribute("aria-busy");
    }
  });
}

bindForm("ai4i", async (form) => {
  result("ai4i", []);
  result("review", []);
  byId("ai4i-empty").hidden = false;
  byId("review-empty").hidden = false;
  byId("probability").hidden = true;
  const record = Object.fromEntries(form);
  delete record.context;
  for (const field of Object.keys(record)) {
    if (field !== "product_type") record[field] = Number(record[field]);
  }
  const data = await post("/api/ai4i", {context_id: "ai4i:" + form.get("context"), record});
  const prediction = data.prediction;
  byId("probability").hidden = false;
  byId("ai4i-empty").hidden = true;
  byId("review-empty").hidden = true;
  byId("probability-value").textContent = percent.format(prediction.calibrated_failure_probability);
  byId("probability-meter").value = prediction.calibrated_failure_probability;
  const review = [
    ["Cas", data.context_id],
    ["Revue", labels[data.review.status]],
    ["Motif", data.review.reasons.join(" ")],
    ["Avertissements", prediction.support_warnings.join(", ") || "Aucun"],
  ];
  const explanation = prediction.explanation ? [
    ["Augmentent le score", prediction.explanation.increasing.join(", ") || "Aucun"],
    ["Diminuent le score", prediction.explanation.decreasing.join(", ") || "Aucun"],
  ] : [];
  result("ai4i", [
    ...review,
    ["Modèle", prediction.model_version],
    ["Seuil d'alerte", percent.format(prediction.decision_threshold)],
    ["Distance au seuil", percent.format(prediction.distance_to_threshold)],
    ["Statut du modèle", prediction.status],
    ["Entropie normalisée", prediction.normalized_entropy.toFixed(3)],
    ["Dispersion des arbres", prediction.tree_dispersion.toFixed(3)],
    ...explanation,
    ["SHA-256 du paquet", data.provenance.integrity_sha256],
  ]);
  result("review", [...review, ["Action", "Confirmation humaine requise"]]);
  return "Prédiction prête.";
});

bindForm("scania-inference", async (form) => {
  byId("scania-prediction-table").hidden = true;
  result("scania-inference", []);
  const data = await post("/api/scania/predict", {context_id: form.get("context")});
  const rows = data.horizons.map((row) => {
    const tr = el("tr");
    const horizon = el("th", row.horizon);
    horizon.scope = "row";
    tr.append(horizon, el("td", percent.format(row.cox_ph)), el("td", percent.format(row.weibull_aft)),
      el("td", percent.format(row.between_model_spread)));
    return tr;
  });
  byId("scania-prediction").replaceChildren(...rows);
  byId("scania-prediction-table").hidden = false;
  byId("scania-prediction-table").scrollIntoView({block: "nearest"});
  result("scania-inference", [
    ["Cas de recherche", data.context_id],
    ["Valeurs de capteur manquantes", data.missing_sensor_values],
    ["Incertitude", data.uncertainty],
    ["Exécution du modèle", data.provenance.training_run_id],
    ["SHA-256 du modèle", data.provenance.survival_parameters_sha256],
  ]);
  byId("review-scania-note").textContent = data.context_id + " · Risque non calibré. Mise en service bloquée.";
  return "Estimations de recherche prêtes. Aucune action n'est autorisée.";
});

async function showReference(imageId) {
  const data = await request("/api/vision?" + new URLSearchParams({image_id: imageId}));
  if (visionStatus.catalog_preview && data.review_disposition === "RETAIN_FOR_EXPLORATORY_REFERENCE") {
    const preview = byId("vision-catalog-image");
    preview.hidden = false;
    preview.src = "/api/vision/preview?" + new URLSearchParams({image_id: imageId});
    preview.onerror = () => { preview.hidden = true; };
  }
  result("vision", [
    ["Cas", data.context_id],
    ["Référence d'origine", data.original_reference],
    ["Dossier Kaggle", data.original_folder_labels],
    ["Statut de revue", data.review_disposition === "RETAIN_FOR_EXPLORATORY_REFERENCE" ? "Conservée pour exploration" : "Écartée"],
    ["Droits de réutilisation", data.reuse_rights === "UNVERIFIED" ? "Non vérifiés" : data.reuse_rights],
    ["Étiquette de panne vérifiée", data.verified_failure_label === "UNVERIFIED" ? "Non vérifiée" : data.verified_failure_label || "Aucune"],
    ["Catalog", data.provenance],
  ]);
}

bindForm("vision", async (form) => {
  const term = form.get("image_id").trim();
  byId("vision-matches").replaceChildren();
  byId("vision-catalog-image").hidden = true;
  result("vision", []);
  if (/^[0-9a-f]{64}$/i.test(term)) {
    await showReference(term.toLowerCase());
    return "Référence affichée.";
  }
  const data = await request("/api/vision/search?" + new URLSearchParams({q: term}));
  byId("vision-matches").classList.toggle("gallery", Boolean(visionStatus.catalog_preview));
  for (const row of data.references) {
    const item = el("li");
    const button = el("button", row.original_reference);
    button.type = "button";
    if (visionStatus.catalog_preview) {
      const thumbnail = el("img");
      thumbnail.alt = "";
      thumbnail.loading = "lazy";
      thumbnail.src = "/api/vision/preview?" + new URLSearchParams({image_id: row.image_id});
      thumbnail.onerror = () => { thumbnail.hidden = true; };
      button.prepend(thumbnail);
    }
    button.addEventListener("click", async () => {
      byId("vision-message").textContent = "Chargement de la référence…";
      try {
        await showReference(row.image_id);
        byId("vision-message").textContent = "Référence affichée.";
      } catch (error) {
        byId("vision-message").textContent = error.message;
      }
    });
    item.append(button);
    byId("vision-matches").append(item);
  }
  if (data.references.length === 0) return "Aucune référence ne correspond.";
  return data.references.length + " références affichées sur " + data.total + ".";
});

async function imageUpload(file, analyze) {
  if (!file?.size || file.size > 4 * 1024 * 1024) throw new Error("Choisissez une image de 4 Mio maximum.");
  const path = analyze ? "/api/vision/analyze" : "/api/vision/upload";
  const data = await request(path, {
    method: "POST", body: file,
    headers: {"Content-Type": file.type, "X-Image-Cloud-Consent": analyze ? "yes" : "no"},
  });
  if (byId("vision-file").files[0] !== file) return;
  byId("vision-upload-image").src = data.preview;
  byId("vision-upload-image").hidden = false;
  const details = [["Dimensions", data.provenance.width + " × " + data.provenance.height],
    ["SHA-256 de l'image", data.provenance.sha256]];
  if (data.analysis) {
    details.push(["Fournisseur", data.provider + " · " + data.model],
      ["Observations visibles", data.analysis.visible.join(" ")],
      ["Apparence", {NO_OBVIOUS_UNUSUAL_FEATURES: "Rien d'inhabituel", POSSIBLY_UNUSUAL: "Peut-être inhabituelle", INDETERMINATE: "Indéterminée"}[data.analysis.appearance]],
      ["Interprétation provisoire", data.analysis.interpretation],
      ["Limites", data.analysis.limitations]);
    byId("review-vision-note").textContent = "Les observations de Groq pour l'image " + data.provenance.sha256.slice(0, 12) +
      " exigent une revue humaine. " + data.analysis.limitations;
  }
  result("upload", details);
}

function updateVisionConsent() {
  byId("vision-analyze").disabled = !visionStatus.groq_upload_analysis ||
    !byId("vision-file").files.length || !byId("vision-consent").checked;
}
byId("vision-consent").addEventListener("change", updateVisionConsent);
byId("vision-file").addEventListener("change", () => {
  byId("vision-consent").checked = false;
  byId("vision-upload-image").hidden = true;
  byId("upload-message").textContent = "";
  byId("review-vision-note").textContent = "Choisissez une image pour l'examiner.";
  result("upload", []);
  updateVisionConsent();
});
bindForm("upload", async () => {
  await imageUpload(byId("vision-file").files[0], false);
  return "Aperçu local prêt.";
});
byId("vision-analyze").addEventListener("click", async () => {
  const file = byId("vision-file").files[0];
  byId("vision-analyze").disabled = true;
  byId("vision-consent").disabled = true;
  byId("vision-file").disabled = true;
  byId("upload-message").textContent = "En attente de Groq Vision…";
  try {
    await imageUpload(file, true);
    byId("upload-message").textContent = "Observations exploratoires prêtes à relire.";
  } catch (error) {
    byId("upload-message").textContent = error.message;
  } finally {
    byId("vision-file").disabled = false;
    byId("vision-consent").disabled = false;
    updateVisionConsent();
  }
});

bindForm("rag", async (form) => {
  const question = form.get("question").trim();
  if (!question) throw new Error("Saisissez une question.");
  const turn = el("div", undefined, "turn");
  const answer = el("div", "Recherche dans les pages approuvées…", "answer");
  turn.append(el("p", question, "query"), answer);
  const chat = byId("chat");
  chat.append(turn);
  chat.scrollTop = chat.scrollHeight;
  byId("rag-empty").hidden = true;
  try {
    const data = await post("/api/rag", {question});
    answer.replaceChildren(el("strong", labels[data.status]), el("p", data.answer));
    if (data.citations.length) {
      const chips = el("div", undefined, "citations");
      for (const citation of data.citations) {
        chips.append(sourceLink(citation, citation.title.split(" — ")[0] + " · p. " + citation.page));
      }
      answer.append(chips);
      const quoted = data.citations.filter(citation => citation.quote);
      if (quoted.length) {
        const verification = el("details", undefined, "passages");
        verification.append(el("summary", "Citations vérifiées"));
        for (const citation of quoted) {
          verification.append(el("p", "p. " + citation.page + " · " + citation.quote));
        }
        answer.append(verification);
      }
      byId("review-rag-note").textContent = "La dernière réponse cite " +
        data.citations.map(citation => citation.title.split(" — ")[0] + " p. " + citation.page).join(", ") +
        ". Vérifiez la source avant d'agir.";
    }
    if (data.evidence.length) {
      const passages = el("details", undefined, "passages");
      passages.open = data.status === "EVIDENCE_ONLY";
      passages.append(el("summary", "Extraits trouvés (" + data.evidence.length + ")"));
      for (const passage of data.evidence) {
        const para = el("p");
        para.append(sourceLink(passage, passage.title.split(" — ")[0] + " · p. " + passage.page),
          document.createTextNode(" — " + passage.snippet));
        passages.append(para);
      }
      answer.append(passages);
    }
    if (byId("question").value.trim() === question) byId("question").value = "";
    chat.scrollTop = chat.scrollHeight;
    return labels[data.status];
  } catch (error) {
    answer.textContent = error.message;
    throw error;
  }
});

const impactActions = {inspection: "Inspection", monitoring: "Surveillance", repair: "Réparation",
  replacement: "Remplacement", expert_escalation: "Avis d'un expert"};
for (const [action, title] of Object.entries(impactActions)) {
  const row = el("tr");
  const heading = el("th", title);
  heading.scope = "row";
  row.append(heading);
  for (const [field, description] of [["direct_cost", "coût direct"], ["duration_hours", "durée en heures"],
                                     ["residual_probability", "probabilité résiduelle"]]) {
    const cell = el("td");
    const input = el("input");
    input.name = action + "_" + field;
    input.type = "number";
    input.min = "0";
    input.step = "any";
    if (field === "residual_probability") input.max = "1";
    input.setAttribute("aria-label", title + " " + description);
    cell.append(input);
    row.append(cell);
  }
  byId("impact-action-inputs").append(row);
}

const fieldNames = {
  production_units_per_hour: "unités par heure", failure_downtime_hours: "arrêt en cas de panne",
  downtime_cost_per_hour: "coût d'une heure d'arrêt", failure_direct_cost: "coût direct de la panne",
  inspection_slots: "créneaux d'inspection", repair_hours: "durée de réparation", replacement_hours: "durée de remplacement",
  duration_hours: "durée", direct_cost: "coût direct", residual_probability: "probabilité résiduelle",
  additional_failure_consequence: "conséquence de la panne", USER_SCENARIO: "hypothèses de scénario",
  OWNER_OPERATING_INPUT: "valeurs réelles de l'exploitant", INSPECTION_CAPACITY_UNCONFIRMED: "créneau d'inspection non confirmé",
  NO_INSPECTION_CAPACITY: "aucun créneau d'inspection", DOWNTIME_LIMIT_UNCONFIRMED: "durée d'arrêt non confirmée",
  DOWNTIME_LIMIT_AT_RISK: "arrêt maximal dépassé ou incertain", RULE_OR_CALIBRATED_EVIDENCE_MISSING: "règle ou probabilité calibrée absente",
  AT_OR_ABOVE_RULE_THRESHOLD: "au-dessus du seuil de la règle", BELOW_RULE_THRESHOLD: "sous le seuil de la règle",
  UNCERTAINTY_CROSSES_RULE_THRESHOLD: "l'incertitude recoupe le seuil",
};
let latestImpact;
const numeric = (form, key) => form.get(key) === "" ? undefined : Number(form.get(key));
const prettyField = (item) => fieldNames[item] || item.toLowerCase().replaceAll("_", " ");
function range(value, currency = "") {
  if (!value) return "Indisponible";
  const format = new Intl.NumberFormat("fr", {maximumFractionDigits: 3});
  const suffix = currency ? " " + currency : "";
  return format.format(value.base) + suffix + (value.low === value.high ? "" :
    " (" + format.format(value.low) + "–" + format.format(value.high) + suffix + ")");
}

bindForm("impact", async (form) => {
  latestImpact = undefined;
  byId("impact-export").disabled = true;
  result("impact", []);
  byId("impact-comparison").hidden = true;
  const inputs = Object.fromEntries(["production_units_per_hour", "failure_downtime_hours",
    "downtime_cost_per_hour", "failure_direct_cost", "inspection_slots"].map(key => [key, numeric(form, key)]));
  const low = numeric(form, "failure_low");
  const high = numeric(form, "failure_high");
  if (low !== undefined || high !== undefined) {
    if ([low, high, inputs.failure_downtime_hours].includes(undefined)) throw new Error("Renseignez l'arrêt attendu et ses deux bornes.");
    inputs.failure_downtime_hours = {low, base: inputs.failure_downtime_hours, high};
  }
  const actions = {};
  for (const action of Object.keys(impactActions)) {
    const values = Object.fromEntries(["direct_cost", "duration_hours", "residual_probability"].map(
      key => [key, numeric(form, action + "_" + key)]));
    if (Object.values(values).some(value => value !== undefined)) actions[action] = values;
  }
  const policy = {};
  if (form.get("basis")) policy.basis = form.get("basis");
  if (form.get("policy_reference")) policy.reference = form.get("policy_reference");
  if (form.get("priority_order")) policy.criticality_order = form.get("priority_order").split(",");
  const maximum = numeric(form, "max_downtime_hours");
  if (maximum !== undefined) policy.max_downtime_hours = maximum;
  const cutoff = numeric(form, "priority_probability_cutoff");
  if (cutoff !== undefined) policy.priority_probability_cutoff = cutoff;
  const probability = form.has("probability_attested") ? {
    kind: "OWNER_ATTESTED_CALIBRATED", equipment_id: form.get("equipment_id").trim(),
    reference: form.get("probability_reference"), horizon: form.get("probability_horizon"),
    baseline_probability: numeric(form, "baseline_probability"),
  } : {};
  const assessment = await post("/api/decision/impact", {
    equipment_id: form.get("equipment_id"), context: form.get("context"), provenance: form.get("provenance"),
    currency: form.get("currency"), criticality: form.get("criticality") || null,
    inputs, actions, policy, probability_evidence: probability,
  });
  latestImpact = assessment;
  byId("impact-export").disabled = false;
  const {failure_impact: impact, currency} = assessment;
  result("impact", [
    ["Équipement et source", assessment.equipment_id + " · " + assessment.provenance],
    ["Nature des valeurs", prettyField(assessment.context)],
    ["Unités de production perdues", range(impact.lost_production_units)],
    ["Coût de l'arrêt", range(impact.downtime_cost, currency)],
    ["Conséquence de la panne", range(impact.additional_failure_consequence, currency)],
    ["Valeurs manquantes", assessment.missing_inputs.map(prettyField).join(", ") || "Aucune"],
    ["Priorité par criticité", assessment.priority_band ?? "Aucune règle applicable"],
    ["Priorité par risque", prettyField(assessment.risk_priority)],
    ["Ordre de comparaison", assessment.ranking.map(action => impactActions[action]).join(" → ") || "Valeurs comparables insuffisantes"],
    ["Sensibilité aux bornes", assessment.ranking_stable_over_ranges === null ? "Indisponible" :
      assessment.ranking_stable_over_ranges ? "L'ordre tient sur toutes les bornes" : "Les intervalles se chevauchent"],
    ["Calcul", Object.values(assessment.formulas).join(" · ")],
    ["Approbation", "Une confirmation technique et une approbation humaine sont requises."],
  ]);
  byId("impact-comparison-rows").replaceChildren(...assessment.alternatives.map((item) => {
    const row = el("tr");
    const name = el("th", impactActions[item.action]);
    name.scope = "row";
    row.append(name, el("td", range(item.planned_cost, currency)), el("td", range(item.expected_total, currency)),
      el("td", item.constraints.concat(item.missing).map(prettyField).join(", ") || "Aucune"));
    return row;
  }));
  byId("impact-comparison").hidden = !assessment.alternatives.length;
  return assessment.status === "COMPARISON_READY" ? "Comparaison de coûts prête à relire. Ce n'est pas une recommandation." : "Résultat partiel. Vérifiez les valeurs manquantes.";
});

byId("impact-export").addEventListener("click", () => {
  if (!latestImpact) return;
  const {equipment_id, provenance, policy, probability_evidence, ...summary} = latestImpact;
  if (summary.context === "OWNER_OPERATING_INPUT") {
    delete summary.inputs;
    delete summary.failure_impact;
    summary.alternatives = summary.alternatives.map(({action, constraints, missing}) => ({action, constraints, missing}));
  }
  const safe = {...summary, policy: {basis: policy.basis},
    probability_evidence: {kind: probability_evidence.kind, horizon_specified: Boolean(probability_evidence.horizon)}};
  const url = URL.createObjectURL(new Blob([JSON.stringify(safe, null, 2)], {type: "application/json"}));
  const download = el("a");
  download.href = url;
  download.download = "comparaison-maintenance.json";
  download.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
