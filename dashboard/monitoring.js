/* Follow-up of the recorded diagnoses. An empty state says what is missing: no figure is supposed. */
import {byId, el, empty, FAILURES, factList, number, rate, request, table, tag} from "./core.js";

const LEVELS = {STABLE: ["Stable", "ok"], MODERATE: ["Écart modéré", "warn"], SHIFTED: ["Écart important", "bad"]};
function histogram(mode, {counts, threshold}) {
  const most = Math.max(...counts), total = counts.reduce((sum, count) => sum + count, 0);
  const columns = counts.map((count, i) => {
    const bar = el("i"), column = el("div", bar);
    bar.style.height = count / most * 100 + "%";
    column.title = "Score de " + number(i / 10, 1) + " à " + number((i + 1) / 10, 1) + " : " + count + " diagnostic" + (count > 1 ? "s" : "");
    return column;
  }), cut = el("b");
  cut.style.left = threshold * 100 + "%";
  const plot = el("div", [...columns, cut], "histogram");
  plot.setAttribute("role", "img");
  plot.setAttribute("aria-label", FAILURES[mode][0] + " : " + counts.map((count, i) => count + " entre " + number(i / 10, 1) + " et " + number((i + 1) / 10, 1)).join(", "));
  return el("div", [el("h3", FAILURES[mode][0]), plot, el("div", [el("span", "0"), el("span", "Score"), el("span", "1")], "axis"), el("p", total + " diagnostics. Trait : seuil " + number(threshold, 3) + ".", "hint")]);
}

export async function showMonitoring() {
  const {quality, drift, scores, score_scope: scope} = await request("/api/monitoring"), few = [];
  if (!quality.diagnoses) {
    byId("quality-view").replaceChildren(empty("Aucun diagnostic n'est enregistré : il n'y a rien à suivre."));
  } else {
    byId("quality-view").replaceChildren(factList([["Diagnostics enregistrés", String(quality.diagnoses)], ["Relevés différents", quality.distinct + (quality.repeated ? " (" + quality.repeated + " répétés, comptés une fois)" : "")],
      ["Relevés complets", quality.complete + " sur " + quality.distinct], ["Hors du domaine du modèle", quality.outside_domain + " sur " + quality.distinct + ", soit " + rate(quality.outside_domain / quality.distinct)]]),
    table("Valeurs manquantes", ["Mesure", "Relevés sans cette valeur"], Object.entries(quality.missing).map(([name, count]) => [name, count + " sur " + quality.distinct])));
  }
  if (drift.status === "COMPUTED") {
    few.push(table("Indice de stabilité entre les données d'entraînement et les relevés enregistrés", ["Mesure", "Indice", "Lecture"], drift.fields.map(row => [row.name, number(row.index, 3), tag(...LEVELS[row.level])])),
      el("p", "Repères usuels : stable sous " + number(drift.limits[0], 2) + ", écart important à partir de " + number(drift.limits[1], 2) + ". Aucun exploitant n'a validé ces repères.", "hint"));
  } else {
    few.push(empty(drift.status === "NO_REFERENCE" ? "La référence d'entraînement de ce modèle est absente. Aucune dérive n'est calculée." :
      "Dérive non calculée : " + drift.available + " relevés complets et différents, " + drift.needed + " nécessaires. Quelques démonstrations ne sont pas une dérive."));
  }
  byId("drift-view").replaceChildren(...few);
  const drawn = Object.entries(scores);
  byId("scores-view").replaceChildren(drawn.length ? el("div", drawn.map(([mode, row]) => histogram(mode, row)), "histograms") : empty("Aucun score dans le domaine du modèle pour l'instant."));
  if (scope?.excluded_diagnoses) byId("scores-view").append(el("p", scope.excluded_diagnoses +
    " diagnostic(s) d’une autre version ou sans empreinte sont exclus du graphique des scores.", "hint"));
}
