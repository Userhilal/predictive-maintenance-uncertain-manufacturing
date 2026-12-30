/* Maintenance agent: one request, its answer, and everything needed to check it.
   The page decides nothing: status, uncertainty and review needs all come from the server. */
import {bindForm, bullets, button, byId, current, el, icon, link, number, post, request, say, recorded, source, state, table, tag} from "./core.js";
import {dial} from "./chart.js";
import {board} from "./diagnosis.js";
import {pageCard} from "./assistant.js";
import {caseKey, caseName, openedCase} from "./journey.js";

const NUMBERS = ["air_temperature_K", "process_temperature_K", "rotational_speed_rpm", "torque_Nm", "tool_wear_min"];
const STATUS = {INSUFFICIENT_EVIDENCE: "Preuves insuffisantes"};
/* The heading of each result when the answer is made of the results themselves. */
const SUBJECTS = {predict_failure_modes: "Diagnostic", predict_binary_failure: "Modèle historique", get_diagnosis: "Mesures", inspect_component_image: "Photo",
  compare_evidence: "Mesures et photo", explain_diagnosis: "Explication du score", simulate_reading: "Simulation", retrieve_manufacturing_documents: "Manuels",
  retrieve_scania_documents: "Documents", search_imported_documents: "Documents importés", rank_vehicles: "Classement", get_vehicle_history: "Historique",
  predict_vehicle_risk: "Risque", estimate_remaining_time: "Temps avant réparation", estimate_failure_impact: "Impact", compare_repair_or_replacement: "Réparer ou remplacer",
  route_decision: "Orientation", read_intervention_schedule: "Planning", check_resources: "Ressources", prepare_maintenance_proposal: "Proposition",
  prepare_intervention_proposal: "Proposition", generate_diagnostic_report: "Rapport", explain_vehicle_risk: "Explication du risque", read_case_file: "Dossier",
  read_priorities: "Priorités", explain_term: "Définition"};
const READINGS = {product_type: ["type", ""], air_temperature_K: ["air", " K"], process_temperature_K: ["procédé", " K"], rotational_speed_rpm: ["vitesse", " tr/min"],
  torque_Nm: ["couple", " Nm"], tool_wear_min: ["usure", " min"]};
const DOUBTS = {
  EXPLANATION_SCOPE: "Portée de l'explication",
  SCORE_NOT_PROBABILITY: "Score, pas une probabilité", NOT_CALIBRATED: "Non calibré", CALIBRATED_ON_BENCHMARK_ONLY: "Calibré sur un banc d'essai seulement",
  MODEL_DISAGREEMENT: "Modèles en désaccord", WEAK_MODEL: "Modèle peu fiable", MISSING_DATA: "Données manquantes",
  OUT_OF_DISTRIBUTION: "Hors du domaine connu", NO_DOCUMENT_EVIDENCE: "Aucune preuve documentaire", VISUAL_AMBIGUITY: "Photo ambiguë", RECOGNISED_TEXT: "Texte reconnu",
  SOURCES_DISAGREE: "Sources contradictoires", SEVERITY_UNKNOWN: "Gravité inconnue", SERVICE_UNAVAILABLE: "Service absent", ASSUMED_VALUES: "Valeurs saisies",
};
const SAMPLES = ["Quelle panne pour un couple de 60 Nm et une vitesse de 1350 tr/min ?", "Comment vérifier l'alignement d'un moteur ?",
  "Quels véhicules faut-il inspecter en premier ?"];
const ABOUT = {"MANUFACTURING": ["Que montrent les mesures de ce diagnostic ?", "Pourquoi ce score ?", "Que faut-il faire maintenant ?"],
  "SCANIA": ["Quel est le risque de ce véhicule ?", "Quels capteurs expliquent ce résultat ?", "Que faut-il faire maintenant ?"]};
const KEY = "maintenance-conversation", KEPT = 8;
const LOOKS = ["diagnosis", "docsearch", "fleet"], LOOKS_CASE = ["chart", "analysis", "wrench"];
/* `told` is the open case that the agent already knows: it is sent once, so that the person can then speak of something else. */
let told = null, turns = [];
let attached = null, purposes = {}, samples = null, ready = false, parentRun = null, memory = null, remote = false, conversation = 0;

