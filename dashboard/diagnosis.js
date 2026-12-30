/* Guided diagnosis: measurements, results, optional picture, impact and decision, report. */
import {bindForm, bullets, busy, byId, createReport, el, factList, FAILURES, guarded, link, number, onShow, post, recorded, request, say, source, state,
  tag, VISUAL_CLASSES} from "./core.js";
import {attach} from "./agent.js";
import {caseKey, openCase} from "./journey.js";
import {visualView} from "./inspection.js";
import {pace, point} from "./scene.js";
import {contributionBars, simulation} from "./simulate.js";
import {economicsPart, fillAssessment, impactPart, proposalFacts, readAssessment, routingPart, showAssessment, showProposal} from "./assessment.js";

const ROLES = {possible_cause: "Cause possible, à confirmer", inspection: "Vérification recommandée",
  measurement: "Mesure à vérifier", prevention: "Maintenance préventive", action: "Action à envisager", repair_or_replace: "Réparer ou remplacer", safety: "Sécurité"};
const INPUTS = {product_type: ["f-type", "Type de produit", ""], air_temperature_K: ["f-air", "Température de l'air", "K"],
  process_temperature_K: ["f-process", "Température du procédé", "K"], rotational_speed_rpm: ["f-speed", "Vitesse de rotation", "tr/min"],
  torque_Nm: ["f-torque", "Couple", "Nm"], tool_wear_min: ["f-wear", "Usure de l'outil", "min"]};
/* What each measurement describes on the drawing of the machine. It helps to read the form: it does not place a failure. */
const DRAWN = {air_temperature_K: ["cooling", "l’air qui refroidit la carcasse"], process_temperature_K: ["winding", "la chaleur produite pendant l’usinage"],
  rotational_speed_rpm: ["rotor", "la vitesse de la partie tournante"], torque_Nm: ["gears", "l’effort transmis par les engrenages"], tool_wear_min: ["shaft", "l’outil, monté en bout d’arbre"]};
const LIMIT = 4 * 1024 * 1024;
const PARTS = ["measures", "results", "image", "impact", "report"];  // The last part of the address, for example #diagnosis/12/impact.
let diagnosis = null, step = 1, examples = [], example = null, picked = null, pictured = null, sent = null;

/* Steps */
function show(wanted, focus = true, replace = false) {
  if (wanted > 1 && !diagnosis) return;
  step = wanted;
  const address = "#diagnosis/" + diagnosis?.id + "/" + PARTS[step - 1];
  if (diagnosis && location.hash.startsWith("#diagnosis") && location.hash !== address) {
    history[replace ? "replaceState" : "pushState"](null, "", address);  // A reload and the Back button keep the step.
    window.dispatchEvent(new Event("page-shown"));
  }
  for (const panel of document.querySelectorAll("#diagnosis [data-panel]")) panel.hidden = Number(panel.dataset.panel) !== step;
  for (const item of byId("steps").querySelectorAll("button")) {
    const own = Number(item.dataset.step);
    item.disabled = own > 1 && !diagnosis;
    item.classList.toggle("past", own < step);
    if (own === step) item.setAttribute("aria-current", "step");
    else item.removeAttribute("aria-current");
  }
  byId("diagnosis-restart").hidden = !diagnosis;
  if (step === 5) showSummary();
  if (focus) {
    byId("step-" + step + "-title").focus({preventScroll: true});
    window.scrollTo(0, 0);
  }
}
byId("steps").addEventListener("click", (event) => {
  const item = event.target.closest("button");
  if (item) show(Number(item.dataset.step));
});
for (const item of document.querySelectorAll("#diagnosis [data-goto]")) item.addEventListener("click", () => show(Number(item.dataset.goto)));

