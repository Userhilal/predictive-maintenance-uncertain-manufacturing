/* Human decisions on proposals, then the work order and the schedule of each approved one. */
import {bullets, button, byId, createReport, el, empty, factList, FAILURES, guarded, link, moment, number, onShow, post, range, recorded, request, say, state, table, tag, whole} from "./core.js";
import {signalsOf} from "./journey.js";
import {forgetResources, planFacts, planForm} from "./planning.js";
import {showResources} from "./resources.js";

const VIEWS = {pending: "PENDING", approved: "APPROVED", rejected: "REJECTED", superseded: "SUPERSEDED"};
const NOTHING = {pending: "Aucune proposition en attente. Une proposition vient d'un diagnostic dont vous avez évalué l'impact, ou d'un véhicule qui atteint le seuil de revue.",
  approved: "Aucune proposition approuvée.", rejected: "Aucune proposition refusée.", superseded: "Aucune proposition remplacée par une analyse plus récente."};
const MOVES = {IN_PROGRESS: "Commencer l'intervention", ON_HOLD: "Mettre en pause", DONE: "Terminer l'intervention", CANCELLED: "Annuler l'ordre"};
const ORDER = ["URGENT", "HIGH", "MEDIUM", "LOW"];
let proposals = [], view = "pending", wanted = null;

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
    recorded();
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
  reason.addEventListener("input", () => {
    error.textContent = "";
    reason.removeAttribute("aria-invalid");
  });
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

/* A conflict is shown to the planner. The software never moves an intervention by itself. */
const subject = (key) => key.replace(/^work_order:/, "ordre de travail nº ").replace(/^proposal:/, "proposition nº ");
const clash = (row) => row.conflicts.map(item => "Même créneau que : " + subject(item.with) + " (" + item.resources.join(", ") + ").");

function schedule(card, row) {
  if (!state.account || !row.next_statuses.length) return null;
  const plan = planForm("order-" + row.work_order_id, row.work_order_plan || {}), error = el("div", undefined, "field-error");
  /* The form stays open when the server refuses, so that nothing has to be typed again. */
  const save = async (accept) => {
    const values = plan.read();
    error.textContent = values.priority ? "" : "Choisissez une priorité.";
    if (!values.priority) return;
    try {
      await post("/api/work-orders/plan", {work_order: row.work_order_id, version: row.work_order_version, plan: values, accept_conflicts: accept});
    } catch (problem) {
      error.replaceChildren(el("p", problem.message), ...(problem.status === "RESOURCE_CONFLICT" ? [button("Enregistrer malgré le conflit", () => save(true), "secondary")] : []));
      return;
    }
    recorded();
    await guarded(load, "decide-message")();
    byId("decide-message").textContent = "Planning de l'ordre de travail nº " + row.work_order_id + " enregistré.";
    byId("decide-message").scrollIntoView({block: "center"});
  };
  return el("details", [el("summary", row.work_order_plan?.start ? "Modifier le planning" : "Planifier"), plan.node, error,
    el("div", button("Enregistrer le planning", () => save(false)), "actions")]);
}

function orderBlock(card, row) {
  const block = el("div", el("div", [el("strong", "Ordre de travail nº " + row.work_order_id),
    tag(say(row.work_order_status), row.work_order_status === "DONE" ? "ok" : "")], "panel-head"), "order");
  if (row.work_order_plan) block.append(factList(planFacts(row.work_order_plan)));
  if (row.closing) block.append(factList([[row.work_order_status === "DONE" ? "Compte rendu" : "Motif de l'annulation", row.closing.note],
    ["Fin", moment(row.closing.at) + ", par " + row.closing.by], ...(row.closing.used.length ? [["Pièces utilisées", row.closing.used.join(", ")]] : [])]));
  if (!row.next_statuses.length) return block;
  const moves = el("div", undefined, "actions");
  moves.append(...row.next_statuses.map(status => button(status === "IN_PROGRESS" && row.work_order_status === "ON_HOLD" ? "Reprendre l'intervention" : MOVES[status], () => {
    if (["DONE", "CANCELLED"].includes(status)) {
      const form = closingForm(card, row, status);
      moves.replaceWith(form.node);
      form.focus();
    } else {
      act(card, "/api/work-orders/advance", {work_order: row.work_order_id, status, version: row.work_order_version},
        () => "Ordre de travail nº " + row.work_order_id + " : " + say(status).toLowerCase() + ".");
    }
  }, ["CANCELLED", "ON_HOLD"].includes(status) ? "secondary" : "")));
  block.append(state.account ? moves : el("p", "Connectez-vous pour faire avancer cet ordre.", "hint"));
  const plan = schedule(card, row);
  if (plan) block.append(plan);
  return block;
}

