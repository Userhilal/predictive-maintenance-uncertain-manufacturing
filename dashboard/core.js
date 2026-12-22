/* Shared helpers: elements, labels, requests and page navigation. */
export const byId = (id) => document.getElementById(id);
export const state = {status: null, account: null, accounts: null};

export const FAILURES = {
  TWF: ["Usure de l'outil", "L'outil atteint la fin de sa durée d'utilisation."],
  HDF: ["Défaut de dissipation thermique", "La chaleur du procédé n'est plus assez évacuée."],
  PWF: ["Défaut de puissance", "La puissance mécanique est trop faible ou trop forte."],
  OSF: ["Surcharge mécanique", "Le couple est trop élevé pour un outil déjà usé."],
  RNF: ["Défaillance aléatoire", "Une panne sans lien avec les mesures."],
};
export const VISUAL_CLASSES = {Crack: "Fissure", Misalignment: "Désalignement", "Normal condition": "État normal", Normal: "État normal",
  "Surface defects": "Défaut de surface", Wear: "Usure"};
const names = {
  FAILURE_DETECTED: "Défaillance prédite", NO_FAILURE_DETECTED: "Aucune défaillance prédite", UNCERTAIN: "Incertain",
  INSUFFICIENT_INFORMATION: "Mesures insuffisantes", OUT_OF_DISTRIBUTION: "Hors du domaine du modèle",
  DETECTED: "Prédit", NOT_DETECTED: "Non prédit", ABSTAINED: "Sans réponse", UNSUPPORTED: "Non pris en charge",
  VISIBLE_ANOMALY: "Anomalie visible", NO_VISIBLE_ANOMALY: "Aucune anomalie visible", INCONCLUSIVE: "Image non concluante",
  POOR_QUALITY: "Image de qualité insuffisante", UNSUPPORTED_IMAGE: "Image hors sujet",
  TABULAR_ONLY: "Mesures seules", TABULAR_WITH_VISUAL: "Mesures et image pertinente",
  TABULAR_WITH_INCONCLUSIVE_VISUAL: "Mesures et image non concluante",
  POTENTIAL_CONTRADICTION: "Contradiction possible", INSUFFICIENT_EVIDENCE: "Preuves insuffisantes",
  UNSUPPORTED_MODALITY: "L'image ne peut pas appuyer ce résultat", SCANIA: "Flotte", MANUFACTURING: "Industrie",
  REVIEW: "Revue suggérée", ROUTINE: "Sous le seuil de revue", PENDING: "En attente", APPROVED: "Approuvée", REJECTED: "Refusée",
  SUPERSEDED: "Remplacée", OPEN: "Ouvert", IN_PROGRESS: "En cours", DONE: "Terminé", CANCELLED: "Annulé",
  PROPOSAL_CREATED: "Proposition créée", PROPOSAL_APPROVED: "Proposition approuvée", PROPOSAL_REJECTED: "Proposition refusée",
  PROPOSAL_SUPERSEDED: "Proposition remplacée", WORK_ORDER_CREATED: "Ordre de travail créé",
  WORK_ORDER_UPDATED: "Ordre de travail modifié", REPORT_CREATED: "Rapport créé", USER_CREATED: "Compte créé",
  SIGNED_IN: "Connexion", DIAGNOSIS_RECORDED: "Diagnostic enregistré", IMAGE_EVIDENCE_ADDED: "Image ajoutée au diagnostic",
  IMAGE_EVIDENCE_REMOVED: "Image retirée du diagnostic", VEHICLE_EVALUATED: "Véhicule analysé",
  INSPECT_COMPONENT_X: "Inspecter le composant X",
  VERIFIED_REFERENCE_ANSWER: "Réponse de référence vérifiée", EVIDENCE_ONLY: "Extraits trouvés", ANSWERED: "Réponse rédigée et citée",
  REVIEW_REQUIRED: "Revue requise", NO_BENCHMARK_ALERT: "Aucune alerte",
  NEEDS_INPUT: "Information manquante", PARTIAL: "Réponse partielle", REFUSED: "Demande refusée", UNAVAILABLE: "Non installé",
  INVALID_INPUT: "Valeur refusée", NO_EVIDENCE: "Sans résultat utilisable", OK: "Réussi", ERROR: "Échec",
  LLM_AGENT: "Agent avec modèle de langage", DETERMINISTIC: "Règles seules", DEGRADED: "Mode dégradé",
  HIGH: "Élevée", MODERATE: "Modérée", DOCUMENTED: "Documentaire", NOT_ASSESSED: "Non évaluée",
  AGENT_ANSWERED: "Demande traitée par l'agent", AGENT_REFUSED: "Demande refusée par l'agent",
  STEP_guard_request: "Contrôle de la demande", STEP_understand: "Contexte et plan", STEP_collect: "Contrôle des données",
  STEP_analyse: "Modèles et photo", STEP_documents: "Recherche documentaire", STEP_impact: "Impact et coûts",
  STEP_prepare: "Proposition ou rapport", STEP_uncertainty: "Incertitudes", STEP_answer: "Réponse",
};
export const say = (code) => names[code] || String(code).charAt(0) + String(code).slice(1).toLowerCase().replaceAll("_", " ");

