/* Shared helpers: elements, labels, requests and page navigation. */
export const byId = (id) => document.getElementById(id);
export const state = {status: null, account: null, accounts: null, rules: null};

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
  TABULAR_WITH_INCONCLUSIVE_VISUAL: "Mesures seules, la photo ne tranche pas",
  POTENTIAL_CONTRADICTION: "Contradiction possible", INSUFFICIENT_EVIDENCE: "Preuves insuffisantes",
  UNSUPPORTED_MODALITY: "L'image ne peut pas appuyer ce résultat", SCANIA: "Flotte", MANUFACTURING: "Industrie",
  REVIEW: "Revue suggérée", ROUTINE: "Sous le seuil de revue", PENDING: "En attente", APPROVED: "Approuvée", REJECTED: "Refusée",
  SUPERSEDED: "Remplacée", OPEN: "Ouvert", IN_PROGRESS: "En cours", DONE: "Terminé", CANCELLED: "Annulé",
  PROPOSAL_CREATED: "Proposition créée", PROPOSAL_APPROVED: "Proposition approuvée", PROPOSAL_REJECTED: "Proposition refusée",
  PROPOSAL_SUPERSEDED: "Proposition remplacée", WORK_ORDER_CREATED: "Ordre de travail créé",
  WORK_ORDER_UPDATED: "Ordre de travail modifié", REPORT_CREATED: "Rapport créé", USER_CREATED: "Compte créé",
  SIGNED_IN: "Connexion", DIAGNOSIS_RECORDED: "Diagnostic enregistré", IMAGE_EVIDENCE_ADDED: "Image ajoutée au diagnostic",
  IMAGE_EVIDENCE_REMOVED: "Image retirée du diagnostic", VEHICLE_EVALUATED: "Véhicule analysé",
  INSPECT_COMPONENT_X: "Inspecter le composant X", ON_HOLD: "En pause", WITHDRAWN: "Retiré",
  IMPACT_ASSESSED: "Impact évalué", IMPACT_REMOVED: "Évaluation de l'impact retirée", WORK_ORDER_PLANNED: "Intervention planifiée", RESOURCE_SAVED: "Ressource déclarée", PART_USED: "Pièce sortie du stock",
  DOCUMENT_DECLARED: "Document déclaré", DOCUMENT_IMPORTED: "Document importé", DOCUMENT_APPROVED: "Document approuvé",
  DOCUMENT_REJECTED: "Document refusé", DOCUMENT_WITHDRAWN: "Document retiré",
  VERIFIED_REFERENCE_ANSWER: "Réponse de référence vérifiée", EVIDENCE_ONLY: "Extraits trouvés", ANSWERED: "Réponse rédigée et citée",
  REVIEW_REQUIRED: "Revue requise", NO_BENCHMARK_ALERT: "Aucune alerte",
  NEEDS_INPUT: "Information manquante", PARTIAL: "Réponse partielle", REFUSED: "Demande refusée", UNAVAILABLE: "Non installé",
  INVALID_INPUT: "Valeur refusée", NO_EVIDENCE: "Sans résultat utilisable", OK: "Réussi", ERROR: "Échec",
  LLM_AGENT: "Agent avec modèle de langage", DETERMINISTIC: "Règles seules", DEGRADED: "Mode dégradé",
  HIGH: "Élevée", MODERATE: "Modérée", DOCUMENTED: "Documentaire", NOT_ASSESSED: "Non évaluée",
  AGENT_ANSWERED: "Demande traitée par l'agent", AGENT_REFUSED: "Demande refusée par l'agent",
  STEP_guard_request: "Contrôle de la demande", STEP_understand: "Contexte et plan", STEP_collect: "Contrôle des données",
  STEP_analyse: "Modèles et photo", STEP_documents: "Recherche documentaire", STEP_impact: "Impact et coûts",
  STEP_route: "Orientation de la décision", STEP_prepare: "Proposition ou rapport", STEP_uncertainty: "Incertitudes", STEP_answer: "Réponse",
};
export const say = (code) => names[code] || String(code).charAt(0) + String(code).slice(1).toLowerCase().replaceAll("_", " ");

/* The object of an audit event in words, as in src/reports.py. */
const RECORDS = {prediction: "Analyse", proposal: "Proposition", work_order: "Ordre de travail", report: "Rapport", document: "Document",
  agent_run: "Demande à l'agent", user: "Compte", resource: "Ressource"};