function forget() {
  if (diagnosis && caseKey() === "MANUFACTURING:" + diagnosis.id) openCase(null);
  diagnosis = null;
  if (location.hash.startsWith("#diagnosis/")) history.replaceState(null, "", "#diagnosis");
  byId("modes-message").textContent = "";
  show(1, false);
}
byId("diagnosis-restart").addEventListener("click", () => {
  byId("modes-form").reset();
  gauges();
  byId("modes-example").value = "";
  example = null;
  clearErrors();
  forget();
  show(1);
});

/* Step 1: measurements */
function errorOf(field) {
  return byId(INPUTS[field][0].replace("f-", "e-"));
}
function flag(field, text, soft = false) {
  const note = errorOf(field);
  note.textContent = text;
  note.hidden = !text;
  note.classList.toggle("soft", soft);
  if (text && !soft) byId(INPUTS[field][0]).setAttribute("aria-invalid", "true");
  else byId(INPUTS[field][0]).removeAttribute("aria-invalid");
}
/* Where the typed value stands inside the range that the model knows. */
const spans = {};
function gauge(field) {
  const bar = spans[field], input = byId(INPUTS[field][0]), limits = state.status?.platform?.manufacturing.support;
  if (!bar || !limits) return;
  const low = limits.minimum[field], high = limits.maximum[field], share = (Number(input.value) - low) / (high - low), typed = input.value !== "" && !input.validity.badInput;
  bar.classList.toggle("set", typed);
  bar.classList.toggle("outside", typed && (share < 0 || share > 1));
  bar.style.setProperty("--at", Math.min(Math.max(typed ? share : 0, 0), 1));
  if (field === "rotational_speed_rpm") pace(byId("bench-scene"), typed ? share : null);
}
const gauges = () => Object.keys(spans).forEach(gauge);
byId("modes-form").addEventListener("focusin", (event) => {
  const [part, words] = DRAWN[event.target.name] || [];
  point(byId("bench-scene"), part);
  byId("bench-caption").textContent = part ? INPUTS[event.target.name][1] + " : " + words + ". Le dessin aide à lire la mesure, il ne localise pas une panne." : "Choisissez une mesure : la pièce qu’elle décrit s’allume sur le dessin.";
});
function clearErrors() {
  for (const field of Object.keys(INPUTS)) flag(field, "");
  byId("modes-partial").hidden = true;
}
/* Warn as soon as a value leaves the range the model knows. The server still decides. */
function checkRange(field) {
  const input = byId(INPUTS[field][0]), limits = state.status?.platform?.manufacturing.support;
  if (input.validity.badInput) return flag(field, "Saisissez un nombre.");
  const value = Number(input.value), low = limits?.minimum[field], high = limits?.maximum[field];
  if (input.value !== "" && input.name.endsWith("_K") && value < 150) return flag(field, "Saisissez des kelvins : ajoutez 273,15 aux degrés Celsius.");
  const outside = input.value !== "" && low !== undefined && (value < low || value > high);
  return flag(field, outside ? "Hors du domaine connu du modèle (" + number(low, 1) + " à " + number(high, 1) + "). Il ne fera pas de prédiction." : "", true);
}
byId("modes-form").addEventListener("input", (event) => {
  byId("modes-example").value = "";
  example = null;
  byId("modes-partial").hidden = true;
  if (diagnosis) forget();
  checkRange(event.target.name);
  gauge(event.target.name);
});
byId("modes-example").addEventListener("change", (event) => {
  example = examples[event.target.value] || null;
  for (const field of Object.keys(INPUTS)) byId(INPUTS[field][0]).value = example ? example.record[field] : "";
  gauges();
  clearErrors();
  forget();
});

