/* Impact, propagation, repair or replace, and routing of one diagnosis. Every figure is typed by the user:
   nothing is prefilled, and the calculation is made by the server. */
import {bullets, button, byId, el, factList, FAILURES, go, icon, labelled, link, moment, number, post, quantity, range, say, state, table, tag, typed, working} from "./core.js";
import {rangeBars} from "./chart.js";
import {choice, planFacts, planForm} from "./planning.js";

const PLAIN = {production_units_per_hour: "Production (unités par heure)", downtime_cost_per_hour: "Coût d'une heure d'arrêt",
  indirect_cost: "Coûts indirects", budget: "Budget disponible", max_downtime_hours: "Arrêt maximal accepté (h)",
  operating_hours_per_day: "Heures de production par jour"};
const OPTIONS = {repair: "Réparer", replacement: "Remplacer"};
const AMOUNTS = {direct_cost: "Coût direct", duration_hours: "Durée de l'intervention (h)", lead_time_days: "Délai d'approvisionnement (jours)",
  expected_months: "Durée de service attendue (mois)"};
const WAITING = {yes: "Oui", no: "Non"};
const LINKS = {source: "Machine arrêtée", target: "Machine alimentée", buffer_hours: "Réserve (h)", share: "Part touchée (%)",
  downtime_cost_per_hour: "Coût d'une heure d'arrêt", production_units_per_hour: "Unités par heure"};
const EFFECTS = {TRIGGERED: "warn"};
const form = byId("assessment-form");
const flagged = ({prediction}) => prediction.detected.concat(prediction.uncertain || []);
const failuresOf = (diagnosis) => flagged(diagnosis).length ? flagged(diagnosis) : ["SCENARIO"];
const nameOf = (mode) => FAILURES[mode]?.[0] || "Panne hypothétique, non prédite";

/* Form */
function cell(name, label, value = "", list = null) {
  const node = list ? choice(list, value, "Non renseigné") : Object.assign(el("input"), {value, maxLength: 200});
  node.name = name;
  node.setAttribute("aria-label", label);
  return node;
}
const row = (heading, cells) => el("tr", [Object.assign(el("th", heading), {scope: "row"}), ...cells.map(item => el("td", item))]);

function addLink(link = {}, machine = {}) {
  const values = {source: link.source ?? byId("i-equipment").value, target: link.target ?? "", buffer_hours: typed(link.buffer_hours),
    share: typed(link.share, 100), downtime_cost_per_hour: typed(machine.downtime_cost_per_hour), production_units_per_hour: typed(machine.production_units_per_hour)};
  const line = el("tr", Object.entries(LINKS).map(([key, label]) => el("td", cell("link_" + key, label, values[key]))));
  line.append(el("td", button("Retirer", () => line.remove(), "link-button")));
  byId("assessment-links").append(line);
}
byId("assessment-add").addEventListener("click", () => addLink());

/* Draw the form again from the saved values, or empty. */
export function fillAssessment(diagnosis) {
  const saved = diagnosis.assessment?.inputs || {}, {labels} = state.rules;
  form.reset();
  const contexts = Object.entries(labels.contexts).filter(([code]) => state.account || code !== "OWNER_OPERATING_INPUT");
  byId("i-context").replaceChildren(new Option("Choisir", ""), ...contexts.map(([code, text]) => new Option(text, code)));
  byId("i-criticality").replaceChildren(new Option("Non renseignée", ""), ...Object.entries(labels.criticality).map(([code, text]) => new Option(text, code)));
  for (const key of ["equipment_id", "context", "provenance", "currency", "criticality"]) form.elements[key].value = saved[key] || "";
  for (const key of Object.keys(PLAIN)) form.elements[key].value = typed(saved[key]);
  byId("assessment-failures").replaceChildren(...failuresOf(diagnosis).map(mode => row(nameOf(mode), ["downtime_hours", "direct_cost"].map(key =>
    cell(mode + "_" + key, nameOf(mode) + ", " + (key === "direct_cost" ? "coût direct" : "durée d'arrêt en heures"), typed(saved.failures?.[mode]?.[key]))))));
  byId("assessment-links").replaceChildren();
  for (const link of saved.links || []) addLink(link, saved.machines?.[link.target]);
  const options = saved.options || {}, each = (label, build) => row(label, Object.keys(OPTIONS).map(name => build(name, options[name] || {}, OPTIONS[name] + ", " + label.toLowerCase())));
  byId("assessment-options").replaceChildren(
    ...Object.entries(AMOUNTS).map(([key, label]) => each(label, (name, value, text) => cell(name + "_" + key, text, typed(value[key])))),
    each("La machine reste arrêtée pendant le délai", (name, value, text) => cell(name + "_waiting", text, value.waiting_stops_production == null ? "" : value.waiting_stops_production ? "yes" : "no", WAITING)),
    each("Faisabilité technique", (name, value, text) => cell(name + "_feasibility", text, value.feasibility, labels.feasibility)),
    each("Preuve de la faisabilité", (name, value, text) => cell(name + "_feasibility_reference", text, value.feasibility_reference || "")),
    each("État du fournisseur", (name, value, text) => cell(name + "_supplier_status", text, value.supplier_status, labels.suppliers)),
    each("Nom du fournisseur", (name, value, text) => cell(name + "_supplier", text, value.supplier || "")));
  byId("assessment-spread").open = Boolean(saved.links?.length);
  byId("assessment-compare").open = Boolean(saved.options);
  byId("assessment-clear").hidden = !diagnosis.assessment;
}

