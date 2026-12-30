/* Priority, dates and resources: the same fields when an intervention is proposed and when it is rescheduled. */
import {button, el, labelled, moment, number, request, state} from "./core.js";

const pad = (value) => String(value).padStart(2, "0");
const local = (date) => date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" + pad(date.getDate()) + "T" + pad(date.getHours()) + ":" + pad(date.getMinutes());

/* The list of choices comes from the server, so the page and the report use the same words. */
export function choice(options, value = "", first = "Choisir") {
  const node = el("select", [new Option(first, ""), ...Object.entries(options).map(([code, text]) => new Option(text, code))]);
  node.value = value || "";
  return node;
}

/* Names already declared, read once and offered under the field. */
let known = null;
export const forgetResources = () => { known = null; };
async function suggest(target, field) {
  if (!state.account) return;
  known ??= request("/api/resources").then(data => data.resources).catch(() => []);
  const rows = await known, names = () => field.value.split(",").map(item => item.trim()).filter(Boolean);
  if (rows.length) target.replaceChildren("Déclarées : ", ...rows.flatMap((row, i) => [i ? ", " : "", button(row.name + (row.left === null ? "" : " (reste " + row.left + ")"), () => {
    const kept = names();  // A second click takes the name back out, so the button always does something.
    field.value = (kept.includes(row.name) ? kept.filter(name => name !== row.name) : [...kept, row.name]).join(", ");
  }, "link-button")]));
}
window.addEventListener("signed-out", forgetResources);

export function planForm(id, plan = {}) {
  const text = (value, limit = 200) => Object.assign(el("input"), {value: value || "", maxLength: limit});
  const priority = choice(state.rules.labels.priorities, plan.priority || plan.suggested_priority);
  const start = Object.assign(el("input"), {type: "datetime-local", value: plan.start || "", min: plan.start && plan.start < local(new Date()) ? plan.start : local(new Date())});
  const hours = Object.assign(el("input"), {type: "number", min: "0.5", step: "any", value: plan.hours ?? ""});
  const resources = text((plan.resources || []).join(", "), 1000), assignee = text(plan.assignee), note = text(plan.note);
  const offered = el("p", undefined, "hint"), needed = labelled(id + "-resources", "Ressources", resources, "Équipes, outils ou pièces, séparés par des virgules.");
  needed.append(offered);
  suggest(offered, resources);
  return {
    node: el("div", [labelled(id + "-priority", "Priorité", priority, plan.suggested_priority ? "Suggérée par les règles : " +
      state.rules.labels.priorities[plan.suggested_priority].toLowerCase() + "." : null),
    labelled(id + "-start", "Début", start, "Laissez vide si la date n'est pas connue."), labelled(id + "-hours", "Durée (h)", hours),
    needed,
    labelled(id + "-assignee", "Responsable", assignee), labelled(id + "-note", "Remarque", note)], "fields three"),
    read: () => ({priority: priority.value || null, start: start.value || null, hours: hours.value === "" ? null : Number(hours.value),
      resources: resources.value.split(",").map(item => item.trim()).filter(Boolean), assignee: assignee.value.trim() || null, note: note.value.trim() || null}),
  };
}

export function planFacts(plan) {
  return [["Priorité", state.rules.labels.priorities[plan.priority]],
    ["Date", plan.start ? moment(plan.start) + ", pendant " + number(plan.hours, 1) + " h" : "Non planifiée"],
    ["Ressources", plan.resources.join(", ") || "Aucune indiquée"], ["Responsable", plan.assignee || "Non désigné"],
    ...(plan.note ? [["Remarque", plan.note]] : [])];
}
