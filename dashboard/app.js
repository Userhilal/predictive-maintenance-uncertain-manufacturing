/* Start-up: navigation frame, account, service availability and the overview page. */
import {badge, bindForm, button, byId, el, empty, FAILURES, guarded, link, moment, navigate, number, onShow, post, request, say, state, tag, whole} from "./core.js";
import {startDiagnosis} from "./diagnosis.js";
import {startFleet} from "./fleet.js";
import {refreshPending} from "./decisions.js";
import {startAssistant} from "./assistant.js";
import {ask, startAgent} from "./agent.js";
import "./journey.js";
import "./reports.js";
import "./costs.js";
import "./library.js";
import {startAdmin} from "./admin.js";
import {startResearch} from "./research.js";

/* Navigation frame */
const shell = byId("shell");
const mobileNavigation = matchMedia("(max-width: 900px)");
function menu(open, restoreFocus = false) {
  shell.classList.toggle("menu-open", open);
  shell.querySelector(".surface").inert = open;
  byId("menu").setAttribute("aria-expanded", String(open));
  if (open) byId("menu-close").focus();
  if (restoreFocus) byId("menu").focus();
}
byId("menu").addEventListener("click", () => menu(true));
byId("menu-close").addEventListener("click", () => menu(false, true));
mobileNavigation.addEventListener("change", ({matches}) => { if (!matches) menu(false); });
document.addEventListener("click", (event) => {
  if (shell.classList.contains("menu-open") && !event.target.closest("#menu")) {
    const link = event.target.closest("#rail a");
    if (link || !event.target.closest("#rail")) menu(false, !link || link.hash === location.hash);
  }
  if (event.target.closest(".skip")) {
    event.preventDefault();
    byId("workspace").focus();
  }
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && shell.classList.contains("menu-open")) {
    menu(false, true);
  }
});
function collapse(on) {
  shell.classList.toggle("collapsed", on);
  byId("collapse").setAttribute("aria-pressed", String(on));
  byId("collapse").title = on ? "Agrandir le menu" : "Réduire le menu";
  byId("collapse").querySelector(".label").textContent = byId("collapse").title;
}
collapse(localStorage.getItem("menu") === "collapsed");
byId("collapse").addEventListener("click", () => {
  const on = !shell.classList.contains("collapsed");
  localStorage.setItem("menu", on ? "collapsed" : "open");
  collapse(on);
});
history.scrollRestoration = "manual";
window.addEventListener("hashchange", () => navigate(true));
byId("service-retry").addEventListener("click", () => window.location.reload());

/* Account */
function showAccount(user) {
  const changed = state.account?.username !== user?.username;
  state.account = user;
  byId("account-name").hidden = !user;
  byId("account-name").textContent = user ? user.username + ", " + (user.role === "approver" ? "approbateur" : "opérateur") : "";
  byId("account-action").textContent = user ? "Se déconnecter" : "Se connecter";
  if (changed) window.dispatchEvent(new Event("account-changed"));
}
window.addEventListener("signed-out", () => showAccount(null));
byId("account").addEventListener("click", async () => {
  if (!state.account) {
    byId("login-message").textContent = state.accounts === 0
      ? "Aucun compte sur cet ordinateur. Créez-en un dans un terminal : .venv\\Scripts\\python -m src.store NOM --role approver" : "";
    byId("login-dialog").showModal();
    return;
  }
  try {
    showAccount((await post("/api/logout", {})).user);
    navigate(false);
  } catch { /* request() already shows that the service is down. */ }
});
byId("login-close").addEventListener("click", () => byId("login-dialog").close());
bindForm("login", async (form) => {
  const {user} = await post("/api/login", {username: form.get("username"), password: form.get("password")});
  byId("login-form").reset();
  byId("login-dialog").close();
  showAccount(user);
  navigate(false);
  return "";
}, "Connexion…");

/* Overview */
/* Each count comes from the same API as the original overview. The ring
   counts industrial records only. Fleet risk has a separate meaning. */
