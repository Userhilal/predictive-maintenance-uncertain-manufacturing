/* Academic tools kept for traceability: original picture catalogue, external picture analysis, binary model, reserved survival cases. */
import {badge, bindForm, button, byId, el, facts, post, rate, request, say, table} from "./core.js";

let vision = {};
const LIMIT = 4 * 1024 * 1024;

async function showReference(id) {
  const data = await request("/api/vision?" + new URLSearchParams({image_id: id})), kept = data.review_disposition === "RETAIN_FOR_EXPLORATORY_REFERENCE";
  byId("vision-catalog-image").hidden = !(vision.catalog_preview && kept);
  if (vision.catalog_preview && kept) byId("vision-catalog-image").src = "/api/vision/preview?" + new URLSearchParams({image_id: id});
  facts(byId("vision-result"), [["Référence d'origine", data.original_reference], ["Dossier d'origine", data.original_folder_labels],
    ["Statut de revue", kept ? "Conservée pour exploration" : "Écartée"],
    ["Droits de réutilisation", data.reuse_rights === "UNVERIFIED" ? "Non vérifiés" : data.reuse_rights],
    ["Étiquette de panne vérifiée", ["UNVERIFIED", "UNKNOWN"].includes(data.verified_failure_label) ? "Non vérifiée" : data.verified_failure_label || "Aucune"],
    ["Catalogue", data.provenance]]);
}
bindForm("vision", async (form) => {
  const term = form.get("image_id").trim();
  byId("vision-matches").replaceChildren();
  byId("vision-catalog-image").hidden = byId("vision-result").hidden = true;
  if (/^[0-9a-f]{64}$/i.test(term)) {
    await showReference(term.toLowerCase());
    return "Référence affichée.";
  }
  const data = await request("/api/vision/search?" + new URLSearchParams({q: term}));
  byId("vision-matches").replaceChildren(...data.references.map((row) => {
    const picture = vision.catalog_preview ? Object.assign(el("img"), {alt: "", loading: "lazy", src: "/api/vision/preview?" + new URLSearchParams({image_id: row.image_id})}) : null;
    if (picture) picture.onerror = () => { picture.hidden = true; };
    return el("li", button([picture, row.original_reference], async () => {
      try {
        await showReference(row.image_id);
        byId("vision-message").textContent = "Référence affichée.";
      } catch (error) {
        byId("vision-message").textContent = error.message;
      }
    }));
  }));
  return data.references.length ? data.references.length + " références affichées sur " + data.total + "." : "Aucune référence ne correspond.";
}, "Recherche…");

bindForm("external", async () => {
  const file = byId("external-file").files[0];
  if (!file?.size || file.size > LIMIT) throw new Error("Choisissez une image de 4 Mio maximum.");
  byId("external-image").hidden = byId("external-result").hidden = true;
  const data = await request("/api/vision/analyze", {method: "POST", body: file, headers: {"Content-Type": file.type, "X-Image-Cloud-Consent": "yes"}});
  byId("external-image").src = data.preview;
  byId("external-image").hidden = false;
  byId("external-consent").checked = false;
  facts(byId("external-result"), [["Fournisseur", data.provider + ", " + data.model], ["Composant visible", data.analysis.component], ["Observations visibles", data.analysis.visible.join(" ")],
    ["Apparence", {NO_OBVIOUS_UNUSUAL_FEATURES: "Rien d'inhabituel", POSSIBLY_UNUSUAL: "Peut-être inhabituelle", INDETERMINATE: "Indéterminée"}[data.analysis.appearance]],
    ["Interprétation provisoire", data.analysis.interpretation], ["Limites", data.analysis.limitations], ["SHA-256 de l'image", data.provenance.sha256]]);
  return "Observations exploratoires à relire par une personne.";
}, "Envoi et analyse…");

bindForm("binary", async (form) => {
  byId("binary-result").hidden = true;
  const {context, ...record} = Object.fromEntries(form);
  for (const field of Object.keys(record)) if (field !== "product_type") record[field] = Number(record[field]);
  const data = await post("/api/ai4i", {context_id: "ai4i:" + context, record}), {prediction, review} = data;
  facts(byId("binary-result"), [["Probabilité calibrée de panne", rate(prediction.calibrated_failure_probability)],
    ["Seuil d'alerte", rate(prediction.decision_threshold)], ["Revue", say(review.status)], ["Motif", review.reasons.join(" ")],
    ["Avertissements", prediction.support_warnings.join(", ") || "Aucun"], ["Entropie normalisée", prediction.normalized_entropy.toFixed(3)],
    ["Dispersion des arbres", prediction.tree_dispersion.toFixed(3)],
    ...(prediction.explanation ? [["Augmentent le score", prediction.explanation.increasing.join(", ") || "Aucun"], ["Diminuent le score", prediction.explanation.decreasing.join(", ") || "Aucun"]] : []),
    ["Modèle", prediction.model_version], ["SHA-256 du paquet", data.provenance.integrity_sha256]]);
  return "Prédiction prête.";
});

bindForm("reserved", async (form) => {
  byId("reserved-table").replaceChildren();
  byId("reserved-result").hidden = true;
  const data = await post("/api/scania/predict", {context_id: form.get("context")});
  byId("reserved-table").replaceChildren(table("Réparation enregistrée avant chaque horizon, non calibrée", ["Pas anonymisés", "Cox PH", "Weibull AFT", "Écart entre modèles"],
    data.horizons.map(row => [String(row.horizon), rate(row.cox_ph), rate(row.weibull_aft), rate(row.between_model_spread)])));
  facts(byId("reserved-result"), [["Valeurs de capteur manquantes", String(data.missing_sensor_values)], ["Incertitude", data.uncertainty],
    ["Exécution du modèle", data.provenance.training_run_id], ["SHA-256 du modèle", data.provenance.survival_parameters_sha256]]);
  return "Estimations de recherche prêtes. Aucune action n'est autorisée.";
});

export function startResearch(status) {
  vision = status.vision;
  badge("vision-state", vision.catalog_preview ? "Images disponibles" : "Références seulement", vision.catalog_preview ? "ok" : "");
  const external = vision.groq_upload_analysis, binary = status.ai4i.status === "ACADEMIC_INFERENCE_AVAILABLE", reserved = status.scania.research_inference;
  badge("external-state", external ? "Disponible" : "Inactif", external ? "ok" : "");
  byId("external-form").hidden = !external;
  byId("external-note").textContent = external ? "L'image part chez Groq (" + vision.model + "). Le diagnostic industriel n'en a pas besoin."
    : "Aucun service externe n'est configuré. Le diagnostic industriel n'en a pas besoin.";
  badge("binary-state", binary ? "Disponible" : "Non installé", binary ? "ok" : "");
  byId("binary-form").hidden = !binary;
  if (!binary) byId("binary-message").textContent = "Le paquet vérifié AI4I H1 est absent de cet ordinateur.";
  badge("reserved-state", reserved ? "Disponible" : "Non configuré", reserved ? "ok" : "");
  byId("reserved-form").hidden = !reserved;
  if (!reserved) byId("reserved-message").textContent = "Lancez l'application avec le dossier d'entraînement SCANIA version 2 pour l'activer.";
  byId("reserved-case").append(...(reserved?.cases || []).map(name => new Option("Cas " + name.split("-").at(-1), name)));
}
