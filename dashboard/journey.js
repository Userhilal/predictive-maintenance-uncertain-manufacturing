/* The open case, followed from page to page: what it is, where it stands and what to do next.
   The server decides the steps and the next action (src/dossier.py). This bar only shows them. */
import {button, byId, current, el, FAILURES, go, icon, link, number, request, say} from "./core.js";

const KEY = "maintenance-case", STATES = {DONE: "fait", CURRENT: "à faire maintenant", TODO: "à venir", BLOCKED: "bloqué", NOT_NEEDED: "sans objet"};
const NAMES = ["Surveiller", "Diagnostiquer", "Comprendre", "Décider", "Agir et suivre"];
let opened = null, asked = 0;
try { opened = JSON.parse(sessionStorage.getItem(KEY)); } catch { /* A damaged value is only forgotten. */ }

/* {context, id} for a saved analysis, {context: "SCANIA", vehicle} for a vehicle that nobody has analysed yet. */
export const openedCase = () => opened;
export const caseKey = (item = opened) => item ? item.context + ":" + (item.id ?? "v" + item.vehicle) : null;
export const caseName = () => !opened ? "" : opened.context === "MANUFACTURING" ? "diagnostic nº " + opened.id
  : "véhicule " + opened.vehicle + (opened.step == null ? "" : " au pas " + number(opened.step, 1));

export function openCase(item) {
  const changed = caseKey(item) !== caseKey();
  opened = item;
  if (item) sessionStorage.setItem(KEY, JSON.stringify(item));
  else sessionStorage.removeItem(KEY);
  if (changed) window.dispatchEvent(new Event("case-changed"));
  return refresh();
}

function step({label, state, detail, page}, index) {
  const text = [el("span", state === "DONE" ? "✓" : state === "BLOCKED" ? "!" : state === "NOT_NEEDED" ? "–" : String(index + 1), "mark"),
    el("span", [el("strong", label), el("span", ", " + STATES[state], "visually-hidden"), el("small", detail)], "what")];
  const item = el("li", page ? link(text, "#" + page) : el("span", text), state.toLowerCase().replace("_", "-"));
  if (state === "CURRENT") item.setAttribute("aria-current", "step");
  return item;
}

function draw(title, facts, steps, next) {
  byId("journey-title").replaceChildren(el("strong", title), ...facts.filter(Boolean).map(text => el("span", text)));
  byId("journey-steps").replaceChildren(...steps.map(step));
  const page = next.page.startsWith("/") ? next.page : "#" + next.page;
  byId("journey-next").replaceChildren(...(page === location.hash ? [el("span", ["À faire ici : ", el("strong", next.label.charAt(0).toLowerCase() + next.label.slice(1))])]
    : [go(next.label, page, /report/.test(page) ? "reports" : page.startsWith("#decisions") ? "scale" : page.startsWith("#fleet") ? "gauge" : "wrench")]), current().detail === "agent" ? "" : link([icon("spark"), "Interroger l’assistant"], "#assistant/agent", "quiet"));
}

function show(data) {
  const signals = data.signals.map(row => (data.context === "SCANIA" ? "Score " : row.name + " : ") + number(row.score, 3) + " (seuil " + number(row.threshold, 3) + ")");
  draw(data.title, [data.context === "MANUFACTURING" ? data.equipment : "Relevé au pas " + number(data.step, 1), say(data.result), ...signals], data.steps, data.next);
  byId("journey-others").replaceChildren(...data.others.slice(0, 2).map(row => el("p", ["Autre demande ouverte sur cet équipement : ",
    link("proposition nº " + row.id, "#decisions/" + row.status.toLowerCase() + "/" + row.id), "."])));
}

export async function refresh() {
  const bar = byId("journey"), turn = ++asked;
  bar.hidden = !opened || current().page === "admin";
  if (bar.hidden) return;
  if (opened.id == null) {
    byId("journey-others").replaceChildren();
    draw("Véhicule " + opened.vehicle, ["Aucun relevé analysé"], NAMES.map((label, index) => ({label, state: index ? "TODO" : "CURRENT", detail: index ? "" : "Relevé à choisir",
      page: index ? null : "fleet/" + opened.vehicle})), {label: "Analyser un relevé", page: "fleet/" + opened.vehicle});
    return;
  }
  try {
    const data = await request("/api/dossier?" + new URLSearchParams({context: opened.context, id: opened.id}));
    if (turn === asked) show(data);
  } catch (error) {
    if (turn !== asked) return;
    if (error.code === 404 || error.code === 400) openCase(null);  // The record belongs to another database.
    else bar.hidden = true;
  }
}
byId("journey-close").replaceChildren(button("Fermer le dossier", () => openCase(null), "link-button"));
window.addEventListener("page-shown", refresh);
window.addEventListener("recorded", refresh);
window.addEventListener("account-changed", refresh);

/* The names of the predicted failures, with their score and threshold. */
export const signalsOf = (row) => (row.signals || []).map(item => FAILURES[item.mode][0] + (item.status === "UNCERTAIN" ? " (incertain)" : "") + " : score " + number(item.score, 3) + " pour un seuil de " + number(item.threshold, 3));
