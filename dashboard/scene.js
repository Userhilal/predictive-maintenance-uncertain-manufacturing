/* The two animated drawings: the workshop machine and the truck. They are illustrations, and each one says so.
   They move only while they are visible, can be paused, and stay still when the system asks for less motion. */
import {button, el, icon} from "./core.js";
import {calm} from "./motion.js";

const SVG = "http://www.w3.org/2000/svg";
const draw = (kind, attributes = {}, children = []) => {
  const node = document.createElementNS(SVG, kind);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
};
const picture = (name, className) => Object.assign(el("img", undefined, className), {src: "/scenes/" + name + ".webp", alt: "", decoding: "async", draggable: false});

/* The visible parts of the machine, in the coordinates of its drawing (1346 x 678). */
export const PARTS = {
  cooling: ["Carcasse ventilée", [[92, 262], [214, 124], [330, 130], [286, 250], [292, 470], [318, 516], [226, 552], [120, 520], [74, 400]], [180, 330]],
  winding: ["Bobinage", [[430, 196], [500, 192], [496, 226], [436, 262], [420, 360], [440, 452], [466, 484], [446, 504], [392, 482], [356, 360], [384, 232]], [420, 214]],
  rotor: ["Rotor", [[474, 250], [606, 248], [632, 300], [632, 398], [606, 450], [474, 442], [452, 396], [450, 300]], [540, 346]],
  gears: ["Engrenages", [[822, 220], [886, 228], [952, 250], [1002, 296], [1006, 400], [968, 466], [928, 530], [850, 530], [806, 498], [752, 420], [750, 320], [782, 244]], [872, 372]],
  shaft: ["Arbre de sortie", [[1202, 336], [1312, 336], [1318, 370], [1312, 406], [1202, 406], [1190, 370]], [1262, 370]],
};
/* Wheels of the truck in the coordinates of its drawing (1360 x 678): centre, half width, half height. */
const WHEELS = [[698, 509, 21, 43], [951, 498, 13, 33], [1026, 498, 12, 31], [1175, 488, 8, 24], [1203, 488, 6.5, 21], [1223, 488, 6, 20]];

function motor(scene) {
  const zones = draw("svg", {viewBox: "0 0 1346 678", class: "zones", "aria-hidden": "true"},
    Object.entries(PARTS).map(([name, [, points]]) => draw("polygon", {points: points.map(point => point.join()).join(" "), "data-part": name})));
  const labels = el("div", Object.entries(PARTS).map(([name, [text, , [x, y]]]) => {
    const label = el("span", text, "part-label");
    label.dataset.part = name;
    // On a phone the sides of the drawing are cut: a label stays inside the part that is seen.
    label.style.left = "clamp(50% - 50cqw + 72px, " + x / 13.46 + "%, 50% + 50cqw - 72px)";
    label.style.top = y / 6.78 + "%";
    return label;
  }), "part-labels");
  scene.append(picture("motor", "plate"), el("div", undefined, "spin"), zones, labels, el("div", undefined, "scan-plane"));
}

function truck(scene) {
  const wheels = draw("svg", {viewBox: "0 0 1360 678", class: "wheels", "aria-hidden": "true"}, WHEELS.map(([x, y, rx, ry]) => {
    const holes = Array.from({length: 10}, (_, i) => draw("ellipse", {cx: 0, cy: -72, rx: 10, ry: 15, transform: "rotate(" + i * 36 + ")", class: "hole"}));
    const bolts = Array.from({length: 10}, (_, i) => draw("circle", {cx: 0, cy: -36, r: 5, transform: "rotate(" + (i * 36 + 18) + ")", class: "bolt"}));
    return draw("g", {transform: "matrix(" + rx / 100 + " 0 0 " + ry / 100 + " " + x + " " + y + ")"}, [draw("g", {class: "wheel"}, [...holes, ...bolts])]);
  }));
  const frames = [[612, 412, 170, 192], [900, 420, 96, 156], [986, 426, 82, 146]].map(([x, y, width, height], i) => {
    const frame = el("i", undefined, "lock");
    for (const [name, value, size] of [["left", x, 13.6], ["width", width, 13.6], ["top", y, 6.78], ["height", height, 6.78]]) frame.style[name] = value / size + "%";
    frame.style.setProperty("--turn", i);
    return frame;
  });
  scene.append(el("div", undefined, "hall"), el("div", [picture("truck", "plate"), wheels, el("i", undefined, "sweep"), el("i", undefined, "lamp"), el("i", undefined, "lamp far"), ...frames], "vehicle"),
    el("div", el("i"), "road"));
}

/* Only what can be seen moves. */
const watch = new IntersectionObserver(rows => rows.forEach(({target, isIntersecting}) => target.classList.toggle("offstage", !isIntersecting)));
document.addEventListener("visibilitychange", () => document.documentElement.classList.toggle("asleep", document.hidden));

let paused = localStorage.getItem("scenes") === "paused";
const controls = new Set();
function applyPause() {
  document.documentElement.classList.toggle("scenes-paused", paused || calm.matches);
  for (const control of controls) {
    control.replaceChildren(icon(paused ? "play" : "pause"));
    control.setAttribute("aria-label", paused ? "Relancer l'animation" : "Arrêter l'animation");
    control.title = control.getAttribute("aria-label");
    control.hidden = calm.matches;
  }
}
calm.addEventListener("change", applyPause);

/* Fill an element marked data-scene="motor" or data-scene="truck". */
function build(host) {
  const stage = el("div", undefined, "scene-stage"), kind = host.dataset.scene;
  stage.setAttribute("aria-hidden", "true");
  (kind === "motor" ? motor : truck)(stage);
  const control = button("", () => {
    paused = !paused;
    localStorage.setItem("scenes", paused ? "paused" : "playing");
    applyPause();
  }, "scene-pause");
  controls.add(control);
  host.classList.add("scene", "scene-" + kind);
  host.prepend(stage);
  host.append(el("span", "Illustration", "scene-note"), control);
  watch.observe(host);
  /* A light change of view under the pointer. */
  host.addEventListener("pointermove", (event) => {
    if (calm.matches || event.pointerType === "touch") return;
    const box = host.getBoundingClientRect();
    host.style.setProperty("--px", ((event.clientX - box.left) / box.width - .5).toFixed(3));
    host.style.setProperty("--py", ((event.clientY - box.top) / box.height - .5).toFixed(3));
  });
  host.addEventListener("pointerleave", () => { host.style.setProperty("--px", 0); host.style.setProperty("--py", 0); });
}
for (const host of document.querySelectorAll("[data-scene]")) build(host);
applyPause();

/* Point at a part of the machine, or at nothing. */
export function point(host, part) {
  for (const node of host.querySelectorAll("[data-part]")) node.classList.toggle("lit", node.dataset.part === part);
  host.classList.toggle("pointing", Boolean(part));
}
/* The drawn speed follows a typed speed: slower or faster than usual, without pretending to be a measurement. */
export function pace(host, share) {
  host.style.setProperty("--spin", (share === null ? .7 : 1.25 - 1.0 * Math.min(Math.max(share, 0), 1)).toFixed(2) + "s");
}