async function predict() {
  const record = {};
  for (const [field, [id]] of Object.entries(INPUTS)) {
    const {value} = byId(id);
    record[field] = value === "" ? null : field === "product_type" ? value : Number(value);
  }
  const chosen = example;
  diagnosis = await post("/api/manufacturing/predict", {record});
  showResults(chosen);
  resetPicture();
  showDecision(true);
  byId("diagnosis-report-message").textContent = "";
  show(2);
  openCase({context: "MANUFACTURING", id: diagnosis.id});
  return "Diagnostic nº " + diagnosis.id + " enregistré.";
}
bindForm("modes", async () => {
  const fields = Object.keys(INPUTS), wrong = fields.filter(field => byId(INPUTS[field][0]).validity.badInput);
  wrong.forEach(field => flag(field, "Saisissez un nombre."));
  if (wrong.length) throw new Error("Corrigez les valeurs signalées.");
  const missing = fields.filter(field => byId(INPUTS[field][0]).value === "");
  missing.forEach(field => flag(field, "À renseigner."));
  byId("modes-partial").hidden = !missing.length;
  if (missing.length) {
    byId(INPUTS[missing[0]][0]).focus();
    throw new Error("Le modèle a besoin des six mesures. Une valeur manquante n'est jamais remplacée.");
  }
  return predict();
});
byId("modes-partial").addEventListener("click", guarded(predict, "modes-message"));

/* Step 2: results */
function meter(mode) {
  const track = el("div", undefined, "meter"), fill = el("i"), cut = el("b");
  fill.style.width = mode.score * 100 + "%";
  cut.style.left = mode.threshold * 100 + "%";
  if (mode.threshold < .12) cut.className = "near-start";
  if (mode.threshold > .88) cut.className = "near-end";
  track.append(fill, cut);
  track.setAttribute("role", "img");
  track.setAttribute("aria-label", "Score " + number(mode.score, 3) + ", seuil " + number(mode.threshold, 3));
  return track;
}
/* Every scored failure on one scale from 0 to 1, each with its own threshold. */
export function board(modes) {
  const rows = modes.filter(mode => mode.score !== null && mode.status !== "ABSTAINED").sort((a, b) => b.score / b.threshold - a.score / a.threshold);
  if (!rows.length) return null;
  return el("div", [el("div", rows.map(mode => el("div", [el("span", [symbol(mode.mode), el("b", mode.name)], "board-name"), meter(mode),
    el("span", [el("strong", number(mode.score, 3)), el("small", "seuil " + number(mode.threshold, 3))], "board-score")],
  mode.score >= mode.threshold ? "over" : "")), "board-rows"), el("p", "Le trait vertical marque le seuil de chaque modèle. Un score n’est pas une probabilité.", "hint")], "board");
}
/* The same drawing for a failure everywhere on the page. */
function symbol(code) {
  const space = "http://www.w3.org/2000/svg", drawing = document.createElementNS(space, "svg"), use = document.createElementNS(space, "use");
  drawing.setAttribute("aria-hidden", "true");
  drawing.setAttribute("class", "mode-icon");
  use.setAttribute("href", "#i-" + code.toLowerCase());
  drawing.append(use);
  return drawing;
}
const title = (mode) => [symbol(mode.mode), mode.name + " ", el("span", mode.mode, "code")];
const evaluationLink = () => link("Évaluation des modèles", "#admin/evaluation");

function foundCard(mode) {
  const sure = mode.status === "DETECTED";
  const head = el("div", [el("h3", title(mode)), tag(say(mode.status), sure ? "warn" : "")], "panel-head");
  return el("article", [head,
    mode.reliability === "LOW" ? el("p", [tag("À confirmer"), " Résultat fragile : " + mode.limitation + " ", evaluationLink()]) : null, el("p", FAILURES[mode.mode][1]),
    el("p", "Score " + number(mode.score, 3) + " pour un seuil de " + number(mode.threshold, 3) + "." +
      (sure ? "" : " " + mode.members_above_threshold + " versions du modèle sur " + mode.members + " dépassent le seuil.")),
    el("h4", "Mesures qui ont le plus pesé"),
    contributionBars(mode) || bullets(mode.factors.map(item => item.factor + " à " + item.value + " (médiane " + item.median + ") " +
      (item.score_change >= 0 ? "augmente" : "diminue") + " le score de " + number(Math.abs(item.score_change), 3)))], sure ? "found" : "found unsure");
}

