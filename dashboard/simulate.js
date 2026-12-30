/* Contribution of each reading to a score, and the "what if" simulation. Every score is computed by the model on the server. */
import {bullets, button, el, FAILURES, labelled, number, post, say, state, table, tag} from "./core.js";
import {lineChart, SERIES} from "./chart.js";

const READINGS = {air_temperature_K: ["Température de l'air", "K"], process_temperature_K: ["Température du procédé", "K"],
  rotational_speed_rpm: ["Vitesse de rotation", "tr/min"], torque_Nm: ["Couple", "Nm"], tool_wear_min: ["Usure de l'outil", "min"]};
const signed = (value) => (value >= .0005 ? "+" : value <= -.0005 ? "−" : "") + number(Math.abs(value), 3);  // No sign on a value shown as 0.

/* The bars start from the middle: to the right the reading raises the score, to the left it lowers it. */
export function contributionBars(mode) {
  if (!mode.contributions?.length) return null;
  const most = Math.max(...mode.contributions.map(item => Math.abs(item.contribution)), 1e-9);
  const rows = mode.contributions.map((item) => {
    const bar = el("i", undefined, item.contribution >= 0 ? "up" : "down"), track = el("div", bar, "push");
    bar.style.width = Math.abs(item.contribution) / most * 50 + "%";
    track.title = item.factor + " à " + item.value + ", médiane d'entraînement " + item.median + " : " + signed(item.contribution);
    track.setAttribute("role", "img");
    track.setAttribute("aria-label", track.title + " unité de score, par rapport à la référence");
    return el("div", [el("span", [item.factor, el("small", item.value + " (médiane " + item.median + ")")]), track, el("span", signed(item.contribution))]);
  });
  return el("div", [el("div", rows, "pushes"), el("p", "Départ : " + number(mode.median_score, 3) + " pour une machine aux valeurs médianes. Les contributions s'additionnent jusqu'au score, " +
    number(mode.score, 3) + ". À droite, la contribution augmente le score ; à gauche, elle le diminue. Valeurs arrondies, en unités de score, pas en pourcentage.", "hint"),
    el("p", "Valeurs de Shapley à référence médiane fixe, pour le même type de produit. Elles expliquent le modèle, pas une causalité physique. Les combinaisons intermédiaires peuvent être hors domaine : elles ne constituent pas des réglages réalisables.", "hint")]);
}

function difference(before, after) {
  if (before.score === null || before.status === "ABSTAINED" || after.status === "ABSTAINED") return "—";
  return signed(after.score - before.score);
}
const cell = (mode) => mode.score === null || mode.status === "ABSTAINED" ? "—" : number(mode.score, 3);