/* The end of an intervention is written by a person: what was done, or why it was cancelled. */
function closingForm(card, row, status) {
  const done = status === "DONE", id = "closing-" + row.work_order_id, note = el("textarea"), error = el("p", "", "field-error");
  const label = el("label", done ? "Compte rendu : ce qui a été constaté et fait" : "Motif de l'annulation");
  const boxes = done ? row.planned_parts.map(name => Object.assign(el("input"), {type: "checkbox", checked: true, value: name})) : [];
  Object.assign(note, {id, rows: 3, maxLength: 500});
  label.htmlFor = id;
  note.addEventListener("input", () => { error.textContent = ""; note.removeAttribute("aria-invalid"); });
  const send = () => {
    if (!note.value.trim()) {
      error.textContent = done ? "Écrivez le compte rendu avant de terminer." : "Écrivez le motif avant d'annuler.";
      note.setAttribute("aria-invalid", "true");
      note.focus();
      return;
    }
    const used = boxes.filter(box => box.checked).map(box => box.value);
    act(card, "/api/work-orders/advance", {work_order: row.work_order_id, status, version: row.work_order_version, note: note.value.trim(), ...(done ? {used} : {})}, () => {
      forgetResources();
      return "Ordre de travail nº " + row.work_order_id + " : " + say(status).toLowerCase() + "." + (used.length ? " Sorties du stock : " + used.join(", ") + "." : "");
    });
  };
  return {focus: () => note.focus(), node: el("div", [label, note, error,
    ...(boxes.length ? [el("fieldset", [el("legend", "Pièces utilisées, à retirer du stock"), ...boxes.map(box => el("label", [box, " " + box.value], "check"))])] : []),
    el("div", [button(done ? "Enregistrer la fin de l'intervention" : "Confirmer l'annulation", send), button("Retour", () => load(), "secondary")], "actions")], "closing")};
}

const industrial = (row) => row.context === "MANUFACTURING";
const heading = (row) => industrial(row) ? state.rules.actions[row.action] + " : " + row.equipment : say(row.action) + " du véhicule " + row.vehicle;
const level = (value) => value ? [...new Set([value.low, value.high])].map(code => state.rules.impact_levels[code]).join(" à ") : "inconnu";

/* What stays unknown at the moment of the decision. A person must see it before the approval, not after. */
function doubts(row) {
  const signals = row.signals || [];
  return [signals.some(item => item.status === "UNCERTAIN") ? "Les versions du modèle ne sont pas d'accord entre elles." : null,
    signals.some(item => item.reliability === "LOW") ? "Le modèle est fragile pour cette panne." : null,
    row.evidence_state === "POTENTIAL_CONTRADICTION" ? "La photo et les mesures semblent se contredire." : row.evidence_state === "TABULAR_WITH_INCONCLUSIVE_VISUAL" ? "La photo ne permet pas de conclure." : null,
    row.estimate?.missing ? row.estimate.missing + (row.estimate.missing > 1 ? " valeurs d'exploitation manquent" : " valeur d'exploitation manque") + " à l'évaluation de l'impact." : null,
    row.extrapolated ? "Les estimations de survie sont extrapolées." : null, "Un score n'est pas une probabilité."].filter(Boolean);
}
const cost = (row) => row.estimate?.restricted ? "Connectez-vous pour le consulter" : row.estimate?.cost ? range(row.estimate.cost, row.estimate.currency) + ", selon les valeurs saisies" : "Non calculé, il manque des valeurs";
const twins = (row) => row.next_statuses.length || row.status === "PENDING" ? proposals.filter(other => other.id !== row.id && other.context === row.context &&
  other.equipment.toLowerCase() === row.equipment.toLowerCase() && (other.status === "PENDING" || other.next_statuses.length)) : [];