/* No score reached its threshold. The measured quality of each model is in the evaluation page. */
function otherModes(modes) {
  return el("div", modes.map(mode => el("div", [
    el("div", [el("h3", title(mode)), tag(say(mode.status))], "panel-head"),
    mode.score === null ? null : el("p", mode.status === "ABSTAINED" ? "Score non retenu hors du domaine." : "Score " + number(mode.score, 3) + ", seuil " + number(mode.threshold, 3) +
      "." + (mode.reliability === "LOW" ? " Un cas peut échapper à ce modèle." : ""), "hint"),
    mode.contributions?.length ? el("details", [el("summary", "Contribution de chaque mesure"), contributionBars(mode)]) : null,
  ], "mode guide")));
}
/* A failure without a model has no result: neither predicted, nor excluded. */
function withoutModel(modes) {
  return el("div", modes.map(mode => el("div", [el("div", [el("h3", title(mode)), tag("Prédiction indisponible")], "panel-head"),
    el("p", ["Ni prédite, ni exclue. ", evaluationLink()], "hint")], "mode guide")));
}

function showResults(chosen) {
  const {prediction} = diagnosis, found = prediction.modes.filter(mode => ["DETECTED", "UNCERTAIN"].includes(mode.status));
  const absent = prediction.modes.filter(mode => mode.status === "UNSUPPORTED");
  const others = prediction.modes.filter(mode => !found.includes(mode) && !absent.includes(mode)), detected = prediction.detected.length;
  byId("step-2-title").dataset.state = prediction.status;
  byId("step-2-title").textContent = {
    FAILURE_DETECTED: detected > 1 ? detected + " défaillances prédites" : "Une défaillance prédite",
    NO_FAILURE_DETECTED: "Aucune défaillance prédite", UNCERTAIN: "Résultat incertain",
    INSUFFICIENT_INFORMATION: "Mesures insuffisantes pour prédire", OUT_OF_DISTRIBUTION: "Mesures hors du domaine du modèle",
  }[prediction.status];
  const intro = {
    NO_FAILURE_DETECTED: "Aucun score n'atteint son seuil. Cela n'exclut pas une panne que le modèle ne connaît pas.",
    UNCERTAIN: "Les versions du modèle ne sont pas d'accord entre elles. Faites vérifier la machine.",
    OUT_OF_DISTRIBUTION: "Le modèle ne se prononce pas : ces valeurs ne ressemblent pas à ses données d'entraînement.",
    INSUFFICIENT_INFORMATION: "À renseigner : " + prediction.missing.join(", ") + ".",
  }[prediction.status];
  const nodes = [];
  if (intro) nodes.push(el("p", intro));
  if (prediction.reasons.length && prediction.status !== "INSUFFICIENT_INFORMATION") nodes.push(bullets(prediction.reasons));
  if (chosen) {
    nodes.push(el("p", "Pour cet exemple, le banc d'essai enregistre : " +
      (chosen.recorded_modes.map(code => FAILURES[code][0].toLowerCase()).join(" et ") || "aucune défaillance") + ".", "message"));
  }
  const drawn = board(prediction.modes);
  if (drawn) nodes.push(drawn);
  if (found.length) nodes.push(el("div", found.map(foundCard), "found-list"));
  if (others.length) nodes.push(el("h3", prediction.status === "OUT_OF_DISTRIBUTION" ? "Défaillances sans réponse" : "Défaillances non prédites"), otherModes(others));
  if (absent.length) nodes.push(el("h3", "Hors de portée du modèle"), withoutModel(absent));
  if (prediction.derived) {
    const {temperature_gap_K: gap, mechanical_power_W: power, wear_torque_minNm: load} = prediction.derived;
    nodes.push(el("h3", "Grandeurs calculées à partir des mesures"), el("div", [["hdf", "Écart de température procédé-air", number(gap, 1), "K"], ["pwf", "Puissance mécanique", number(power), "W"], ["osf", "Usure × couple", number(load), "min·Nm"]]
      .map(([code, label, value, unit]) => el("div", [symbol(code), el("span", label), el("strong", [value, el("small", unit)])])), "readouts"));
  }
  if (prediction.modes.length) nodes.push(el("p", prediction.score_semantics, "message"));
  if (prediction.modes.length) nodes.push(simulation(diagnosis));
  byId("modes-view").replaceChildren(...nodes);
}