/* A value left empty is not sent, so the server can name it as missing. */
export function readAssessment(diagnosis) {
  const data = new FormData(form), text = name => data.get(name).trim() || null, amount = (name, label, scale) => quantity(data.get(name), label, scale);
  const kept = (entries) => Object.fromEntries(entries.filter(([, value]) => value !== null && value !== undefined));
  const values = {...kept(["equipment_id", "context", "provenance", "currency", "criticality"].map(key => [key, text(key)])),
    ...kept(Object.entries(PLAIN).map(([key, label]) => [key, amount(key, label)])),
    failures: Object.fromEntries(failuresOf(diagnosis).map(mode => [mode, kept([["downtime_hours", amount(mode + "_downtime_hours", "durée d'arrêt, " + nameOf(mode))],
      ["direct_cost", amount(mode + "_direct_cost", "coût direct, " + nameOf(mode))]])]).filter(([, value]) => Object.keys(value).length))};
  const links = [], machines = {};
  for (const line of byId("assessment-links").children) {
    const read = Object.fromEntries([...line.querySelectorAll("input")].map(input => [input.name.replace("link_", ""), input.value.trim()]));
    links.push({source: read.source, target: read.target, buffer_hours: quantity(read.buffer_hours, LINKS.buffer_hours), share: quantity(read.share, LINKS.share, .01)});
    const figures = kept(["downtime_cost_per_hour", "production_units_per_hour"].map(key => [key, quantity(read[key], LINKS[key])]));
    for (const [key, value] of Object.entries(figures)) {
      if (machines[read.target]?.[key] !== undefined && JSON.stringify(machines[read.target][key]) !== JSON.stringify(value)) {
        throw new Error("La machine " + read.target + " a deux valeurs différentes : " + LINKS[key].toLowerCase() + ".");
      }
      machines[read.target] = {...machines[read.target], [key]: value};
    }
  }
  if (links.length) Object.assign(values, {links, machines});
  const options = Object.fromEntries(Object.keys(OPTIONS).map(name => [name, kept([
    ...Object.entries(AMOUNTS).map(([key, label]) => [key, amount(name + "_" + key, OPTIONS[name] + ", " + label.toLowerCase())]),
    ["waiting_stops_production", {yes: true, no: false}[data.get(name + "_waiting")]],
    ...["feasibility", "feasibility_reference", "supplier_status", "supplier"].map(key => [key, text(name + "_" + key)])])]));
  if (Object.values(options).some(option => Object.keys(option).length)) values.options = options;
  return values;
}

/* Results */
const named = (codes, words) => codes.map(code => words[code] || say(code)).join(", ");
const part = (heading, ...nodes) => el("section", [el("h3", heading), ...nodes]);
const level = (value) => !value ? "Inconnu" : value.low === value.high ? state.rules.impact_levels[value.low] : state.rules.impact_levels[value.low] + " à " + state.rules.impact_levels[value.high];

