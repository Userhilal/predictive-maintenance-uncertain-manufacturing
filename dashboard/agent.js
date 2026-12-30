/* Maintenance agent: one request, its answer, and everything needed to check it.
   The page decides nothing: status, uncertainty and review needs all come from the server. */
import {bindForm, bullets, button, byId, el, link, number, post, request, say, source, state, table, tag} from "./core.js";

const NUMBERS = ["air_temperature_K", "process_temperature_K", "rotational_speed_rpm", "torque_Nm", "tool_wear_min"];
const STATUS = {ANSWERED: "Réponse complète", INSUFFICIENT_EVIDENCE: "Preuves insuffisantes"};
const DOUBTS = {
  EXPLANATION_SCOPE: "Portée de l'explication",
  SCORE_NOT_PROBABILITY: "Score, pas une probabilité", NOT_CALIBRATED: "Non calibré", CALIBRATED_ON_BENCHMARK_ONLY: "Calibré sur un banc d'essai seulement",
  MODEL_DISAGREEMENT: "Modèles en désaccord", WEAK_MODEL: "Modèle peu fiable", MISSING_DATA: "Données manquantes",
  OUT_OF_DISTRIBUTION: "Hors du domaine connu", NO_DOCUMENT_EVIDENCE: "Aucune preuve documentaire", VISUAL_AMBIGUITY: "Photo ambiguë", RECOGNISED_TEXT: "Texte reconnu",
  SOURCES_DISAGREE: "Sources contradictoires", SEVERITY_UNKNOWN: "Gravité inconnue", SERVICE_UNAVAILABLE: "Service absent", ASSUMED_VALUES: "Valeurs saisies",
};
const SAMPLES = ["Quelle panne pour un couple de 60 Nm et une vitesse de 1350 tr/min ?", "Comment vérifier l'alignement d'un moteur ?",
  "Le véhicule 1234 présente-t-il un risque ?"];
let attached = null, purposes = {}, samples = null, ready = false, parentRun = null, conversation = 0;

function resume(id) {
  parentRun = id;
  const note = byId("agent-continuation");
  note.hidden = !id;
  note.textContent = id ? "Votre prochaine question pourra reprendre le contexte de la demande nº " + id + "." : "";
}

function resetConversation() {
  conversation++;
  resume(null);
  attach(null);
  byId("agent-form").reset();
  byId("agent-history").open = false;
  byId("agent-previous").replaceChildren();
  byId("agent-history-status").textContent = "";
  byId("agent-chat").replaceChildren(...(samples ? [samples] : []));
  byId("agent-conversation").hidden = !ready || !state.account;
}

function addTurn(question) {
  const answer = el("div", "Analyse en cours…", "answer"), turn = el("article", [el("p", question, "query"), answer]);
  samples?.remove();
  byId("agent-chat").append(turn);
  return {answer, turn};
}

window.addEventListener("account-changed", resetConversation);
byId("agent-new").addEventListener("click", resetConversation);
byId("agent-history").addEventListener("toggle", async event => {
  const status = byId("agent-history-status"), select = byId("agent-previous"), current = conversation;
  if (!event.target.open || !state.account) return;
  select.disabled = true;
  status.textContent = "Chargement des demandes…";
  try {
    const {runs} = await request("/api/agent/runs");
    if (current !== conversation) return;
    select.replaceChildren(new Option("Choisir une demande", ""), ...runs.map(run =>
      new Option("Nº " + run.id + " · " + (run.question || "Demande enregistrée").slice(0, 95), run.id)));
    status.textContent = runs.length ? "" : "Aucune demande enregistrée pour votre compte.";
  } catch (error) {
    if (current === conversation) status.textContent = error.message;
  } finally {
    if (current === conversation) select.disabled = false;
  }
});
byId("agent-previous").addEventListener("change", async event => {
  const id = event.target.value, current = ++conversation;
  if (!id || !state.account) return;
  const status = byId("agent-history-status");
  status.textContent = "Ouverture de la demande…";
  try {
    const run = await request("/api/agent/run?id=" + encodeURIComponent(id));
    if (current !== conversation) return;
    resetConversation();
    show(addTurn(run.question).answer, run);
    resume(run.id);
    byId("agent-question").focus();
  } catch (error) {
    if (current === conversation) status.textContent = error.message;
  }
});

