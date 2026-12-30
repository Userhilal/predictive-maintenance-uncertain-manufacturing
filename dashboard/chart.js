/* The charts of the pages: a line chart, a ring of counts, a histogram and a dial. Each draws received values only. Gaps stay gaps. */
import {el, number, table} from "./core.js";

export const SERIES = ["#00766c", "#1f4e79"];
const SVG = "http://www.w3.org/2000/svg";
function shape(kind, attributes, text) {
  const node = document.createElementNS(SVG, kind);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

/* Shares of a total. The parts with nothing are left out, and the numbers stand beside the ring. */
export function ring(parts, total) {
  const svg = shape("svg", {viewBox: "0 0 120 120", "aria-hidden": "true", class: "ring-art"});
  svg.append(shape("circle", {cx: 60, cy: 60, r: 50, class: "ring-track"}));
  const filled = parts.filter(([count]) => count);
  let start = 0;
  for (const [count, kind] of filled) {
    const share = 100 * count / total, gap = filled.length > 1 ? Math.min(1.2, share / 2) : 0;
    const arc = shape("circle", {cx: 60, cy: 60, r: 50, pathLength: 100, class: "ring-part " + kind, transform: "rotate(" + (start * 3.6 - 90) + " 60 60)"});
    arc.style.setProperty("--share", share - gap);
    svg.append(arc);
    start += share;
  }
  return svg;
}

/* How many vehicles have each score, from 0 to 1. The bars past the threshold carry the alert colour. */
export function histogram(target, {counts, cut, label, chosen}) {
  const width = 300, height = 116, base = 92, most = Math.max(...counts, 1), slot = width / counts.length, tip = el("div", undefined, "tip"), at = cut * width;
  const svg = shape("svg", {viewBox: "0 0 " + width + " " + height, role: "img", "aria-label": label, class: "histogram-art"});
  const size = count => count ? Math.max(2, Math.sqrt(count / most) * (base - 18)) : 0;
  counts.forEach((count, i) => {
    const middle = (i + .5) / counts.length, bar = shape("rect", {x: i * slot + 1, width: slot - 2, y: base - size(count), height: size(count), rx: 1.5, class: middle >= cut ? "bar over" : "bar"});
    bar.style.setProperty("--turn", i);
    const hit = shape("rect", {x: i * slot, width: slot, y: 0, height: base, class: "hit"});
    hit.addEventListener("pointerenter", () => {
      tip.textContent = "Score de " + number(i / counts.length, 2) + " à " + number((i + 1) / counts.length, 2) + " : " + new Intl.NumberFormat("fr").format(count) + (count > 1 ? " véhicules" : " véhicule");
      tip.hidden = false;
      tip.style.left = Math.min(Math.max((i / counts.length) * 100, 0), 52) + "%";
    });
    svg.append(bar, hit);
  });
  svg.addEventListener("pointerleave", () => { tip.hidden = true; });
  svg.append(shape("line", {x1: 0, x2: width, y1: base, y2: base, class: "axis-line"}), shape("line", {x1: at, x2: at, y1: 8, y2: base, class: "cut"}),
    shape("text", {x: at + 5, y: 15, class: "halo"}, "Seuil " + number(cut, 3)), shape("text", {x: 0, y: height - 8}, "Score 0"), shape("text", {x: width, y: height - 8, "text-anchor": "end"}, "1"));
  if (chosen !== undefined) svg.append(shape("path", {d: "M" + chosen * width + " " + (base + 2) + "l-5 9h10z", class: "pin"}));
  tip.hidden = true;
  target.replaceChildren(el("p", label, "chart-title"), el("div", [svg, tip], "plot"), el("p", "Hauteur des barres en racine carrée du nombre de véhicules, pour garder visibles les plus petites.", "hint"));
}

/* A half dial from 0 to 1 with its threshold. The needle turns from the score that was shown before. */
const turned = new WeakMap();
export function dial(target, {score, threshold, label}) {
  const angle = value => Math.PI * (1 - Math.min(Math.max(value, 0), 1)), spot = (value, r) => [(100 + Math.cos(angle(value)) * r).toFixed(2), (100 - Math.sin(angle(value)) * r).toFixed(2)];
  const arc = (from, to, r) => "M" + spot(from, r).join(" ") + "A" + r + " " + r + " 0 0 1 " + spot(to, r).join(" ");
  const svg = shape("svg", {viewBox: "0 0 200 118", role: "img", "aria-label": label, class: "dial-art"}), before = turned.get(target) ?? 0, needle = shape("g", {class: "needle"});
  svg.append(shape("path", {d: arc(0, threshold, 82), class: "dial-under"}), shape("path", {d: arc(threshold, 1, 82), class: "dial-over"}));
  for (let i = 0; i <= 10; i++) svg.append(shape("path", {d: "M" + spot(i / 10, 68).join(" ") + "L" + spot(i / 10, i % 5 ? 64 : 60).join(" "), class: "dial-tick"}));
  svg.append(shape("path", {d: "M" + spot(threshold, 92).join(" ") + "L" + spot(threshold, 70).join(" "), class: "dial-cut"}));
  needle.append(shape("path", {d: "M100 96.5L42 100L100 103.5z"}), shape("circle", {cx: 100, cy: 100, r: 8}), shape("circle", {cx: 100, cy: 100, r: 3, class: "pivot"}));
  needle.style.setProperty("--from", before * 180 + "deg");
  needle.style.setProperty("--to", Math.min(Math.max(score, 0), 1) * 180 + "deg");
  turned.set(target, score);
  svg.append(needle);
  target.replaceChildren(svg);
  return svg;
}

/* Low, central and high values on one common scale from zero. A value that is missing is said, never drawn. */
export function rangeBars(rows, format) {
  const known = rows.filter(([, value]) => value), most = Math.max(...known.map(([, value]) => value.high), 0);
  if (!known.length || !most) return null;
  return el("div", rows.map(([label, value, strong]) => {
    const track = el("div", undefined, "range-track");
    if (value) {
      const fill = el("i"), mark = el("b");
      fill.style.setProperty("--low", value.low / most);
      fill.style.setProperty("--high", value.high / most);
      mark.style.setProperty("--base", value.base / most);
      track.append(fill, mark);
      track.title = "De " + format(value.low) + " à " + format(value.high) + ", valeur centrale " + format(value.base);
    }
    return el("div", [el("span", label), track, el("strong", value ? format(value.base) : "Non fourni")], strong ? "total" : "");
  }), "ranges");
}

/* What raises (to the right) or lowers (to the left) a result, around a middle line. */
export function signedBars(rows, format) {
  const most = Math.max(...rows.map(([, value]) => Math.abs(value)), 1e-9);
  return el("div", rows.map(([label, value]) => {
    const bar = el("i", undefined, value >= 0 ? "up" : "down"), track = el("div", bar, "push");
    bar.style.width = Math.abs(value) / most * 50 + "%";
    return el("div", [el("span", label), track, el("span", format(value))]);
  }), "pushes");
}
/* Two estimates of the same quantity, one line per horizon. */
export function pairBars(rows, names, format) {
  const most = Math.max(...rows.flatMap(([, ...values]) => values), 1e-9);
  return el("div", [el("div", names.map((name, i) => {
    const swatch = el("i");
    swatch.style.background = SERIES[i];
    return el("span", [swatch, name]);
  }), "legend"), ...rows.map(([label, ...values]) => el("div", [el("span", label), el("div", values.map((value, i) => {
    const bar = el("i");
    bar.style.background = SERIES[i];
    bar.style.setProperty("--share", value / most);
    return el("div", [bar, el("small", format(value))]);
  }), "pair")], "horizon"))], "horizons");
}

/* Draw at the width of the target and again when that width changes, so that labels keep their size. */
export function lineChart(target, options) {
  let chosen = options.chosen, width = 0, first = true, place = () => {};
  target.resize?.disconnect();
  target.replaceChildren();
  const draw = () => {
    const wanted = Math.floor(target.clientWidth);
    if (!wanted || wanted === width) return;
    width = wanted;
    target.classList.toggle("tracing", first);  // The line is traced once, not at each change of width.
    first = false;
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
    if (cut < high) svg.append(shape("rect", {class: "over-zone", x: left, width: width - left - right, y: top, height: Math.max(py(cut) - top, 0)}));
    svg.append(shape("line", {class: "cut", x1: left, x2: width - right, y1: py(cut), y2: py(cut)}),
      shape("text", {class: "halo", x: left + 6, y: py(cut) - 5}, cutLabel + " " + format(cut)));
  }
  for (const item of series) {
    let path = "", open = false, area = "", began = 0;
    item.values.forEach((value, i) => {
      if (value !== null) {
        if (!open) began = px(x[i]);
        area += (open ? "L" : "M") + px(x[i]).toFixed(1) + " " + py(value).toFixed(1);
        if ((item.values[i + 1] ?? null) === null) area += "L" + px(x[i]).toFixed(1) + " " + py(low) + "L" + began.toFixed(1) + " " + py(low) + "z";
      }
      if (value !== null) path += (open ? "L" : "M") + px(x[i]).toFixed(1) + " " + py(value).toFixed(1);
      open = value !== null;
      const alone = value !== null && (item.values[i - 1] ?? null) === null && (item.values[i + 1] ?? null) === null;
      if (alone || x.length <= 8 && value !== null) {
        svg.append(shape("circle", {cx: px(x[i]), cy: py(value), r: 4, fill: item.color, stroke: "#fff", "stroke-width": 2}));
      }
    });
    if (series.length === 1) svg.append(shape("path", {d: area, fill: item.color, class: "area"}));
    svg.append(shape("path", {d: path, fill: "none", stroke: item.color, "stroke-width": 2, "stroke-linejoin": "round", pathLength: 1, class: "trace"}));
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
  const spots = series.map(item => shape("circle", {r: 4.5, fill: item.color, class: "spot", visibility: "hidden"}));
  svg.append(mark, cursor, ...spots, hit);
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
    if (cut !== undefined && series.length === 1 && series[0].values[i] !== null) tip.textContent += series[0].values[i] >= cut ? " · seuil atteint" : " · sous le seuil";
    spots.forEach((spot, k) => {
      const value = series[k].values[i];
      spot.setAttribute("visibility", value === null ? "hidden" : "visible");
      if (value === null) return;
      spot.setAttribute("cx", px(x[i]));
      spot.setAttribute("cy", py(value));
    });
    tip.hidden = false;
    const edge = width * share;
    const preferred = share > .5 ? edge - tip.offsetWidth - 8 : edge + 8;
    tip.style.left = Math.max(0, Math.min(preferred, width - tip.offsetWidth)) + "px";
  });
  hit.addEventListener("pointerleave", () => {
    for (const node of [cursor, ...spots]) node.setAttribute("visibility", "hidden");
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
