/* Start-up: navigation frame, account, service availability and the overview page. */
import {badge, bindForm, button, byId, el, empty, FAILURES, go, guarded, icon, link, moment, navigate, number, onShow, post, request, say, state, tag, whole} from "./core.js";
import {countTo} from "./motion.js";
import "./scene.js";
import {histogram, ring} from "./chart.js";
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
  if (event.key === "Escape" && shell.classList.contains("menu-open") && !byId("account-menu").matches(":popover-open")) {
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

/* Account: the space at the foot of the side menu. Signed out, it opens the sign-in window. Signed in, it opens its own menu. */
const account = byId("account"), accountMenu = byId("account-menu");
const initials = (name) => name.split(/[^\p{L}\p{N}]+/u).filter(Boolean).slice(0, 2).map(part => part[0].toUpperCase()).join("");
function showAccount(user) {
  const changed = state.account?.username !== user?.username, role = !user ? "" : user.role === "approver" ? "Approbateur" : "Opérateur";
  state.account = user;
  accountMenu.hidePopover();
  account.classList.toggle("signed-in", Boolean(user));
  account.title = user ? user.username + ", " + role.toLowerCase() : "Se connecter";
  byId("account-action").hidden = Boolean(user);
  for (const id of ["account-name", "account-menu-name"]) byId(id).textContent = user?.username || "";
  for (const id of ["account-role", "account-menu-role"]) byId(id).textContent = role;
  for (const id of ["account-avatar", "account-menu-avatar"]) byId(id).replaceChildren(user ? initials(user.username) : icon("user"));
  // The browser itself opens and closes the menu: Escape, a click outside and the state read by a screen reader.
  if (user) account.setAttribute("popovertarget", "account-menu");
  else account.removeAttribute("popovertarget");
  if (changed) window.dispatchEvent(new Event("account-changed"));
}
/* The menu is above the side menu, or beside it when it is collapsed. */
accountMenu.addEventListener("beforetoggle", ({newState}) => {
  if (newState !== "open") return;
  const box = account.getBoundingClientRect(), beside = shell.classList.contains("collapsed") && !mobileNavigation.matches;
  byId("account-message").textContent = "";
  accountMenu.style.left = (beside ? box.right + 14 : box.left) + "px";
  accountMenu.style.bottom = innerHeight - (beside ? box.bottom : box.top - 8) + "px";
  accountMenu.style.width = beside ? "" : box.width + "px";
});
window.addEventListener("resize", () => accountMenu.hidePopover());
accountMenu.addEventListener("click", (event) => { if (event.target.closest("a")) accountMenu.hidePopover(); });
function signIn() {
  if (shell.classList.contains("menu-open")) menu(false, true);
  byId("login-message").textContent = state.accounts === 0
    ? "Aucun compte sur cet ordinateur. Créez-en un dans un terminal : .venv\\Scripts\\python -m src.store NOM --role approver" : "";
  byId("login-dialog").showModal();
}
async function signOut() {
  try {
    showAccount((await post("/api/logout", {})).user);
  } catch (error) {
    byId("account-message").textContent = error.message;
    return false;
  }
  navigate(false);
  return true;
}
window.addEventListener("signed-out", () => showAccount(null));
account.addEventListener("click", () => { if (!state.account) signIn(); });
byId("account-logout").addEventListener("click", signOut);
byId("account-switch").addEventListener("click", async () => { if (await signOut()) signIn(); });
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
/* Each count comes from the records. The ring counts industrial diagnoses only: fleet risk has another meaning. */
function drawBreakdown(outcomes) {
  const positive = outcomes.FAILURE_DETECTED || 0, negative = outcomes.NO_FAILURE_DETECTED || 0;
  const total = Object.values(outcomes).reduce((a, b) => a + b, 0);
  const items = [["Défaillance prédite", positive, "flagged"], ["Aucune défaillance prédite", negative, "normal"], ["Sans conclusion", total - positive - negative, "undecided"]];
  const words = el("div", [countTo(el("strong"), total, whole.format, byId("diagnostic-stats")), el("span", total === 1 ? "diagnostic" : "diagnostics")], "ring-words");
  byId("diagnostic-stats").replaceChildren(el("div", [ring(items.map(([, count, kind]) => [count, kind]), total), words], "ring"), el("ul", items.map(([name, count, kind]) =>
    el("li", [el("span", name), el("strong", whole.format(count))], kind)), "outcomes"));
  return [total, positive];
}
/* The figures written on the two drawings. Each one opens its list. */
const chipKeys = {};
const chips = (id, rows) => byId(id).replaceChildren(...rows.map(([value, label, href, kind]) =>
  link([countTo(el("strong"), value, whole.format, chipKeys[id + kind] ??= {}), el("span", label)], href, kind)));

/* The stages an intervention really goes through. */
function drawPipeline(proposals, orders) {
  const stages = [["À valider", proposals.PENDING || 0, "clipboard", "#decisions/pending"], ["Ouvertes", orders.OPEN || 0, "planning", "#decisions/approved"],
    ["En cours", (orders.IN_PROGRESS || 0) + (orders.ON_HOLD || 0), "gear", "#decisions/approved"], ["Terminées", orders.DONE || 0, "flag", "#decisions/approved"]];
  byId("figures").replaceChildren(...stages.map(([label, count, name, href]) =>
    link([el("span", [icon(name), countTo(el("strong"), count, whole.format, chipKeys["stage" + label] ??= {})], "phase-mark"), el("span", label)], href, count ? "phase active" : "phase")));
}

function renderRecord(row) {
  const industrial = row.context === "MANUFACTURING";
  const subject = industrial ? "Diagnostic nº " + row.id : "Véhicule " + row.vehicle;
  const result = industrial ? row.detected.map(code => FAILURES[code][0]).join(", ") || say(row.status) : say(row.level);
  const tone = ["FAILURE_DETECTED", "REVIEW"].includes(industrial ? row.status : row.level) ? "flagged"
    : ["NO_FAILURE_DETECTED", "ROUTINE"].includes(industrial ? row.status : row.level) ? "normal" : "undecided";
  return el("li", link([el("span", [icon(industrial ? "machine" : "fleet"), subject], "record-subject"), el("span", result, "record-result " + tone),
    el("span", moment(row.created), "record-time")], industrial ? "#diagnosis/" + row.id : "#fleet/" + row.vehicle + "/" + row.id));
}

/* What waits for somebody, in the order of the written rule of src/dossier.py. */
const KINDS = {LATE: ["En retard", "bad"], CONFLICT: ["Conflit", "bad"], SHORTAGE: ["Stock insuffisant", "bad"], TO_APPROVE: ["À valider", "warn"], NO_DATE: ["Sans date", "warn"],
  NO_IMPACT: ["Impact à évaluer", ""]};
const FIRST = 6;
let every = false;
function drawAttention({attention, attention_total: total}) {
  const all = byId("attention-all");
  all.hidden = attention.length <= FIRST;
  all.textContent = every ? "Réduire" : attention.length < total ? "Voir les " + attention.length + " premiers" : "Tout voir";
  all.onclick = () => { every = !every; drawAttention({attention, attention_total: total}); };
  byId("overview-attention").replaceChildren(total ? el("ul", attention.slice(0, every ? undefined : FIRST).map(row => el("li", link([el("span", row.title, "record-subject"),
    el("span", row.detail, "record-detail"), tag(...KINDS[row.kind])], "#" + row.page))), "recent-rows attention-rows")
    : empty("Rien n’attend : aucune proposition à valider, aucun retard, aucun conflit et aucun impact à évaluer."));
}
function drawFleet(fleet) {
  if (!fleet) return byId("overview-vehicles").replaceChildren(empty("Le modèle de flotte n’est pas installé."));
  const plot = el("div");
  byId("overview-vehicles").replaceChildren(plot, el("ul", fleet.top.map(row => el("li", [link("Véhicule " + row.vehicle, "#fleet/" + row.vehicle), el("span", "score " + number(row.score, 3))])), "rows"),
    el("p", "Score de classement au dernier relevé, pas une probabilité. Historique anonymisé, sans véhicule connecté.", "hint"));
  histogram(plot, {counts: fleet.spread, cut: fleet.threshold, label: whole.format(fleet.above) + " véhicules sur " + whole.format(fleet.vehicles) + " atteignent le seuil de revue"});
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
    : "Relisez l’historique de chaque véhicule et repérez ceux à inspecter.";
  const [total, positive] = drawBreakdown(data.outcomes);
  chips("atelier-hud", [[total, total > 1 ? "diagnostics enregistrés" : "diagnostic enregistré", "#reports", "plain"], [positive, "avec défaillance prédite", "#reports", positive ? "hot" : "plain"]]);
  chips("parc-hud", data.fleet ? [[data.fleet.vehicles, "véhicules dans l’historique", "#fleet", "plain"], [data.fleet.above, "au-dessus du seuil de revue", "#fleet", "hot"]] : []);
  drawAttention(data);
  drawFleet(data.fleet);
  drawPipeline(data.proposals, orders);
  byId("overview-planned").replaceChildren(data.planned.length ? el("ul", data.planned.slice(0, 3).map(row => el("li", [
    link([icon("planning"), row.equipment], "#decisions/approved/" + row.proposal), el("span", moment(row.start))])), "rows")
    : el("p", "Aucune intervention ouverte n’a de date.", "hint"));
  byId("overview-recent").replaceChildren(data.recent.length
    ? el("ul", data.recent.map(renderRecord), "recent-rows")
    : empty("Aucun résultat à afficher. Lancez une analyse pour consulter les résultats.", go("Lancer un diagnostic", "#diagnosis/new", "gear", "button secondary")));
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
  byId("connection").hidden = ready === list.length;  // Shown only when something is missing.
  for (const [id, up] of [["overview-diagnosis", list[0][1]], ["overview-fleet", list[2][1]]]) {
    badge(id, up ? "Disponible" : "Non installé", up ? "ok" : "warn");
    byId(id).hidden = up;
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