export function recordName(code) {
  const [kind, ...rest] = String(code).split(":"), name = rest.join(":");
  return RECORDS[kind] ? RECORDS[kind] + (/^\d+$/.test(name) ? " nº " : " ") + name : String(code);
}

export const whole = new Intl.NumberFormat("fr");
const percent = new Intl.NumberFormat("fr", {style: "percent", maximumFractionDigits: 1});
export const rate = (value) => percent.format(value);
export const number = (value, digits = 0) => new Intl.NumberFormat("fr", {maximumFractionDigits: digits}).format(value);
const clock = new Intl.DateTimeFormat("fr", {dateStyle: "medium", timeStyle: "short"});
export const moment = (value) => clock.format(new Date(value));

/* One typed value, or a range such as "6 à 10". The middle of a range is its central value, unless three values are given. */
export function quantity(text, label, scale = 1) {
  if (!String(text ?? "").trim()) return null;
  const parts = String(text).split(/\s*à\s*/).map(part => part.replace(/\s/g, "").replace(",", "."));
  if (parts.length > 3 || parts.some(part => !/^\d+(\.\d+)?$/.test(part))) throw new Error("Saisissez un nombre, ou un intervalle comme 6 à 10 : " + label.toLowerCase() + ".");
  const values = parts.map(part => Number((Number(part) * scale).toPrecision(12)));
  if (values.some((value, index) => index && value < values[index - 1])) throw new Error("Écrivez l'intervalle du plus petit au plus grand : " + label.toLowerCase() + ".");
  return values.length === 1 ? values[0] : {low: values[0], base: values.length === 3 ? values[1] : (values[0] + values[1]) / 2, high: values.at(-1)};
}
/* The text that gives this value back through quantity(). */
export function typed(value, scale = 1) {
  if (value === null || value === undefined) return "";
  const text = (item) => String(Number((item * scale).toPrecision(12))).replace(".", ",");
  if (typeof value === "number") return text(value);
  const middle = Math.abs((value.low + value.high) / 2 - value.base) < 1e-9;
  return (middle ? [value.low, value.high] : [value.low, value.base, value.high]).map(text).join(" à ");
}
export function range(value, unit = "") {
  if (!value) return "Indisponible";
  const {format} = new Intl.NumberFormat("fr", {maximumFractionDigits: 3}), suffix = unit ? " " + unit : "";
  return format(value.base) + suffix + (value.low === value.high ? "" : " (de " + format(value.low) + " à " + format(value.high) + suffix + ")");
}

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
export function labelled(id, text, control, hint) {
  control.id = id;
  const note = hint ? Object.assign(el("p", hint, "hint"), {id: id + "-hint"}) : null;
  if (note) control.setAttribute("aria-describedby", note.id);
  return el("div", [Object.assign(el("label", text), {htmlFor: id}), control, note], "field");
}
/* An icon of the page sprite. */
export function icon(name, className = "") {
  const space = "http://www.w3.org/2000/svg", drawing = document.createElementNS(space, "svg"), use = document.createElementNS(space, "use");
  drawing.setAttribute("aria-hidden", "true");
  if (className) drawing.setAttribute("class", className);
  use.setAttribute("href", "#i-" + name);
  drawing.append(use);
  return drawing;
}
/* A link that opens another screen: its own icon, its name and an arrow. */
export const go = (text, href, name, className = "button") => link([icon(name), text, icon("arrow", "arrow")], href, className);

