"use strict";

/* Manufacturing diagnosis, fleet replay, decisions and monitoring. Uses the helpers in app.js. */
const names = {
  FAILURE_DETECTED: "Panne prédite", NO_FAILURE_DETECTED: "Aucune panne prédite", UNCERTAIN: "Incertain",
  INSUFFICIENT_INFORMATION: "Informations insuffisantes", OUT_OF_DISTRIBUTION: "Hors de la plage du modèle",
  DETECTED: "Prédit", NOT_DETECTED: "Non prédit", ABSTAINED: "Sans réponse", UNSUPPORTED: "Non pris en charge",
  VISIBLE_ANOMALY: "Anomalie visible", NO_VISIBLE_ANOMALY: "Aucune anomalie visible", INCONCLUSIVE: "Image non concluante",
  POOR_QUALITY: "Image de qualité insuffisante", UNSUPPORTED_IMAGE: "Image hors sujet",
  TABULAR_ONLY: "Relevés seuls", TABULAR_WITH_VISUAL: "Relevés et image pertinente",
  TABULAR_WITH_INCONCLUSIVE_VISUAL: "Relevés et image non concluante",
  POTENTIAL_CONTRADICTION: "Contradiction possible", INSUFFICIENT_EVIDENCE: "Preuves insuffisantes",
  UNSUPPORTED_MODALITY: "L'image ne peut pas appuyer ce résultat", SCANIA: "SCANIA", MANUFACTURING: "Industrie",
  REVIEW: "Revue suggérée", ROUTINE: "Sous le seuil", PENDING: "En attente", APPROVED: "Approuvée", REJECTED: "Refusée",
  SUPERSEDED: "Remplacée", OPEN: "Ouvert", IN_PROGRESS: "En cours", DONE: "Terminé", CANCELLED: "Annulé",
  PROPOSAL_CREATED: "Proposition créée", PROPOSAL_APPROVED: "Proposition approuvée", PROPOSAL_REJECTED: "Proposition refusée",
  PROPOSAL_SUPERSEDED: "Proposition remplacée", WORK_ORDER_CREATED: "Ordre de travail créé",
  WORK_ORDER_UPDATED: "Ordre de travail modifié", REPORT_CREATED: "Rapport créé", USER_CREATED: "Compte créé",
  SIGNED_IN: "Connexion", DIAGNOSIS_RECORDED: "Diagnostic enregistré", IMAGE_EVIDENCE_ADDED: "Image ajoutée au diagnostic", VEHICLE_EVALUATED: "Véhicule évalué",
};
const guidanceRoles = {possible_cause: "Cause possible, à confirmer", inspection: "Vérification recommandée",
  measurement: "Mesure à vérifier", prevention: "Maintenance préventive", action: "Action à envisager", repair_or_replace: "Réparer ou remplacer", safety: "Sécurité"};
const categories = {
  TWF: ["Usure de l'outil", "L'outil atteint la fin de sa durée d'utilisation."],
  HDF: ["Défaut de dissipation thermique", "La chaleur du procédé n'est plus assez évacuée."],
  PWF: ["Défaut de puissance", "La puissance mécanique est trop faible ou trop forte."],
  OSF: ["Surcharge mécanique", "Le couple est trop élevé pour un outil déjà usé."],
  RNF: ["Défaillance aléatoire", "Une panne sans lien avec les relevés."],
};
const modelNames = {cox_ph: "Cox PH", weibull_aft: "Weibull AFT", kaplan_meier: "Kaplan-Meier, sans capteurs"};
const modelTasks = {ai4i_modes: "Modes de défaillance", vision_defects: "Anomalies sur image",
  scania_c1: "Score de risque à 48 pas", scania_survival: "Survie et temps restant"};
const say = (code) => names[code] || String(code).charAt(0) + String(code).slice(1).toLowerCase().replaceAll("_", " ");
const rate = (value) => percent.format(value);
const number = (value, digits = 0) => new Intl.NumberFormat("fr", {maximumFractionDigits: digits}).format(value);
const moment = (value) => value.slice(0, 19).replace("T", " ") + " UTC";
const tag = (text, kind = "plain-state") => el("span", text, "badge " + kind);
let platform = null;
let diagnosis = null;
let evaluation = null;
let account = null;

function bullets(items) {
  const list = el("ul", undefined, "plain");
  list.append(...items.map(item => el("li", item)));
  return list;
}

function table(caption, columns, rows) {
  const node = el("table");
  const head = el("tr");
  head.append(...columns.map(column => Object.assign(el("th", column), {scope: "col"})));
  const body = el("tbody");
  for (const row of rows) {
    const line = el("tr");
    row.forEach((cell, index) => {
      const item = el(index ? "td" : "th");
      if (!index) item.scope = "row";
      item.append(cell);
      line.append(item);
    });
    body.append(line);
  }
  const header = el("thead");
  header.append(head);
  node.append(el("caption", caption), header, body);
  return node;
}

