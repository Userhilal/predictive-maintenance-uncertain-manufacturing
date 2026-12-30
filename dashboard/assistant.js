/* Document search. The two collections have their own route, documents and conversation. */
import {bindForm, button, byId, el, icon, link, post, say, source, tag} from "./core.js";

const SAMPLES = {
  equipment: ["Comment vérifier l'alignement d'un moteur ?", "How often should motor bearings be lubricated?", "Usure du foret"],
  method: ["What are the class time windows before failure?", "Comment le dernier relevé est-il choisi au hasard en validation ?"],
};
const shorten = (title) => title.split(" — ")[0];

/* The words of the question, marked where the passage really contains them. */
const PLAIN = new Set("comment quel quelle quels quelles dans pour avec faut doit être cette what which when where should does have with from that this often".split(" "));
export function marked(text, question) {
  const words = [...new Set(question.toLowerCase().match(/[\p{L}\d]{4,}/gu) || [])].filter(word => !PLAIN.has(word)).map(word => word.replace(/s$/, ""));
  if (!words.length) return [text];
  return text.split(new RegExp("(?<![\\p{L}\\d])(" + words.join("|") + ")", "iu")).map((part, i) => i % 2 ? el("mark", part) : part);
}
/* One passage of an approved page: the page number, the document and the exact text. */
export function pageCard(row, text, question, extra = []) {
  return el("div", [el("span", [el("small", "page"), el("b", String(row.page))], "page-mark"),
    el("div", [el("p", [source(row, row.title + ", p. " + row.page), ...extra]), el("p", marked(text, question))])], "passage");
}
function show(target, data, question) {
  const refused = data.status === "INSUFFICIENT_EVIDENCE";
  const words = question + " " + (data.translated_query || "");
  target.replaceChildren(tag(say(data.status), refused ? "warn" : ""), el("p", data.answer, "written"));
  if (data.translated_query) target.append(el("p", "Recherche faite en anglais, langue des documents : « " + data.translated_query + " »", "hint"));
  if (data.removed_claims) target.append(el("p", data.removed_claims + " phrase(s) retirée(s) : leur citation n'existe pas dans le document.", "hint"));
  if (data.retrieval_warning) target.append(el("p", data.retrieval_warning, "hint"));
  if (data.untranslated?.length) target.append(el("p", "Mots français que la recherche ne connaît pas : " + data.untranslated.join(", ") +
    ". Les manuels sont en anglais : essayez un autre mot, ou posez la question en anglais.", "hint"));
  if (data.unknown_names?.length) target.append(el("p", "Absent des documents : " + data.unknown_names.join(", ") + ".", "hint"));
  if (data.citations.length) {
    target.append(el("p", ["Sources : ", ...data.citations.flatMap((row, i) => [i ? ", " : "", source(row, shorten(row.title) + ", p. " + row.page)])]));
    const quoted = data.citations.filter(row => row.quote);
    if (quoted.length) target.append(el("details", [el("summary", "Citations vérifiées"), ...quoted.map(row => el("p", "p. " + row.page + " : « " + row.quote + " »", "hint"))]));
  }
  if (!data.evidence.length) return;
  const passages = data.evidence.map(row => pageCard(row, row.snippet, words));
  target.append(...(data.citations.length ? [el("details", [el("summary", "Extraits trouvés (" + passages.length + ")"), ...passages])] : passages));
  if (!refused) target.append(el("p", link([icon("spark"), "Poser une question à l’assistant"], "#assistant/agent", "quiet")));
  if (!refused) target.append(el("p", "Ouvrez la page citée avant d'agir. Une recherche peut manquer un passage utile.", "hint"));
}

function collection(id, path) {
  bindForm(id, async (form) => {
    const question = form.get("question").trim();
    if (!question) throw new Error("Écrivez une question.");
    byId(id + "-samples")?.remove();
    const answer = el("div", [el("span", undefined, "dots"), "Recherche dans les pages approuvées…"], "answer waiting"), turn = el("article", [el("p", question, "query"), answer]);
    byId(id + "-chat").prepend(turn);  // The last search is the first one read.
    try {
      const consent = form.has("cloud_consent");
      if (consent) byId("method-cloud").checked = false;
      show(answer, await post(path, consent ? {question, cloud_consent: true} : {question}), question);
    } catch (error) {
      answer.textContent = error.message;
      return "";
    } finally {
      answer.classList.remove("waiting");
    }
    const field = byId(id + "-question");
    if (field.value.trim() === question) field.value = "";
    turn.scrollIntoView({block: "nearest"});
    return "";
  }, "");
}
for (const id of ["equipment", "method"]) byId(id + "-question").addEventListener("keydown", event => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  if (event.target.value.trim()) byId(id + "-form").requestSubmit();
});
collection("equipment", "/api/manufacturing/documents");
collection("method", "/api/rag");

export function startAssistant(status) {
  const drafting = status.rag.model;
  byId("method-cloud-label").hidden = !drafting;
  byId("method-cloud").disabled = !drafting;
  for (const [id, data, note] of [
    ["equipment", status.platform?.manufacturing_documents, "Recherche locale : la page affiche des extraits exacts, sans texte rédigé par un modèle."],
    ["method", status.rag, drafting ? "Recherche locale par défaut. La rédaction par " + drafting + " est facultative." :
      "Rédaction automatique inactive. La recherche locale affiche des extraits exacts et des réponses de référence vérifiées."],
  ]) {
    const documents = data?.documents || [], ready = documents.length > 0;
    for (const control of byId(id + "-form").querySelectorAll("textarea, button")) control.disabled = !ready;
    byId(id + "-note").textContent = ready ? note : "L'index de ces documents n'est pas construit sur cet ordinateur. La recherche est indisponible.";
    if (ready && id === "equipment" && data.retrieval?.experimental && !data.retrieval.degraded) {
      byId(id + "-note").textContent = "Recherche multilingue locale expérimentale : extraits exacts et pages vérifiables, sans génération de texte.";
    }
    byId(id + "-list").replaceChildren(...documents.map(row => el("li", [icon("docsearch"), el("div", [source(row, row.title),
      el("small", (row.page_count || row.pages) + " pages. " + row.license)])], "book")));
    if (!ready) continue;
    const samples = el("div", SAMPLES[id].map(text => button([icon("search"), el("span", text)], () => {
      byId(id + "-question").value = text;
      byId(id + "-question").focus();
    })), "samples"), start = el("div", [el("p", "Choisissez une question à modifier avant l’envoi", "hint"), samples]);
    start.id = id + "-samples";
    byId(id + "-chat").replaceChildren(start);
  }
}