/* The two activities keep their own evidence and their own order. */
function evidence(row, rank, waiting) {
  if (!industrial(row)) return [["Référence", "Proposition nº " + row.id + ", relevé au pas " + number(row.step, 1)], ["Créée le", moment(row.created)], ["Motif", row.reason],
    ["Preuve", "Score de risque " + number(row.score, 4) + " pour un seuil de " + number(row.threshold, 4) + ". Ce n'est pas une probabilité."],
    ...(row.status === "PENDING" ? [["Priorité", rank + " sur " + waiting + ", par score décroissant"]] : [])];
  return [["Référence", "Proposition nº " + row.id + ", diagnostic nº " + row.prediction_id], ["Proposée par", row.submitted_by + ", le " + moment(row.created)],
    ["Motif", row.reason], ["Pannes prédites", signalsOf(row).join(" ; ") || (row.detected || []).map(code => FAILURES[code][0]).join(", ") || "Aucune"],
    ["Coût estimé de la panne", cost(row)],
    ["Orientation", row.route + ", impact " + level(row.impact) + (row.plan.outside_route ? ". Cette intervention sort de l'orientation proposée." : "")],
    ...(row.work_order_id ? [] : planFacts(row.plan))];
}

function proposalCard(row, rank, waiting) {
  const card = el("article", undefined, "panel proposal"), pending = row.status === "PENDING", message = el("p", "", "message");
  card.dataset.status = row.status;
  card.id = "proposal-" + row.id;
  card.tabIndex = -1;
  card.append(el("div", [el("h2", heading(row)), tag(say(row.status), row.status === "APPROVED" ? "ok" : pending ? "warn" : "")], "panel-head"),
    factList([...evidence(row, rank, waiting),
      ...(row.decision ? [["Décision", say(row.decision) + " par " + row.decided_by + " le " + moment(row.decided)], ["Motif de la décision", row.decision_reason]] : [])]));
  card.append(el("details", [el("summary", "Ce qui reste incertain"), bullets(doubts(row))]));
  if (twins(row).length) card.append(el("div", el("div", [el("strong", "Autre demande ouverte sur cet équipement"), el("p", twins(row).flatMap((other, i) => [i ? ", " : "",
    link("proposition nº " + other.id, "#decisions/" + other.status.toLowerCase() + "/" + other.id)]))]), "alert warning"));
  if (row.shortages.length) card.append(el("div", el("div", [el("strong", "Stock insuffisant"), el("p", "Plus de demandes que de pièces déclarées : " + row.shortages.join(", ") + ".")]), "alert warning"));
  if (row.conflicts.length) card.append(el("div", el("div", [el("strong", "Conflit de planning"), bullets(clash(row))]), "alert warning"));
  if (row.work_order_id) card.append(orderBlock(card, row));
  if (pending && industrial(row) && row.submitted_by === state.account?.username) card.append(el("p", "Une autre personne doit valider votre proposition.", "message"));
  else if (pending && state.account?.role === "approver") card.append(decisionForm(card, row));
  else if (pending) card.append(el("p", state.account ? "Votre compte d'opérateur ne permet pas de décider." : "Connectez-vous comme approbateur pour décider.", "message"));
  card.append(el("div", [industrial(row) ? link("Voir le diagnostic", "#diagnosis/" + row.prediction_id, "button-link") : link("Voir le véhicule", "#fleet/" + row.vehicle + "/" + row.prediction_id, "button-link"),
    button("Créer le rapport", async (event) => {
      event.target.disabled = true;
      await createReport(industrial(row) ? "diagnosis" : "evaluation", row.prediction_id, message);
      event.target.disabled = false;
    }, "secondary")], "actions foot-actions"), message);
  return card;
}