export function simulation(diagnosis) {
  const {record} = diagnosis, limits = state.status?.platform?.manufacturing.support, inputs = {}, output = el("div"), message = el("p", "", "message");
  message.setAttribute("role", "status");
  let curve = null, asked = 0;
  const clear = () => {
    asked++;
    message.textContent = "";
    output.replaceChildren();
  };
  const boxes = Object.entries(READINGS).map(([field, [name, unit]]) => {
    const box = Object.assign(el("input"), {type: "number", step: "any", value: record[field], required: true});
    box.min = "0";
    box.addEventListener("input", clear);
    inputs[field] = box;
    return labelled("s-" + field, name + " (" + unit + ")", box, "Mesuré : " + number(record[field], 1) +
      (limits ? ". Domaine : " + number(limits.minimum[field], 1) + " à " + number(limits.maximum[field], 1) : ""));
  });
  const vary = el("select", Object.entries(READINGS).map(([field, [name]]) => new Option(name, field)));
  const worst = [...diagnosis.prediction.modes].filter(mode => mode.score !== null).sort((a, b) => b.score / b.threshold - a.score / a.threshold)[0];
  const watched = el("select", diagnosis.prediction.modes.filter(mode => mode.score !== null).map(mode => new Option(mode.name, mode.mode)));
  vary.value = "torque_Nm";
  if (worst) watched.value = worst.mode;

  const draw = (result) => {
    const target = el("div"), mode = result.after.modes.find(item => item.mode === watched.value), {curve: line} = result;
    curve.replaceChildren(el("h4", mode.name + " selon : " + line.label.toLowerCase()), target,
      el("p", "Les autres mesures gardent leur valeur simulée. Le trait vertical marque la valeur simulée. Là où la courbe s'interrompt, la combinaison sort du domaine du modèle.", "hint"));
    lineChart(target, {x: line.x, series: [{name: "Score", color: SERIES[0], values: line.scores[mode.mode]}], label: "Score de " + mode.name.toLowerCase() + " selon " + line.label.toLowerCase(),
      cut: mode.threshold, chosen: line.value >= line.x[0] && line.value <= line.x.at(-1) ? line.value : undefined, xLabel: line.label + " (" + line.unit + ")", tipLabel: line.label, top: 1});
  };
  let last = null;
  const run = async () => {
    clear();
    const own = asked, after = {product_type: record.product_type};
    for (const [field, box] of Object.entries(inputs)) {
      if (box.value === "" || box.validity.badInput) {
        message.textContent = "Saisissez un nombre : " + READINGS[field][0].toLowerCase() + ".";
        box.focus();
        return;
      }
      after[field] = Number(box.value);
      if (!Number.isFinite(after[field]) || after[field] < 0 || (after[field] === 0 && field !== "tool_wear_min")) {
        message.textContent = "Saisissez une valeur positive : " + READINGS[field][0].toLowerCase() + ". Seule l'usure peut être nulle.";
        box.focus();
        return;
      }
    }
    message.textContent = "Calcul par le modèle…";
    try {
      const result = await post("/api/manufacturing/simulate", {before: record, after, vary: vary.value});
      if (own !== asked) return;
      last = result;
      const changed = Object.keys(READINGS).filter(field => after[field] !== record[field]);
      const old = result.before.derived, fresh = result.after.derived;
      curve = el("div");
      output.replaceChildren(el("p", ["Résultat simulé : ", tag(say(result.after.status), result.after.status === "FAILURE_DETECTED" ? "warn" : ""), " Mesuré : ", tag(say(result.before.status))]),
        el("p", changed.length ? "Modifié : " + changed.map(field => READINGS[field][0].toLowerCase() + " de " + number(record[field], 1) + " à " + number(after[field], 1) + " " + READINGS[field][1]).join(", ") + "." : "Aucune mesure n'a été modifiée."),
        ...(result.after.reasons.length ? [el("div", el("div", [el("strong", "Hors du domaine du modèle : il ne se prononce pas"), bullets(result.after.reasons)]), "alert warning")] : []),
        el("div", table("", ["Défaillance", "Score mesuré", "Score simulé", "Différence", "Seuil", "Résultat simulé"], result.after.modes.map((mode, i) => [FAILURES[mode.mode][0], cell(result.before.modes[i]), cell(mode),
          difference(result.before.modes[i], mode), mode.threshold === null ? "—" : number(mode.threshold, 3), say(mode.status)])), "table-wrap"),
        el("p", "Puissance mécanique : " + number(old.mechanical_power_W) + " W mesurés, " + number(fresh.mechanical_power_W) + " W simulés. Écart de température : " +
          number(old.temperature_gap_K, 1) + " K, puis " + number(fresh.temperature_gap_K, 1) + " K. Usure × couple : " + number(old.wear_torque_minNm) + ", puis " + number(fresh.wear_torque_minNm) + " min·Nm.", "hint"),
        curve, el("p", result.limit, "message"));
      draw(result);
      message.textContent = "Simulation non enregistrée. Le diagnostic nº " + diagnosis.id + " ne change pas.";
    } catch (error) {
      if (own === asked) message.textContent = error.message;
    }
  };
  watched.addEventListener("change", () => last && output.childElementCount && draw(last));
  vary.addEventListener("change", () => output.childElementCount && run());
  const form = el("form", [el("div", boxes, "fields three"), el("div", [labelled("s-vary", "Mesure tracée sur la courbe", vary), labelled("s-watched", "Défaillance tracée", watched)], "fields"),
    el("div", [Object.assign(el("button", "Simuler"), {type: "submit"}), button("Revenir aux mesures", () => {
      for (const [field, box] of Object.entries(inputs)) box.value = record[field];
      clear();
    }, "secondary")], "actions")]);
  form.noValidate = true;
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    run();
  });
  return el("details", [el("summary", "Et si une mesure changeait ?"), el("p", "Modifiez une ou plusieurs mesures : le modèle recalcule les scores. Rien n'est enregistré. Conservez les unités ; ne supposez pas que les autres mesures resteraient constantes sur la machine réelle. La validation du formulaire ne garantit pas la faisabilité physique ; le serveur vérifie aussi le domaine conjoint et peut s'abstenir."), form, message, output], "simulation");
}