/* The last answers stay in this tab after a reload. They disappear with the tab, a new conversation or another account. */
function keepTurns() {
  try {
    if (turns.length) sessionStorage.setItem(KEY, JSON.stringify({account: state.account?.username || null, told, turns: turns.slice(-KEPT)}));
    else sessionStorage.removeItem(KEY);
  } catch { sessionStorage.removeItem(KEY); /* Too large for the browser: the conversation continues without this copy. */ }
}
function restore() {
  let saved = null;
  try { saved = JSON.parse(sessionStorage.getItem(KEY)); } catch { /* A damaged copy is only forgotten. */ }
  if (!saved?.turns?.length) return;
  if (saved.account !== (state.account?.username || null)) return sessionStorage.removeItem(KEY);  // The session ended: its conversation goes with it.
  ({told, turns} = saved);
  for (const {question, run} of turns) show(addTurn(question).answer, run);
  resume(turns.at(-1).run);
}

/* What the next question may use without repeating it. A visitor's conversation stays in this tab: the server does not keep it. */
function retained(kept) {
  const readings = Object.entries(kept?.readings || {}).map(([name, value]) => READINGS[name][0] + " " + (typeof value === "number" ? number(value, 2) : value) + READINGS[name][1]);
  return [kept?.diagnosis ? "diagnostic nº " + kept.diagnosis : null, readings.length ? "mesures en attente : " + readings.join(", ") : null,
    kept?.vehicle !== null && kept?.vehicle !== undefined ? "véhicule " + kept.vehicle + (kept.step === null ? "" : ", pas " + number(kept.step, 1)) : null].filter(Boolean);
}
function resume(run) {
  parentRun = run?.id || null;
  memory = run?.memory || null;
  showContext();
}
/* An open case that the agent does not know yet becomes the subject of the next question. */
function showContext() {
  const note = byId("agent-continuation"), kept = retained(memory), fresh = !attached && openedCase() && caseKey() !== told;
  note.hidden = !kept.length && !fresh;
  note.textContent = fresh ? "La prochaine question portera sur le dossier ouvert : " + caseName() + "." : kept.length ? "Contexte retenu : " + kept.join(" ; ") + "." : "";
}
function drawSamples() {
  if (!samples) return;
  const list = openedCase() ? ABOUT[openedCase().context] : SAMPLES;
  samples.replaceChildren(el("p", "Choisissez une question à modifier avant l’envoi", "hint"), el("div", list.map((text, i) => button([icon((openedCase() ? LOOKS_CASE : LOOKS)[i]), el("span", text)], () => {
    byId("agent-question").value = text;
    byId("agent-question").focus();
  })), "samples"));
}
window.addEventListener("case-changed", () => { showContext(); drawSamples(); });

function resetConversation() {
  conversation++;
  told = null;
  turns = [];
  keepTurns();
  resume(null);
  attach(null);
  byId("agent-form").reset();
  byId("agent-history").open = false;
  byId("agent-previous").replaceChildren();
  byId("agent-history-status").textContent = "";
  byId("agent-chat").replaceChildren(...(samples ? [samples] : []));
  byId("agent-conversation").hidden = !ready;
  byId("agent-history").hidden = !state.account;
}

/* The typed data belong to one request. The conversation keeps what was understood, the consent stays until a new conversation. */
function clearData() {
  const consent = byId("agent-cloud-consent").checked, question = byId("agent-question").value;
  byId("agent-form").reset();
  byId("agent-cloud-consent").checked = consent;
  byId("agent-question").value = question;
}

function addTurn(question) {
  const answer = el("div", undefined, "answer"), turn = el("article", [el("p", question, "query"), answer]);
  samples?.remove();
  byId("agent-chat").append(turn);
  return {answer, turn};
}