export const whole = new Intl.NumberFormat("fr");
const percent = new Intl.NumberFormat("fr", {style: "percent", maximumFractionDigits: 1});
export const rate = (value) => percent.format(value);
export const number = (value, digits = 0) => new Intl.NumberFormat("fr", {maximumFractionDigits: digits}).format(value);
const clock = new Intl.DateTimeFormat("fr", {dateStyle: "medium", timeStyle: "short"});
export const moment = (value) => clock.format(new Date(value));

export function el(tag, content, className) {
  const element = document.createElement(tag);
  if (content !== undefined) element.append(...[content].flat().filter(item => item !== null && item !== undefined));
  if (className) element.className = className;
  return element;
}
export function link(text, href, className) {
  const node = el("a", text, className);
  node.href = href;
  if (!href.startsWith("#")) Object.assign(node, {target: "_blank", rel: "noreferrer"});
  return node;
}
export function button(text, action, className) {
  const node = el("button", text, className);
  node.type = "button";
  node.addEventListener("click", action);
  return node;
}
/* Status chips. Colour is kept for real warnings, and the text always says the state. */
export const tag = (text, kind = "") => el("span", text, "badge " + kind);
export function badge(id, text, kind = "") {
  byId(id).textContent = text;
  byId(id).className = "badge " + kind;
}
export const bullets = (items) => el("ul", items.map(item => el("li", item)), "plain");
export function facts(target, entries) {
  target.replaceChildren(...entries.map(([label, value]) => el("div", [el("dt", label), el("dd", value)])));
  target.hidden = !entries.length;
  return target;
}
export const factList = (entries) => facts(el("dl", undefined, "facts"), entries);
export function table(caption, columns, rows) {
  const head = el("tr", columns.map(column => Object.assign(el("th", column), {scope: "col"})));
  const body = rows.map(row => el("tr", row.map((cell, index) => {
    const item = el(index ? "td" : "th", cell);
    if (!index) item.scope = "row";
    return item;
  })));
  return el("table", [caption ? el("caption", caption) : null, el("thead", head), el("tbody", body)]);
}
export const empty = (text, action) => el("div", [el("p", text), action], "empty");

/* A cited page: only the https address recorded with the approved document is opened. */
export function source(row, text) {
  const url = new URL(row.source_reference);
  if (url.protocol !== "https:") return el("span", text);
  if (row.page) url.hash = "page=" + row.page;
  return link(text, url.href);
}

