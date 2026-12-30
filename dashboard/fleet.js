/* Fleet replay: vehicle list, recorded risk and sensor history, analysis of one readout. */
import {bindForm, bullets, busy, button, byId, createReport, current, el, empty, factList, facts, guarded, link, moment, number, onShow, post,
  rate, recorded, request, say, table, tag, whole} from "./core.js";
import {attach} from "./agent.js";
import {openCase} from "./journey.js";
import {dial, histogram, lineChart, pairBars, SERIES, signedBars} from "./chart.js";
import {countTo} from "./motion.js";

let listed = [], total = 0, spread = null, threshold = 0, vehicle = null, riskPlot = null, evaluation = null, available = false;

/* Vehicle list */
function drawList() {
  byId("vehicle-list").replaceChildren(...listed.map((row) => {
    const over = row.last_score >= threshold, item = el("li", button([
      el("span", "Véhicule " + row.vehicle), el("span", number(row.last_score, 3), over ? "over" : ""),
      el("small", row.readouts + " relevés, dernier pas " + number(row.last_step, 1) + (over ? ", seuil atteint" : "")),
      el("i", undefined, over ? "level over" : "level")], () => { location.hash = "#fleet/" + row.vehicle; }));
    item.querySelector(".level").style.setProperty("--share", row.last_score);
    if (row.vehicle === vehicle?.vehicle) item.firstChild.setAttribute("aria-current", "true");
    return item;
  }));
  byId("fleet-total").textContent = total ? listed.length + " véhicules sur " + whole.format(total) : "Aucun numéro ne commence ainsi.";
  if (spread) histogram(byId("fleet-spread"), {counts: spread, cut: threshold, chosen: vehicle?.risk_scores.at(-1), label: "Derniers scores du parc" + (vehicle ? ", véhicule " + vehicle.vehicle + " repéré" : "")});
  byId("fleet-more").hidden = listed.length >= total;
  const position = listed.findIndex(row => row.vehicle === vehicle?.vehicle);
  byId("vehicle-previous").disabled = position < 1;
  byId("vehicle-next").disabled = position < 0 || position === listed.length - 1;
}
async function loadList(more = false) {
  const query = byId("fleet-query").value.trim(), sort = byId("fleet-sort").value;
  const data = await request("/api/fleet/vehicles?" + new URLSearchParams({q: query, sort, offset: more ? listed.length : 0}));
  if (query !== byId("fleet-query").value.trim() || sort !== byId("fleet-sort").value) return;
  ({total, threshold, spread} = data);
  listed = more ? [...listed, ...data.vehicles] : data.vehicles;
  drawList();
}
byId("fleet-query").addEventListener("input", guarded(() => loadList(), "fleet-message"));
byId("fleet-sort").addEventListener("change", guarded(() => loadList(), "fleet-message"));
byId("fleet-more").addEventListener("click", guarded(() => loadList(true), "fleet-message"));
const move = (by) => () => {
  const position = listed.findIndex(row => row.vehicle === vehicle.vehicle);
  location.hash = "#fleet/" + listed[position + by].vehicle;
};
byId("vehicle-previous").addEventListener("click", move(-1));
byId("vehicle-next").addEventListener("click", move(1));

