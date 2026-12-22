/* Human decisions on inspection proposals, then the work order of each approved one. */
import {button, byId, createReport, el, empty, factList, guarded, link, moment, number, onShow, post, request, say, state, tag, whole} from "./core.js";

const VIEWS = {pending: "PENDING", approved: "APPROVED", rejected: "REJECTED", superseded: "SUPERSEDED"};
const NOTHING = {pending: "Aucune proposition en attente. Une proposition apparaît quand un véhicule analysé atteint le seuil de revue.",
  approved: "Aucune proposition approuvée.", rejected: "Aucune proposition refusée.", superseded: "Aucune proposition remplacée par une analyse plus récente."};
const MOVES = {IN_PROGRESS: "Commencer l'intervention", DONE: "Marquer comme terminée", CANCELLED: "Annuler l'ordre"};
let proposals = [], view = "pending";

export function refreshPending(count) {
  byId("nav-pending").hidden = !count;
  byId("nav-pending").textContent = count;
}

/* The list is always read again after an action, so it shows what the server stored. */
async function act(card, path, payload, done) {
  for (const item of card.querySelectorAll("button")) item.disabled = true;
  let text;
  try {
    text = done(await post(path, payload));
  } catch (error) {
    text = error.message;
  }
  await guarded(load, "decide-message")();
  byId("decide-message").textContent = text;
  byId("decide-message").scrollIntoView({block: "center"});
}

function decisionForm(card, row) {
  const reason = el("textarea"), error = el("p", "", "field-error"), label = el("label", "Motif de la décision (obligatoire)");
  reason.id = "reason-" + row.id;
  reason.rows = 2;
  reason.maxLength = 500;
  label.htmlFor = reason.id;
  const decide = (decision) => () => {
    if (!reason.value.trim()) {
      error.textContent = "Écrivez le motif avant de décider.";
      reason.setAttribute("aria-invalid", "true");
      reason.focus();
      return;
    }
    act(card, "/api/decisions/decide", {proposal: row.id, version: row.version, decision, reason: reason.value.trim()},
      result => "Proposition nº " + row.id + " " + say(decision).toLowerCase() + "." +
        (result.work_order_id ? " L'ordre de travail nº " + result.work_order_id + " est ouvert." : ""));
  };
  return el("div", [label, reason, error, el("div", [button("Approuver et ouvrir un ordre de travail", decide("APPROVED")),
    button("Refuser", decide("REJECTED"), "secondary")], "actions tight")], "decide");
}

function orderBlock(card, row) {
  const block = el("div", el("div", [el("strong", "Ordre de travail nº " + row.work_order_id),
    tag(say(row.work_order_status), row.work_order_status === "DONE" ? "ok" : "")], "panel-head"), "order");
  if (!row.next_statuses.length) return block;
  block.append(state.account ? el("div", row.next_statuses.map(status => button(MOVES[status], () =>
    act(card, "/api/work-orders/advance", {work_order: row.work_order_id, status},
      () => "Ordre de travail nº " + row.work_order_id + " : " + say(status).toLowerCase() + "."), status === "CANCELLED" ? "secondary" : "")), "actions")
    : el("p", "Connectez-vous pour faire avancer cet ordre.", "hint"));
  return block;
}

function proposalCard(row, rank, waiting) {
  const card = el("article", undefined, "panel"), pending = row.status === "PENDING", message = el("p", "", "message");
  card.append(el("div", [el("h2", say(row.action) + " du véhicule " + row.vehicle), tag(say(row.status), row.status === "APPROVED" ? "ok" : "")], "panel-head"),
    factList([["Référence", "Proposition nº " + row.id + ", relevé au pas " + number(row.step, 1)], ["Créée le", moment(row.created)],
      ["Motif", row.reason], ["Preuve", "Score de risque " + number(row.score, 4) + " pour un seuil de " + number(row.threshold, 4) + ". Ce n'est pas une probabilité."],
      ...(pending ? [["Priorité", rank + " sur " + waiting + ", par score décroissant"]] : []),
      ...(row.decision ? [["Décision", say(row.decision) + " par " + row.decided_by + " le " + moment(row.decided)], ["Motif de la décision", row.decision_reason]] : [])]));
  if (row.work_order_id) card.append(orderBlock(card, row));
  if (pending && state.account?.role === "approver") card.append(decisionForm(card, row));
  else if (pending) card.append(el("p", state.account ? "Votre compte d'opérateur ne permet pas de décider." : "Connectez-vous comme approbateur pour décider.", "message"));
  card.append(el("div", [link("Voir le véhicule", "#fleet/" + row.vehicle, "button-link"),
    button("Créer le rapport", async (event) => {
      event.target.disabled = true;
      await createReport("evaluation", row.prediction_id, message);
      event.target.disabled = false;
    }, "secondary")], "actions foot-actions"), message);
  return card;
}

function draw() {
  if (!VIEWS[view]) return;
  const waiting = proposals.filter(row => row.status === "PENDING").sort((a, b) => b.score - a.score);
  const rows = view === "pending" ? waiting : proposals.filter(row => row.status === VIEWS[view]);
  byId("proposal-list").replaceChildren(...(rows.length ? rows.map((row, index) => proposalCard(row, index + 1, waiting.length))
    : [empty(NOTHING[view], view === "pending" ? link("Choisir un véhicule", "#fleet") : null)]));
}

async function load() {
  const [list, {user}, {monitoring}] = await Promise.all([request("/api/decisions"), request("/api/session"), request("/api/platform")]);
  proposals = list.proposals;
  if (!user && state.account) window.dispatchEvent(new Event("signed-out"));
  state.account = user;
  const all = Object.values(monitoring.proposals).reduce((sum, count) => sum + count, 0);
  byId("count-pending").textContent = monitoring.proposals.PENDING || 0;
  byId("count-approved").textContent = monitoring.proposals.APPROVED || 0;
  byId("count-rejected").textContent = monitoring.proposals.REJECTED || 0;
  byId("count-superseded").textContent = monitoring.proposals.SUPERSEDED || 0;
  refreshPending(monitoring.proposals.PENDING || 0);
  byId("decisions-note").textContent = "Lu à " + new Date().toLocaleTimeString("fr", {hour: "2-digit", minute: "2-digit"}) + "." +
    (all > proposals.length ? " Les " + proposals.length + " propositions les plus récentes sur " + whole.format(all) + " sont affichées." : "");
  draw();
}

byId("decisions-refresh").addEventListener("click", guarded(async () => {
  byId("decide-message").textContent = "";
  await load();
}, "decide-message"));
onShow.decisions = guarded(async (wanted) => {
  view = wanted;
  byId("decisions-refresh").hidden = view === "costs";
  byId("decide-message").textContent = "";
  await load();
}, "decide-message");