function showAttached() {
  byId("agent-attached").replaceChildren(...(attached ? [el("span", "Joint : " + attached.label), button("Retirer", () => attach(null), "link-button")] : []));
  byId("agent-attached").hidden = !attached;
}
/* Other pages send their own record here: a diagnosis, a vehicle readout or a cost comparison. */
export function attach(item, question) {
  attached = item;
  showAttached();
  if (question) byId("agent-question").value = question;
  if (item) {
    resume(null);
    location.hash = "#assistant/agent";
    byId("agent-question").focus({preventScroll: true});
  }
}

function details(title, ...nodes) {
  return el("details", [el("summary", title), ...nodes]);
}
function follow({diagnosis, proposal, report}, tools) {
  const used = new Set(tools.map(row => row.tool));
  return [diagnosis && ["predict_failure_modes", "get_diagnosis", "explain_diagnosis"].some(name => used.has(name))
    ? ["Ouvrir le diagnostic nº " + diagnosis, "#diagnosis/" + diagnosis] : null,
    proposal ? ["Proposition nº " + proposal + " dans le Centre de décisions", "#decisions/pending"] : null,
    report ? ["Ouvrir le rapport nº " + report, "/reports/" + report] : null].filter(Boolean).map(([text, href]) => el("p", link(text, href)));
}
function show(target, run) {
  const {uncertainty, human_review: review, llm} = run, weak = !["ANSWERED"].includes(run.status);
  target.replaceChildren(el("p", [tag(STATUS[run.status] || say(run.status), weak ? "warn" : "ok"), " ", tag(say(run.mode), run.mode === "DEGRADED" ? "warn" : ""), " ",
    tag("Incertitude : " + say(uncertainty.level).toLowerCase(), uncertainty.level === "HIGH" ? "warn" : "")]), el("p", run.answer));
  if (review.required) target.append(el("div", el("div", [el("strong", "Validation humaine nécessaire"), bullets(review.reasons)]), "alert warning"));
  target.append(...follow(run.links, run.results));
  if (uncertainty.items.length) {
    target.append(el("h3", "Incertitudes et limites"), bullets(uncertainty.items.map(item => (DOUBTS[item.kind] || item.kind) + " : " + item.message)));
  }
  const passages = run.sources.map(row => el("div", [source(row, row.title + ", p. " + row.page), el("p", row.exact_quote ? "« " + row.text + " »" : row.text)], "passage"));
  if (passages.length) {
    const sources = details("Sources (" + passages.length + ")", ...passages);
    sources.open = run.results.every(row => row.tool.startsWith("retrieve_"));  // The quotations are the answer here.
    target.append(sources);
  }
  if (run.results.length) {
    target.append(details("Résultats des outils (" + run.results.length + ")", el("div", table("", ["Outil", "État", "Résultat", "Durée"],
      run.results.map(row => [purposes[row.tool] || row.tool, say(row.status), row.facts.join(" "), number(row.duration_ms) + " ms"])), "table-wrap")));
  }
  target.append(details("Étapes du traitement", el("div", table("", ["Étape", "Détail", "Durée"],
    run.trace.map(row => [say("STEP_" + row.node), row.note || "—", number(row.ms) + " ms"])), "table-wrap"), el("p", run.mode_description, "hint")));
  const assistance = llm.planned ? "Plan assisté par " + llm.model + ". " : llm.ordered ? "Ordre des faits proposé par " + llm.model + ". " : "";
  if (run.parent_run && run.reused?.length) target.append(el("p", "Contexte repris de la demande nº " + run.parent_run + ".", "hint"));
  target.append(el("p", "Demande nº " + run.id + ". " + assistance + "Faits assemblés sur ce poste. " +
    (llm.problem ? "Remarque : " + llm.problem + ". " : "") + "Aucune action sur un équipement.", "hint"));
}

