/* One list of everything recorded: diagnoses, fleet analyses, proposals, decisions and work orders. */
import {busy, button, byId, createReport, el, empty, FAILURES, guarded, icon, link, moment, number, onShow, request, say, table, whole} from "./core.js";

const TYPES = {diagnosis: "Diagnostic industriel", evaluation: "Analyse de flotte", proposal: "Proposition d'intervention", decision: "Décision", order: "Ordre de travail"};
const LOOKS = {diagnosis: "machine", evaluation: "fleet", proposal: "clipboard", decision: "scale", order: "wrench"};
let rows = [], totals = "";

function collect(records, proposals) {
  const saved = new Map(records.map(row => [row.id, row]));
  const about = row => row.context === "MANUFACTURING" ? row.equipment + ", diagnostic nº " + row.prediction_id : "Véhicule " + row.vehicle + ", pas " + number(row.step, 1);
  return [
    ...records.map(row => row.context === "MANUFACTURING"
      ? {type: "diagnosis", id: row.id, subject: (row.equipment ? row.equipment + ", " : "") + (row.visual ? "Mesures et image" : "Mesures"), result: say(row.status) +
          (row.detected.length ? " : " + row.detected.map(code => FAILURES[code][0].toLowerCase()).join(", ") : "") + (row.route ? ". Orientation : " + row.route.toLowerCase() : ""), date: row.created, person: row.actor, prediction: row.id, report: row.report_id}
      : {type: "evaluation", id: row.id, subject: about(row), result: say(row.level) + ", score " + number(row.score, 4), date: row.created, person: row.actor, prediction: row.id, report: row.report_id}),
    ...proposals.flatMap((row) => {
      const shared = {subject: about(row), kind: row.context === "MANUFACTURING" ? "diagnosis" : "evaluation", prediction: row.prediction_id, report: saved.get(row.prediction_id)?.report_id};
      return [
        {...shared, type: "proposal", id: row.id, result: say(row.status), date: row.created, person: row.context === "MANUFACTURING" ? row.submitted_by : "Règle de revue"},
        row.decision ? {...shared, type: "decision", id: row.id, result: say(row.decision) + " : " + row.decision_reason, date: row.decided, person: row.decided_by} : null,
        row.work_order_id ? {...shared, type: "order", id: row.work_order_id, result: say(row.work_order_status), date: row.work_order_created, person: row.decided_by} : null,
      ].filter(Boolean);
    }),
  ].sort((a, b) => b.date.localeCompare(a.date));
}

function actions(row) {
  const message = el("p", "", "hint"), kind = row.kind || row.type;
  const create = button(row.report ? "Mettre à jour" : "Créer", async (event) => {
    const report = await busy(event.currentTarget, () => createReport(kind, row.prediction, message));
    if (report) for (const other of rows) if (other.prediction === row.prediction) other.report = report;
  }, "secondary");
  create.setAttribute("aria-label", create.textContent + " le rapport, " + TYPES[row.type].toLowerCase() + " nº " + row.id);
  return el("div", [kind === "diagnosis" ? link("Ouvrir le diagnostic", "#diagnosis/" + row.prediction) : null, row.report ? link("Rapport nº\u00a0" + row.report, "/reports/" + row.report) : null, create, message], "report-cell");
}

function draw() {
  const form = new FormData(byId("reports-filter")), text = form.get("text").trim().toLowerCase(), from = form.get("from");
  const kept = rows.filter(row => (!form.get("type") || row.type === form.get("type")) &&
    (!form.get("report") || (form.get("report") === "yes") === Boolean(row.report)) &&
    (!from || new Date(row.date) >= new Date(from + "T00:00")) &&
    (!text || [row.subject, "nº " + row.id, row.person].some(value => value.toLowerCase().includes(text))));
  byId("reports-message").textContent = rows.length ? whole.format(kept.length) + (kept.length > 1 ? " enregistrements sur " : " enregistrement sur ") + whole.format(rows.length) + "." + totals : "";
  if (!kept.length) {
    const nothing = empty(rows.length ? "Aucun enregistrement ne correspond à ces filtres." : "Rien n'est encore enregistré.",
      rows.length ? null : link("Commencer un diagnostic", "#diagnosis"));
    nothing.classList.add("inset");
    byId("reports-view").replaceChildren(nothing);
    return;
  }
  const list = table("", ["Enregistrement", "Objet", "Résultat", "Date", "Personne", "Rapport"],
    kept.map(row => [el("span", [icon(LOOKS[row.type]), TYPES[row.type] + " nº\u00a0" + row.id], "with-icon " + row.type), row.subject, row.result, moment(row.date), row.person, actions(row)]));
  list.className = "listing";
  const labels = Array.from(list.tHead.rows[0].cells, cell => cell.textContent);
  for (const row of list.tBodies[0].rows) {
    for (const cell of row.cells) cell.dataset.label = labels[cell.cellIndex];
  }
  byId("reports-view").replaceChildren(list);
}
byId("reports-filter").addEventListener("input", draw);
byId("reports-filter").addEventListener("reset", () => queueMicrotask(draw));
byId("reports-filter").addEventListener("submit", event => event.preventDefault());
onShow.reports = guarded(async () => {
  const [{records, total}, {proposals}] = await Promise.all([request("/api/records"), request("/api/decisions")]);
  rows = collect(records, proposals);
  totals = total > records.length ? " Seules les " + records.length + " dernières analyses sur " + whole.format(total) + " sont lues." : "";
  draw();
}, "reports-message");