/* The state of a button: working while the request runs, done only after a real success. */
export function working(control, on = true) {
  if (!control) return;
  control.classList.remove("done");
  control.classList.toggle("working", on);
}
export function confirmed(control) {
  if (!control?.isConnected) return;
  working(control, false);
  control.classList.add("done");
  setTimeout(() => control.classList.remove("done"), 1800);
}
/* Run one action from its button. The action returns null when it failed and has already said why. */
export async function busy(control, action) {
  control.disabled = true;
  working(control);
  let result = null;
  try {
    result = await action();
  } finally {
    control.disabled = false;
    working(control, false);
  }
  if (result !== null) confirmed(control);
  return result;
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
export const empty = (text, action, name = "empty") => el("div", [icon(name, "empty-art"), el("p", text), action], "empty");

/* A cited page: only the https address recorded with an approved document, or a file of the local library, is opened. */
export function source(row, text) {
  const url = new URL(row.source_reference, location.origin), local = url.origin === location.origin && url.pathname === "/api/documents/file";
  if (!local && url.protocol !== "https:") return el("span", text);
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
    byId("connection").hidden = false;
    throw new Error("Le service local ne répond pas. Aucun résultat n'a été calculé.");
  }
  if (!response.ok) {
    const missing = {REFERENCE_NOT_FOUND: "Cette image est absente du catalogue.", MODEL_PACKAGE_UNAVAILABLE: "Ce modèle n'est pas installé."};
    throw Object.assign(new Error(data.error || missing[data.status] || "La demande a échoué."), {code: response.status, status: data.status});
  }
  return data;
}
export const post = (path, payload) => request(path, {
  method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)});
/* Another part of the page may show what has just been saved. */
export const recorded = () => window.dispatchEvent(new Event("recorded"));

export const guarded = (action, message) => async (...values) => {
  try {
    await action(...values);
  } catch (error) {
    byId(message).textContent = error.message;
  }
};

export function bindForm(id, callback, during = "Calcul en cours…", messageId = id + "-message") {
  const form = byId(id + "-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submit = form.querySelector("button[type=submit]"), message = byId(messageId), values = new FormData(form);
    submit.disabled = true;
    working(submit);
    form.setAttribute("aria-busy", "true");
    message.textContent = during;
    try {
      const said = await callback(values);
      message.textContent = said;
      if (said) confirmed(submit);
    } catch (error) {
      message.textContent = error.message;
    } finally {
      submit.disabled = false;
      submit.classList.remove("working");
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
    recorded();
    const data = link("Télécharger les données", "/api/reports?id=" + report);
    data.download = "rapport-" + report + ".json";
    target.replaceChildren("Rapport nº\u00a0" + report + " enregistré. ", link("Ouvrir et imprimer", "/reports/" + report), " · ", data);
    return report;
  } catch (error) {
    target.textContent = error.message;
    return null;
  }
}

/* Pages are sections named by the address, for example #admin/models, #fleet/1234 or #decisions/pending/5. */
const pages = {overview: "Vue d'ensemble", diagnosis: "Diagnostic industriel", fleet: "Surveillance de flotte",
  decisions: "Centre de décisions", assistant: "Recherche documentaire", reports: "Rapports", admin: "Administration"};
export const onShow = {};
export function current() {
  const [page, detail = "", part = "", more = ""] = location.hash.slice(1).split("/");
  return Object.hasOwn(pages, page) ? {page, detail, part, more} : {page: "overview", detail: "", part: "", more: ""};
}
let shown = null;
export function navigate(focus) {
  const {page, detail, part, more} = current(), section = byId(page), tabs = [...section.querySelectorAll(".tabs a")];
  for (const name of Object.keys(pages)) byId(name).hidden = name !== page;
  const entries = [...document.querySelectorAll(".rail nav a")];
  const selected = entries.find(item => item.hash === location.hash) || entries.find(item => item.hash === "#" + page);
  for (const item of entries) {
    if (item === selected) item.setAttribute("aria-current", "page");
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
    for (const block of section.querySelectorAll("[data-view]")) block.hidden = !block.dataset.view.split(" ").includes(view);
  }
  const active = tabs.find(item => item.hasAttribute("aria-current"));
  if (active) active.parentElement.scrollLeft = active.offsetLeft - active.parentElement.offsetLeft - 16;
  if (page === "assistant") {
    const agent = view === "agent";
    if (agent) title = "Assistant intelligent";
    byId("assistant-title").textContent = title;
    byId("assistant-intro").textContent = agent
      ? "Joignez un diagnostic, un relevé ou une comparaison de coûts pour préciser votre demande."
      : "Consultez les sources et vérifiez les passages cités.";
  }
  byId("location").textContent = page === "overview" ? "Centre de maintenance" : title;
  byId("shell").dataset.page = page;
  document.title = title + " · Maintenance Lab";
  const screen = active ? active.hash : page;
  if (focus && shown !== screen) {
    byId(page + "-title").focus({preventScroll: true});
    window.scrollTo(0, 0);
  }
  shown = screen;
  onShow[page]?.(view, part, more);
  window.dispatchEvent(new Event("page-shown"));
}