/* Step 3: optional picture */
function setPicture(file) {
  picked = file;
  const ready = Boolean(file) || Boolean(byId("inspection-catalog").value);
  byId("dropzone").hidden = ready;
  byId("inspection-preview").hidden = !ready;
  byId("inspection-edit").hidden = !ready;
  byId("inspection-submit").disabled = !ready;
}
function clearPicture() {
  byId("inspection-file").value = byId("inspection-catalog").value = "";
  byId("inspection-image").removeAttribute("src");
  byId("inspection-message").textContent = "";
  setPicture(null);
}
function resetPicture() {
  pictured = sent = null;
  clearPicture();
  byId("inspection-component").value = "";
  byId("inspection-form").hidden = byId("visual-view").hidden = byId("visual-edit").hidden = byId("image-continue").hidden = true;
  byId("image-choice").hidden = false;
}
/* The server decodes the file and returns a cleaned preview, so a bad file is refused here. */
async function choose(file) {
  if (!file) return;
  clearPicture();
  if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) throw new Error("Choisissez une image JPEG, PNG ou WebP.");
  if (file.size > LIMIT) throw new Error("Choisissez une image de 4 Mio maximum.");
  byId("inspection-message").textContent = "Vérification du fichier…";
  const {preview, provenance} = await request("/api/vision/upload", {method: "POST", body: file, headers: {"Content-Type": file.type}});
  byId("inspection-image").src = preview;
  byId("inspection-caption").textContent = file.name + ", " + provenance.width + " × " + provenance.height + " pixels";
  setPicture(file);
  byId("inspection-message").textContent = "";
}
const pick = guarded(choose, "inspection-message");
byId("inspection-file").addEventListener("change", event => pick(event.target.files[0]));
byId("inspection-replace").addEventListener("click", () => {
  if (picked) byId("inspection-file").click();
  else clearPicture();
});
byId("inspection-clear").addEventListener("click", clearPicture);
for (const name of ["dragover", "dragleave", "drop"]) {
  byId("dropzone").addEventListener(name, (event) => {
    event.preventDefault();
    byId("dropzone").classList.toggle("over", name === "dragover");
    if (name === "drop") pick(event.dataTransfer.files[0]);
  });
}
byId("inspection-catalog").addEventListener("change", (event) => {
  const {value, selectedOptions} = event.target;
  picked = null;
  byId("inspection-file").value = "";
  if (value) {
    byId("inspection-image").src = "/api/vision/preview?" + new URLSearchParams({image_id: value});
    byId("inspection-caption").textContent = "Image de référence " + selectedOptions[0].textContent;
  }
  setPicture(null);
});
function askPicture() {
  byId("image-choice").hidden = byId("visual-view").hidden = byId("visual-edit").hidden = true;
  byId("inspection-form").hidden = false;
}
byId("image-yes").addEventListener("click", () => {
  askPicture();
  byId("inspection-file").focus();
});
byId("image-no").addEventListener("click", () => show(4));
/* The server computes the direction again when the picture changes. */
function keep(updated) {
  diagnosis = {...updated, proposal: diagnosis.proposal};
  showDecision(false);
  recorded();
}
byId("visual-replace").addEventListener("click", () => {
  clearPicture();
  askPicture();
});
byId("visual-remove").addEventListener("click", guarded(async () => {
  keep(await post("/api/manufacturing/image/remove", {diagnosis: diagnosis.id}));
  resetPicture();
  byId("diagnosis-report-message").textContent = "";
  byId("inspection-message").textContent = "Image retirée du diagnostic nº " + diagnosis.id + ".";
}, "inspection-message"));