/* Selected vehicle */
function selectStep(index) {
  if (!vehicle || index < 0 || index >= vehicle.steps.length) return;
  byId("fleet-step").selectedIndex = index;
  const score = vehicle.risk_scores[index], step = number(vehicle.steps[index], 1);
  const summary = byId("reading-summary");
  if (score == null || vehicle.threshold == null) {
    summary.textContent = "Pas " + step + " · Comparaison au seuil indisponible.";
  } else {
    const over = score >= vehicle.threshold;
    summary.replaceChildren(el("strong", "Pas " + step), el("span", "Score " + number(score, 4)),
      tag(over ? "Seuil de revue atteint" : "Sous le seuil de revue", over ? "warn" : ""));
  }
  riskPlot?.place(vehicle.steps[index]);
  showDial(score, step);
}
/* The dial shows the readout chosen on the curve. */
function showDial(score, step) {
  const words = byId("dial-words"), {threshold: cut} = vehicle;
  if (score == null || cut == null) {
    byId("vehicle-dial").replaceChildren();
    words.textContent = "Score indisponible pour ce relevé.";
    return;
  }
  const over = score >= cut;
  dial(byId("vehicle-dial"), {score, threshold: cut, label: "Score " + number(score, 3) + ", seuil de revue " + number(cut, 3)});
  words.className = over ? "dial-words over" : "dial-words";
  words.replaceChildren(countTo(el("strong"), score, value => number(value, 3), words), el("span", "Score au pas " + step), el("small", (over ? "Seuil de revue atteint : " : "Sous le seuil de revue : ") + number(cut, 3)));
}
function drawSensor() {
  lineChart(byId("sensor-chart"), {x: vehicle.steps, label: "Capteur " + vehicle.sensor + " selon le pas",
    series: [{name: vehicle.sensor, color: SERIES[0], values: vehicle.values}], format: value => number(value, 2)});
}
/* Every saved analysis of the vehicle, so that two readouts can be compared and one opened again. */
function drawSaved(rows) {
  byId("saved-evaluations").hidden = !rows.length;
  byId("saved-view").replaceChildren(table("De la plus récente à la plus ancienne", ["Analyse", "Pas", "Score", "Résultat", "Date"], rows.map(row => [
    link("Nº\u00a0" + row.id, "#fleet/" + vehicle.vehicle + "/" + row.id), number(row.step, 1), number(row.score, 4), say(row.level), moment(row.created)])));
}
function drawEvents(rows) {
  byId("history-view").replaceChildren(rows.length ? el("div", table("Du plus ancien au plus récent", ["Date", "Personne", "Événement"],
    rows.map(row => [moment(row.created), row.actor, say(row.action)])), "table-wrap") : empty("Aucune action enregistrée pour ce véhicule."));
}
/* Another vehicle: the drawing drives in once. */
function arrive() {
  const scene = byId("fleet-scene");
  scene.classList.remove("arriving");
  void scene.offsetWidth;  // The movement starts again only after a new layout.
  scene.classList.add("arriving");
}
let wanted = null;
async function openVehicle(id, chosen = false) {
  wanted = id;
  byId("fleet-message").textContent = "Chargement du véhicule " + id + "…";
  const data = await request("/api/fleet/vehicle?" + new URLSearchParams({id, sensor: byId("fleet-sensor").value}));
  if (wanted !== id) return;
  const last = data.risk_scores.at(-1), over = last >= data.threshold;
  vehicle = data;
  evaluation = null;
  byId("evaluation").hidden = true;
  byId("fleet-message").textContent = byId("evaluate-message").textContent = "";
  byId("vehicle-title").replaceChildren("Véhicule " + data.vehicle + " ", tag(over ? "Seuil de revue atteint" : "Sous le seuil de revue", over ? "warn" : ""));
  facts(byId("vehicle-facts"), [["Rang par score", whole.format(data.rank) + (data.rank === 1 ? "er" : "e") + " sur " + whole.format(data.ranked)], ["Relevés", String(data.steps.length)], ["Période", number(data.steps[0], 1) + " à " + number(data.steps.at(-1), 1) + " pas"],
    ["Dernier score", number(last, 4)], ["Seuil de revue", number(data.threshold, 4)]]);
  byId("fleet-step").replaceChildren(...data.steps.map(step => new Option(number(step, 1), step)));
  byId("vehicle").hidden = false;
  arrive();
  riskPlot = lineChart(byId("risk-chart"), {x: data.steps, label: "Score de risque du véhicule " + id + " selon le pas",
    series: [{name: "Score de risque", color: SERIES[0], values: data.risk_scores}], cut: data.threshold, cutLabel: "Seuil de revue",
    chosen: data.steps.at(-1), onPick: selectStep});
  selectStep(data.steps.length - 1);
  drawSensor();
  facts(byId("specs"), Object.entries(data.specifications));
  drawEvents(data.events);
  drawSaved(data.evaluations);
  drawList();
  if (chosen) {  // The first vehicle of the list is only a preview: it does not replace the open case.
    const last = data.evaluations[0];
    openCase({context: "SCANIA", vehicle: id, id: last?.id ?? null, step: last?.step ?? null});
  }
}
/* The result exactly as it was saved, with the present state of its proposal. */
async function openEvaluation(id, part) {
  if (evaluation?.id !== id) {
    const saved = await request("/api/fleet/evaluation?id=" + id);
    if (saved.vehicle !== vehicle?.vehicle) throw new Error("L'analyse nº " + id + " concerne un autre véhicule.");
    showEvaluation(saved);
    const index = vehicle.steps.findIndex(step => Math.abs(step - saved.observation_step) < 1e-6);
    if (index >= 0) selectStep(index);
  }
  openCase({context: "SCANIA", vehicle: vehicle.vehicle, id, step: evaluation.observation_step});
  const target = byId(part === "report" ? "fleet-report" : "evaluation-title");
  target.focus({preventScroll: true});
  target.scrollIntoView({block: "center"});
}
const open = guarded(openVehicle, "fleet-message"), openSaved = guarded(openEvaluation, "fleet-message");
byId("fleet-step").addEventListener("change", event => selectStep(event.target.selectedIndex));
byId("fleet-sensor").addEventListener("change", guarded(async () => {
  const sensor = byId("fleet-sensor").value, data = await request("/api/fleet/vehicle?" + new URLSearchParams({id: vehicle.vehicle, sensor}));
  if (sensor !== byId("fleet-sensor").value || data.vehicle !== vehicle.vehicle) return;
  vehicle = data;
  drawSensor();
}, "fleet-message"));