export function routingPart({routing}) {
  const {labels} = state.rules;
  const evidence = routing.evidence_assessment;
  const evidenceLabel = {INDETERMINATE: "Orientation indéterminée", LIMITED: "Éléments limités", CONSISTENT: "Critères concordants"};
  return part("Orientation de la décision", el("p", [tag(routing.label, routing.route === "HUMAN_REVIEW" ? "warn" : "ok"), " ",
    tag("Impact " + level(routing.impact_range).toLowerCase())]), bullets(routing.reasons),
  evidence ? el("p", evidenceLabel[evidence.status] + " · " + evidence.known_impact_criteria + "/" + evidence.total_impact_criteria +
    " critères d’impact renseignés. La validation reste humaine.", "hint") : null,
  el("details", [el("summary", "Pourquoi cette orientation (" + routing.criteria.length + " règles lues)"),
    el("div", table("", ["Règle", "Constat", "Niveau", "Effet"], routing.criteria.map(item => [item.label, item.text, item.kind === "IMPACT" ? level(item.level) : "—",
      tag(labels.rule_states[item.status], EFFECTS[item.status] || "")])), "table-wrap"),
    el("p", "Règles version " + routing.rules.version + ". Ce sont des propositions académiques, à valider par l'entreprise.", "hint")]));
}

export function impactPart(assessment) {
  const {impact, currency, propagation, rules} = assessment, {labels} = state.rules, money = value => range(value, currency);
  const drawn = rangeBars([["Coût de l'arrêt", impact.downtime_cost], ["Coûts directs", impact.direct_cost], ["Coûts indirects", impact.indirect_cost],
    [impact.indirect_costs_included ? "Conséquence totale" : "Conséquence, sans les coûts indirects", impact.additional_failure_consequence, true]], value => number(value) + " " + currency);
  const nodes = [...(drawn ? [drawn] : []), factList([["Équipement", assessment.equipment_id], ["Nature des valeurs", labels.contexts[assessment.context] + ". Source : " + assessment.provenance],
    ["Durée d'arrêt", range(assessment.downtime_hours, "h")], ["Production perdue", range(impact.lost_production_units, "unités")],
    ["Coût de l'arrêt", money(impact.downtime_cost)], ["Coûts directs", money(impact.direct_cost)], ["Coûts indirects", money(impact.indirect_cost)],
    [impact.indirect_costs_included ? "Conséquence totale" : "Conséquence, sans les coûts indirects", money(impact.additional_failure_consequence)],
    ...(propagation.status === "COMPUTED" ? [["Avec les autres machines", propagation.total_cost ? money(impact.total_with_propagation) : "Incomplet, il manque le coût de : " + propagation.without_cost.join(", ")]] : [])])];
  if (assessment.missing.length) nodes.push(el("p", "Valeurs manquantes : " + named(assessment.missing, labels.impact_fields) + ".", "field-error soft"));
  if (assessment.failures.length > 1) {
    nodes.push(el("div", table("Panne par panne", ["Panne", "Arrêt", "Coût direct", "Coût total"], assessment.failures.map(item =>
      [item.name, range(item.downtime_hours, "h"), money(item.direct_cost), money(item.cost)])), "table-wrap"), el("p", rules.combination, "hint"));
  }
  nodes.push(el("p", rules.condition, "hint"));
  if (propagation.status === "OUTAGE_UNKNOWN") nodes.push(el("p", "L'effet sur les autres machines ne peut pas être calculé : la durée d'arrêt manque."));
  if (propagation.machines.length) {
    nodes.push(el("div", table("Effet sur les autres machines", ["Machine", "Chemin", "Arrêt", "Production perdue", "Coût"], propagation.machines.map(item =>
      [item.machine, item.path.join(" → "), range(item.stopped_hours, "h"), range(item.lost_production_units, "unités"), money(item.cost)])), "table-wrap"),
    el("p", propagation.rule, "hint"));
  }
  return part("Impact de la panne", ...nodes);
}

export function economicsPart({economics, currency}) {
  if (!economics) return null;
  const {labels} = state.rules, units = {planned_cost: currency, downtime_hours: "h", lead_time_days: "j", expected_months: "mois"};
  const [repair, replacement] = economics.options, notes = option => [...option.blockers, ...option.warnings];
  const better = item => item.better === "EQUAL" ? "Égalité" : item.better ? labels.options[item.better] + (item.certain ? "" : ", intervalles proches") : "Inconnu";
  const line = (label, build) => [label, build(repair), build(replacement), ""];
  return part("Réparer ou remplacer", el("p", [economics.preferred ? tag(labels.options[economics.preferred], "ok") : null, " ", labels.verdicts[economics.verdict]]),
    el("div", table("", ["Critère", "Réparer", "Remplacer", "Avantage"], [...economics.criteria.map(item => [item.label.charAt(0).toUpperCase() + item.label.slice(1) + ", poids " + number(item.weight * 100) + " %",
      range(repair[item.criterion], units[item.criterion]), range(replacement[item.criterion], units[item.criterion]), better(item)]),
    line("Coût par mois de service", option => range(option.cost_per_month, currency)),
    line("Faisabilité", option => labels.feasibility[option.feasibility] + (option.feasibility_reference ? " : " + option.feasibility_reference : "")),
    line("Fournisseur", option => labels.suppliers[option.supplier_status] + (option.supplier ? " : " + option.supplier : "")),
    line("Contraintes et réserves", option => named(notes(option), labels.limits) || "Aucune"),
    line("Valeurs manquantes", option => named(option.missing, labels.option_fields) || "Aucune")]), "table-wrap"),
    el("p", economics.method + (economics.weights_source === "USER" ? " Poids fournis par l'utilisateur." : " Poids proposés par défaut dans les règles."), "hint"));
}

