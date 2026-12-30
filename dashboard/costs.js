/* Cost comparison of interventions from the user's own values. Nothing is prefilled. */
import {rangeBars} from "./chart.js";
import {bindForm, byId, el, facts, number, post, range, table} from "./core.js";
import {attach} from "./agent.js";

const ACTIONS = {inspection: "Inspection", monitoring: "Surveillance", repair: "Réparation", replacement: "Remplacement", expert_escalation: "Avis d'un expert"};
const WORDS = {
  production_units_per_hour: "unités par heure", failure_downtime_hours: "arrêt en cas de panne",
  downtime_cost_per_hour: "coût d'une heure d'arrêt", failure_direct_cost: "coût direct de la panne", failure_indirect_cost: "coûts indirects de la panne",
  inspection_slots: "créneaux d'inspection", repair_hours: "durée de réparation", replacement_hours: "durée de remplacement",
  duration_hours: "durée", direct_cost: "coût direct", residual_probability: "probabilité résiduelle",
  additional_failure_consequence: "conséquence de la panne", USER_SCENARIO: "hypothèses de scénario",
  OWNER_OPERATING_INPUT: "valeurs réelles de l'exploitant", INSPECTION_CAPACITY_UNCONFIRMED: "créneau d'inspection non confirmé",
  NO_INSPECTION_CAPACITY: "aucun créneau d'inspection", DOWNTIME_LIMIT_UNCONFIRMED: "durée d'arrêt non confirmée",
  DOWNTIME_LIMIT_AT_RISK: "arrêt maximal dépassé ou incertain", RULE_OR_CALIBRATED_EVIDENCE_MISSING: "règle ou probabilité calibrée absente",
  AT_OR_ABOVE_RULE_THRESHOLD: "au-dessus du seuil de la règle", BELOW_RULE_THRESHOLD: "sous le seuil de la règle",
  UNCERTAINTY_CROSSES_RULE_THRESHOLD: "l'incertitude recoupe le seuil",
};
const COLUMNS = {direct_cost: "coût direct", duration_hours: "durée en heures", residual_probability: "probabilité résiduelle"};
byId("impact-action-inputs").append(...Object.entries(ACTIONS).map(([action, title]) => el("tr", [
  Object.assign(el("th", title), {scope: "row"}), ...Object.entries(COLUMNS).map(([field, description]) => {
    const input = Object.assign(el("input"), {name: action + "_" + field, type: "number", min: "0", step: "any"});
    if (field === "residual_probability") input.max = "1";
    input.setAttribute("aria-label", title + ", " + description);
    return el("td", input);
  })])));

let latest = null, sent = null;
const numeric = (form, key) => form.get(key) === "" ? undefined : Number(form.get(key));
const words = (item) => WORDS[item] || item.toLowerCase().replaceAll("_", " ");

