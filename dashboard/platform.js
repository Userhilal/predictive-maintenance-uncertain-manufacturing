"use strict";

/* Manufacturing diagnosis, fleet replay, decisions and monitoring. Uses the helpers in app.js. */
const names = {
  FAILURE_DETECTED: "Failure predicted", NO_FAILURE_DETECTED: "No failure predicted", UNCERTAIN: "Uncertain",
  INSUFFICIENT_INFORMATION: "Not enough information", OUT_OF_DISTRIBUTION: "Outside the model's range",
  DETECTED: "Predicted", NOT_DETECTED: "Not predicted", ABSTAINED: "No answer given", UNSUPPORTED: "Not supported",
  VISIBLE_ANOMALY: "Visible anomaly", NO_VISIBLE_ANOMALY: "No visible anomaly", INCONCLUSIVE: "Inconclusive picture",
  POOR_QUALITY: "Poor picture quality", UNSUPPORTED_IMAGE: "Unsupported picture",
  TABULAR_ONLY: "Readings only", TABULAR_WITH_VISUAL: "Readings with a relevant picture",
  TABULAR_WITH_INCONCLUSIVE_VISUAL: "Readings with an inconclusive picture",
  POTENTIAL_CONTRADICTION: "Possible contradiction", INSUFFICIENT_EVIDENCE: "Not enough evidence",
  UNSUPPORTED_MODALITY: "A picture cannot support this finding", SCANIA: "SCANIA",
};
const guidanceRoles = {possible_cause: "Possible cause, not a diagnosis", inspection: "Recommended verification",
  action: "Maintenance action to consider"};
const say = (code) => names[code] || String(code).charAt(0) + String(code).slice(1).toLowerCase().replaceAll("_", " ");
const rate = (value) => percent.format(value);
const number = (value, digits = 0) => new Intl.NumberFormat("en", {maximumFractionDigits: digits}).format(value);
const moment = (value) => value.slice(0, 19).replace("T", " ") + " UTC";
const tag = (text, kind = "plain-state") => el("span", text, "badge " + kind);
let platform = null;
let diagnosis = null;
let evaluation = null;
let account = null;

function bullets(items) {
  const list = el("ul", undefined, "plain");
  list.append(...items.map(item => el("li", item)));
  return list;
}

function table(caption, columns, rows) {
  const node = el("table");
  const head = el("tr");
  head.append(...columns.map(column => Object.assign(el("th", column), {scope: "col"})));
  const body = el("tbody");
  for (const row of rows) {
    const line = el("tr");
    row.forEach((cell, index) => {
      const item = el(index ? "td" : "th");
      if (!index) item.scope = "row";
      item.append(cell);
      line.append(item);
    });
    body.append(line);
  }
  const header = el("thead");
  header.append(head);
  node.append(el("caption", caption), header, body);
  return node;
}

