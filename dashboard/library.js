/* Imported documents: declaration, local reading, approval by another person, then search with exact pages. */
import {pageCard} from "./assistant.js";
import {bindForm, button, byId, el, empty, guarded, icon, link, number, onShow, post, request, say, state, tag} from "./core.js";

const DECISIONS = {APPROVED: "Approuver", REJECTED: "Refuser", WITHDRAWN: "Retirer de la recherche"};
const STATES = {PENDING: "À valider", APPROVED: "Approuvé", REJECTED: "Refusé", WITHDRAWN: "Retiré"};
const count = (value, word) => number(value) + " " + word + (value > 1 ? "s" : "");
let shelf = null;

const passage = (question) => (row) => pageCard({...row, title: row.title + ", version " + row.version}, row.snippet || "Texte réservé aux personnes connectées.", question,
  [" ", tag(shelf.collections[row.collection]), " ", row.recognised_text ? tag("Texte reconnu, à vérifier", "warn") : null]);
bindForm("library-search", async (form) => {
  const question = form.get("question").trim(), target = byId("library-answer");
  if (!question) throw new Error("Écrivez une question.");
  const data = await post("/api/documents/search", {question, context: form.get("context")});
  target.replaceChildren(el("p", question, "query"), tag(say(data.status), data.evidence.length ? "" : "warn"), el("p", data.answer), ...data.evidence.map(passage(question)));
  return "";
}, "Recherche dans les documents approuvés…");

/* The extracted text, page by page, to compare with the original before approving. */
function reader(row) {
  const view = el("div"), page = Object.assign(el("input"), {type: "number", min: "1", max: String(row.pages), value: "1"});
  const read = async () => {
    view.textContent = "Lecture…";
    try {
      const data = await request("/api/documents/page?" + new URLSearchParams({id: row.id, page: page.value}));
      view.replaceChildren(...data.passages.map(item => el("div", [item.suspicious ? tag("Consigne suspecte, écartée de la recherche", "bad") : null, el("p", item.text)], "passage")));
    } catch (error) {
      view.textContent = error.message;
    }
  };
  page.id = "page-" + row.id;
  const label = Object.assign(el("label", "Page, sur " + row.pages), {htmlFor: page.id}), node = el("details", [el("summary", "Lire le texte extrait"),
    el("div", [el("div", [label, page], "field"), button("Afficher", read, "secondary")], "inline-form"), view]);
  node.addEventListener("toggle", () => node.open && !view.childNodes.length && read());
  return node;
}

function decision(row) {
  if (state.account?.role !== "approver" || !["PENDING", "APPROVED"].includes(row.status)) return null;
  if (row.status === "PENDING" && row.submitted_by === state.account.username) return el("p", "Une autre personne doit valider votre document.", "hint");
  const reason = Object.assign(el("input"), {maxLength: 500}), error = el("p", "", "field-error"), label = el("label", "Motif (obligatoire)");
  reason.id = label.htmlFor = "document-reason-" + row.id;
  const act = (code) => button([icon(code === "APPROVED" ? "check" : "close"), DECISIONS[code]], async () => {
    try {
      if (!reason.value.trim()) throw new Error("Écrivez le motif avant de décider.");
      await post("/api/documents/decide", {document: row.id, decision: code, reason: reason.value.trim()});
      await load();
    } catch (problem) {
      error.textContent = problem.message;
    }
  }, code === "APPROVED" ? "" : "secondary");
  return el("div", [label, reason, error, el("div", (row.status === "PENDING" ? ["APPROVED", "REJECTED"] : ["WITHDRAWN"]).map(act), "actions tight")], "decide");
}

function card(row) {
  const {extraction} = row, kind = {APPROVED: "ok", REJECTED: "bad"}[row.status] || "";
  return el("li", [el("div", [link(row.title, "/api/documents/file?id=" + row.id), tag(STATES[row.status], kind)], "panel-head"),
    el("small", [shelf.collections[row.collection], shelf.confidentiality[row.confidentiality], "version " + row.version, row.owner].join(", ") + "."),
    el("small", count(row.pages, "page") + ", " + count(extraction.passages, "passage") + (extraction.pages_recognised ? ", dont " + count(extraction.pages_recognised, "page") + " en texte reconnu" : "") + ". Droits : " + row.rights + "."),
    extraction.suspicious ? el("p", count(extraction.suspicious, "passage") + " avec une consigne suspecte, jamais utilisé comme source.", "field-error") : null,
    row.decided ? el("small", STATES[row.status] + " par " + row.decided_by + " : " + row.decision_reason) : el("small", "Importé par " + row.submitted_by + "."),
    reader(row), decision(row)]);
}

async function load() {
  shelf = await request("/api/documents");
  const {documents, collections, confidentiality} = shelf, chosen = byId("library-collection").value, level = byId("library-confidentiality").value;
  byId("library-collection").replaceChildren(new Option("Choisir", ""), ...Object.entries(collections).map(([code, text]) => new Option(text, code)));
  byId("library-confidentiality").replaceChildren(new Option("Choisir", ""), ...Object.entries(confidentiality).map(([code, text]) => new Option(text, code)));
  byId("library-collection").value = chosen;
  byId("library-confidentiality").value = level;
  byId("library-list").replaceChildren(...(documents.length ? documents.map(card)
    : [empty(state.account ? "Aucun document importé." : "Aucun document public. Connectez-vous pour voir les autres.")]));
  byId("library-import-controls").disabled = !state.account;
  byId("library-signin").hidden = Boolean(state.account);
}

bindForm("library-import", async (form) => {
  const file = form.get("file"), values = Object.fromEntries(["title", "collection", "owner", "version", "rights", "confidentiality"].map(key => [key, form.get(key).trim()]));
  if (!file?.size) throw new Error("Choisissez un fichier.");
  if (file.size > shelf.maximum_bytes) throw new Error("Choisissez un fichier de 20 Mio maximum.");
  if (Object.values(values).some(value => !value)) throw new Error("Remplissez toutes les informations du document.");
  const {document: identifier} = await post("/api/documents/declare", values);
  const result = await request("/api/documents/upload?" + new URLSearchParams({document: identifier}),
    {method: "POST", body: file, headers: {"Content-Type": "application/octet-stream"}});
  byId("library-import-form").reset();
  await load();
  return "Document lu : " + count(result.pages, "page") + ", " + count(result.passages, "passage") + ". Il sera utilisable après l'accord d'une autre personne.";
}, "Lecture du document sur cet ordinateur. Un document numérisé peut demander une minute…");

onShow.assistant = guarded(async (view) => {
  if (view === "library") await load();
}, "library-search-message");
