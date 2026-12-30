/* One line chart for risk, sensor, survival and precision-recall plots. Gaps stay gaps. */
import {el, number, table} from "./core.js";

export const SERIES = ["#00796f", "#b8531d"];
const SVG = "http://www.w3.org/2000/svg";
function shape(kind, attributes, text) {
  const node = document.createElementNS(SVG, kind);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

/* Draw at the width of the target and again when that width changes, so that labels keep their size. */
export function lineChart(target, options) {
  let chosen = options.chosen, width = 0, place = () => {};
  target.resize?.disconnect();
  target.replaceChildren();
  const draw = () => {
    const wanted = Math.floor(target.clientWidth);
    if (!wanted || wanted === width) return;
    width = wanted;
    place = render(target, {...options, chosen}, width);
  };
  target.resize = new ResizeObserver(draw);
  target.resize.observe(target);
  draw();
  return {place(step) {
    chosen = step;
    place(step);
  }};
}

function render(target, {x, series, label, cut, cutLabel = "Seuil", chosen, onPick, format = value => number(value, 3),
  xLabel = "Pas de temps anonymisés", tipLabel = "Pas", xFormat = value => number(value, 1), top: ceiling}, width) {
  const known = series.flatMap(item => item.values).filter(value => value !== null);
  if (!known.length) {
    target.replaceChildren(el("p", "Aucune valeur enregistrée.", "hint"));
    return () => {};
  }
  const height = width < 480 ? 220 : 250, left = 60, right = 14, top = 14, bottom = 42;
  const low = Math.min(0, ...known), high = Math.max(...known, cut ?? -Infinity, ceiling ?? -Infinity, low + 1e-9);
  const first = x[0], last = x.length > 1 ? x.at(-1) : x[0] + 1;
  const px = value => left + (value - first) / (last - first) * (width - left - right);
  const py = value => height - bottom - (value - low) / (high - low) * (height - top - bottom);
  const svg = shape("svg", {viewBox: `0 0 ${width} ${height}`, width, height, role: "img", "aria-label": label});
  for (let i = 0; i <= 4; i++) {
    const value = low + (high - low) * i / 4;
    svg.append(shape("line", {class: "grid", x1: left, x2: width - right, y1: py(value), y2: py(value)}),
      shape("text", {x: left - 8, y: py(value) + 4, "text-anchor": "end"},
        Math.abs(high) >= 10000 ? new Intl.NumberFormat("fr", {notation: "compact"}).format(value) : format(value)));
  }
  // Keep the end labels even when a narrow screen cannot fit every observation.
  const labelWidth = Math.max(...[first, last].map(v => String(xFormat(v)).length * 8), 42);
  const slots = Math.max(2, Math.floor((width - left - right) / (labelWidth + 18)));
  const count = Math.min(slots, 5);
  const ticks = x.length <= Math.min(slots, 8) ? x
    : Array.from({length: count}, (_, i) => first + (last - first) * i / (count - 1));
  ticks.forEach((step, i) => svg.append(shape("text", {x: px(step), y: height - bottom + 18,
    "text-anchor": !i ? "start" : i === ticks.length - 1 ? "end" : "middle"}, xFormat(step))));
  svg.append(shape("text", {x: (left + width) / 2, y: height - 4, "text-anchor": "middle"}, xLabel));
  if (cut !== undefined) {
    svg.append(shape("line", {class: "cut", x1: left, x2: width - right, y1: py(cut), y2: py(cut)}),
      shape("text", {class: "halo", x: left + 6, y: py(cut) - 5}, cutLabel + " " + format(cut)));
  }
  for (const item of series) {
    let path = "", open = false;
    item.values.forEach((value, i) => {
      if (value !== null) path += (open ? "L" : "M") + px(x[i]).toFixed(1) + " " + py(value).toFixed(1);
      open = value !== null;
      const alone = value !== null && (item.values[i - 1] ?? null) === null && (item.values[i + 1] ?? null) === null;
      if (alone || x.length <= 8 && value !== null) {
        svg.append(shape("circle", {cx: px(x[i]), cy: py(value), r: 4, fill: item.color, stroke: "#fff", "stroke-width": 2}));
      }
    });
    svg.append(shape("path", {d: path, fill: "none", stroke: item.color, "stroke-width": 2, "stroke-linejoin": "round"}));
  }
  const mark = shape("line", {class: "chosen", y1: top, y2: height - bottom, visibility: "hidden"});
  const place = (step) => {
    mark.setAttribute("x1", px(step));
    mark.setAttribute("x2", px(step));
    mark.setAttribute("visibility", "visible");
  };
  if (chosen !== undefined) place(chosen);
  const cursor = shape("line", {class: "cursor", y1: top, y2: height - bottom, visibility: "hidden"});
  const hit = shape("rect", {class: onPick ? "hit pick" : "hit", x: left, y: top, width: width - left - right, height: height - top - bottom});
  svg.append(mark, cursor, hit);
  const tip = el("div", undefined, "tip");
  tip.hidden = true;
  const nearest = (event) => {
    const wanted = event.clientX - svg.getBoundingClientRect().left;
    let best = 0;
    x.forEach((value, i) => { if (Math.abs(px(value) - wanted) < Math.abs(px(x[best]) - wanted)) best = i; });
    return best;
  };
  hit.addEventListener("pointermove", (event) => {
    const i = nearest(event), share = px(x[i]) / width;
    cursor.setAttribute("x1", px(x[i]));
    cursor.setAttribute("x2", px(x[i]));
    cursor.setAttribute("visibility", "visible");
    tip.textContent = tipLabel + " " + xFormat(x[i]) + " · " + series.map(item =>
      (series.length > 1 ? item.name + " " : "") + (item.values[i] === null ? "absent" : format(item.values[i]))).join(" · ");
    tip.hidden = false;
    const edge = width * share;
    const preferred = share > .5 ? edge - tip.offsetWidth - 8 : edge + 8;
    tip.style.left = Math.max(0, Math.min(preferred, width - tip.offsetWidth)) + "px";
  });
  hit.addEventListener("pointerleave", () => {
    cursor.setAttribute("visibility", "hidden");
    tip.hidden = true;
  });
  if (onPick) hit.addEventListener("click", event => onPick(nearest(event)));
  const legend = series.length > 1 ? el("div", series.map((item) => {
    const swatch = el("i");
    swatch.style.background = item.color;
    return el("span", [swatch, item.name]);
  }), "legend") : null;
  const values = el("details", el("summary", "Afficher les valeurs"), "values");
  values.addEventListener("toggle", () => {
    if (values.open && values.childElementCount === 1) {
      values.append(el("div", table("", [tipLabel, ...series.map(item => item.name)], x.map((step, i) =>
        [xFormat(step), ...series.map(item => item.values[i] === null ? "absent" : format(item.values[i]))])), "table-wrap short"));
    }
  });
  target.replaceChildren(...[legend, el("div", [svg, tip], "plot"), values].filter(Boolean));
  return place;
}