/* One line chart for risk, sensor and survival plots. Gaps stay gaps. */
const SVG = "http://www.w3.org/2000/svg";
function shape(kind, attributes, text) {
  const node = document.createElementNS(SVG, kind);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

function lineChart(target, {x, series, label, cut, chosen, onPick, format = value => number(value, 3)}) {
  const width = window.innerWidth < 780 ? 340 : 620, height = 230, left = 58, right = 12, top = 12, bottom = 40;
  const known = series.flatMap(item => item.values).filter(value => value !== null);
  if (!known.length) {
    target.replaceChildren(el("p", "No value was recorded for this sensor."));
    return;
  }
  const low = Math.min(0, ...known), high = Math.max(...known, cut ?? -Infinity, low + 1e-9);
  const first = x[0], last = x.length > 1 ? x.at(-1) : x[0] + 1;
  const px = value => left + (value - first) / (last - first) * (width - left - right);
  const py = value => height - bottom - (value - low) / (high - low) * (height - top - bottom);
  const svg = shape("svg", {viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": label});
  for (let i = 0; i <= 4; i++) {
    const value = low + (high - low) * i / 4;
    svg.append(shape("line", {class: "grid", x1: left, x2: width - right, y1: py(value), y2: py(value)}),
      shape("text", {x: left - 8, y: py(value) + 4, "text-anchor": "end"},
        Math.abs(high) >= 10000 ? new Intl.NumberFormat("en", {notation: "compact"}).format(value) : format(value)));
  }
  const ticks = x.length <= 8 ? x : [0, 1, 2, 3, 4].map(i => first + (last - first) * i / 4);
  ticks.forEach((step, i) => svg.append(shape("text", {x: px(step), y: height - bottom + 18,
    "text-anchor": !i ? "start" : i === ticks.length - 1 ? "end" : "middle"}, number(step, 1))));
  svg.append(shape("text", {x: (left + width) / 2, y: height - 4, "text-anchor": "middle"}, "Anonymized time steps"));
  if (cut !== undefined) {
    svg.append(shape("line", {class: "cut", x1: left, x2: width - right, y1: py(cut), y2: py(cut)}),
      shape("text", {class: "halo", x: left + 6, y: py(cut) - 5}, "Review threshold " + format(cut)));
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
  const mark = shape("line", {class: "chosen", y1: top, y2: height - bottom});
  const place = (step) => {
    mark.setAttribute("x1", px(step));
    mark.setAttribute("x2", px(step));
  };
  if (chosen !== undefined) {
    place(chosen);
    svg.append(mark);
  }
  const cursor = shape("line", {class: "cursor", y1: top, y2: height - bottom, visibility: "hidden"});
  const hit = shape("rect", {class: "hit", x: left, y: top, width: width - left - right, height: height - top - bottom});
  svg.append(cursor, hit);
  const tip = el("div", undefined, "tip");
  tip.hidden = true;
  const nearest = (event) => {
    const box = svg.getBoundingClientRect();
    const wanted = (event.clientX - box.left) / box.width * width;
    let best = 0;
    x.forEach((value, i) => { if (Math.abs(px(value) - wanted) < Math.abs(px(x[best]) - wanted)) best = i; });
    return best;
  };
  hit.addEventListener("pointermove", (event) => {
    const i = nearest(event), share = px(x[i]) / width;
    cursor.setAttribute("x1", px(x[i]));
    cursor.setAttribute("x2", px(x[i]));
    cursor.setAttribute("visibility", "visible");
    tip.textContent = "Step " + number(x[i], 1) + " · " + series.map(item =>
      (series.length > 1 ? item.name + " " : "") + (item.values[i] === null ? "missing" : format(item.values[i]))).join(" · ");
    tip.hidden = false;
    tip.style.left = share * 100 + "%";
    tip.style.transform = `translateX(${share > .5 ? "-105%" : "5%"})`;
  });
  hit.addEventListener("pointerleave", () => {
    cursor.setAttribute("visibility", "hidden");
    tip.hidden = true;
  });
  if (onPick) hit.addEventListener("click", event => onPick(nearest(event)));
  const plot = el("div", undefined, "plot");
  plot.append(svg, tip);
  const parts = [plot];
  if (series.length > 1) {
    const legend = el("div", undefined, "legend");
    for (const item of series) {
      const entry = el("span"), swatch = el("i");
      swatch.style.background = item.color;
      entry.append(swatch, item.name);
      legend.append(entry);
    }
    parts.unshift(legend);
  }
  target.replaceChildren(...parts);
  return {place};
}

/* Manufacturing */
function modeRow(mode) {
  const row = el("div", undefined, "mode"), head = el("div", undefined, "mode-head");
  head.append(el("strong", mode.name + " (" + mode.mode + ")"),
    tag(say(mode.status), mode.status === "DETECTED" ? "found" : mode.status === "UNCERTAIN" ? "" : "plain-state"));
  row.append(head);
  if (mode.score !== null) {
    const track = el("div", undefined, "score-track"), fill = el("div", undefined, "score-fill"),
      cut = el("div", undefined, "score-cut");
    fill.style.width = mode.score * 100 + "%";
    cut.style.left = mode.threshold * 100 + "%";
    track.append(fill, cut);
    row.append(track, el("p", "Model score " + mode.score.toFixed(3) + ", threshold " + mode.threshold.toFixed(3) + "."));
  }
  row.append(el("p", mode.limitation));
  if (mode.factors.length) {
    row.append(bullets(mode.factors.map(item => item.factor + " at " + item.value + " (typical " + item.median + ") " +
      (item.score_change >= 0 ? "raises" : "lowers") + " the score by " + Math.abs(item.score_change).toFixed(3))));
  }
  return row;
}

function guidanceBlock(item) {
  const nodes = [el("h3", diagnosis.prediction.modes.find(mode => mode.mode === item.mode).name, "guide-title")];
  if (!item.evidence.length) nodes.push(el("p", item.message));
  for (const entry of item.evidence) {
    const block = el("div", undefined, "guide"), source = el("a", entry.title + ", p. " + entry.page);
    const url = new URL(entry.source_reference);
    if (url.protocol === "https:") {
      source.href = url.href;
      source.target = "_blank";
      source.rel = "noreferrer";
    }
    block.append(el("strong", guidanceRoles[entry.role]), el("p", entry.statement), el("blockquote", entry.quote), source);
    nodes.push(block);
  }
  if (item.evidence.length) nodes.push(el("p", item.message, "minor"));
  return nodes;
}

function showEvidence() {
  const {fusion, recommendations} = diagnosis;
  byId("fusion-view").replaceChildren(el("p", say(fusion.state), "headline"), bullets(fusion.notes),
    el("p", fusion.human_inspection_recommended ? "Have a qualified person inspect the machine." : "No inspection is suggested. Keep monitoring.", "message"),
    el("p", fusion.method, "minor"));
  byId("guidance-view").replaceChildren(...(recommendations.length ? recommendations.flatMap(guidanceBlock)
    : [el("p", "No failure mode was predicted, so no guidance was looked up.")]));
}

function resetPicture() {
  byId("inspection-form").reset();
  byId("inspection-form").hidden = true;
  byId("image-choice").hidden = false;
  byId("visual-view").hidden = true;
  byId("inspection-message").textContent = "";
  byId("diagnosis-report-message").textContent = "";
}

function clearDiagnosis() {
  diagnosis = null;
  byId("modes-view").hidden = true;
  byId("modes-empty").hidden = false;
  byId("diagnosis-next").hidden = true;
}

let benchmarkRow = null;
byId("modes-example").addEventListener("change", (event) => {
  benchmarkRow = examples[event.target.value] || null;
  const form = byId("modes-form");
  for (const field of ["product_type", "air_temperature_K", "process_temperature_K", "rotational_speed_rpm", "torque_Nm", "tool_wear_min"]) {
    form.elements[field].value = benchmarkRow ? benchmarkRow.record[field] : "";
  }
  byId("modes-message").textContent = "";
  clearDiagnosis();
});
byId("modes-form").addEventListener("input", (event) => {
  if (event.target.id === "modes-example") return;
  benchmarkRow = null;
  byId("modes-example").value = "";
  clearDiagnosis();
});

bindForm("modes", async (form) => {
  clearDiagnosis();
  const row = benchmarkRow, record = {};
  for (const input of byId("modes-form").querySelectorAll("input")) {
    if (input.validity.badInput) throw new Error("Enter numbers only.");
  }
  for (const [key, value] of form) record[key] = value === "" ? null : key === "product_type" ? value : Number(value);
  diagnosis = await post("/api/manufacturing/predict", {record});
  const {prediction} = diagnosis;
  const nodes = [el("p", say(prediction.status), "headline")];
  if (prediction.missing.length) nodes.push(el("p", "Missing: " + prediction.missing.join(", ") + "."));
  if (prediction.reasons.length) nodes.push(bullets(prediction.reasons));
  if (row) {
    nodes.push(el("p", "The benchmark records " + (row.recorded_modes.join(" and ") || "no failure") + " for this row (UDI " + row.udi + ").", "message"));
  }
  nodes.push(...prediction.modes.map(modeRow));
  if (prediction.modes.length) nodes.push(el("p", prediction.score_semantics + " The dark line marks the threshold.", "minor"));
  byId("modes-view").replaceChildren(...nodes);
  byId("modes-view").hidden = false;
  byId("modes-empty").hidden = true;
  resetPicture();
  showEvidence();
  byId("diagnosis-next").hidden = false;
  return "Diagnosis " + diagnosis.id + " saved.";
});

let examples = [];
async function loadExamples() {
  examples = (await request("/api/manufacturing/examples")).examples;
  examples.forEach((row, index) => {
    const option = el("option", row.label + " (UDI " + row.udi + ")");
    option.value = index;
    byId("modes-example").append(option);
  });
}

byId("image-yes").addEventListener("click", () => {
  byId("image-choice").hidden = true;
  byId("inspection-form").hidden = false;
  byId("inspection-form").elements.component.focus();
});
byId("image-no").addEventListener("click", () => {
  byId("image-choice").hidden = true;
  byId("inspection-message").textContent = "Continuing without a picture. The report is ready to create.";
});

function showVisual(source) {
  const {visual} = diagnosis, view = byId("visual-view"), image = el("img"), detail = el("div");
  image.src = source;
  image.alt = "The inspected picture";
  detail.append(el("p", say(visual.status), "headline"), el("p", visual.message));
  if (visual.picture_role === "CATALOG_TRAINING_PICTURE") {
    detail.append(el("p", "The model may have been trained on this catalog picture, so this result is not a fair test."));
  }
  if (visual.anomaly_score !== null) detail.append(el("p", "Anomaly score " + visual.anomaly_score.toFixed(3) + ". " + visual.score_semantics, "minor"));
  if (visual.sensitivity) {
    const extra = el("details", undefined, "passages"), grid = el("div", undefined, "influence");
    const cells = visual.sensitivity.flat(), most = Math.max(...cells, 1e-9);
    for (const value of cells) {
      const cell = el("i");
      cell.style.opacity = .08 + .92 * Math.max(value, 0) / most;
      cell.title = "Score change " + value.toFixed(3);
      grid.append(cell);
    }
    extra.append(el("summary", "Which areas influenced the score"), grid,
      el("p", "Darker cells of the central crop changed the score most when hidden. This does not locate a defect."));
    detail.append(extra);
  }
  detail.append(el("p", visual.limitation, "minor"));
  view.replaceChildren(image, detail);
  view.hidden = false;
}

bindForm("inspection", async (form) => {
  const file = byId("inspection-file").files[0], catalog = byId("inspection-catalog").value, component = form.get("component");
  if (Boolean(file) === Boolean(catalog)) throw new Error("Choose one picture: a file or a catalog entry.");
  const wanted = diagnosis;
  let updated, source;
  if (file) {
    if (file.size > 4 * 1024 * 1024) throw new Error("Select an image of at most 4 MiB.");
    const preview = await request("/api/vision/upload", {method: "POST", body: file, headers: {"Content-Type": file.type}});
    updated = await request("/api/manufacturing/image?" + new URLSearchParams({diagnosis: wanted.id, component}),
      {method: "POST", body: file, headers: {"Content-Type": file.type}});
    source = preview.preview;
  } else {
    updated = await post("/api/manufacturing/catalog-image", {diagnosis: wanted.id, image_id: catalog, component});
    source = "/api/vision/preview?" + new URLSearchParams({image_id: catalog});
  }
  if (diagnosis !== wanted) return "";
  diagnosis = updated;
  showVisual(source);
  showEvidence();
  return "Picture result added to diagnosis " + diagnosis.id + ".";
});

async function loadCatalog() {
  if (!visionStatus.catalog_preview) return;
  for (const folder of ["Crack", "Misalignment", "Normal", "Surface defects", "Wear"]) {
    const group = el("optgroup");
    group.label = folder;
    const found = await request("/api/vision/search?" + new URLSearchParams({q: folder}));
    for (const row of found.references) {
      const option = el("option", row.original_reference.split("/").slice(-2).join("/"));
      option.value = row.image_id;
      group.append(option);
    }
    byId("inspection-catalog").append(group);
  }
  byId("catalog-choice").hidden = false;
}

function bindReport(id, path, payload) {
  byId(id).addEventListener("click", async () => {
    const message = byId(id + "-message");
    byId(id).disabled = true;
    try {
      const {report} = await post(path, payload());
      const link = el("a", "Open report " + report);
      link.href = "/reports/" + report;
      link.target = "_blank";
      message.replaceChildren(link);
    } catch (error) {
      message.textContent = error.message;
    } finally {
      byId(id).disabled = false;
    }
  });
}
bindReport("diagnosis-report", "/api/manufacturing/report", () => ({diagnosis: diagnosis.id}));
bindReport("fleet-report", "/api/fleet/report", () => ({evaluation: evaluation.id}));

bindForm("manuals", async (form) => {
  const data = await post("/api/manufacturing/documents", {question: form.get("question")});
  byId("manuals-view").replaceChildren(...data.evidence.map((row) => {
    const block = el("div", undefined, "guide"), link = el("a", row.title + ", p. " + row.page);
    link.href = row.source_reference;
    link.target = "_blank";
    link.rel = "noreferrer";
    block.append(link, el("p", row.snippet));
    return block;
  }));
  return data.answer;
});

/* Fleet */
let history_ = null;
let riskPlot = null;
async function loadVehicles() {
  const wanted = byId("fleet-query").value.trim();
  const data = await request("/api/fleet/vehicles?" + new URLSearchParams({q: wanted}));
  if (wanted !== byId("fleet-query").value.trim()) return;
  byId("fleet-vehicle").replaceChildren(...data.vehicles.map((row) => {
    const option = el("option", row.vehicle + " · " + row.readouts + " readouts");
    option.value = row.vehicle;
    return option;
  }));
  byId("fleet-message").textContent = data.total ? "Showing " + data.vehicles.length + " of " + whole.format(data.total) + " vehicles." : "No vehicle number starts with that.";
  if (data.total) await loadVehicle();
}

function selectStep(index) {
  byId("fleet-step").selectedIndex = index;
  riskPlot?.place(history_.steps[index]);
}

function drawSensor() {
  byId("sensor-note").textContent = "Sensor " + history_.sensor + ", as recorded. Its physical meaning is anonymized.";
  lineChart(byId("sensor-chart"), {x: history_.steps, label: "Sensor " + history_.sensor + " over time",
    series: [{name: history_.sensor, color: "#2a78d6", values: history_.values}], format: value => number(value, 2)});
}

function events(rows) {
  byId("history-view").replaceChildren(rows.length ? table("Newest last", ["Time", "Person", "Event"],
    rows.map(row => [moment(row.created), row.actor, say(row.action)])) : el("p", "Nothing has been recorded for this vehicle."));
}

async function loadVehicle() {
  const vehicle = byId("fleet-vehicle").value;
  byId("evaluation").hidden = true;
  const data = await request("/api/fleet/vehicle?" + new URLSearchParams({id: vehicle, sensor: byId("fleet-sensor").value}));
  if (vehicle !== byId("fleet-vehicle").value) return;
  history_ = data;
  byId("fleet-step").replaceChildren(...data.steps.map((step) => {
    const option = el("option", number(step, 1));
    option.value = step;
    return option;
  }));
  riskPlot = lineChart(byId("risk-chart"), {x: data.steps, label: "Risk score over time for vehicle " + vehicle,
    series: [{name: "Risk score", color: "#2a78d6", values: data.risk_scores}], cut: data.threshold,
    chosen: data.steps.at(-1), onPick: selectStep});
  selectStep(data.steps.length - 1);
  drawSensor();
  result("specs", Object.entries(data.specifications));
  events(data.events);
  byId("fleet-charts").hidden = byId("fleet-records").hidden = false;
}

const guarded = (action, message) => async () => {
  try {
    await action();
  } catch (error) {
    byId(message).textContent = error.message;
  }
};
byId("fleet-query").addEventListener("input", guarded(loadVehicles, "fleet-message"));
byId("fleet-vehicle").addEventListener("change", guarded(loadVehicle, "fleet-message"));
byId("fleet-step").addEventListener("change", event => selectStep(event.target.selectedIndex));
byId("fleet-sensor").addEventListener("change", guarded(async () => {
  const sensor = byId("fleet-sensor").value;
  const data = await request("/api/fleet/vehicle?" + new URLSearchParams({id: byId("fleet-vehicle").value, sensor}));
  if (sensor !== byId("fleet-sensor").value) return;
  history_ = data;
  drawSensor();
}, "fleet-message"));

function proposalText(proposal) {
  return {PENDING: "Proposal " + proposal.id + " is waiting for an approver.",
    SUPERSEDED: "Proposal " + proposal.id + " was replaced by a newer evaluation."}[proposal.status] ||
    "Proposal " + proposal.id + " is " + proposal.status.toLowerCase() + ".";
}

bindForm("fleet", async (form) => {
  evaluation = await post("/api/fleet/evaluate", {vehicle: Number(form.get("vehicle")), step: Number(form.get("step"))});
  const {risk, survival, remaining_time: remaining, recorded_proposal: proposal} = evaluation, measured = risk.policy_evaluation;
  byId("evaluation-title").textContent = "Vehicle " + evaluation.vehicle + " at step " + number(evaluation.observation_step, 1);
  const facts = el("dl", undefined, "result");
  for (const [label, value] of [
    ["Risk score", number(risk.score, 4) + " (threshold " + number(risk.threshold, 4) + ")"],
    ["Meaning", "Ranks vehicles by recorded repair within " + risk.horizon + " steps. Not a probability."],
    ["Readouts used", evaluation.readouts_used + " of " + evaluation.readouts_available],
    ["Missing sensor values", evaluation.missing_sensor_values + " of 105"],
    ["Rule", risk.policy + ". Academic proposal, not approved for operations."],
    ["Tested on other vehicles", measured.true_positives + " of " + measured.flagged_known + " flagged vehicles had a repair. " +
      measured.true_positives + " of " + measured.recorded_repairs + " repairs were flagged."],
  ]) {
    const line = el("div");
    line.append(el("dt", label), el("dd", value));
    facts.append(line);
  }
  byId("risk-view").replaceChildren(el("p", risk.level === "REVIEW" ? "Review suggested" : "Below the review threshold", "headline"),
    ...(evaluation.warnings.length ? [bullets(evaluation.warnings)] : []), facts);
  const plot = el("div"), beyond = remaining.beyond_observed_follow_up;
  lineChart(plot, {x: survival.horizons.map(row => row.horizon), label: "Estimated share with a recorded repair by horizon",
    series: [{name: "Cox PH", color: "#2a78d6", values: survival.horizons.map(row => row.cox_ph)},
      {name: "Weibull AFT", color: "#c2591b", values: survival.horizons.map(row => row.weibull_aft)}], format: rate});
  byId("survival-view").replaceChildren(el("p", "Median " + number(remaining.median) + " steps to a recorded repair", "headline"),
    el("p", "Range from " + number(remaining.q10) + " to " + number(remaining.q90) + " steps (10% to 90% model quantiles). " +
      "Not a time to physical failure, and not calibrated." + (beyond.length ? " Values above " + number(remaining.observed_follow_up) +
        " steps go beyond anything observed." : "")), plot,
    table("Estimated repair by horizon", ["Steps ahead", "Cox PH", "Weibull AFT"],
      survival.horizons.map(row => [String(row.horizon), rate(row.cox_ph), rate(row.weibull_aft)])));
  const view = [el("p", proposal ? proposalText(proposal) : evaluation.proposal
    ? "This step reaches the threshold, but a newer step was already evaluated, so no proposal was made."
    : "No proposal. The score is below the review threshold.")];
  if (proposal) view.push(Object.assign(el("a", "Open the Decision Center", "inline-link"), {href: "#decisions"}));
  byId("proposal-view").replaceChildren(...view);
  byId("fleet-report-message").textContent = "";
  byId("evaluation").hidden = false;
  events((await request("/api/fleet/vehicle?" + new URLSearchParams({id: evaluation.vehicle}))).events);
  return "Evaluation " + evaluation.id + " saved.";
});

/* Decisions */
function showAccount(user) {
  account = user;
  byId("login-form").hidden = Boolean(user);
  byId("account").hidden = !user;
  byId("account-name").textContent = user ? user.username + ", " + user.role : "";
  if (!user && platform_users === 0) byId("login-message").textContent = "No account exists yet. Create one with python -m src.store NAME --role approver.";
}

let platform_users = null;
function proposalCard(row) {
  const card = el("article", undefined, "panel"), head = el("div", undefined, "panel-head");
  head.append(el("h2", "Proposal " + row.id + ": inspect Component X on vehicle " + row.vehicle),
    tag(say(row.status), row.status === "PENDING" ? "" : row.status === "APPROVED" ? "ready" : "plain-state"));
  card.append(head, el("p", "Risk score " + number(row.score, 4) + " at step " + number(row.step, 1) + ", threshold " +
    number(row.threshold, 4) + ". Created " + moment(row.created) + "."));
  if (row.decision) card.append(el("p", say(row.decision) + " by " + row.decided_by + " on " + moment(row.decided) + ": " + row.decision_reason));
  if (row.status === "PENDING" && account?.role === "approver") {
    const label = el("label", "Reason (required)"), reason = el("input"), actions = el("div", undefined, "actions");
    reason.maxLength = 500;
    label.append(reason);
    for (const [decision, text, kind] of [["APPROVED", "Approve and open work order", ""], ["REJECTED", "Reject", "quiet"]]) {
      const button = el("button", text, kind);
      button.type = "button";
      button.addEventListener("click", () => act(actions, "/api/decisions/decide",
        {proposal: row.id, version: row.version, decision, reason: reason.value},
        done => "Proposal " + row.id + " " + decision.toLowerCase() + "." + (done.work_order_id ? " Work order " + done.work_order_id + " is open." : "")));
      actions.append(button);
    }
    card.append(label, actions);
  } else if (row.status === "PENDING") card.append(el("p", "Sign in as an approver to decide.", "message"));
  if (row.work_order_id) {
    const line = el("div", undefined, "actions");
    card.append(el("p", "Work order " + row.work_order_id + ": " + say(row.work_order_status), "message"), line);
    if (account) for (const status of row.next_statuses) {
      const button = el("button", {IN_PROGRESS: "Start work", DONE: "Mark done", CANCELLED: "Cancel work order"}[status], "quiet");
      button.type = "button";
      button.addEventListener("click", () => act(line, "/api/work-orders/advance", {work_order: row.work_order_id, status},
        () => "Work order " + row.work_order_id + ": " + say(status).toLowerCase() + "."));
      line.append(button);
    }
  }
  return card;
}

async function act(group, path, payload, done) {
  for (const button of group.children) button.disabled = true;
  let message;
  try {
    message = done(await post(path, payload));
  } catch (error) {
    message = error.message;
    if (payload.decision && !payload.reason.trim()) {
      for (const button of group.children) button.disabled = false;
      byId("decide-message").textContent = message;
      return;
    }
  }
  await loadDecisions();
  byId("decide-message").textContent = message;
}

async function loadDecisions() {
  const {proposals} = await request("/api/decisions");
  byId("proposal-list").replaceChildren(...(proposals.length ? proposals.map(proposalCard)
    : [el("p", "No proposal yet. Evaluate a vehicle to create one when its score reaches the threshold.")]));
}

bindForm("login", async (form) => {
  const {user} = await post("/api/login", {username: form.get("username"), password: form.get("password")});
  byId("login-form").reset();
  showAccount(user);
  await loadDecisions();
  return "Signed in.";
});
byId("logout").addEventListener("click", guarded(async () => {
  showAccount((await post("/api/logout", {})).user);
  byId("login-message").textContent = "Signed out.";
  await loadDecisions();
}, "login-message"));

/* Monitoring */
async function loadPlatform() {
  const {models, monitoring, audit} = await request("/api/platform");
  byId("registry-view").replaceChildren(table("Each package loads only if its SHA-256 matches", ["Context", "Task", "Datasets", "State", "Package SHA-256"],
    models.map(row => [row.context, row.task, row.datasets.join(", "), tag(row.loaded ? "Loaded" : "Not installed", row.loaded ? "ready" : ""), row.sha256.slice(0, 16) + "…"])));
  const counted = values => Object.entries(values).map(([key, count]) => say(key) + ": " + count).join(", ") || "None yet";
  result("monitoring", [["Predictions", counted(monitoring.predictions)], ["Diagnosis results", counted(monitoring.manufacturing_outcomes)],
    ["Fleet results", counted(monitoring.fleet_levels)], ["Proposals", counted(monitoring.proposals)],
    ["Work orders", counted(monitoring.work_orders)], ["Accounts", String(monitoring.users)]]);
  byId("audit-view").replaceChildren(el("p", audit.events + " events. " + (audit.chain_intact ? "The hash chain is intact." : "The hash chain is broken: a record was altered.")),
    audit.latest.length ? table("Latest events", ["Time", "Person", "Event", "Record"], audit.latest.map(row => [moment(row.created), row.actor, say(row.action), row.object]))
      : el("p", audit.events ? "Sign in on the Decision Center page to read the events." : "Nothing has been recorded yet."));
  const rows = [];
  const modes = platform?.manufacturing.validation?.per_mode || {};
  for (const [mode, quality] of Object.entries(modes)) {
    rows.push([mode, "F1 " + quality.f1.toFixed(2), quality.positives + " failures in the validation rows"]);
  }
  if (platform?.inspection.test) {
    const test = platform.inspection.test;
    rows.push(["Picture anomaly", "Recall " + rate(test.anomaly_vs_normal.recall), rate(test.anomaly_vs_normal.normal_correct) + " of normal pictures cleared"],
      ["Picture defect type", "Accuracy " + rate(test.accuracy), "Weak, so the type is usually withheld"]);
  }
  if (platform?.fleet.policy) {
    const rule = platform.fleet.policy.evaluation;
    rows.push(["Fleet review rule", "Precision " + rate(rule.precision), "Recall " + rate(rule.recall) + " on " + rule.recorded_repairs + " repairs"]);
    for (const [name, quality] of Object.entries(platform.fleet.survival.holdout_quality)) {
      rows.push([name.replaceAll("_", " "), "C-index " + quality.harrell_c_index.toFixed(3), "Brier " + quality.integrated_brier_score.toFixed(4)]);
    }
  }
  byId("quality-view").replaceChildren(table("Measured on rows held out of training", ["Model", "Result", "Context"], rows));
}

onShow.decisions = guarded(async () => {
  platform_users = (await request("/api/platform")).monitoring.users;
  showAccount((await request("/api/session")).user);
  await loadDecisions();
}, "decide-message");
onShow.platform = () => { if (platform) loadPlatform(); };

onStatus.push(async (state) => {
  platform = state;
  const ready = {modes: "manufacturing", manuals: "manufacturing_documents", fleet: "fleet"};
  for (const [id, key] of Object.entries(ready)) {
    const status = state?.[key]?.status || "MODEL_PACKAGE_UNAVAILABLE", available = !status.includes("UNAVAILABLE");
    badge(id + "-state", available ? {modes: "Research model ready", manuals: "Documents indexed", fleet: "Historical replay"}[id] : "Not installed", available);
    byId(id + "-controls").disabled = !available;
  }
  if (!state) return;
  for (const row of state.manufacturing_documents.documents) {
    const item = el("li"), link = el("a", row.title);
    link.href = row.source_reference;
    link.target = "_blank";
    link.rel = "noreferrer";
    item.append(link, el("small", row.page_count + " pages · " + row.license));
    byId("manuals-list").append(item);
  }
  await loadExamples();
  if (state.inspection.status !== "VISUAL_INSPECTION_AVAILABLE") {
    byId("inspection-controls").disabled = true;
    byId("inspection-message").textContent = "Picture inspection is not installed on this computer.";
  } else await loadCatalog();
  if (state.fleet.sensors) {
    byId("fleet-sensor").replaceChildren(...state.fleet.sensors.map(name => el("option", name)));
    await guarded(loadVehicles, "fleet-message")();
  }
  if (location.hash === "#platform") loadPlatform();
});

navigate(false);
loadStatus();