/* One line chart for risk, sensor and survival plots. Gaps stay gaps. */
const SVG = "http://www.w3.org/2000/svg";
function shape(kind, attributes, text) {
  const node = document.createElementNS(SVG, kind);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

function lineChart(target, {x, series, label, cut, chosen, onPick, format = value => number(value, 3),
  xLabel = "Pas de temps anonymisés", tipLabel = "Pas",
  xFormat = value => number(value, 1), top: ceiling}) {
  const width = window.innerWidth < 780 ? 340 : 620, height = 230, left = 58, right = 12, top = 12, bottom = 40;
  const known = series.flatMap(item => item.values).filter(value => value !== null);
  if (!known.length) {
    target.replaceChildren(el("p", "Aucune valeur enregistrée pour ce capteur."));
    return;
  }
  const low = Math.min(0, ...known), high = Math.max(...known, cut ?? -Infinity, ceiling ?? -Infinity, low + 1e-9);
  const first = x[0], last = x.length > 1 ? x.at(-1) : x[0] + 1;
  const px = value => left + (value - first) / (last - first) * (width - left - right);
  const py = value => height - bottom - (value - low) / (high - low) * (height - top - bottom);
  const svg = shape("svg", {viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": label});
  for (let i = 0; i <= 4; i++) {
    const value = low + (high - low) * i / 4;
    svg.append(shape("line", {class: "grid", x1: left, x2: width - right, y1: py(value), y2: py(value)}),
      shape("text", {x: left - 8, y: py(value) + 4, "text-anchor": "end"},
        Math.abs(high) >= 10000 ? new Intl.NumberFormat("fr", {notation: "compact"}).format(value) : format(value)));
  }
  const ticks = x.length <= 8 ? x : [0, 1, 2, 3, 4].map(i => first + (last - first) * i / 4);
  ticks.forEach((step, i) => svg.append(shape("text", {x: px(step), y: height - bottom + 18,
    "text-anchor": !i ? "start" : i === ticks.length - 1 ? "end" : "middle"}, xFormat(step))));
  svg.append(shape("text", {x: (left + width) / 2, y: height - 4, "text-anchor": "middle"}, xLabel));
  if (cut !== undefined) {
    svg.append(shape("line", {class: "cut", x1: left, x2: width - right, y1: py(cut), y2: py(cut)}),
      shape("text", {class: "halo", x: left + 6, y: py(cut) - 5}, "Seuil de revue " + format(cut)));
  }
  for (const item of series) {
    let path = "", open = false;
    item.values.forEach((value, i) => {
      if (value !== null) path += (open ? "L" : "M") + px(x[i]).toFixed(1) + " " + py(value).toFixed(1);
      open = value !== null;
      const alone = value !== null && (item.values[i - 1] ?? null) === null && (item.values[i + 1] ?? null) === null;
      if (alone || x.length <= 8 && value !== null) {
        svg.append(shape("circle", {cx: px(x[i]), cy: py(value), r: 4, fill: item.color, stroke: "#fff", "stroke-width": 2}));
      }
    });
    svg.append(shape("path", {d: path, fill: "none", stroke: item.color, "stroke-width": 2, "stroke-linejoin": "round"}));
  }
  const mark = shape("line", {class: "chosen", y1: top, y2: height - bottom});
  const place = (step) => {
    mark.setAttribute("x1", px(step));
    mark.setAttribute("x2", px(step));
  };
  if (chosen !== undefined) {
    place(chosen);
    svg.append(mark);
  }
  const cursor = shape("line", {class: "cursor", y1: top, y2: height - bottom, visibility: "hidden"});
  const hit = shape("rect", {class: "hit", x: left, y: top, width: width - left - right, height: height - top - bottom});
  svg.append(cursor, hit);
  const tip = el("div", undefined, "tip");
  tip.hidden = true;
  const nearest = (event) => {
    const box = svg.getBoundingClientRect();
    const wanted = (event.clientX - box.left) / box.width * width;
    let best = 0;
    x.forEach((value, i) => { if (Math.abs(px(value) - wanted) < Math.abs(px(x[best]) - wanted)) best = i; });
    return best;
  };
  hit.addEventListener("pointermove", (event) => {
    const i = nearest(event), share = px(x[i]) / width;
    cursor.setAttribute("x1", px(x[i]));
    cursor.setAttribute("x2", px(x[i]));
    cursor.setAttribute("visibility", "visible");
    tip.textContent = tipLabel + " " + xFormat(x[i]) + " · " + series.map(item =>
      (series.length > 1 ? item.name + " " : "") + (item.values[i] === null ? "absent" : format(item.values[i]))).join(" · ");
    tip.hidden = false;
    tip.style.left = share * 100 + "%";
    tip.style.transform = `translateX(${share > .5 ? "-105%" : "5%"})`;
  });
  hit.addEventListener("pointerleave", () => {
    cursor.setAttribute("visibility", "hidden");
    tip.hidden = true;
  });
  if (onPick) hit.addEventListener("click", event => onPick(nearest(event)));
  const plot = el("div", undefined, "plot");
  plot.append(svg, tip);
  const parts = [plot];
  if (series.length > 1) {
    const legend = el("div", undefined, "legend");
    for (const item of series) {
      const entry = el("span"), swatch = el("i");
      swatch.style.background = item.color;
      entry.append(swatch, item.name);
      legend.append(entry);
    }
    parts.unshift(legend);
  }
  target.replaceChildren(...parts);
  return {place};
}

/* Manufacturing */
function modeRow(mode) {
  const row = el("div", undefined, "mode"), head = el("div", undefined, "mode-head");
  head.append(el("strong", mode.name + " (" + mode.mode + ")"),
    tag(say(mode.status), mode.status === "DETECTED" ? "found" : mode.status === "UNCERTAIN" ? "" : "plain-state"));
  row.append(head);
  if (mode.score !== null) {
    const track = el("div", undefined, "score-track"), fill = el("div", undefined, "score-fill"),
      cut = el("div", undefined, "score-cut");
    fill.style.width = mode.score * 100 + "%";
    cut.style.left = mode.threshold * 100 + "%";
    track.append(fill, cut);
    row.append(track, el("p", "Score " + number(mode.score, 3) + ", seuil " + number(mode.threshold, 3) + "."));
  }
  row.append(el("p", mode.limitation));
  if (mode.factors.length) {
    row.append(bullets(mode.factors.map(item => item.factor + " à " + item.value + " (médiane " + item.median + ") " +
      (item.score_change >= 0 ? "augmente" : "diminue") + " le score de " + number(Math.abs(item.score_change), 3))));
  }
  return row;
}

function guidanceBlock(item) {
  const nodes = [el("h3", diagnosis.prediction.modes.find(mode => mode.mode === item.mode).name, "guide-title")];
  if (!item.evidence.length) nodes.push(el("p", item.message));
  for (const entry of item.evidence) {
    const block = el("div", undefined, "guide"), source = el("a", entry.title + ", p. " + entry.page);
    const url = new URL(entry.source_reference);
    if (url.protocol === "https:") {
      source.href = url.href;
      source.target = "_blank";
      source.rel = "noreferrer";
    }
    block.append(el("strong", guidanceRoles[entry.role]), el("p", entry.statement), el("blockquote", entry.quote), source);
    nodes.push(block);
  }
  if (item.evidence.length) nodes.push(el("p", item.message, "minor"));
  return nodes;
}

function showEvidence() {
  const {fusion, recommendations} = diagnosis;
  byId("fusion-view").replaceChildren(el("p", say(fusion.state), "headline"), bullets(fusion.notes),
    el("p", fusion.human_inspection_recommended ? "Faites inspecter la machine par une personne qualifiée." : "Aucune inspection suggérée. Poursuivez la surveillance.", "message"),
    el("p", fusion.method, "minor"));
  byId("guidance-view").replaceChildren(...(recommendations.length ? recommendations.flatMap(guidanceBlock)
    : [el("p", "Aucun mode prédit, donc aucune recommandation recherchée.")]));
}

function resetPicture() {
  byId("inspection-form").reset();
  byId("inspection-form").hidden = true;
  byId("image-choice").hidden = false;
  byId("visual-view").hidden = true;
  byId("inspection-message").textContent = "";
  byId("diagnosis-report-message").textContent = "";
}

function clearDiagnosis() {
  diagnosis = null;
  byId("modes-view").hidden = true;
  byId("modes-empty").hidden = false;
  byId("diagnosis-next").hidden = true;
}

let benchmarkRow = null;
byId("modes-example").addEventListener("change", (event) => {
  benchmarkRow = examples[event.target.value] || null;
  const form = byId("modes-form");
  for (const field of ["product_type", "air_temperature_K", "process_temperature_K", "rotational_speed_rpm", "torque_Nm", "tool_wear_min"]) {
    form.elements[field].value = benchmarkRow ? benchmarkRow.record[field] : "";
  }
  byId("modes-message").textContent = "";
  clearDiagnosis();
});
byId("modes-form").addEventListener("input", (event) => {
  if (event.target.id === "modes-example") return;
  benchmarkRow = null;
  byId("modes-example").value = "";
  clearDiagnosis();
});

bindForm("modes", async (form) => {
  clearDiagnosis();
  const row = benchmarkRow, record = {};
  for (const input of byId("modes-form").querySelectorAll("input")) {
    if (input.validity.badInput) throw new Error("Saisissez uniquement des nombres.");
  }
  for (const [key, value] of form) record[key] = value === "" ? null : key === "product_type" ? value : Number(value);
  diagnosis = await post("/api/manufacturing/predict", {record});
  const {prediction} = diagnosis;
  const nodes = [el("p", say(prediction.status), "headline")];
  if (prediction.missing.length) nodes.push(el("p", "À renseigner : " + prediction.missing.join(", ") + "."));
  if (prediction.reasons.length) nodes.push(bullets(prediction.reasons));
  if (row) {
    nodes.push(el("p", "Le jeu AI4I enregistre " + (row.recorded_modes.join(" et ") || "aucune panne") + " pour cette ligne (UDI " + row.udi + ").", "message"));
  }
  nodes.push(...prediction.modes.map(modeRow));
  if (prediction.modes.length) nodes.push(el("p", prediction.score_semantics + " Le trait sombre marque le seuil.", "minor"));
  byId("modes-view").replaceChildren(...nodes);
  byId("modes-view").hidden = false;
  byId("modes-empty").hidden = true;
  resetPicture();
  showEvidence();
  byId("diagnosis-next").hidden = false;
  return "Diagnostic nº " + diagnosis.id + " enregistré.";
});

let examples = [];
async function loadExamples() {
  examples = (await request("/api/manufacturing/examples")).examples;
  examples.forEach((row, index) => {
    const option = el("option", row.label + " (UDI " + row.udi + ")");
    option.value = index;
    byId("modes-example").append(option);
  });
}

byId("image-yes").addEventListener("click", () => {
  byId("image-choice").hidden = true;
  byId("inspection-form").hidden = false;
  byId("inspection-form").elements.component.focus();
});
byId("image-no").addEventListener("click", () => {
  byId("image-choice").hidden = true;
  byId("inspection-message").textContent = "Vous continuez sans image. Le rapport peut être créé.";
});

function showVisual(source) {
  const {visual} = diagnosis, view = byId("visual-view"), image = el("img"), detail = el("div");
  image.src = source;
  image.alt = "Image analysée";
  detail.append(el("p", say(visual.status), "headline"), el("p", visual.message));
  if (visual.picture_role === "CATALOG_TRAINING_PICTURE") {
    detail.append(el("p", "Le modèle a peut-être vu cette image à l'entraînement. Ce résultat n'est pas un test équitable."));
  }
  if (visual.anomaly_score !== null) detail.append(el("p", "Score d'anomalie " + number(visual.anomaly_score, 3) + ". " + visual.score_semantics, "minor"));
  if (visual.sensitivity) {
    const extra = el("details", undefined, "passages"), grid = el("div", undefined, "influence");
    const cells = visual.sensitivity.flat(), most = Math.max(...cells, 1e-9);
    for (const value of cells) {
      const cell = el("i");
      cell.style.opacity = .08 + .92 * Math.max(value, 0) / most;
      cell.title = "Variation du score " + number(value, 3);
      grid.append(cell);
    }
    extra.append(el("summary", "Zones qui ont influencé le score"), grid,
      el("p", "Les cases foncées du cadre central changent le plus le score quand on les masque. Cela ne localise pas un défaut."));
    detail.append(extra);
  }
  detail.append(el("p", visual.limitation, "minor"));
  view.replaceChildren(image, detail);
  view.hidden = false;
}

bindForm("inspection", async (form) => {
  const file = byId("inspection-file").files[0], catalog = byId("inspection-catalog").value, component = form.get("component");
  if (Boolean(file) === Boolean(catalog)) throw new Error("Choisissez une seule image : un fichier ou une entrée du catalogue.");
  if (file && file.size > 4 * 1024 * 1024) throw new Error("Choisissez une image de 4 Mio maximum.");
  const wanted = diagnosis;
  byId("inspection-message").textContent = "Analyse en cours. Elle peut prendre une dizaine de secondes.";
  byId("diagnosis-report").disabled = true;
  try {
    return await inspectPicture(wanted, file, catalog, component);
  } finally {
    byId("diagnosis-report").disabled = false;
  }
});

async function inspectPicture(wanted, file, catalog, component) {
  let updated, source;
  if (file) {
    const preview = await request("/api/vision/upload", {method: "POST", body: file, headers: {"Content-Type": file.type}});
    updated = await request("/api/manufacturing/image?" + new URLSearchParams({diagnosis: wanted.id, component}),
      {method: "POST", body: file, headers: {"Content-Type": file.type}});
    source = preview.preview;
  } else {
    updated = await post("/api/manufacturing/catalog-image", {diagnosis: wanted.id, image_id: catalog, component});
    source = "/api/vision/preview?" + new URLSearchParams({image_id: catalog});
  }
  if (diagnosis !== wanted) return "";
  diagnosis = updated;
  showVisual(source);
  showEvidence();
  return "Résultat de l'image ajouté au diagnostic nº " + diagnosis.id + ".";
}

async function loadCatalog() {
  if (!visionStatus.catalog_preview) return;
  for (const folder of ["Crack", "Misalignment", "Normal", "Surface defects", "Wear"]) {
    const group = el("optgroup");
    group.label = folder;
    const found = await request("/api/vision/search?" + new URLSearchParams({q: folder}));
    for (const row of found.references) {
      const option = el("option", row.original_reference.split("/").slice(-2).join("/"));
      option.value = row.image_id;
      group.append(option);
    }
    byId("inspection-catalog").append(group);
  }
  byId("catalog-choice").hidden = false;
}

function bindReport(id, path, payload) {
  byId(id).addEventListener("click", async () => {
    const message = byId(id + "-message");
    byId(id).disabled = true;
    try {
      const {report} = await post(path, payload());
      const link = el("a", "Ouvrir le rapport nº " + report);
      link.href = "/reports/" + report;
      link.target = "_blank";
      message.replaceChildren(link);
    } catch (error) {
      message.textContent = error.message;
    } finally {
      byId(id).disabled = false;
    }
  });
}
bindReport("diagnosis-report", "/api/manufacturing/report", () => ({diagnosis: diagnosis.id}));
bindReport("fleet-report", "/api/fleet/report", () => ({evaluation: evaluation.id}));

bindForm("manuals", async (form) => {
  const data = await post("/api/manufacturing/documents", {question: form.get("question")});
  byId("manuals-view").replaceChildren(...data.evidence.map((row) => {
    const block = el("div", undefined, "guide"), link = el("a", row.title + ", p. " + row.page);
    link.href = row.source_reference;
    link.target = "_blank";
    link.rel = "noreferrer";
    block.append(link, el("p", row.snippet));
    return block;
  }));
  return data.answer;
});

/* Fleet */
let history_ = null;
let riskPlot = null;
async function loadVehicles() {
  const wanted = byId("fleet-query").value.trim();
  const data = await request("/api/fleet/vehicles?" + new URLSearchParams({q: wanted}));
  if (wanted !== byId("fleet-query").value.trim()) return;
  byId("fleet-vehicle").replaceChildren(...data.vehicles.map((row) => {
    const option = el("option", row.vehicle + " · " + row.readouts + " relevés");
    option.value = row.vehicle;
    return option;
  }));
  byId("fleet-message").textContent = data.total ? data.vehicles.length + " véhicules affichés sur " + whole.format(data.total) + "." : "Aucun numéro de véhicule ne commence ainsi.";
  if (data.total) await loadVehicle();
}

function selectStep(index) {
  byId("fleet-step").selectedIndex = index;
  riskPlot?.place(history_.steps[index]);
}

function drawSensor() {
  byId("sensor-note").textContent = "Capteur " + history_.sensor + ", valeurs brutes. Sa signification physique est anonymisée.";
  lineChart(byId("sensor-chart"), {x: history_.steps, label: "Capteur " + history_.sensor + " dans le temps",
    series: [{name: history_.sensor, color: "#2a78d6", values: history_.values}], format: value => number(value, 2)});
}

function events(rows) {
  byId("history-view").replaceChildren(rows.length ? table("Du plus ancien au plus récent", ["Heure", "Personne", "Événement"],
    rows.map(row => [moment(row.created), row.actor, say(row.action)])) : el("p", "Aucune action enregistrée pour ce véhicule."));
}

async function loadVehicle() {
  const vehicle = byId("fleet-vehicle").value;
  byId("evaluation").hidden = true;
  const data = await request("/api/fleet/vehicle?" + new URLSearchParams({id: vehicle, sensor: byId("fleet-sensor").value}));
  if (vehicle !== byId("fleet-vehicle").value) return;
  history_ = data;
  byId("fleet-step").replaceChildren(...data.steps.map((step) => {
    const option = el("option", number(step, 1));
    option.value = step;
    return option;
  }));
  riskPlot = lineChart(byId("risk-chart"), {x: data.steps, label: "Score de risque dans le temps, véhicule " + vehicle,
    series: [{name: "Score de risque", color: "#2a78d6", values: data.risk_scores}], cut: data.threshold,
    chosen: data.steps.at(-1), onPick: selectStep});
  selectStep(data.steps.length - 1);
  drawSensor();
  result("specs", Object.entries(data.specifications));
  events(data.events);
  byId("fleet-charts").hidden = byId("fleet-records").hidden = false;
}

const guarded = (action, message) => async () => {
  try {
    await action();
  } catch (error) {
    byId(message).textContent = error.message;
  }
};
byId("fleet-query").addEventListener("input", guarded(loadVehicles, "fleet-message"));
byId("fleet-vehicle").addEventListener("change", guarded(loadVehicle, "fleet-message"));
byId("fleet-step").addEventListener("change", event => selectStep(event.target.selectedIndex));
byId("fleet-sensor").addEventListener("change", guarded(async () => {
  const sensor = byId("fleet-sensor").value;
  const data = await request("/api/fleet/vehicle?" + new URLSearchParams({id: byId("fleet-vehicle").value, sensor}));
  if (sensor !== byId("fleet-sensor").value) return;
  history_ = data;
  drawSensor();
}, "fleet-message"));

function proposalText(proposal) {
  return {PENDING: "La proposition nº " + proposal.id + " attend un approbateur.",
    SUPERSEDED: "La proposition nº " + proposal.id + " a été remplacée par une évaluation plus récente."}[proposal.status] ||
    "Proposition nº " + proposal.id + " : " + say(proposal.status).toLowerCase() + ".";
}

bindForm("fleet", async (form) => {
  evaluation = await post("/api/fleet/evaluate", {vehicle: Number(form.get("vehicle")), step: Number(form.get("step"))});
  const {risk, survival, remaining_time: remaining, recorded_proposal: proposal} = evaluation, measured = risk.policy_evaluation;
  byId("evaluation-title").textContent = "Véhicule " + evaluation.vehicle + " au pas " + number(evaluation.observation_step, 1);
  const facts = el("dl", undefined, "result");
  for (const [label, value] of [
    ["Score de risque", number(risk.score, 4) + " (seuil " + number(risk.threshold, 4) + ")"],
    ["Signification", "Classe les véhicules selon une réparation enregistrée sous " + risk.horizon + " pas. Pas une probabilité."],
    ["Relevés utilisés", evaluation.readouts_used + " sur " + evaluation.readouts_available],
    ["Valeurs manquantes", evaluation.missing_sensor_values + " capteurs sur 105"],
    ["Règle", "Revue des 5 % de scores les plus élevés. Proposition académique, non approuvée pour l'exploitation."],
    ["Test sur d'autres véhicules", measured.true_positives + " véhicules signalés sur " + measured.flagged_known + " ont eu une réparation. " +
      measured.true_positives + " réparations sur " + measured.recorded_repairs + " ont été signalées."],
  ]) {
    const line = el("div");
    line.append(el("dt", label), el("dd", value));
    facts.append(line);
  }
  byId("risk-view").replaceChildren(el("p", risk.level === "REVIEW" ? "Revue suggérée" : "Sous le seuil de revue", "headline"),
    ...(evaluation.warnings.length ? [bullets(evaluation.warnings)] : []), facts);
  const plot = el("div"), beyond = remaining.beyond_observed_follow_up;
  lineChart(plot, {x: survival.curve.steps, label: "Part estimée sans réparation enregistrée, selon le nombre de pas",
    series: [{name: "Cox PH", color: "#2a78d6", values: survival.curve.cox_ph},
      {name: "Weibull AFT", color: "#c2591b", values: survival.curve.weibull_aft}], format: rate, xLabel: "Pas après l'observation"});
  byId("survival-view").replaceChildren(el("p", (survival.extrapolated ? "Estimation extrapolée, à ne pas utiliser" : "Médiane : " + number(remaining.median) + " pas avant une réparation enregistrée"), "headline"),
    el("p", "De " + number(remaining.q10) + " à " + number(remaining.q90) + " pas (quantiles 10 % et 90 % du modèle). " +
      "Ce n'est pas un temps avant panne physique, et ce n'est pas calibré." + (beyond.length ? " Au-delà de " + number(remaining.observed_follow_up) +
        " pas, aucun suivi n'a été observé." : "")),
    el("p", "Part estimée sans réparation enregistrée :", "message"), plot,
    table("Réparation estimée avant chaque horizon", ["Pas à venir", "Cox PH", "Weibull AFT"],
      survival.horizons.map(row => [String(row.horizon), rate(row.cox_ph), rate(row.weibull_aft)])));
  const view = [el("p", proposal ? proposalText(proposal) : evaluation.proposal
    ? "Ce pas atteint le seuil, mais un pas plus récent a déjà été évalué. Aucune proposition n'est créée."
    : "Aucune proposition. Le score est sous le seuil de revue.")];
  if (proposal) view.push(Object.assign(el("a", "Ouvrir le Centre de décision", "inline-link"), {href: "#decisions"}));
  byId("proposal-view").replaceChildren(...view);
  byId("fleet-report-message").textContent = "";
  byId("evaluation").hidden = false;
  events((await request("/api/fleet/vehicle?" + new URLSearchParams({id: evaluation.vehicle}))).events);
  return "Évaluation nº " + evaluation.id + " enregistrée.";
});

/* Decisions */
function showAccount(user) {
  account = user;
  byId("login-form").hidden = Boolean(user);
  byId("account").hidden = !user;
  byId("account-name").textContent = user ? user.username + ", " + (user.role === "approver" ? "approbateur" : "opérateur") : "";
  if (!user && platform_users === 0) byId("login-message").textContent = "Aucun compte. Créez-en un dans un terminal : .venv\\Scripts\\python -m src.store NOM --role approver";
}

let platform_users = null;
function proposalCard(row) {
  const card = el("article", undefined, "panel"), head = el("div", undefined, "panel-head");
  head.append(el("h2", "Proposition nº " + row.id + " : inspecter le composant X du véhicule " + row.vehicle),
    tag(say(row.status), row.status === "PENDING" ? "" : row.status === "APPROVED" ? "ready" : "plain-state"));
  card.append(head, el("p", "Score de risque " + number(row.score, 4) + " au pas " + number(row.step, 1) + ", seuil " +
    number(row.threshold, 4) + ". Créée le " + moment(row.created) + "."));
  if (row.decision) card.append(el("p", say(row.decision) + " par " + row.decided_by + " le " + moment(row.decided) + " : " + row.decision_reason));
  if (row.status === "PENDING" && account?.role === "approver") {
    const label = el("label", "Motif (obligatoire)"), reason = el("input"), actions = el("div", undefined, "actions");
    reason.maxLength = 500;
    label.append(reason);
    for (const [decision, text, kind] of [["APPROVED", "Approuver et ouvrir un ordre de travail", ""], ["REJECTED", "Refuser", "quiet"]]) {
      const button = el("button", text, kind);
      button.type = "button";
      button.addEventListener("click", () => act(actions, "/api/decisions/decide",
        {proposal: row.id, version: row.version, decision, reason: reason.value},
        done => "Proposition nº " + row.id + " : " + say(decision).toLowerCase() + "." + (done.work_order_id ? " L'ordre de travail nº " + done.work_order_id + " est ouvert." : "")));
      actions.append(button);
    }
    card.append(label, actions);
  } else if (row.status === "PENDING") card.append(el("p", "Connectez-vous comme approbateur pour décider.", "message"));
  if (row.work_order_id) {
    const line = el("div", undefined, "actions");
    card.append(el("p", "Ordre de travail nº " + row.work_order_id + " : " + say(row.work_order_status).toLowerCase(), "message"), line);
    if (account) for (const status of row.next_statuses) {
      const button = el("button", {IN_PROGRESS: "Commencer", DONE: "Terminer", CANCELLED: "Annuler l'ordre"}[status], "quiet");
      button.type = "button";
      button.addEventListener("click", () => act(line, "/api/work-orders/advance", {work_order: row.work_order_id, status},
        () => "Ordre de travail nº " + row.work_order_id + " : " + say(status).toLowerCase() + "."));
      line.append(button);
    }
  }
  return card;
}

async function act(group, path, payload, done) {
  for (const button of group.children) button.disabled = true;
  let message;
  try {
    message = done(await post(path, payload));
  } catch (error) {
    message = error.message;
    if (payload.decision && !payload.reason.trim()) {
      for (const button of group.children) button.disabled = false;
      byId("decide-message").textContent = message;
      return;
    }
  }
  await loadDecisions();
  byId("decide-message").textContent = message;
}

async function loadDecisions() {
  const {proposals} = await request("/api/decisions");
  byId("proposal-list").replaceChildren(...(proposals.length ? proposals.map(proposalCard)
    : [el("p", "Aucune proposition. Évaluez un véhicule : une proposition est créée si son score atteint le seuil.")]));
}

bindForm("login", async (form) => {
  const {user} = await post("/api/login", {username: form.get("username"), password: form.get("password")});
  byId("login-form").reset();
  showAccount(user);
  await loadDecisions();
  return "Vous êtes connecté.";
});
byId("logout").addEventListener("click", guarded(async () => {
  showAccount((await post("/api/logout", {})).user);
  byId("login-message").textContent = "Vous êtes déconnecté.";
  await loadDecisions();
}, "login-message"));

/* Monitoring */
async function loadPlatform() {
  const {models, monitoring, audit} = await request("/api/platform");
  byId("registry-view").replaceChildren(table("Un modèle se charge seulement si son SHA-256 correspond", ["Contexte", "Tâche", "Données", "État", "SHA-256"],
    models.map(row => [row.context === "SCANIA" ? "SCANIA" : "Industrie", modelTasks[row.name] || row.task, row.datasets.join(", "), tag(row.loaded ? "Chargé" : "Non installé", row.loaded ? "ready" : ""), row.sha256.slice(0, 16) + "…"])));
  const counted = values => Object.entries(values).map(([key, count]) => say(key) + " : " + count).join(", ") || "Rien pour l'instant";
  result("monitoring", [["Prédictions", counted(monitoring.predictions)], ["Résultats des diagnostics", counted(monitoring.manufacturing_outcomes)],
    ["Résultats de la flotte", counted(monitoring.fleet_levels)], ["Propositions", counted(monitoring.proposals)],
    ["Ordres de travail", counted(monitoring.work_orders)], ["Comptes", String(monitoring.users)]]);
  byId("audit-view").replaceChildren(el("p", audit.events + " événements. " + (audit.chain_intact ? "La chaîne d'empreintes est intacte." : "La chaîne d'empreintes est rompue : un enregistrement a été modifié.")),
    audit.latest.length ? table("Derniers événements", ["Heure", "Personne", "Événement", "Enregistrement"], audit.latest.map(row => [moment(row.created), row.actor, say(row.action), row.object]))
      : el("p", audit.events ? "Connectez-vous dans le Centre de décision pour lire les événements." : "Rien n'est encore enregistré."));
  const rows = [];
  const modes = platform?.manufacturing.validation?.per_mode || {};
  for (const [mode, quality] of Object.entries(modes)) {
    rows.push([mode, "F1 " + number(quality.f1, 2), quality.positives + " pannes dans les lignes de validation"]);
  }
  if (platform?.inspection.test) {
    const test = platform.inspection.test;
    rows.push(["Anomalie sur image", "Rappel " + rate(test.anomaly_vs_normal.recall), rate(test.anomaly_vs_normal.normal_correct) + " des images normales reconnues"],
      ["Type de défaut sur image", "Exactitude " + rate(test.accuracy), "Faible, donc le type est presque toujours retenu"]);
  }
  if (platform?.fleet.policy) {
    const rule = platform.fleet.policy.evaluation;
    rows.push(["Règle de revue SCANIA", "Précision " + rate(rule.precision), "Rappel " + rate(rule.recall) + " sur " + rule.recorded_repairs + " réparations"]);
    for (const [name, quality] of Object.entries(platform.fleet.survival.holdout_quality)) {
      rows.push([modelNames[name], "Indice C " + number(quality.harrell_c_index, 3), "Brier intégré " + number(quality.integrated_brier_score, 4)]);
    }
  }
  byId("quality-view").replaceChildren(table("Mesurée sur des données réservées", ["Modèle", "Résultat", "Précision utile"], rows));
}

/* Scientific evaluation: measured results only, read from the committed evaluation files. */
const between = (pair, format = rate) => pair ? format(pair[0]) + " à " + format(pair[1]) : "—";
function panel(title, ...nodes) {
  const node = el("article", undefined, "panel table-wrap");
  node.append(el("h2", title), ...nodes.filter(Boolean));
  return node;
}

function ai4iPanels({comparison, status}) {
  const checked = status.validation, nodes = [panel("AI4I : modes de défaillance", table(
    "Validation, " + whole.format(checked.rows) + " lignes", ["Mode", "Cas", "Précision (IC 95 %)", "Rappel (IC 95 %)", "F1", "AP", "ROC-AUC"],
    Object.entries(checked.per_mode).map(([mode, row]) => [mode, String(row.positives),
      rate(row.precision) + " (" + between(row.precision_95ci) + ")", rate(row.recall) + " (" + between(row.recall_95ci) + ")",
      number(row.f1, 2), number(row.pr_auc, 2), number(row.roc_auc, 3)])),
    el("p", "F1 macro " + number(checked.macro_f1, 3) + ", F1 micro " + number(checked.micro_f1, 3) + ", perte de Hamming " +
      number(checked.hamming_loss, 4) + ". Lignes en panne entièrement correctes : " + rate(checked.exact_match_ratio_failed_rows) + ". " +
      "Sans aucun modèle, prédire « aucune panne » donne déjà " + rate(checked.all_negative_exact_match_baseline) + " de lignes exactes.", "message"),
    el("p", "HDF, PWF et OSF suivent des formules publiées que le modèle retrouve. Pour TWF, neuf alertes sur dix sont fausses. RNF n'a pas assez d'exemples pour entraîner un modèle.", "minor"))];
  if (comparison) {
    const rows = Object.entries(comparison.comparison.candidates).sort((a, b) => b[1].macro_oof_pr_auc - a[1].macro_oof_pr_auc);
    nodes.push(panel("AI4I : comparaison des modèles", table("Précision moyenne hors pli, entraînement seulement",
      ["Modèle", "Moyenne", "TWF", "HDF", "PWF", "OSF"], rows.map(([name, row]) => [name.replaceAll("_", " ") +
        (name === comparison.comparison.served ? " (retenu)" : ""), number(row.macro_oof_pr_auc, 3),
        ...["TWF", "HDF", "PWF", "OSF"].map(mode => number(row.oof_pr_auc[mode], 3))])),
      el("p", "Les règles publiées obtiennent un F1 de 1 sur HDF, PWF et OSF : ces scores mesurent une formule retrouvée, pas une compétence industrielle.", "minor")));
  }
  return nodes;
}

function visionPanel(test) {
  return panel("Images : anomalie et type de défaut", table(test.images + " images réservées", ["Classe", "Images", "Précision", "Rappel", "F1"],
    Object.entries(test.per_class).map(([name, row]) => [visualClasses[name] || name, String(row.images), rate(row.precision), rate(row.recall), number(row.f1, 2)])),
    el("p", "Exactitude à cinq classes : " + rate(test.accuracy) + " (" + between(test.accuracy_95ci) + "), contre " + rate(test.majority_baseline_accuracy) +
      " pour la classe la plus fréquente. Rappel des anomalies : " + rate(test.anomaly_vs_normal.recall) + ".", "message"),
    el("p", "Droits et étiquettes de ces images non vérifiés par un expert.", "minor"));
}

function fleetPanels({c1, survival}) {
  const curve = el("div"), ranking = c1.ranking;
  const nodes = [panel("SCANIA C1 : score de risque à 48 pas", table(whole.format(c1.vehicles) + " véhicules réservés", ["Modèle", "AP (IC 95 %)", "ROC-AUC (IC 95 %)"],
    [["C1", ranking.c1], ["Âge du véhicule seul", ranking.age_only]].map(([name, row]) => [name,
      number(row.vehicle_ap.value, 3) + " (" + between(row.vehicle_ap["95ci"], v => number(v, 3)) + ")",
      number(row.vehicle_roc_auc.value, 3) + " (" + between(row.vehicle_roc_auc["95ci"], v => number(v, 3)) + ")"])
      .concat([["Sans aucune donnée", number(ranking.no_feature_ap, 3), "0,5"]])), el("p", "Précision selon le rappel de C1 :", "message"), curve),
  panel("SCANIA C1 : charge de revue", table("Un relevé par véhicule, " + c1.review_capacity.c1[0].repairs_total + " réparations connues",
    ["Part revue", "Véhicules", "Issue inconnue", "Réparations trouvées (IC 95 %)", "Précision", "Avec l'âge seul"],
    c1.review_capacity.c1.map((row, i) => [rate(row.reviewed_share), String(row.vehicles_reviewed), String(row.outcome_unknown),
      row.repairs_found + ", soit " + rate(row.capture) + " (" + between(row.capture_95ci) + ")", rate(row.precision_known),
      String(c1.review_capacity.age_only[i].repairs_found)])),
    el("p", "Les véhicules censurés avant 48 pas n'ont pas d'issue connue : ils comptent dans la charge, pas dans la précision.", "minor"))];
  requestAnimationFrame(() => lineChart(curve, {x: c1.precision_recall_curve.recall.slice(1), label: "Courbe précision-rappel de C1",
    series: [{name: "Précision", color: "#2a78d6", values: c1.precision_recall_curve.precision.slice(1)}], format: rate, xFormat: rate, top: .5, xLabel: "Rappel", tipLabel: "Rappel"}));
  const models = Object.entries(survival.models);
  nodes.push(panel("SCANIA : modèles de survie", table(whole.format(survival.vehicles) + " véhicules réservés, " + survival.events + " réparations",
    ["Modèle", "Indice C (IC 95 %)", "Brier intégré", "Vraisemblance négative"], models.map(([name, row]) => [modelNames[name],
      number(row.c_index.value, 3) + (row.c_index["95ci"] ? " (" + between(row.c_index["95ci"], v => number(v, 3)) + ")" : ""),
      number(row.integrated_brier_score, 4), number(row.grouped_nll, 4)])),
    el("p", "Le gain de vraisemblance sur Kaplan-Meier n'est pas démontré : son intervalle contient zéro.", "message"),
    table("Discrimination et calibration de Cox selon l'horizon", ["Pas", "AUC dynamique (IC 95 %)", "Prédit", "Observé", "Groupe le plus à risque"],
      survival.models.cox_ph.by_horizon.map(row => [String(row.horizon), number(row.dynamic_auc, 3) + " (" + between(row.dynamic_auc_95ci, v => number(v, 3)) + ")",
        rate(row.mean_predicted), rate(row.observed), rate(row.risk_groups.at(-1).predicted) + " prédit, " + rate(row.risk_groups.at(-1).observed) + " observé"])),
    el("p", "Contrôle de calibration : 0 modèle accepté sur 4. Le Test officiel reste fermé.", "minor")));
  return nodes;
}

function documentPanel({sets}) {
  return panel("Documentation industrielle : recherche", table("Questions écrites à l'avance", ["Jeu", "Page attendue en 1er", "Dans les 5 premiers", "Hors sujet refusés", "Extraits conformes à la page"],
    Object.entries(sets).map(([name, row]) => [name === "fresh" ? "Neuf, lu une fois" : "Réglage", rate(row.retrieval.hit_at_1), rate(row.retrieval.hit_at_5),
      row.retrieval.unsupported_correctly_refused + " sur " + row.retrieval.unsupported_questions,
      row.citations.excerpts_found_on_cited_page + " sur " + row.citations.excerpts_checked])),
    el("p", "Petit jeu écrit par le développeur, sans panel d'experts.", "minor"));
}

const visualClasses = {Crack: "Fissure", Misalignment: "Désalignement", "Normal condition": "État normal", "Surface defects": "Défaut de surface", Wear: "Usure"};
onShow["evaluation-page"] = guarded(async () => {
  byId("evaluation-page-message").textContent = "Chargement des mesures…";
  const data = await request("/api/evaluations"), nodes = [];
  if (data.ai4i) nodes.push(...ai4iPanels(data.ai4i));
  if (data.vision) nodes.push(visionPanel(data.vision));
  if (data.scania) nodes.push(...fleetPanels(data.scania));
  if (data.documents) nodes.push(documentPanel(data.documents));
  byId("evaluation-page-view").replaceChildren(...nodes);
  byId("evaluation-page-message").textContent = nodes.length ? "" : "Aucun modèle évalué n'est installé sur cet ordinateur.";
}, "evaluation-page-message");

onShow.decisions = guarded(async () => {
  platform_users = (await request("/api/platform")).monitoring.users;
  showAccount((await request("/api/session")).user);
  await loadDecisions();
}, "decide-message");
onShow.platform = () => { if (platform) loadPlatform(); };

onStatus.push(async (state) => {
  platform = state;
  const ready = {modes: "manufacturing", manuals: "manufacturing_documents", fleet: "fleet"};
  for (const [id, key] of Object.entries(ready)) {
    const status = state?.[key]?.status || "MODEL_PACKAGE_UNAVAILABLE", available = !status.includes("UNAVAILABLE");
    badge(id + "-state", available ? {modes: "Modèle de recherche prêt", manuals: "Documents indexés", fleet: "Relecture historique"}[id] : "Non installé", available);
    byId(id + "-controls").disabled = !available;
  }
  const quality = state?.manufacturing.validation?.per_mode || {};
  byId("category-list").replaceChildren(...Object.entries(categories).map(([mode, [name, description]]) => {
    const item = el("li"), known = quality[mode];
    item.append(el("strong", name + " (" + mode + ")"), el("span", description),
      tag(known ? (known.f1 < .7 ? "Modèle peu fiable" : "Modèle disponible") : "Sans modèle", known && known.f1 >= .7 ? "ready" : ""));
    return item;
  }));
  if (!state) return;
  for (const row of state.manufacturing_documents.documents) {
    const item = el("li"), link = el("a", row.title);
    link.href = row.source_reference;
    link.target = "_blank";
    link.rel = "noreferrer";
    item.append(link, el("small", row.page_count + " pages · " + row.license));
    byId("manuals-list").append(item);
  }
  await loadExamples();
  if (state.inspection.status !== "VISUAL_INSPECTION_AVAILABLE") {
    byId("inspection-controls").disabled = true;
    byId("inspection-message").textContent = "L'analyse d'images n'est pas installée sur cet ordinateur. Vous pouvez continuer sans image.";
  } else await loadCatalog();
  if (state.fleet.sensors) {
    byId("fleet-sensor").replaceChildren(...state.fleet.sensors.map(name => el("option", name)));
    await guarded(loadVehicles, "fleet-message")();
  }
  if (location.hash === "#platform") loadPlatform();
});

navigate(false);
loadStatus();