function payload(form) {
  const data = {question: form.get("question").trim(), cloud_consent: form.has("cloud_consent")}, record = {};
  if (!data.question) throw new Error("Écrivez une question.");
  if (form.get("context")) data.context = form.get("context");
  if (form.get("product_type")) record.product_type = form.get("product_type");
  for (const name of NUMBERS) if (form.get(name) !== "") record[name] = Number(form.get(name));
  if (Object.keys(record).length) data.record = record;
  if (form.get("vehicle") !== "") data.vehicle = Number(form.get("vehicle"));
  if (form.get("action")) data.action = form.get("action");
  if (form.get("reason").trim()) data.reason = form.get("reason").trim();
  if (form.get("priority")) data.plan = {priority: form.get("priority"), start: null, hours: null, resources: [], assignee: null, note: null};
  if (form.has("propose")) data.propose = true;
  if (form.has("report")) data.report = true;
  if (parentRun && state.account) data.parent_run = parentRun;
  return {...data, ...attached?.fields};
}
bindForm("agent", async (form) => {
  const data = payload(form), current = conversation, {answer, turn} = addTurn(data.question);
  byId("agent-cloud-consent").checked = false;  // One consent is worth one request.
  try {
    const run = await post("/api/agent/ask", data);
    if (current !== conversation) return "";
    show(answer, run);
    if (state.account && run.status !== "REFUSED") {
      resume(run.id);
      attach(null);
      byId("agent-form").reset();
    }
    if (run.status === "NEEDS_INPUT") byId("agent-data").open = true;
    else if (byId("agent-question").value.trim() === data.question) byId("agent-question").value = "";
  } catch (error) {
    if (current === conversation) answer.textContent = error.message;
  }
  turn.scrollIntoView({block: "nearest"});
  return "";
}, "Consultation des outils et des données…");

export async function startAgent() {
  const status = await request("/api/agent/status"), model = status.llm;
  ready = status.status === "AGENT_AVAILABLE";
  for (const id of ["agent-question", "agent-submit"]) byId(id).disabled = !ready;
  for (const id of ["diagnosis-agent", "fleet-agent", "impact-agent"]) byId(id).hidden = !ready;
  byId("agent-note").textContent = !ready ? "L'agent n'est pas installé. Lancez l'application avec la commande principale du projet. Les autres pages fonctionnent sans lui."
    : status.description + (model?.available ? " Modèle distant : " + model.model + ". Rien n'est envoyé sans votre accord pour la demande." : "");
  byId("agent-consent").hidden = !["MODEL_AVAILABLE", "PAUSED_AFTER_ERROR"].includes(model?.state);
  purposes = Object.fromEntries(status.tools.map(row => [row.name, row.purpose.charAt(0).toUpperCase() + row.purpose.slice(1)]));
  byId("agent-tools").replaceChildren(...status.tools.map(row => el("li", [purposes[row.name],
    el("small", [row.available ? "Disponible" : "Non installé", row.only_on_request ? "seulement à votre demande" : null].filter(Boolean).join(", "))])));
  if (!ready) return;
  for (const [id, words] of [["a-action", state.rules.actions], ["a-priority", state.rules.labels.priorities]]) {
    byId(id).append(...Object.entries(words).map(([code, text]) => new Option(text, code)));
  }
  samples = el("div", [el("p", "Choisissez une question à modifier avant l’envoi", "hint"), el("div", SAMPLES.map(text => button(text, () => {
    byId("agent-question").value = text;
    byId("agent-question").focus();
  })), "samples")]);
  resetConversation();
}