export function showAssessment(assessment, restricted = false) {
  const target = byId("assessment-result");
  target.hidden = !assessment && !restricted;
  if (restricted) {
    target.replaceChildren(el("p", "Connectez-vous pour consulter ou modifier les valeurs d’exploitation."));
    return;
  }
  target.replaceChildren(...(assessment ? [routingPart(assessment), impactPart(assessment), economicsPart(assessment)].filter(Boolean) : []));
}

/* Proposal. The approval itself stays in the decision center, by another person. */
export const proposalFacts = (proposal) => [["Intervention", state.rules.actions[proposal.action] + ", " + proposal.equipment], ["Motif", proposal.reason],
  ["Proposée par", proposal.submitted_by + ", le " + moment(proposal.created)], ...planFacts(proposal.work_order_plan || proposal.plan),
  ["Validation humaine", proposal.decision ? say(proposal.decision) + " par " + proposal.decided_by + " : " + proposal.decision_reason : say(proposal.status)],
  ...(proposal.work_order_id ? [["Ordre de travail", "nº " + proposal.work_order_id + ", " + say(proposal.work_order_status).toLowerCase()]] : [])];

export function showProposal(diagnosis, reload) {
  const target = byId("assessment-proposal"), {assessment, proposal} = diagnosis;
  target.hidden = !assessment;
  if (!assessment) return;
  const heading = el("h2", "Proposer une intervention"), live = proposal && ["PENDING", "APPROVED"].includes(proposal.status);
  if (live) {
    target.replaceChildren(el("div", [el("h2", "Intervention proposée"), tag(say(proposal.status), proposal.status === "APPROVED" ? "ok" : "")], "panel-head"),
      factList(proposalFacts(proposal)), el("div", go("Ouvrir le Centre de décisions", "#decisions/" + proposal.status.toLowerCase() + "/" + proposal.id, "scale"), "actions"));
    return;
  }
  const closed = proposal ? el("p", "La proposition nº " + proposal.id + " est " + say(proposal.status).toLowerCase() + ". Vous pouvez en faire une autre.") : null;
  if (!state.account) {
    target.replaceChildren(...[heading, closed, el("p", "Connectez-vous pour proposer une intervention. Une autre personne devra l'approuver.")].filter(Boolean));
    return;
  }
  const {routing} = assessment, action = el("select", new Option("Choisir", "")), reason = el("textarea"), message = el("p", "", "message");
  for (const [label, keep] of [["Selon l'orientation", true], ["Hors de l'orientation, à justifier", false]]) {
    const group = el("optgroup", Object.entries(state.rules.actions).filter(([code]) => routing.actions.includes(code) === keep).map(([code, text]) => new Option(text, code)));
    group.label = label;
    action.append(group);
  }
  Object.assign(reason, {rows: 2, maxLength: 500});
  message.setAttribute("role", "status");
  const plan = planForm("proposal", {suggested_priority: routing.suggested_priority}), send = button([icon("send"), "Soumettre à un approbateur", icon("arrow", "arrow")], async () => {
    send.disabled = true;
    working(send);
    message.textContent = "Envoi de la proposition…";
    try {
      if (!action.value || !reason.value.trim()) throw new Error("Choisissez l'intervention et écrivez son motif.");
      await post("/api/manufacturing/proposal", {diagnosis: diagnosis.id, action: action.value, reason: reason.value.trim(), plan: plan.read()});
      await reload();
    } catch (error) {
      message.textContent = error.message;
      send.disabled = false;
      working(send, false);
    }
  });
  target.replaceChildren(...[heading, closed, el("p", "Cette proposition vient de vous. Une autre personne devra l'approuver."),
    el("div", [labelled("proposal-action", "Intervention", action), labelled("proposal-reason", "Motif", reason)], "fields"), plan.node,
    el("div", send, "actions"), message].filter(Boolean));
}
