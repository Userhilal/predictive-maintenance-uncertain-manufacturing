/* The result of the optional picture: what was analysed, the score and its zones, and how it stands next to the readings. */
import {bullets, button, el, factList, icon, number, rate, request, say, state, table, tag, VISUAL_CLASSES} from "./core.js";

const VERDICT = {VISIBLE_ANOMALY: "warn", NO_VISIBLE_ANOMALY: "ok"};
const APPEARANCE = {NO_OBVIOUS_UNUSUAL_FEATURES: "Rien d'inhabituel", POSSIBLY_UNUSUAL: "Peut-être inhabituelle", INDETERMINATE: "Indéterminée"};
const PLACES = ["en haut", "au-dessus du centre", "sous le centre", "en bas"], SIDES = ["à gauche", "au centre gauche", "au centre droit", "à droite"];
const SEEN = {CATALOG_TRAINING_PICTURE: "Image utilisée à l'entraînement : ce résultat n'est pas un test équitable.",
  NEAR_TRAINING_PICTURE: "Image presque identique à une image d'entraînement : ce résultat n'est pas un test équitable."};

/* The three zones are the two cuts of the installed model. They are left out for a result of another version. */
function gauge(visual, service) {
  const score = visual.anomaly_score, cuts = service.package_sha256 === visual.package_sha256 ? service.anomaly_decision : null;
  const track = el("div", undefined, "gauge-track"), pointer = el("b");
  if (cuts) {
    for (const [name, from, to] of [["clear", 0, cuts.clear_below], ["unsure", cuts.clear_below, cuts.flag_from], ["flag", cuts.flag_from, 1]]) {
      const zone = el("i", undefined, name);
      zone.style.width = (to - from) * 100 + "%";
      track.append(zone);
    }
  }
  pointer.style.left = score * 100 + "%";
  track.append(pointer);
  track.setAttribute("role", "img");
  track.setAttribute("aria-label", "Score d'anomalie " + number(score, 3) + " sur une échelle de 0 à 1" +
    (cuts ? ". Aucune anomalie sous " + number(cuts.clear_below, 3) + ", anomalie à partir de " + number(cuts.flag_from, 3) : ""));
  return el("div", [el("div", [el("span", "Score d'anomalie"), el("strong", number(score, 3)), el("span", "sur 1, pas une probabilité")], "gauge-value"), track,
    el("div", [el("span", "0"), el("span", "1")], "gauge-ends"),
    cuts ? el("ul", [["clear", "Aucune anomalie, sous " + number(cuts.clear_below, 3)], ["unsure", "Non concluant entre les deux"],
      ["flag", "Anomalie, dès " + number(cuts.flag_from, 3)]].map(([name, text]) => el("li", [el("i", undefined, name), text])), "gauge-key") : null], "gauge");
}