function drawPlanning() {
  const active = proposals.filter(row => row.status === "PENDING" || row.next_statuses.length)
    .map(row => ({...row, current: row.work_order_plan || row.plan})).sort((a, b) => (a.current?.start || "9").localeCompare(b.current?.start || "9"));
  const flagged = active.filter(row => row.shortages.length || row.conflicts.length);
  const counters = [["Dossiers actifs", active.length],
    ["Sans date", active.filter(row => !row.current?.start).length],
    ["Avec conflit", active.filter(row => row.conflicts.length).length],
    ["Avec stock insuffisant", active.filter(row => row.shortages.length).length]];
  const filter = byId("planning-alerts");
  byId("planning-filter").hidden = !flagged.length;
  if (!flagged.length) filter.checked = false;
  byId("planning-totals").replaceChildren(...counters.map(([label, count], i) =>
    el("div", [el("dt", label), el("dd", whole.format(count))], i >= 2 && count ? "attention" : "")));
  const visible = filter.checked ? flagged : active;
  byId("planning-view").replaceChildren(visible.length ? table("", ["Intervention", "Début", "Fin", "Priorité", "Ressources", "État"], visible.map(({current, ...row}) => {
    const end = current?.start ? new Date(new Date(current.start).getTime() + current.hours * 36e5) : null;
    return [link(heading(row), "#decisions/" + row.status.toLowerCase() + "/" + row.id), current?.start ? moment(current.start) : "Non planifiée", end ? moment(end) : "—",
      current ? state.rules.labels.priorities[current.priority] : "—", current ? [...current.resources, current.assignee].filter(Boolean).join(", ") || "—" : "—",
      [tag(row.work_order_id ? say(row.work_order_status) : "À valider", row.work_order_id ? "" : "warn"), " ", row.conflicts.length ? tag("Conflit", "bad") : null, " ", row.shortages.length ? tag("Stock insuffisant", "bad") : null,
        ...clash(row).map(text => el("p", text, "hint"))]];
  })) : empty("Aucune intervention en cours. Le planning se remplit quand une intervention est proposée."));
}

byId("planning-alerts").addEventListener("change", drawPlanning);

function draw() {
  if (view === "planning") drawPlanning();
  if (!VIEWS[view]) return;
  const rows = proposals.filter(row => row.status === VIEWS[view]), fleet = rows.filter(row => !industrial(row)), machines = rows.filter(industrial);
  if (view === "pending") {
    fleet.sort((a, b) => b.score - a.score);
    machines.sort((a, b) => ORDER.indexOf(a.plan.priority) - ORDER.indexOf(b.plan.priority) || a.id - b.id);
  }
  if (view === "approved") {  // What is left to do comes before what is finished.
    for (const list of [machines, fleet]) list.sort((a, b) => Number(!a.next_statuses.length) - Number(!b.next_statuses.length));
  }
  const group = (title, list) => list.length ? [...(machines.length && fleet.length ? [el("h2", title + " (" + list.length + ")")] : []),
    ...list.map((row, index) => proposalCard(row, index + 1, list.length))] : [];
  byId("proposal-list").replaceChildren(...(rows.length ? [...group("Équipements industriels", machines), ...group("Flotte", fleet)]
    : [empty(NOTHING[view], view === "pending" ? link("Commencer un diagnostic", "#diagnosis/new") : null)]));
}

/* An address such as #decisions/pending/5 shows one proposal, wherever its status has moved it since. */
function reveal() {
  const row = proposals.find(item => item.id === wanted);
  if (!row) {
    if (wanted) byId("decide-message").textContent = "La proposition nº " + wanted + " n'est pas dans cette liste.";
    return;
  }
  if (row.status !== VIEWS[view]) {
    location.replace("#decisions/" + row.status.toLowerCase() + "/" + row.id);
    return;
  }
  const card = byId("proposal-" + wanted);
  card.classList.add("wanted");
  card.focus({preventScroll: true});
  card.scrollIntoView({block: "start"});
}

async function load() {
  const [list, {user}, {monitoring}] = await Promise.all([request("/api/decisions"), request("/api/session"), request("/api/platform")]);
  proposals = list.proposals;
  forgetResources();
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
onShow.decisions = guarded(async (chosen, proposal) => {
  // Direct links can open before the role and planning labels have arrived.
  // start() revisits this route once the startup requests have all completed.
  if (!state.rules) return;
  view = chosen;
  wanted = /^\d+$/.test(proposal) ? Number(proposal) : null;
  byId("decisions-refresh").hidden = ["costs", "resources"].includes(view);
  byId("decide-message").textContent = "";
  await load();
  if (VIEWS[view] && wanted) reveal();
  if (view === "resources") await showResources();
}, "decide-message");