/* Analysis of one readout */
function showRisk({risk, warnings, ...result}) {
  const measured = risk.policy_evaluation;
  byId("risk-view").replaceChildren(el("p", tag(say(risk.level), risk.level === "REVIEW" ? "warn" : "ok")),
    factList([["Score de risque", number(risk.score, 4) + ", seuil " + number(risk.threshold, 4)],
      ["Ce qu'il mesure", "Il classe les véhicules selon une réparation enregistrée sous " + risk.horizon + " pas. Ce n'est pas une probabilité."],
      ["Relevés utilisés", result.readouts_used + " sur " + result.readouts_available], ["Capteurs manquants", result.missing_sensor_values + " sur 105"],
      ["Règle", "Revue des 5 % de scores les plus élevés. Proposition académique, non approuvée pour l'exploitation."],
      ["Fiabilité mesurée", "Sur d'autres véhicules, " + measured.true_positives + " signalés sur " + measured.flagged_known + " ont eu une réparation. " +
        measured.true_positives + " réparations sur " + measured.recorded_repairs + " ont été signalées."]]),
    ...(warnings.length ? [el("h3", "Avertissements"), bullets(warnings)] : []));
}
function showSurvival({survival, remaining_time: left}) {
  const plot = el("div"), beyond = left.beyond_observed_follow_up, cox = survival.cox_explanation;
  byId("survival-view").replaceChildren(
    survival.extrapolated ? el("p", "Entrées inhabituelles : ces estimations sont extrapolées. Ne les utilisez pas.", "alert warning")
      : factList([["Temps médian avant une réparation enregistrée", number(left.median) + " pas"],
        ["Quantiles du modèle (10 % et 90 %)", number(left.q10) + " à " + number(left.q90) + " pas"]]),
    el("p", "Ce n'est pas un temps avant panne, et ces valeurs ne sont pas calibrées. Ces quantiles ne forment pas un intervalle de confiance : leur couverture sur un véhicule individuel n'est pas validée." +
      (beyond.length ? " Aucun suivi n'a été observé au-delà de " + number(left.observed_follow_up) + " pas." : ""), "message"),
    el("h3", "Part estimée sans réparation enregistrée"), plot,
    el("h3", "Réparation estimée avant chaque horizon"),
    pairBars(survival.horizons.map(row => [row.horizon + " pas", row.cox_ph, row.weibull_aft]), ["Cox PH", "Weibull AFT"], rate),
    el("div", table("", ["Pas à venir", "Cox PH", "Weibull AFT", "Écart"],
      survival.horizons.map(row => [String(row.horizon), rate(row.cox_ph), rate(row.weibull_aft), rate(row.spread ?? Math.abs(row.cox_ph - row.weibull_aft))])), "table-wrap"),
    el("p", "L’écart compare les deux estimations non calibrées. Il ne donne pas un intervalle de confiance.", "hint"));
  if (cox) byId("survival-view").append(el("details", [el("summary", "Pourquoi l’estimation Cox PH varie"), el("p", cox.interpretation, "hint"),
    signedBars(cox.drivers.map(row => [row.feature + (row.missing ? " (valeur manquante)" : ""), row.contribution]), value => number(value, 3)),
    el("div", table("Contributions au prédicteur Cox PH", ["Entrée", "Contribution"], [
      ...cox.drivers.map(row => [row.feature + (row.missing ? " (valeur manquante)" : ""), number(row.contribution, 4)]),
      ["Autres entrées", number(cox.other_contributions, 4)], ["Somme avant plafonnement", number(cox.log_relative_hazard, 4)]]), "table-wrap")]));
  lineChart(plot, {x: survival.curve.steps, label: "Part estimée sans réparation enregistrée selon le nombre de pas",
    series: [{name: "Cox PH", color: SERIES[0], values: survival.curve.cox_ph}, {name: "Weibull AFT", color: SERIES[1], values: survival.curve.weibull_aft}],
    format: rate, xLabel: "Pas après l'observation"});
}
function proposalText({recorded_proposal: proposal, proposal: suggested, waiting_proposal: waiting, older_than_latest: older}) {
  if (!proposal) {
    if (waiting && !older) return "La proposition nº " + waiting + " de ce véhicule attend déjà une décision. Connectez-vous pour la remplacer par cette analyse.";
    return suggested ? "Ce relevé atteint le seuil, mais un relevé plus récent a déjà été analysé. Aucune proposition n'est créée."
      : "Aucune inspection proposée : le score est sous le seuil de revue.";
  }
  return {PENDING: "Inspection du composant X proposée. La proposition nº " + proposal.id + " attend un approbateur.",
    SUPERSEDED: "La proposition nº " + proposal.id + " a été remplacée par une analyse plus récente."}[proposal.status] ||
    "Proposition nº " + proposal.id + " : " + say(proposal.status).toLowerCase() + ".";
}
function showEvaluation(result) {
  evaluation = result;
  byId("evaluation-title").textContent = "Risque au pas " + number(result.observation_step, 1);
  showRisk(result);
  showSurvival(result);
  const {recorded_proposal: proposal} = result, view = proposal?.status === "SUPERSEDED" ? "superseded" : proposal?.status.toLowerCase();
  byId("proposal-view").replaceChildren(el("p", proposalText(result)),
    ...(proposal ? [link("Ouvrir dans le Centre de décisions", "#decisions/" + view + "/" + proposal.id)] : []));
  byId("fleet-report-message").textContent = "";
  byId("evaluation").hidden = false;
}
bindForm("fleet", async (form) => {
  const id = vehicle.vehicle, result = await post("/api/fleet/evaluate", {vehicle: id, step: Number(form.get("step"))});
  if (vehicle.vehicle !== id) return "";
  showEvaluation(result);
  if (current().page === "fleet") history.replaceState(null, "", "#fleet/" + id + "/" + result.id);  // A reload keeps the result.
  openCase({context: "SCANIA", vehicle: id, id: result.id, step: result.observation_step});
  recorded();
  byId("evaluation-title").focus({preventScroll: true});
  byId("evaluation").scrollIntoView({block: "nearest"});
  const {events, evaluations} = await request("/api/fleet/vehicle?" + new URLSearchParams({id}));
  if (vehicle.vehicle === id) {
    drawEvents(events);
    drawSaved(evaluations);
  }
  return "Analyse nº " + result.id + " enregistrée.";
}, "Analyse en cours…", "evaluate-message");
byId("fleet-agent").addEventListener("click", () => attach({label: "véhicule " + evaluation.vehicle + " au pas " + number(evaluation.observation_step, 1),
  fields: {vehicle: evaluation.vehicle, step: evaluation.observation_step, evaluation: evaluation.id}}, "Quel est le risque de ce véhicule, et dans combien de temps ?"));
byId("fleet-report").addEventListener("click", async (event) => {
  await busy(event.currentTarget, () => createReport("evaluation", evaluation.id, byId("fleet-report-message")));
  const {events} = await request("/api/fleet/vehicle?" + new URLSearchParams({id: evaluation.vehicle}));
  drawEvents(events);
});

onShow.fleet = async (id, saved, part) => {
  if (!available) return;
  if (!listed.length) await guarded(() => loadList(), "fleet-message")();
  const target = Number(id) || vehicle?.vehicle || listed[0]?.vehicle;
  if (target && target !== vehicle?.vehicle) await open(target, Boolean(id));
  else if (id && !saved) await open(target, true);
  if (/^\d+$/.test(saved) && vehicle?.vehicle === target) await openSaved(Number(saved), part);
};
export function startFleet(status) {
  const {sensors} = status.platform?.fleet || {};
  available = Boolean(sensors);
  byId("fleet-workspace").hidden = !available;
  byId("fleet-unavailable").hidden = available;
  byId("fleet-sensor").replaceChildren(...(sensors || []).map(name => new Option("Capteur " + name, name)));
}