/* A failed request always ends in an error message, never in a replacement result. */
export async function request(path, options) {
  let response, data;
  try {
    response = await fetch(path, options);
    data = await response.json();
  } catch {
    byId("service-down").hidden = false;
    byId("connection").textContent = "Service indisponible";
    byId("connection").className = "connection offline";
    throw new Error("Le service local ne répond pas. Aucun résultat n'a été calculé.");
  }
  if (!response.ok) {
    const missing = {REFERENCE_NOT_FOUND: "Cette image est absente du catalogue.", MODEL_PACKAGE_UNAVAILABLE: "Ce modèle n'est pas installé."};
    throw Object.assign(new Error(data.error || missing[data.status] || "La demande a échoué."), {code: response.status});
  }
  return data;
}
export const post = (path, payload) => request(path, {
  method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)});

export const guarded = (action, message) => async (...values) => {
  try {
    await action(...values);
  } catch (error) {
    byId(message).textContent = error.message;
  }
};

export function bindForm(id, callback, working = "Calcul en cours…", messageId = id + "-message") {
  const form = byId(id + "-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submit = form.querySelector("button[type=submit]"), message = byId(messageId), values = new FormData(form);
    submit.disabled = true;
    form.setAttribute("aria-busy", "true");
    message.textContent = working;
    try {
      message.textContent = await callback(values);
    } catch (error) {
      message.textContent = error.message;
    } finally {
      submit.disabled = false;
      form.removeAttribute("aria-busy");
    }
  });
}

/* Save a report on the server, then offer its page and its data. */
export async function createReport(kind, id, target) {
  target.textContent = "Création du rapport…";
  try {
    const {report} = kind === "diagnosis" ? await post("/api/manufacturing/report", {diagnosis: id})
      : await post("/api/fleet/report", {evaluation: id});
    const data = link("Télécharger les données", "/api/reports?id=" + report);
    data.download = "rapport-" + report + ".json";
    target.replaceChildren("Rapport nº\u00a0" + report + " enregistré. ", link("Ouvrir et imprimer", "/reports/" + report), " · ", data);
    return report;
  } catch (error) {
    target.textContent = error.message;
    return null;
  }
}

/* Pages are sections named by the address, for example #admin/models or #fleet/1234. */
const pages = {overview: "Vue d'ensemble", diagnosis: "Diagnostic industriel", fleet: "Surveillance de flotte",
  decisions: "Centre de décisions", assistant: "Assistant documentaire", reports: "Rapports", admin: "Administration"};
export const onShow = {};
export function current() {
  const [page, detail = ""] = location.hash.slice(1).split("/");
  return Object.hasOwn(pages, page) ? {page, detail} : {page: "overview", detail: ""};
}
let shown = null;
export function navigate(focus) {
  const {page, detail} = current(), section = byId(page), tabs = [...section.querySelectorAll(".tabs a")];
  for (const name of Object.keys(pages)) {
    byId(name).hidden = name !== page;
    const item = document.querySelector(".rail nav a[href='#" + name + "']");
    if (name === page) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  }
  let view = detail, title = pages[page];
  if (tabs.length) {
    const active = tabs.find(item => item.hash === "#" + page + "/" + detail) || tabs[0];
    view = active.hash.split("/")[1];
    for (const item of tabs) {
      if (item === active) item.setAttribute("aria-current", "true");
      else item.removeAttribute("aria-current");
    }
    for (const part of section.querySelectorAll("[data-view]")) part.hidden = !part.dataset.view.split(" ").includes(view);
  }
  const active = tabs.find(item => item.hasAttribute("aria-current"));
  if (active) active.parentElement.scrollLeft = active.offsetLeft - active.parentElement.offsetLeft - 16;
  byId("location").textContent = title;
  document.title = title + " · Maintenance Lab";
  if (focus && shown !== page) {
    byId(page + "-title").focus({preventScroll: true});
    window.scrollTo(0, 0);
  }
  shown = page;
  onShow[page]?.(view);
}