bindForm("impact", async (form) => {
  latest = null;
  byId("impact-export").disabled = byId("impact-agent").disabled = true;
  byId("impact-drawing").replaceChildren();
  byId("impact-result").hidden = byId("impact-comparison").hidden = true;
  const inputs = Object.fromEntries(["production_units_per_hour", "failure_downtime_hours", "downtime_cost_per_hour", "failure_direct_cost",
    "failure_indirect_cost", "inspection_slots"].map(key => [key, numeric(form, key)]));
  const low = numeric(form, "failure_low"), high = numeric(form, "failure_high");
  if (low !== undefined || high !== undefined) {
    if ([low, high, inputs.failure_downtime_hours].includes(undefined)) throw new Error("Renseignez l'arrêt attendu et ses deux bornes.");
    inputs.failure_downtime_hours = {low, base: inputs.failure_downtime_hours, high};
  }
  const actions = {};
  for (const action of Object.keys(ACTIONS)) {
    const values = Object.fromEntries(Object.keys(COLUMNS).map(key => [key, numeric(form, action + "_" + key)]));
    if (Object.values(values).some(value => value !== undefined)) actions[action] = values;
  }
  const policy = {}, maximum = numeric(form, "max_downtime_hours"), cutoff = numeric(form, "priority_probability_cutoff");
  if (form.get("basis")) policy.basis = form.get("basis");
  if (form.get("policy_reference")) policy.reference = form.get("policy_reference");
  if (form.get("priority_order")) policy.criticality_order = form.get("priority_order").split(",");
  if (maximum !== undefined) policy.max_downtime_hours = maximum;
  if (cutoff !== undefined) policy.priority_probability_cutoff = cutoff;
  const evidence = form.has("probability_attested") ? {
    kind: "OWNER_ATTESTED_CALIBRATED", equipment_id: form.get("equipment_id").trim(), reference: form.get("probability_reference"),
    horizon: form.get("probability_horizon"), baseline_probability: numeric(form, "baseline_probability")} : {};
  const values = {
    equipment_id: form.get("equipment_id"), context: form.get("context"), provenance: form.get("provenance"), currency: form.get("currency"),
    criticality: form.get("criticality") || null, inputs, actions, policy, probability_evidence: evidence};
  const assessment = await post("/api/decision/impact", values);
  latest = assessment;
  sent = values;
  byId("impact-export").disabled = byId("impact-agent").disabled = false;
  const {failure_impact: impact, currency} = assessment;
  facts(byId("impact-result"), [
    ["Équipement et source", assessment.equipment_id + ", " + assessment.provenance],
    ["Nature des valeurs", words(assessment.context)],
    ["Unités de production perdues", range(impact.lost_production_units)],
    ["Coût de l'arrêt", range(impact.downtime_cost, currency)],
    ["Conséquence de la panne", range(impact.additional_failure_consequence, currency)],
    ["Valeurs manquantes", assessment.missing_inputs.map(words).join(", ") || "Aucune"],
    ["Priorité par criticité", assessment.priority_band ?? "Aucune règle applicable"],
    ["Priorité par risque", words(assessment.risk_priority)],
    ["Ordre de comparaison", assessment.ranking.map(action => ACTIONS[action]).join(", puis ") || "Valeurs comparables insuffisantes"],
    ["Sensibilité aux bornes", assessment.ranking_stable_over_ranges === null ? "Indisponible" :
      assessment.ranking_stable_over_ranges ? "L'ordre tient sur toutes les bornes" : "Les intervalles se chevauchent"],
    ["Calcul", Object.values(assessment.formulas).join(" ; ")],
    ["Approbation", "Une confirmation technique et une approbation humaine sont requises."],
  ]);
  const amount = value => number(value) + " " + currency;
  byId("impact-drawing").replaceChildren(...[rangeBars([["Coût de l'arrêt", impact.downtime_cost], ["Conséquence de la panne", impact.additional_failure_consequence, true]], amount),
    rangeBars(assessment.alternatives.map(item => [ACTIONS[item.action] + ", coût planifié", item.planned_cost]), amount)].filter(Boolean));
  byId("impact-comparison").replaceChildren(table("Interventions selon vos valeurs", ["Action", "Coût planifié", "Total attendu", "Contraintes et valeurs manquantes"],
    assessment.alternatives.map(item => [ACTIONS[item.action], range(item.planned_cost, currency), range(item.expected_total, currency),
      item.constraints.concat(item.missing).map(words).join(", ") || "Aucune"])));
  byId("impact-comparison").hidden = !assessment.alternatives.length;
  return assessment.status === "COMPARISON_READY" ? "Comparaison prête à relire. Ce n'est pas une recommandation." : "Résultat partiel. Vérifiez les valeurs manquantes.";
});

byId("impact-agent").addEventListener("click", () => attach({label: "comparaison de coûts pour " + sent.equipment_id, fields: {costs: sent}},
  "Faut-il réparer ou remplacer, d'après mes coûts ?"));

/* Real operating values stay out of the exported file. */
byId("impact-export").addEventListener("click", () => {
  if (!latest) return;
  const {equipment_id, provenance, policy, probability_evidence, ...summary} = latest;
  if (summary.context === "OWNER_OPERATING_INPUT") {
    delete summary.inputs;
    delete summary.failure_impact;
    summary.alternatives = summary.alternatives.map(({action, constraints, missing}) => ({action, constraints, missing}));
  }
  const safe = {...summary, policy: {basis: policy.basis},
    probability_evidence: {kind: probability_evidence.kind, horizon_specified: Boolean(probability_evidence.horizon)}};
  const url = URL.createObjectURL(new Blob([JSON.stringify(safe, null, 2)], {type: "application/json"}));
  Object.assign(el("a"), {href: url, download: "comparaison-maintenance.json"}).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