window.addEventListener("account-changed", resetConversation);
byId("agent-new").addEventListener("click", resetConversation);
byId("agent-history").addEventListener("toggle", async event => {
  const status = byId("agent-history-status"), select = byId("agent-previous"), now = conversation;
  if (!event.target.open || !state.account) return;
  select.disabled = true;
  status.textContent = "Chargement des demandes…";
  try {
    const {runs} = await request("/api/agent/runs");
    if (now !== conversation) return;
    select.replaceChildren(new Option("Choisir une demande", ""), ...runs.map(run =>
      new Option("Nº " + run.id + " · " + (run.question || "Demande enregistrée").slice(0, 95), run.id)));
    status.textContent = runs.length ? "" : "Aucune demande enregistrée pour votre compte.";
  } catch (error) {
    if (now === conversation) status.textContent = error.message;
  } finally {
    if (now === conversation) select.disabled = false;
  }
});
byId("agent-previous").addEventListener("change", async event => {
  const id = event.target.value, now = ++conversation;
  if (!id || !state.account) return;
  const status = byId("agent-history-status");
  status.textContent = "Ouverture de la demande…";
  try {
    const run = await request("/api/agent/run?id=" + encodeURIComponent(id));
    if (now !== conversation) return;
    resetConversation();
    show(addTurn(run.question).answer, run);
    turns = [{question: run.question, run}];
    told = caseKey();  // The conversation that is resumed keeps its own subject.
    resume(run);
    keepTurns();
    byId("agent-question").focus();
  } catch (error) {
    if (now === conversation) status.textContent = error.message;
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
  showContext();
  if (item) {
    clearData();  // A vehicle or a reading typed for another request does not belong to this record.
    byId("agent-data").open = false;
    resume(null);
    if (question) byId("agent-question").value = question;
    location.hash = "#assistant/agent";
    byId("agent-question").focus({preventScroll: true});
  }
}

/* While the server works: the time that really passed. The steps are shown afterwards, once they are known. */
function wait(target) {
  const start = performance.now(), clock = el("span", "0 s"), tick = () => { clock.textContent = Math.floor((performance.now() - start) / 1000) + " s"; }, timer = setInterval(tick, 500);
  target.classList.add("waiting");
  target.replaceChildren(el("span", undefined, "dots"), "Consultation des outils et des données… ", clock);
  return () => { clearInterval(timer); target.classList.remove("waiting"); };
}
/* The scores of the record named in the answer, read again from the server and drawn like on its own page. */
async function figures(target, run) {
  const used = new Set(run.results.filter(row => row.facts.length).map(row => row.tool)), kept = run.memory || {};
  try {
    if (run.links.diagnosis && ["predict_failure_modes", "get_diagnosis", "explain_diagnosis"].some(name => used.has(name))) {
      const found = await request("/api/manufacturing/diagnosis?id=" + run.links.diagnosis), drawn = board(found.prediction.modes);
      if (drawn) target.replaceChildren(el("h3", "Scores du diagnostic nº " + run.links.diagnosis), drawn);
    } else if (kept.vehicle != null && ["predict_vehicle_risk", "explain_vehicle_risk"].some(name => used.has(name))) {
      const vehicle = await request("/api/fleet/vehicle?" + new URLSearchParams({id: kept.vehicle})), index = kept.step == null ? vehicle.steps.length - 1 : vehicle.steps.indexOf(kept.step);
      const score = vehicle.risk_scores[index];
      if (score == null || vehicle.threshold == null) return;
      const drawing = el("div", undefined, "dial");
      dial(drawing, {score, threshold: vehicle.threshold, label: "Score " + number(score, 3) + ", seuil de revue " + number(vehicle.threshold, 3)});
      target.replaceChildren(el("h3", "Score du véhicule " + kept.vehicle + " au pas " + number(vehicle.steps[index], 1)), drawing,
        el("p", [el("strong", number(score, 3)), el("small", "seuil de revue " + number(vehicle.threshold, 3))], score >= vehicle.threshold ? "dial-words over" : "dial-words"));
    }
  } catch { /* The answer stays complete without its drawing. */ }
}
/* The tools really called, in order, each with its own duration. */
function called(run) {
  const longest = Math.max(...run.results.map(row => row.duration_ms), 1);
  return el("ul", run.results.map(row => {
    const bar = el("i");
    bar.style.setProperty("--share", row.duration_ms / longest);
    return el("li", [icon(row.facts.length ? "check" : "alert"), el("span", SUBJECTS[row.tool] || purposes[row.tool] || row.tool), el("small", number(row.duration_ms) + " ms"), bar]);
  }), "called");
}
function details(title, ...nodes) {
  return el("details", [el("summary", title), ...nodes]);
}
function follow({diagnosis, proposal, report, next}, tools) {
  const used = new Set(tools.map(row => row.tool));
  return [diagnosis && ["predict_failure_modes", "get_diagnosis", "explain_diagnosis"].some(name => used.has(name))
    ? ["Ouvrir le diagnostic nº " + diagnosis, "#diagnosis/" + diagnosis] : null,
    next && !(proposal || report) ? [next.label, next.page.startsWith("/") ? next.page : "#" + next.page] : null,
    proposal ? ["Proposition nº " + proposal + " dans le Centre de décisions", "#decisions/pending/" + proposal] : null,
    report ? ["Ouvrir le rapport nº " + report, "/reports/" + report] : null].filter(Boolean).map(([text, href]) => link([text, icon("arrow", "arrow")], href, "button secondary"));
}
/* The written answer, then every result that it leaves out. Without a written answer, the results by subject. */
function body(run) {
  const written = run.composition?.sentences || [];
  if (written.length) {
    const {rest, message} = run.composition;
    return [el("p", written.join(" "), "written"), rest.length ? el("div", [el("h3", "Autres résultats"), bullets(rest)]) : null, message ? el("p", message) : null];
  }
  if (!run.results.length || !run.composition) return [el("p", run.answer, "written")];
  const groups = run.results.filter(row => row.facts.length).map(row => el("section", [el("h3", SUBJECTS[row.tool] || row.tool),
    row.facts.length > 1 ? bullets(row.facts) : el("p", row.facts[0])]));
  return [el("div", groups, groups.length > 1 ? "findings" : "findings single"), run.composition.message ? el("p", run.composition.message) : null];
}
function origin(run) {
  const {llm} = run;
  if (run.status === "REFUSED") return "";
  if (llm.wrote) return "Rédigé avec Groq. Chaque phrase a été comparée aux résultats de ce poste.";
  if (llm.problem) return "Établi sur ce poste. Groq n'a pas servi : " + llm.problem + ".";
  return "Établi sur ce poste." + (llm.planned ? " Groq a proposé les outils." : llm.remote_blocked ? " Cochez l'accord Groq pour obtenir une réponse rédigée." : "");
}
/* Everything that explains how the answer was made, folded: limits, exact results, steps. */
function trace(run) {
  const {uncertainty, llm} = run, nodes = [el("p", "Incertitude " + say(uncertainty.level).toLowerCase() + ". " + uncertainty.rule.replace(/^[^:]*: /, "").replace(/^./, letter => letter.toUpperCase()))];
  if (uncertainty.items.length) nodes.push(bullets(uncertainty.items.map(item => (DOUBTS[item.kind] || item.kind) + " : " + item.message)));
  if (run.results.length) nodes.push(el("h3", "Outils appelés"), el("div", table("", ["Outil", "État", "Résultat", "Durée"],
    run.results.map(row => [purposes[row.tool] || row.tool, say(row.status), row.facts.join(" "), number(row.duration_ms) + " ms"])), "table-wrap"));
  nodes.push(el("h3", "Étapes"), el("div", table("", ["Étape", "Détail", "Durée"],
    run.trace.map(row => [say("STEP_" + row.node), row.note || "—", number(row.ms) + " ms"])), "table-wrap"));
  const used = llm.planned || llm.wrote ? " Modèle distant : " + llm.model + "." : "", dropped = llm.dropped?.length ? " Phrases écartées par le contrôle : " + llm.dropped.length + " (" + [...new Set(llm.dropped)].join(", ") + ")." : "";
  nodes.push(el("p", "Demande nº " + run.id + ". " + run.mode_description + used + dropped + (run.parent_run && run.reused?.length ? " Contexte repris de la demande nº " + run.parent_run + "." : "") + " Aucune action sur un équipement.", "hint"));
  return details("Fiabilité et étapes de l'analyse", ...nodes);
}
function show(target, run) {
  const {uncertainty, human_review: review} = run;
  const flags = [run.status === "ANSWERED" ? null : tag(STATUS[run.status] || say(run.status), "warn"),
    uncertainty.level === "HIGH" ? tag("Incertitude élevée", "warn") : null].filter(Boolean);
  target.replaceChildren(...[flags.length ? el("p", flags.flatMap(flag => [flag, " "])) : null, ...body(run)].filter(Boolean));
  const drawing = el("div", undefined, "answer-figures");
  target.append(drawing);
  figures(drawing, run);
  if (review.required) target.append(el("p", [el("strong", "À valider par une personne qualifiée. "), review.reasons.join(" ")], "review-note"));
  const next = follow(run.links, run.results);
  if (next.length) target.append(el("div", next, "answer-actions"));
  const passages = run.sources.map(row => pageCard(row, row.exact_quote ? "« " + row.text + " »" : row.text, run.question || ""));
  if (passages.length) {
    target.append(el("p", [icon("docsearch"), ...run.sources.map(row => source(row, "p. " + row.page + " · " + row.title.split(" — ")[0]))], "source-chips"),
      details("Sources (" + passages.length + ")", ...passages));  // The answer already quotes the best passage.
  }
  if (run.status !== "REFUSED" && run.results.length) target.append(called(run));
  if (run.status !== "REFUSED") target.append(trace(run));
  const note = origin(run);
  if (note) target.append(el("p", note, "hint"));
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
  else if (memory && !state.account) data.memory = memory;
  const item = openedCase();
  if (!attached && item && caseKey() !== told) {
    data.opened = item.context === "MANUFACTURING" ? {diagnosis: item.id}
      : {vehicle: item.vehicle, ...(item.step == null ? {} : {step: item.step}), ...(item.id == null ? {} : {evaluation: item.id})};
  }
  return {...data, ...attached?.fields};
}
bindForm("agent", async (form) => {
  const data = payload(form), now = conversation, {answer, turn} = addTurn(data.question), stop = wait(answer);
  answer.scrollIntoView({block: "nearest"});
  try {
    const run = await post("/api/agent/ask", data);
    if (now !== conversation) return "";
    show(answer, run);
    if (run.status !== "REFUSED") {
      told = caseKey();
      turns.push({question: data.question, run});
      resume(run);
      keepTurns();
      if (run.links.proposal || run.links.report) recorded();
      attach(null);
      clearData();
      byId("agent-data").open = false;
    }
    if (byId("agent-question").value.trim() === data.question) byId("agent-question").value = "";
    byId("agent-question").focus({preventScroll: true});
  } catch (error) {
    if (now === conversation) answer.textContent = error.message;
  } finally {
    stop();
  }
  turn.scrollIntoView({block: "nearest"});
  return "";
}, "");

byId("agent-question").addEventListener("keydown", event => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  if (event.target.value.trim() && !byId("agent-submit").disabled) byId("agent-form").requestSubmit();
});

/* A question asked from another page. */
export function ask(question) {
  location.hash = "#assistant/agent";
  byId("agent-question").value = question;
  if (ready && !byId("agent-submit").disabled) byId("agent-form").requestSubmit();
}

/* The same question, reachable from every page. The open case stays open and becomes the subject. */
const dock = byId("dock"), panel = byId("dock-form"), toggle = byId("dock-toggle");
function openDock(on) {
  panel.hidden = !on;
  toggle.setAttribute("aria-expanded", String(on));
  toggle.lastElementChild.textContent = on ? "Fermer" : "Interroger l’assistant";
  if (!on) return;
  byId("dock-case").textContent = openedCase() ? "Dossier ouvert : " + caseName() + ". Il reste ouvert." : "Aucun dossier ouvert.";
  byId("dock-question").focus();
}
function placeDock() {
  dock.hidden = !ready || ["assistant", "overview"].includes(current().page);
  openDock(false);
}
toggle.addEventListener("click", () => openDock(panel.hidden));
panel.addEventListener("keydown", event => { if (event.key === "Escape") { openDock(false); toggle.focus(); } });
panel.addEventListener("submit", event => {
  event.preventDefault();
  const question = byId("dock-question").value.trim();
  if (!question) return;
  byId("dock-question").value = "";
  ask(question);
});
window.addEventListener("page-shown", placeDock);

export async function startAgent() {
  const status = await request("/api/agent/status"), model = status.llm;
  ready = status.status === "AGENT_AVAILABLE";
  remote = ["MODEL_AVAILABLE", "PAUSED_AFTER_ERROR"].includes(model?.state);
  for (const id of ["agent-question", "agent-submit"]) byId(id).disabled = !ready;
  for (const id of ["diagnosis-agent", "fleet-agent", "impact-agent"]) byId(id).hidden = !ready;
  byId("agent-note").textContent = !ready ? "L'agent n'est pas installé. Lancez l'application avec la commande principale du projet. Les autres pages fonctionnent sans lui."
    : remote ? "Modèle distant : " + model.model + ". Sans votre accord, l'agent répond avec les seuls outils de ce poste." : "L'agent répond avec les outils de ce poste.";
  byId("agent-consent").hidden = !remote;
  byId("agent-remote").hidden = !ready || remote;
  byId("agent-remote").textContent = remote ? "" : "Réponses rédigées indisponibles. " + (status.mode === "DETERMINISTIC" && !status.key_saved_but_not_loaded ? "Groq n'est pas configuré sur ce serveur." : status.description);
  purposes = Object.fromEntries(status.tools.map(row => [row.name, row.purpose.charAt(0).toUpperCase() + row.purpose.slice(1)]));
  byId("agent-tools").replaceChildren(...status.tools.map(row => el("li", [purposes[row.name],
    el("small", [row.available ? "Disponible" : "Non installé", row.only_on_request ? "seulement à votre demande" : null].filter(Boolean).join(", "))])));
  placeDock();
  if (!ready) return;
  for (const [id, words] of [["a-action", state.rules.actions], ["a-priority", state.rules.labels.priorities]]) {
    byId(id).append(...Object.entries(words).map(([code, text]) => new Option(text, code)));
  }
  samples = el("div");
  drawSamples();
  byId("agent-chat").replaceChildren(samples);
  byId("agent-conversation").hidden = false;
  byId("agent-history").hidden = !state.account;
  restore();
  showContext();
}