const selectActivity = (selected) => {
  for (const control of byId("workflows").querySelectorAll(".switcher [aria-controls]")) {
    const chosen = control === selected;
    control.setAttribute("aria-pressed", String(chosen));
    byId(control.getAttribute("aria-controls")).hidden = !chosen;
  }
};
for (const control of byId("workflows").querySelectorAll(".switcher [aria-controls]")) {
  control.addEventListener("click", () => selectActivity(control));
}

function showDate() {
  const now = new Date();
  byId("today").dateTime = [now.getFullYear(), String(now.getMonth()+1).padStart(2, "0"), String(now.getDate()).padStart(2, "0")].join("-");
  byId("today").textContent = now.toLocaleDateString("fr-FR", {dateStyle: "full"});
}
window.addEventListener("pageshow", showDate);
document.addEventListener("visibilitychange", showDate);
showDate();

function drawBreakdown(outcomes) {
  const positive = outcomes.FAILURE_DETECTED || 0;
  const negative = outcomes.NO_FAILURE_DETECTED || 0;
  const total = Object.values(outcomes).reduce((a, b) => a + b, 0);
  const items = [
    ["Défaillance prédite", positive, "flagged"],
    ["Aucune défaillance prédite", negative, "normal"],
    ["Sans conclusion", total - positive - negative, "undecided"],
  ];
  const ring = el("div", [el("strong", whole.format(total)), el("span", total === 1 ? "diagnostic" : "diagnostics")], "ring");
  if (total) {
    ring.style.setProperty("--a", (100 * positive / total) + "%");
    ring.style.setProperty("--b", (100 * (positive + negative) / total) + "%");
    ring.classList.add("filled");
  }
  byId("diagnostic-stats").replaceChildren(ring, el("ul", items.map(([name, count, kind]) =>
    el("li", [el("span", name), el("strong", whole.format(count))], kind)), "outcomes"));
}

function renderRecord(row) {
  const industrial = row.context === "MANUFACTURING";
  const subject = industrial ? "Diagnostic nº " + row.id : "Véhicule " + row.vehicle;
  const result = industrial ? row.detected.map(code => FAILURES[code][0]).join(", ") || say(row.status) : say(row.level);
  const tone = ["FAILURE_DETECTED", "REVIEW"].includes(industrial ? row.status : row.level) ? "flagged"
    : ["NO_FAILURE_DETECTED", "ROUTINE"].includes(industrial ? row.status : row.level) ? "normal" : "undecided";
  return el("li", link([el("span", subject, "record-subject"), el("span", result, "record-result " + tone),
    el("span", moment(row.created), "record-time")], industrial ? "#diagnosis/" + row.id : "#fleet/" + row.vehicle + "/" + row.id));
}

/* What waits for somebody, in the order of the written rule of src/dossier.py. */
const KINDS = {LATE: ["En retard", "bad"], CONFLICT: ["Conflit", "bad"], SHORTAGE: ["Stock insuffisant", "bad"], TO_APPROVE: ["À valider", "warn"], NO_DATE: ["Sans date", "warn"],
  NO_IMPACT: ["Impact à évaluer", ""]};
const FIRST = 6;
let every = false;
function drawAttention({attention, attention_total: total}) {
  const count = byId("attention-count"), all = byId("attention-all");
  count.hidden = !total;
  count.textContent = whole.format(total);
  all.hidden = attention.length <= FIRST;
  all.textContent = every ? "Réduire" : attention.length < total ? "Voir les " + attention.length + " premiers" : "Tout voir";
  all.onclick = () => { every = !every; drawAttention({attention, attention_total: total}); };
  byId("overview-attention").replaceChildren(total ? el("ul", attention.slice(0, every ? undefined : FIRST).map(row => el("li", link([el("span", row.title, "record-subject"),
    el("span", row.detail, "record-detail"), tag(...KINDS[row.kind])], "#" + row.page))), "recent-rows attention-rows")
    : empty("Rien n’attend : aucune proposition à valider, aucun retard, aucun conflit et aucun impact à évaluer."));
}
function drawFleet(fleet) {
  if (!fleet) return byId("overview-vehicles").replaceChildren(empty("Le modèle de flotte n’est pas installé."));
  byId("overview-vehicles").replaceChildren(el("p", [el("strong", whole.format(fleet.above), "big"), " véhicules sur " + whole.format(fleet.vehicles) + " atteignent le seuil de revue à leur dernier relevé."]),
    el("ul", fleet.top.map(row => el("li", [link("Véhicule " + row.vehicle, "#fleet/" + row.vehicle), el("span", "score " + number(row.score, 3))])), "rows"),
    el("p", "Score de classement, pas une probabilité. Historique anonymisé, sans véhicule connecté.", "hint"));
}
byId("ask-form").addEventListener("submit", event => {
  event.preventDefault();
  const field = byId("ask-question"), question = field.value.trim();
  if (!question) return field.focus();
  field.value = "";
  ask(question);
});