/* The analysed square is the centre of the picture, so the map lies exactly on what the model saw. */
function stage(visual, picture) {
  const cells = visual.sensitivity, frame = el("div", undefined, "stage"), figure = el("figure", frame, "inspected");
  if (picture) frame.append(Object.assign(el("img"), {src: picture, alt: "Zone centrale de l'image analysée"}));
  else frame.append(el("p", "L'image n'est pas conservée. Seul son résultat l'est.", "hint"));
  if (!cells) {
    if (picture) figure.append(el("figcaption", "Le modèle analyse ce carré central."));
    return figure;
  }
  const flat = cells.flat(), most = Math.max(...flat.map(Math.abs)), weak = most < .01, map = el("div", undefined, "influence"), top = flat.indexOf(Math.max(...flat));
  flat.forEach((value, index) => {
    const cell = el("i", undefined, value >= 0 ? "raises" : "lowers");
    cell.style.setProperty("--part", (Math.abs(value) / Math.max(most, .05)).toFixed(3));  // A tiny effect stays pale.
    cell.title = "Masquer cette zone change le score de " + number(-value, 3);
    if (index === top && value > 0 && !weak) cell.classList.add("top");
    map.append(cell);
  });
  map.setAttribute("role", "img");
  map.setAttribute("aria-label", flat[top] > 0 && !weak ? "Zone la plus influente : " + PLACES[Math.floor(top / 4)] + ", " + SIDES[top % 4] : "Aucune zone ne pèse nettement sur le score");
  frame.append(map);
  const toggle = button("Masquer la carte", () => {
    map.hidden = !map.hidden;
    toggle.textContent = map.hidden ? "Afficher la carte" : "Masquer la carte";
  }, "secondary");
  if (picture) figure.append(tools(frame, map));
  figure.append(el("figcaption", [el("ul", [el("li", [el("i", undefined, "raises"), "Pousse vers l'anomalie"]), el("li", [el("i", undefined, "lowers"), "Pousse vers l'état normal"])], "gauge-key"), toggle]),
    el("p", (weak ? "Aucune zone ne pèse nettement : masquer une zone change le score de " + number(most, 3) + " au plus." : flat[top] > 0 ? "Zone la plus influente : " + PLACES[Math.floor(top / 4)] + ", " + SIDES[top % 4] + ". La masquer change le score de " + number(-flat[top], 3) + "." : "Aucune zone n'augmente le score.") +
      " La carte décrit le modèle, elle ne localise pas un défaut.", "hint"));
  return figure;
}

/* The original picture and the map on the same frame: a sliding border, the strength of the colours, and a closer view. */
function tools(frame, map) {
  const slider = (label, value, apply) => {
    const input = Object.assign(el("input"), {type: "range", min: "0", max: "100", value});
    input.addEventListener("input", () => apply(Number(input.value)));
    apply(value);
    return el("label", [el("span", label), input]);
  };
  const closer = button([icon("zoom"), "Agrandir"], () => {
    const on = frame.classList.toggle("closer");
    closer.lastChild.textContent = on ? "Vue entière" : "Agrandir";
    closer.setAttribute("aria-pressed", String(on));
  }, "secondary");
  frame.append(el("i", undefined, "divider"));
  frame.addEventListener("pointermove", (event) => {
    const box = frame.getBoundingClientRect();
    frame.style.setProperty("--x", ((event.clientX - box.left) / box.width * 100).toFixed(1) + "%");
    frame.style.setProperty("--y", ((event.clientY - box.top) / box.height * 100).toFixed(1) + "%");
  });
  return el("div", [slider("Image d’origine | carte", 0, value => frame.style.setProperty("--cut", value + "%")),
    slider("Intensité de la carte", 100, value => { map.style.opacity = value / 100; }), closer], "picture-tools");
}

/* The readings and the picture side by side. Each keeps its own result. */
function together({prediction, visual, fusion}) {
  const found = prediction.modes.filter(mode => ["DETECTED", "UNCERTAIN"].includes(mode.status));
  return el("section", [el("h3", "Capteurs et image"), el("div", [
    el("article", [el("span", "Capteurs"), el("strong", say(prediction.status)), found.length ? bullets(found.map(mode => mode.name + ", score " + number(mode.score, 3) + " pour un seuil de " + number(mode.threshold, 3))) : null]),
    el("article", [el("span", "Image"), el("strong", say(visual.status)), visual.label ? el("p", "Type proche : " + VISUAL_CLASSES[visual.label].toLowerCase()) : null]),
    el("article", [el("span", "Lecture commune"), el("strong", say(fusion.state)), bullets(fusion.notes)])], "both"),
  el("p", "Deux analyses indépendantes. L'image ne modifie pas ce résultat des capteurs, et les scores ne sont pas combinés.", "hint")], "together");
}

