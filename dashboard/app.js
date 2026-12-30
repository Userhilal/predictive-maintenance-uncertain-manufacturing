/* Start-up: navigation frame, account, service availability and the overview page. */
import {badge, bindForm, byId, el, empty, FAILURES, guarded, link, moment, navigate, onShow, post, request, say, state, whole} from "./core.js";
import {startDiagnosis} from "./diagnosis.js";
import {startFleet} from "./fleet.js";
import {refreshPending} from "./decisions.js";
import {startAssistant} from "./assistant.js";
import {startAgent} from "./agent.js";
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
    el("span", moment(row.created), "record-time")], industrial ? "#diagnosis/" + row.id : "#fleet/" + row.vehicle));
}

onShow.overview = guarded(async () => {
  const [{monitoring}, {records}, {proposals}] = await Promise.all([
    request("/api/platform"), request("/api/records"), request("/api/decisions")]);
  state.accounts = monitoring.users;
  const fleet = state.status?.platform?.fleet.fleet?.vehicles, orders = monitoring.work_orders;
  const approved = Object.values(orders).reduce((sum, count) => sum + count, 0);
  byId("fleet-caption").textContent = fleet == null
    ? "Consultez les relevés historiques et les scores de risque."
    : whole.format(fleet) + " véhicules dans l’historique. Consultez leurs scores de risque.";
  drawBreakdown(monitoring.manufacturing_outcomes);
  byId("figures").replaceChildren(...[
    ["Propositions en attente", monitoring.proposals.PENDING || 0, "#decisions/pending"],
    ["Ordres de travail approuvés", approved, "#decisions/approved"],
    ["Interventions terminées", orders.DONE || 0, "#decisions/approved"],
  ].map(([label, value, href]) => link([el("span", label), el("strong", typeof value === "number" ? whole.format(value) : value)], href)));
  const waiting = proposals.filter(row => row.status === "PENDING"), pending = [...waiting.filter(row => row.context === "MANUFACTURING"),
    ...waiting.filter(row => row.context !== "MANUFACTURING").sort((a, b) => b.score - a.score)].slice(0, 5);
  byId("overview-pending").replaceChildren(pending.length ? el("ul", pending.map(row => el("li", [
    link(row.context === "MANUFACTURING" ? row.equipment : "Véhicule " + row.vehicle, "#decisions/pending"), el("span", "Proposée le " + moment(row.created))])), "rows")
    : empty("Aucune proposition en attente."));
  byId("overview-recent").replaceChildren(records.length
    ? el("ul", records.slice(0, 5).map(renderRecord), "recent-rows")
    : empty("Aucune analyse enregistrée pour l’instant.", link("Commencer un diagnostic", "#diagnosis")));
  byId("overview-message").textContent = "";
  refreshPending(monitoring.proposals.PENDING || 0);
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