onShow.overview = guarded(async () => {
  const data = await request("/api/overview"), orders = data.work_orders, fleet = data.fleet?.vehicles;
  state.accounts = data.users;
  byId("fleet-caption").textContent = fleet == null
    ? "Consultez les relevés historiques et les scores de risque."
    : whole.format(fleet) + " véhicules dans l’historique. Consultez leurs scores de risque.";
  drawBreakdown(data.outcomes);
  drawAttention(data);
  drawFleet(data.fleet);
  byId("figures").replaceChildren(...[
    ["Propositions en attente", data.proposals.PENDING || 0, "#decisions/pending"],
    ["Interventions ouvertes", (orders.OPEN || 0) + (orders.IN_PROGRESS || 0) + (orders.ON_HOLD || 0), "#decisions/approved"],
    ["Interventions terminées", orders.DONE || 0, "#decisions/approved"],
  ].map(([label, value, href]) => link([el("span", label), el("strong", typeof value === "number" ? whole.format(value) : value)], href)));
  byId("overview-planned").replaceChildren(data.planned.length ? el("ul", data.planned.map(row => el("li", [
    link(row.equipment, "#decisions/approved/" + row.proposal), el("span", moment(row.start))])), "rows")
    : empty("Aucune intervention ouverte n’a de date."));
  byId("overview-recent").replaceChildren(data.recent.length
    ? el("ul", data.recent.map(renderRecord), "recent-rows")
    : empty("Aucune analyse enregistrée pour l’instant.", link("Commencer un diagnostic", "#diagnosis")));
  byId("overview-message").textContent = "";
  refreshPending(data.proposals.PENDING || 0);
}, "overview-message");

/* Availability comes from the server status, one line per service. */
export function services(status) {
  const platform = status.platform, up = (part) => Boolean(platform) && !platform[part].status.includes("UNAVAILABLE");
  return [
    ["Diagnostic industriel", up("manufacturing"), "Modèle des mesures"],
    ["Analyse d'image", up("inspection"), "Facultative dans le diagnostic"],
    ["Surveillance de flotte", up("fleet"), "Relecture historique"],
    ["Documents industriels", up("manufacturing_documents"), "Recherche locale"],
    ["Documents de flotte", Boolean(status.rag.documents?.length), "Recherche locale"],
  ];
}

async function start() {
  navigate(false);
  try {
    [state.status, {user: state.account}, state.rules] = await Promise.all([request("/api/status"), request("/api/session"), request("/api/decision/rules")]);
  } catch {
    return;
  }
  const {status} = state, list = services(status), ready = list.filter(([, up]) => up).length;
  showAccount(state.account);
  byId("connection").textContent = ready + " service" + (ready > 1 ? "s" : "") + " sur " + list.length + (ready > 1 ? " disponibles" : " disponible");
  byId("connection").className = "connection " + (ready === list.length ? "online" : "partial");
  for (const [id, up] of [["overview-diagnosis", list[0][1]], ["overview-fleet", list[2][1]]]) {
    badge(id, up ? "Disponible" : "Non installé", up ? "ok" : "warn");
  }
  startDiagnosis(status);
  startFleet(status);
  startAssistant(status);
  startAgent().catch(() => { /* request() already shows that the service is down. */ });
  startAdmin(list);
  startResearch(status);
  navigate(false);
}
start();