function limits(visual, service) {
  const same = service.package_sha256 === visual.package_sha256, test = same ? service.test : null, flags = test?.served_anomaly_decision, {quality} = visual;
  return el("details", [el("summary", "Limites, corpus et validation"),
    factList([["Portée", visual.limitation],
      ...(same ? [["Corpus", service.data.used_images + " images du web, dont " + service.development_images + " pour l'entraînement et " + test.images + " réservées au contrôle"],
        ["Étiquettes et droits", "Noms de dossier d'origine, non vérifiés par un expert. Droits non vérifiés."]] : []),
      ...(flags ? [["Images réservées avec anomalie", flags.anomaly_flagged + " signalées, " + flags.anomaly_cleared + " manquées, soit " + rate(test.anomaly_vs_normal.recall) + " de rappel"],
        ["Images réservées normales", flags.normal_cleared + " confirmées, " + flags.normal_flagged + " signalées à tort"],
        ["Type de défaut", "Exact pour " + rate(test.accuracy) + " des images réservées. Il n'est affiché que si son score est assez net."]] : []),
      ...(quality ? [["Qualité de cette image", "netteté " + number(quality.sharpness) + ", luminosité " + number(quality.brightness) + ", contraste " + number(quality.contrast)]] : []),
      ...(visual.scope_similarity === null ? [] : [["Ressemblance avec le corpus", number(visual.scope_similarity, 3) + " sur 1"]])]),
    visual.scores ? el("div", table("Score de chaque classe, non calibré", ["Classe", "Score"], Object.entries(visual.scores).map(([name, value]) => [VISUAL_CLASSES[name], number(value, 3)])), "table-wrap") : null,
    visual.sensitivity ? el("div", table("Variation du score quand la zone est masquée", ["", "Gauche", "Centre gauche", "Centre droit", "Droite"],
      visual.sensitivity.map((row, i) => [["Haut", "Au-dessus du centre", "Sous le centre", "Bas"][i], ...row.map(value => number(-value, 3))])), "table-wrap") : null,
    el("p", "Les mesures complètes sont dans Administration, onglet Évaluation des modèles.", "hint")]);
}

/* Only the person's own file, still held by this page, and only after an explicit agreement. */
function remoteDescription(file) {
  if (!file || !state.status?.vision.groq_upload_analysis) return null;
  const agree = Object.assign(el("input"), {type: "checkbox", id: "description-consent"}), message = el("p", undefined, "message"), result = el("div");
  message.setAttribute("role", "status");
  const run = button("Décrire l'image", async () => {
    if (!agree.checked) {
      message.textContent = "Cochez l'accord d'envoi pour cette image.";
      return;
    }
    run.disabled = true;
    message.textContent = "Envoi et description…";
    try {
      const {analysis, model} = await request("/api/vision/analyze", {method: "POST", body: file, headers: {"Content-Type": file.type, "X-Image-Cloud-Consent": "yes"}});
      result.replaceChildren(factList([["Composant visible", analysis.component], ["Observations", bullets(analysis.visible)], ["Apparence", APPEARANCE[analysis.appearance]],
        ["Interprétation provisoire", analysis.interpretation], ["Limite", analysis.limitations]]),
      el("p", "Description par " + model + ", à relire. Elle n'entre ni dans le score, ni dans le diagnostic enregistré.", "hint"));
      message.textContent = "";
    } catch (error) {
      message.textContent = error.message;
    } finally {
      agree.checked = run.disabled = false;
    }
  }, "secondary");
  return el("section", [el("h3", "Description détaillée du composant"),
    el("label", [agree, " J'autorise l'envoi de cette image à Groq pour cette description."], "check"), run, message, result], "description");
}

export function visualView(diagnosis, {picture, file}) {
  const {visual} = diagnosis, service = state.status?.platform?.inspection || {};
  const seen = SEEN[visual.picture_role];
  return [el("div", [stage(visual, picture), el("div", [
    el("div", [tag(say(visual.status), VERDICT[visual.status] || ""), seen ? tag("Image connue du modèle", "warn") : null], "verdict-tags"),
    el("p", visual.message, "lead"),
    visual.anomaly_score === null ? null : gauge(visual, service), seen ? el("p", seen, "hint") : null], "reading-side")], "visual"),
  together(diagnosis), remoteDescription(file), limits(visual, service)].filter(Boolean);
}