bindForm("inspection", async (form) => {
  const component = form.get("component"), catalog = byId("inspection-catalog").value, wanted = diagnosis, file = picked;
  if (!component) {
    byId("inspection-component").focus();
    throw new Error("Indiquez ce que montre l'image.");
  }
  const started = Date.now(), message = byId("inspection-message");
  const timer = setInterval(() => {
    message.textContent = "Contrôle de qualité et analyse en cours depuis " + Math.round((Date.now() - started) / 1000) + " s…";
  }, 1000);
  byId("inspection-progress").hidden = false;
  byId("inspection-controls").disabled = byId("diagnosis-report").disabled = true;
  try {
    const updated = file ? await request("/api/manufacturing/image?" + new URLSearchParams({diagnosis: wanted.id, component}),
      {method: "POST", body: file, headers: {"Content-Type": file.type}})
      : await post("/api/manufacturing/catalog-image", {diagnosis: wanted.id, image_id: catalog, component});
    if (diagnosis !== wanted) return "";
    keep(updated);
  } finally {
    clearInterval(timer);
    byId("inspection-progress").hidden = true;
    byId("inspection-controls").disabled = byId("diagnosis-report").disabled = false;
  }
  pictured = byId("inspection-image").src;
  sent = file;
  byId("inspection-form").hidden = true;
  byId("diagnosis-report-message").textContent = "";
  showVisual();
  byId("visual-edit").hidden = byId("image-continue").hidden = false;
  if (step === 5) showSummary();
  return "Observation ajoutée au diagnostic nº " + diagnosis.id + ".";
}, "Contrôle de qualité et analyse en cours…");

function showVisual() {
  byId("visual-view").replaceChildren(...visualView(diagnosis, {picture: pictured, file: sent}));
  byId("visual-view").hidden = false;
}

/* Step 4: impact and direction. The form is drawn again only when another diagnosis is shown. */
function showDecision(form) {
  if (form) fillAssessment(diagnosis);
  byId("assessment-form").hidden = Boolean(diagnosis.assessment_restricted);
  byId("assessment-clear").hidden = !diagnosis.assessment;
  showAssessment(diagnosis.assessment, diagnosis.assessment_restricted);
  showProposal(diagnosis, refreshProposal);
}
async function refreshProposal() {
  const {proposal} = await request("/api/manufacturing/diagnosis?id=" + diagnosis.id);
  diagnosis.proposal = proposal;
  showDecision(false);
  recorded();
}
async function assess(values) {
  const wanted = diagnosis, updated = await post("/api/manufacturing/assessment", {diagnosis: wanted.id, values});
  if (diagnosis !== wanted) return "";
  keep(updated);
  byId("diagnosis-report-message").textContent = "";
  if (!values) fillAssessment(diagnosis);
  else byId("assessment-result").scrollIntoView({block: "start"});
  return values ? "Évaluation enregistrée avec le diagnostic nº " + diagnosis.id + "." : "Évaluation retirée du diagnostic nº " + diagnosis.id + ".";
}
bindForm("assessment", () => assess(readAssessment(diagnosis)));
byId("assessment-clear").addEventListener("click", guarded(async () => {
  byId("assessment-message").textContent = await assess(null);
}, "assessment-message"));

