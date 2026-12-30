/* People, tools and parts declared by hand. The software supposes neither a stock nor working hours. */
import {bindForm, button, byId, el, empty, guarded, icon, link, moment, number, post, request, state, table, tag} from "./core.js";
import {forgetResources} from "./planning.js";

const KINDS = {PERSON: "Personne ou équipe", TOOL: "Outil", PART: "Pièce"};
const place = ({with: key, start, hours}) => key.replace(/^work_order:/, "ordre nº ").replace(/^proposal:/, "proposition nº ") + (start ? ", " + moment(start) + ", " + number(hours, 1) + "\u00a0h" : ", sans date");
let version = 0;

function edit(row) {
  version = row ? row.version : 0;
  for (const [id, value] of [["name", row?.name], ["kind", row?.kind], ["quantity", row?.quantity], ["note", row?.note]]) byId("r-" + id).value = value ?? "";
  byId("r-name").readOnly = Boolean(row);
  byId("resources-title").textContent = row ? "Modifier : " + row.name : "Déclarer une ressource";
  byId("resources-new").hidden = !row;
  if (row) byId("r-quantity").focus();
}
byId("resources-new").addEventListener("click", () => edit(null));

/* Declared quantity against the requests in progress. Without a declared comparison, the cell stays empty. */
function share(row) {
  if (row.left === null) return "—";
  const asked = row.quantity - row.left, bar = el("i", undefined, "stock-bar" + (row.left < 0 ? " short" : row.left === 0 ? " last" : ""));
  bar.style.setProperty("--share", row.quantity ? Math.min(asked / row.quantity, 1) : asked ? 1 : 0);
  bar.title = asked + " demandée(s) sur " + row.quantity;
  return el("div", [row.left < 0 ? tag("Manque " + -row.left, "bad") : row.left === 0 ? tag("0", "warn") : el("strong", String(row.left)), bar], "stock-cell");
}
const KIND_ICONS = {PERSON: "person", TOOL: "wrench", PART: "stock"};
function draw(rows) {
  forgetResources();
  byId("resources-view").replaceChildren(rows.length ? table("", ["Ressource", "Type", "Quantité", "Besoins en cours", "Reste", "Remarque", ""], rows.map(row => [
    el("span", [icon(KIND_ICONS[row.kind]), row.name], "with-icon"), KINDS[row.kind], String(row.quantity), row.needed_by.length ? el("ul", row.needed_by.map(item => el("li", place(item))), "plain") : "Aucun",
    share(row), row.note || "—",
    button("Modifier", () => edit(row), "link-button")])) : empty("Aucune ressource déclarée. Ajoutez vos techniciens, vos outils et vos pièces : le planning vérifiera alors leur disponibilité."));
}

export const showResources = guarded(async () => {
  byId("resources-form").hidden = !state.account;
  edit(null);
  if (!state.account) {
    byId("resources-view").replaceChildren(empty("Connectez-vous pour voir et déclarer les ressources.", link("Retour aux propositions", "#decisions/pending")));
    return;
  }
  draw((await request("/api/resources")).resources);
}, "resources-message");

bindForm("resources", async (form) => {
  const quantity = Number(form.get("quantity"));
  if (!form.get("name").trim() || !form.get("kind") || form.get("quantity") === "" || !Number.isInteger(quantity)) throw new Error("Indiquez un nom, un type et une quantité entière.");
  const name = form.get("name").trim(), {resources} = await post("/api/resources/save", {name, kind: form.get("kind"), quantity, note: form.get("note").trim() || null, version});
  draw(resources);
  edit(null);
  return "Ressource enregistrée : " + name + ".";
}, "Enregistrement…");