/* Step 5: one summary, then the report saved by the server */
function guidance(item) {
  if (!item.evidence.length) return el("p", FAILURES[item.mode][0] + " : " + item.message);
  const nodes = [el("summary", FAILURES[item.mode][0] + ", " + item.evidence.length + " passages cités")];
  for (const entry of item.evidence) {
    nodes.push(el("div", [el("strong", ROLES[entry.role]), el("p", entry.statement), el("blockquote", "« " + entry.quote + " »"),
      source(entry, entry.title + ", p. " + entry.page)], "guide"));
  }
  nodes.push(el("p", item.message, "hint"));
  return el("details", nodes);
}
const part = (heading, ...nodes) => el("section", [el("h3", heading), ...nodes]);
function importedPart(groups = []) {
  const found = groups.filter(item => item.evidence.length), reserved = groups.some(item => item.reserved);
  return found.length || reserved ? part("Documents importés", reserved ? el("p", "Des documents réservés ont été trouvés. Connectez-vous pour voir leurs références.", "hint") : null, ...found.map(item => el("details", [el("summary", FAILURES[item.mode][0] + ", " + item.evidence.length + " passages"),
    ...item.evidence.map(row => el("div", [source(row, row.title + ", version " + row.version + ", p. " + row.page),
      el("p", row.snippet || "Texte réservé aux personnes connectées."), row.recognised_text ? el("p", "Texte reconnu sur une image, à vérifier.", "hint") : null], "guide"))]))) : null;
}

function showSummary() {
  const {record, prediction, visual, fusion, recommendations, assessment, proposal} = diagnosis;
  const found = prediction.modes.filter(mode => ["DETECTED", "UNCERTAIN"].includes(mode.status));
  const checks = recommendations.flatMap(item => item.evidence.filter(entry => entry.role === "inspection" || entry.role === "measurement"));
  byId("summary-view").replaceChildren(...[
    part("Mesures", factList(Object.entries(INPUTS).map(([field, [, label, unit]]) => [label,
      record[field] === null || record[field] === undefined ? "Non fourni" : typeof record[field] === "number" ? number(record[field], 2) + " " + unit : record[field]]))),
    part("Défaillances prédites", el("p", say(prediction.status) + "."), found.length ? factList(found.map(mode => [mode.name + " (" + mode.mode + ")",
      say(mode.status) + ", score " + number(mode.score, 3) + " pour un seuil de " + number(mode.threshold, 3)])) : null),
    part("Observation visuelle", el("p", visual ? say(visual.status) + ". " + visual.message : "Aucune image fournie.")),
    part("Mesures et image", el("p", say(fusion.state) + "."), bullets(fusion.notes)),
    part("Inspections recommandées", el("p", fusion.human_inspection_recommended ? "Faites inspecter la machine par une personne qualifiée."
      : "Aucune inspection suggérée. Poursuivez la surveillance habituelle."), checks.length ? bullets(checks.map(entry => entry.statement)) : null),
    part("Documentation", ...(recommendations.length ? recommendations.map(guidance)
      : [el("p", "Aucune défaillance prédite, donc aucune documentation recherchée.")])),
    importedPart(diagnosis.documents),
    ...(assessment ? [impactPart(assessment), economicsPart(assessment), routingPart(assessment)]
      : [part("Impact et orientation", el("p", diagnosis.assessment_restricted ? "Connectez-vous pour consulter les valeurs d’exploitation." :
        "Non évalués. Vous pouvez les ajouter à l'étape 4."))]),
    assessment ? part("Intervention proposée", proposal ? factList(proposalFacts(proposal)) : el("p", "Aucune intervention n'est proposée.")) : null,
    part("Incertitudes et limites", bullets([prediction.score_semantics, ...found.map(mode => mode.name + " : " + mode.limitation),
      ...(visual ? [visual.limitation] : []), fusion.method, "Modèle entraîné sur un banc d'essai simulé, non validé sur des machines d'usine."]))].filter(Boolean));
}
byId("diagnosis-agent").addEventListener("click", () => attach({label: "diagnostic nº " + diagnosis.id, fields: {diagnosis: diagnosis.id}},
  "Que montrent les mesures et la photo de ce diagnostic ?"));
byId("diagnosis-report").addEventListener("click", async (event) => {
  await busy(event.currentTarget, () => createReport("diagnosis", diagnosis.id, byId("diagnosis-report-message")));
});

/* A saved diagnosis is opened again with its address, for example #diagnosis/12, or #diagnosis/12/impact for one step. */
const reopen = guarded(async (identifier, part) => {
  const found = await request("/api/manufacturing/diagnosis?id=" + identifier);
  if (location.hash.startsWith("#diagnosis/") && location.hash.split("/")[1] !== String(identifier)) return;  // Another one was asked for meanwhile.
  diagnosis = found;
  byId("modes-message").textContent = "";
  byId("modes-example").value = "";
  example = null;
  for (const [field, [id]] of Object.entries(INPUTS)) byId(id).value = diagnosis.record[field] ?? "";
  gauges();
  clearErrors();
  showResults(null);
  resetPicture();
  if (diagnosis.visual) {
    byId("image-choice").hidden = true;
    showVisual();
    byId("visual-edit").hidden = byId("image-continue").hidden = false;
  }
  showDecision(true);
  byId("diagnosis-report-message").textContent = "";
  show((PARTS.indexOf(part) + 1) || 5, true, true);
  openCase({context: "MANUFACTURING", id: diagnosis.id});
}, "modes-message");
onShow.diagnosis = (detail, part) => {
  if (!state.rules) return;
  if (detail === "new") {
    byId("diagnosis-restart").click();
    history.replaceState(null, "", "#diagnosis");
    return;
  }
  if (/^\d+$/.test(detail) && Number(detail) !== diagnosis?.id) return reopen(detail, part);
  if (!diagnosis) return;
  showDecision(false);
  show((PARTS.indexOf(part) + 1) || step, false, true);
  openCase({context: "MANUFACTURING", id: diagnosis.id});
};

window.addEventListener("account-changed", () => {
  if (!diagnosis) return;
  if (state.account && diagnosis.assessment_restricted) {
    reopen(diagnosis.id, PARTS[step - 1]);
    return;
  }
  if (!state.account && diagnosis.assessment?.context === "OWNER_OPERATING_INPUT") {
    diagnosis = {...diagnosis, assessment: null, assessment_restricted: true};
  }
  showDecision(true);
  if (step === 5) showSummary();
});

/* Start with what the server really has. */
export function startDiagnosis(status) {
  const model = status.platform?.manufacturing, ready = Boolean(model?.support);
  byId("modes-controls").disabled = !ready;
  byId("modes-unavailable").hidden = ready;
  for (const [field, [id]] of Object.entries(INPUTS)) {
    if (ready && field !== "product_type") {
      byId(id.replace("f-", "h-")).append(" Domaine connu : " + number(model.support.minimum[field], 1) + " à " + number(model.support.maximum[field], 1) + ".");
      spans[field] = el("i", el("b"), "span");
      spans[field].setAttribute("aria-hidden", "true");
      byId(id).parentElement.after(spans[field]);
      gauge(field);
    }
  }
  byId("category-list").replaceChildren(...Object.entries(FAILURES).map(([code, [name, description]]) => el("li", [
    symbol(code), el("div", [el("strong", [name + " ", el("span", code, "code")]), el("p", description)])])));
  if (status.platform?.inspection.status !== "VISUAL_INSPECTION_AVAILABLE") {
    byId("image-yes").disabled = true;
    byId("inspection-message").textContent = "L'analyse d'image n'est pas installée sur cet ordinateur. Continuez sans image.";
  } else if (status.vision.catalog_preview) loadCatalog();
  if (ready) loadExamples();
}
const loadExamples = guarded(async () => {
  ({examples} = await request("/api/manufacturing/examples"));
  byId("modes-example").append(...examples.map((row, index) => new Option(row.label, index)));
  byId("modes-example").disabled = !examples.length;
}, "modes-message");
const loadCatalog = guarded(async () => {
  for (const folder of ["Crack", "Misalignment", "Normal", "Surface defects", "Wear"]) {
    const group = el("optgroup"), {references} = await request("/api/vision/search?" + new URLSearchParams({q: folder}));
    group.label = VISUAL_CLASSES[folder];
    group.append(...references.map(row => new Option(row.original_reference.split("/").at(-1), row.image_id)));
    byId("inspection-catalog").append(group);
  }
  byId("catalog-choice").hidden = false;
}, "inspection-message");
show(1, false);
