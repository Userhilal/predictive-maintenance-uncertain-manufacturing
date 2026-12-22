"use strict";

const byId = (id) => document.getElementById(id);
const pages = {
  overview: "Overview", ai4i: "AI4I Prediction", scania: "SCANIA Survival",
  vision: "Vision Workspace", rag: "Document Assistant", review: "Decision Support",
  provenance: "Model & Data Provenance", diagnosis: "Diagnosis", manuals: "Maintenance manuals",
  fleet: "Vehicles", decisions: "Decision Center", platform: "Models and monitoring",
};
const contexts = {
  diagnosis: "Manufacturing", manuals: "Manufacturing", vision: "Manufacturing", ai4i: "Manufacturing",
  fleet: "SCANIA fleet", decisions: "SCANIA fleet", scania: "SCANIA fleet", rag: "SCANIA fleet",
};
const onShow = {};
const onStatus = [];
const labels = {
  ACADEMIC_INFERENCE_AVAILABLE: "Academic inference ready",
  MODEL_PACKAGE_UNAVAILABLE: "Model package unavailable",
  RELEASE_BLOCKED: "Release blocked",
  CATALOG_METADATA_ONLY: "Metadata only",
  DOCUMENT_INDEX_UNAVAILABLE: "Build index to enable",
  DOCUMENT_RETRIEVAL_AVAILABLE: "Indexed PDFs",
  DOCUMENT_ASSISTANT_AVAILABLE: "Groq text available",
  HUMAN_REVIEW_ONLY: "Human review only",
  UNOPENED_FOR_MODEL_EVALUATION: "Unopened for model evaluation",
  NO_BENCHMARK_ALERT: "No benchmark alert",
  REVIEW_REQUIRED: "Review required",
  INSUFFICIENT_EVIDENCE: "Insufficient evidence",
  VERIFIED_REFERENCE_ANSWER: "Reviewed reference answer",
  EVIDENCE_ONLY: "Retrieved evidence",
  ANSWERED: "Groq grounded answer",
};
const whole = new Intl.NumberFormat("en");
const percent = new Intl.NumberFormat("en", {style: "percent", maximumFractionDigits: 2});
let visionStatus = {};
const el = (tag, text, className) => {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
};

function navigate(focus) {
  const requested = location.hash.slice(1);
  const key = Object.hasOwn(pages, requested) ? requested : "overview";
  for (const name of Object.keys(pages)) {
    byId(name).hidden = name !== key;
    const link = document.querySelector("nav a[href='#" + name + "']");
    if (name === key) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  byId("location").textContent = pages[key];
  byId("context-name").textContent = contexts[key] || "Shared";
  onShow[key]?.();
  document.title = pages[key] + " · Maintenance Lab";
  if (focus) {
    byId(key + "-title").focus({preventScroll: true});
    window.scrollTo(0, 0);
  }
}
history.scrollRestoration = "manual";
document.addEventListener("click", (event) => {
  const link = event.target.closest("a[href^='#']");
  if (!link || !Object.hasOwn(pages, link.hash.slice(1)) || event.ctrlKey || event.metaKey ||
      event.altKey || event.shiftKey || event.button !== 0) return;
  event.preventDefault();
  if (location.hash !== link.hash) history.pushState(null, "", link.hash);
  navigate(true);
});
window.addEventListener("hashchange", () => {
  if (location.hash !== "#workspace") navigate(true);
});
navigate(false);

function badge(id, status, ready = false) {
  const node = byId(id);
  node.textContent = labels[status] || status;
  node.classList.toggle("ready", ready);
}

function result(id, entries) {
  const node = byId(id + "-result");
  node.replaceChildren(...entries.map(([label, value]) => {
    const wrapper = el("div");
    wrapper.append(el("dt", label), el("dd", value));
    return wrapper;
  }));
  node.hidden = entries.length === 0;
}

async function request(path, options) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) {
    const status = data.status === "REFERENCE_NOT_FOUND" ? "Image ID is absent from the catalog." : labels[data.status];
    throw new Error(data.error || status || "The local request could not be completed.");
  }
  return data;
}

function post(path, payload) {
  return request(path, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload),
  });
}

function sourceLink(row, label) {
  const link = el("a", label);
  const url = new URL(row.source_reference);
  if (url.protocol === "https:" && url.hostname === "scania.open.care.snd.se") {
    if (row.page) url.hash = "page=" + row.page;
    link.href = url.href;
    link.target = "_blank";
    link.rel = "noreferrer";
  }
  return link;
}

function showScania(source) {
  const audit = source.training_audit;
  byId("vehicle-count").textContent = whole.format(audit.vehicles);
  byId("gate-count").textContent = source.release_check.passing_candidates + " / " + source.release_check.compared_candidates;
  for (const row of audit.horizons) {
    const ratio = row.unknown / audit.vehicles;
    const bar = el("progress");
    bar.max = audit.vehicles;
    bar.value = row.unknown;
    bar.setAttribute("aria-label", "Step " + row.step + ": " + percent.format(ratio) + " unknown");
    const line = el("div", undefined, "bar-row");
    line.append(el("span", "Step " + row.step), bar, el("span", percent.format(ratio)));
    byId("scan-chart").append(line);
    const tr = el("tr");
    const heading = el("th", row.step);
    heading.scope = "row";
    tr.append(heading, el("td", whole.format(row.repairs)), el("td", whole.format(row.unknown)));
    byId("scan-data").append(tr);
  }
  result("scania", [
    ["Supported horizons", source.horizons.join(", ") + " anonymized steps"],
    ["Uncertainty", source.uncertainty],
    ["Official Test", labels[source.protected_test]],
    ["Feasibility report SHA-256", audit.report_sha256],
    ["Evidence record", audit.provenance],
  ]);
  const inference = source.research_inference;
  badge("scania-inference-state", inference ? "Research only" : "Model inputs unavailable", Boolean(inference));
  byId("scania-inference-controls").disabled = !inference;
  if (!inference) byId("scania-inference-message").textContent = "Start with the authorized SCANIA Version 2 training directory.";
  for (const context of inference?.cases || []) {
    const option = el("option", "Internal holdout · " + context.split("-").at(-1));
    option.value = context;
    byId("scania-case").append(option);
  }
}

function showCorpus(rag) {
  const available = Boolean(rag.documents?.length);
  badge("rag-state", rag.status, available);
  badge("rag-mode", rag.status, available);
  byId("rag-controls").disabled = !available;
  byId("document-count").textContent = available ? whole.format(rag.document_count) : "—";
  byId("document-pages").textContent = available ? rag.page_count + " verified pages indexed" : "Local index unavailable";
  byId("corpus-note").textContent = available
    ? (rag.model ? "Groq · " + rag.model : "Lexical search and page evidence are available. Groq generation is not active.")
    : "Build the approved SCANIA PDF index to enable document search.";
  byId("provenance-empty").hidden = available;
  for (const row of rag.documents || []) {
    const item = el("li");
    item.append(sourceLink(row, row.title), el("small", row.pages + " pages · " + row.license));
    byId("corpus").append(item);
    const record = el("li");
    record.append(sourceLink(row, row.title), el("small", row.source_owner + " · " + row.document_version),
      el("small", row.license + " · SHA-256 " + row.content_sha256));
    byId("provenance-docs").append(record);
  }
  if (available) {
    const samples = el("div", undefined, "samples");
    for (const question of ["How is the last readout selected at random in validation?", "What are the class time windows before failure?"]) {
      const button = el("button", question);
      button.type = "button";
      button.addEventListener("click", () => {
        byId("question").value = question;
        byId("question").focus();
      });
      samples.append(button);
    }
    byId("rag-empty").after(samples);
  }
}

async function loadStatus() {
  try {
    const data = await request("/api/status");
    const ai4iReady = data.ai4i.status === "ACADEMIC_INFERENCE_AVAILABLE";
    badge("ai4i-state", data.ai4i.status, ai4iReady);
    badge("scania-state", data.scania.status);
    visionStatus = data.vision;
    badge("vision-state", data.vision.catalog_preview ? "Local archive ready" : data.vision.status, true);
    byId("upload-controls").disabled = !data.vision.upload_preview;
    badge("vision-groq", data.vision.groq_upload_analysis ? "Groq · " + data.vision.model : "Groq analysis unavailable",
      data.vision.groq_upload_analysis);
    byId("ai4i-controls").disabled = !ai4iReady;
    byId("vision-controls").disabled = false;
    byId("connection").textContent = "Local service connected";
    byId("connection").classList.add("online");
    byId("prov-ai4i").textContent = data.ai4i.model + " · Mendeley DOI " + data.ai4i.source_identity.doi +
      " · CSV SHA-256 " + data.ai4i.source_identity.csv_sha256 + " · Protected G2 evaluation pending" +
      (ai4iReady ? " · Package SHA-256 " + data.ai4i.integrity_sha256 : " · H1 package unavailable");
    const providerStates = data.groq || {};
    byId("prov-groq").textContent = ["text", "vision"].map(kind => {
      const config = providerStates[kind];
      return kind + ": " + (config?.model || "model unset") + " · " +
        (config?.state || "UNAVAILABLE").replaceAll("_", " ").toLowerCase();
    }).join(" / ");
    if (!ai4iReady) byId("ai4i-message").textContent = "Start the dashboard with the verified AI4I H1 package to enable inference.";
    showScania(data.scania);
    showCorpus(data.rag);
    for (const show of onStatus) show(data.platform);
  } catch {
    byId("connection").textContent = "Local evidence service unavailable";
    for (const id of ["ai4i-state", "scania-state", "vision-state", "rag-state", "rag-mode"]) badge(id, "Unavailable");
  }
}

function bindForm(id, callback) {
  const form = byId(id + "-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const fields = new FormData(form);
    const button = form.querySelector("button[type=submit]");
    const message = byId(id + "-message");
    button.disabled = true;
    form.setAttribute("aria-busy", "true");
    message.textContent = "Working…";
    try {
      message.textContent = await callback(fields);
    } catch (error) {
      message.textContent = error.message;
    } finally {
      button.disabled = false;
      form.removeAttribute("aria-busy");
    }
  });
}

bindForm("ai4i", async (form) => {
  result("ai4i", []);
  result("review", []);
  byId("ai4i-empty").hidden = false;
  byId("review-empty").hidden = false;
  byId("probability").hidden = true;
  const record = Object.fromEntries(form);
  delete record.context;
  for (const field of Object.keys(record)) {
    if (field !== "product_type") record[field] = Number(record[field]);
  }
  const data = await post("/api/ai4i", {context_id: "ai4i:" + form.get("context"), record});
  const prediction = data.prediction;
  byId("probability").hidden = false;
  byId("ai4i-empty").hidden = true;
  byId("review-empty").hidden = true;
  byId("probability-value").textContent = percent.format(prediction.calibrated_failure_probability);
  byId("probability-meter").value = prediction.calibrated_failure_probability;
  const review = [
    ["Context", data.context_id],
    ["Review", labels[data.review.status]],
    ["Reason", data.review.reasons.join(" ")],
    ["Support warnings", prediction.support_warnings.join(", ") || "None reported"],
  ];
  const explanation = prediction.explanation ? [
    ["Raw score increases", prediction.explanation.increasing.join(", ") || "None"],
    ["Raw score decreases", prediction.explanation.decreasing.join(", ") || "None"],
  ] : [];
  result("ai4i", [
    ...review,
    ["Model", prediction.model_version],
    ["Alert threshold", percent.format(prediction.decision_threshold)],
    ["Threshold distance", percent.format(prediction.distance_to_threshold)],
    ["Model status", prediction.status],
    ["Normalized entropy", prediction.normalized_entropy.toFixed(3)],
    ["Tree dispersion", prediction.tree_dispersion.toFixed(3)],
    ...explanation,
    ["Package integrity SHA-256", data.provenance.integrity_sha256],
  ]);
  result("review", [...review, ["Action authority", "Human confirmation required"]]);
  return "Prediction ready.";
});

bindForm("scania-inference", async (form) => {
  byId("scania-prediction-table").hidden = true;
  result("scania-inference", []);
  const data = await post("/api/scania/predict", {context_id: form.get("context")});
  const rows = data.horizons.map((row) => {
    const tr = el("tr");
    const horizon = el("th", row.horizon);
    horizon.scope = "row";
    tr.append(horizon, el("td", percent.format(row.cox_ph)), el("td", percent.format(row.weibull_aft)),
      el("td", percent.format(row.between_model_spread)));
    return tr;
  });
  byId("scania-prediction").replaceChildren(...rows);
  byId("scania-prediction-table").hidden = false;
  byId("scania-prediction-table").scrollIntoView({block: "nearest"});
  result("scania-inference", [
    ["Research context", data.context_id],
    ["Missing sensor values", data.missing_sensor_values],
    ["Uncertainty", data.uncertainty],
    ["Model run", data.provenance.training_run_id],
    ["Model SHA-256", data.provenance.survival_parameters_sha256],
  ]);
  byId("review-scania-note").textContent = data.context_id + " · Uncalibrated recorded-repair risk. Operational release blocked.";
  return "Research estimates ready. No operational action is authorized.";
});

async function showReference(imageId) {
  const data = await request("/api/vision?" + new URLSearchParams({image_id: imageId}));
  if (visionStatus.catalog_preview && data.review_disposition === "RETAIN_FOR_EXPLORATORY_REFERENCE") {
    const preview = byId("vision-catalog-image");
    preview.hidden = false;
    preview.src = "/api/vision/preview?" + new URLSearchParams({image_id: imageId});
    preview.onerror = () => { preview.hidden = true; };
  }
  result("vision", [
    ["Context", data.context_id],
    ["Original reference", data.original_reference],
    ["Kaggle folder", data.original_folder_labels],
    ["Review disposition", data.review_disposition.replaceAll("_", " ").toLowerCase()],
    ["Reuse rights", data.reuse_rights],
    ["Verified failure label", data.verified_failure_label],
    ["Catalog", data.provenance],
  ]);
}

bindForm("vision", async (form) => {
  const term = form.get("image_id").trim();
  byId("vision-matches").replaceChildren();
  byId("vision-catalog-image").hidden = true;
  result("vision", []);
  if (/^[0-9a-f]{64}$/i.test(term)) {
    await showReference(term.toLowerCase());
    return "Catalog reference ready.";
  }
  const data = await request("/api/vision/search?" + new URLSearchParams({q: term}));
  byId("vision-matches").classList.toggle("gallery", Boolean(visionStatus.catalog_preview));
  for (const row of data.references) {
    const item = el("li");
    const button = el("button", row.original_reference);
    button.type = "button";
    if (visionStatus.catalog_preview) {
      const thumbnail = el("img");
      thumbnail.alt = "";
      thumbnail.loading = "lazy";
      thumbnail.src = "/api/vision/preview?" + new URLSearchParams({image_id: row.image_id});
      thumbnail.onerror = () => { thumbnail.hidden = true; };
      button.prepend(thumbnail);
    }
    button.addEventListener("click", async () => {
      byId("vision-message").textContent = "Loading reference…";
      try {
        await showReference(row.image_id);
        byId("vision-message").textContent = "Catalog reference ready.";
      } catch (error) {
        byId("vision-message").textContent = error.message;
      }
    });
    item.append(button);
    byId("vision-matches").append(item);
  }
  if (data.references.length === 0) return "No retained catalog references matched.";
  return "Showing " + data.references.length + " of " + data.total + " matching references.";
});

async function imageUpload(file, analyze) {
  if (!file?.size || file.size > 4 * 1024 * 1024) throw new Error("Select an image of at most 4 MiB.");
  const path = analyze ? "/api/vision/analyze" : "/api/vision/upload";
  const data = await request(path, {
    method: "POST", body: file,
    headers: {"Content-Type": file.type, "X-Image-Cloud-Consent": analyze ? "yes" : "no"},
  });
  if (byId("vision-file").files[0] !== file) return;
  byId("vision-upload-image").src = data.preview;
  byId("vision-upload-image").hidden = false;
  const details = [["Dimensions", data.provenance.width + " × " + data.provenance.height],
    ["Image SHA-256", data.provenance.sha256]];
  if (data.analysis) {
    details.push(["Provider", data.provider + " · " + data.model],
      ["Visible observations", data.analysis.visible.join(" ")],
      ["Visual appearance", data.analysis.appearance.replaceAll("_", " ").toLowerCase()],
      ["Tentative interpretation", data.analysis.interpretation],
      ["Limitations", data.analysis.limitations]);
    byId("review-vision-note").textContent = "Groq observations for image " + data.provenance.sha256.slice(0, 12) +
      " require human review. " + data.analysis.limitations;
  }
  result("upload", details);
}

function updateVisionConsent() {
  byId("vision-analyze").disabled = !visionStatus.groq_upload_analysis ||
    !byId("vision-file").files.length || !byId("vision-consent").checked;
}
byId("vision-consent").addEventListener("change", updateVisionConsent);
byId("vision-file").addEventListener("change", () => {
  byId("vision-consent").checked = false;
  byId("vision-upload-image").hidden = true;
  byId("upload-message").textContent = "";
  byId("review-vision-note").textContent = "Select an image to review visual evidence.";
  result("upload", []);
  updateVisionConsent();
});
bindForm("upload", async () => {
  await imageUpload(byId("vision-file").files[0], false);
  return "Sanitized local preview ready.";
});
byId("vision-analyze").addEventListener("click", async () => {
  const file = byId("vision-file").files[0];
  byId("vision-analyze").disabled = true;
  byId("vision-consent").disabled = true;
  byId("vision-file").disabled = true;
  byId("upload-message").textContent = "Waiting for Groq Vision…";
  try {
    await imageUpload(file, true);
    byId("upload-message").textContent = "Exploratory observations ready for review.";
  } catch (error) {
    byId("upload-message").textContent = error.message;
  } finally {
    byId("vision-file").disabled = false;
    byId("vision-consent").disabled = false;
    updateVisionConsent();
  }
});

bindForm("rag", async (form) => {
  const question = form.get("question").trim();
  if (!question) throw new Error("Enter a question.");
  const turn = el("div", undefined, "turn");
  const answer = el("div", "Searching approved PDF pages…", "answer");
  turn.append(el("p", question, "query"), answer);
  const chat = byId("chat");
  chat.append(turn);
  chat.scrollTop = chat.scrollHeight;
  byId("rag-empty").hidden = true;
  try {
    const data = await post("/api/rag", {question});
    answer.replaceChildren(el("strong", labels[data.status]), el("p", data.answer));
    if (data.citations.length) {
      const chips = el("div", undefined, "citations");
      for (const citation of data.citations) {
        chips.append(sourceLink(citation, citation.title.split(" — ")[0] + " · p. " + citation.page));
      }
      answer.append(chips);
      const quoted = data.citations.filter(citation => citation.quote);
      if (quoted.length) {
        const verification = el("details", undefined, "passages");
        verification.append(el("summary", "Verified supporting quotations"));
        for (const citation of quoted) {
          verification.append(el("p", "p. " + citation.page + " · " + citation.quote));
        }
        answer.append(verification);
      }
      byId("review-rag-note").textContent = "Latest answer cites " +
        data.citations.map(citation => citation.title.split(" — ")[0] + " p. " + citation.page).join(", ") +
        ". Check the source before acting.";
    }
    if (data.evidence.length) {
      const passages = el("details", undefined, "passages");
      passages.open = data.status === "EVIDENCE_ONLY";
      passages.append(el("summary", "Retrieved evidence (" + data.evidence.length + ")"));
      for (const passage of data.evidence) {
        const para = el("p");
        para.append(sourceLink(passage, passage.title.split(" — ")[0] + " · p. " + passage.page),
          document.createTextNode(" — " + passage.snippet));
        passages.append(para);
      }
      answer.append(passages);
    }
    if (byId("question").value.trim() === question) byId("question").value = "";
    chat.scrollTop = chat.scrollHeight;
    return labels[data.status];
  } catch (error) {
    answer.textContent = error.message;
    throw error;
  }
});

const impactActions = {inspection: "Inspection", monitoring: "Monitoring", repair: "Repair",
  replacement: "Replacement", expert_escalation: "Escalate to an expert"};
for (const [action, title] of Object.entries(impactActions)) {
  const row = el("tr");
  const heading = el("th", title);
  heading.scope = "row";
  row.append(heading);
  for (const [field, description] of [["direct_cost", "direct cost"], ["duration_hours", "duration in hours"],
                                     ["residual_probability", "residual probability"]]) {
    const cell = el("td");
    const input = el("input");
    input.name = action + "_" + field;
    input.type = "number";
    input.min = "0";
    input.step = "any";
    if (field === "residual_probability") input.max = "1";
    input.setAttribute("aria-label", title + " " + description);
    cell.append(input);
    row.append(cell);
  }
  byId("impact-action-inputs").append(row);
}

let latestImpact;
const numeric = (form, key) => form.get(key) === "" ? undefined : Number(form.get(key));
const prettyField = (item) => item.toLowerCase().replaceAll("_", " ");
function range(value, currency = "") {
  if (!value) return "Unavailable";
  const format = new Intl.NumberFormat("en", {maximumFractionDigits: 3});
  const suffix = currency ? " " + currency : "";
  return format.format(value.base) + suffix + (value.low === value.high ? "" :
    " (" + format.format(value.low) + "–" + format.format(value.high) + suffix + ")");
}

bindForm("impact", async (form) => {
  latestImpact = undefined;
  byId("impact-export").disabled = true;
  result("impact", []);
  byId("impact-comparison").hidden = true;
  const inputs = Object.fromEntries(["production_units_per_hour", "failure_downtime_hours",
    "downtime_cost_per_hour", "failure_direct_cost", "inspection_slots"].map(key => [key, numeric(form, key)]));
  const low = numeric(form, "failure_low");
  const high = numeric(form, "failure_high");
  if (low !== undefined || high !== undefined) {
    if ([low, high, inputs.failure_downtime_hours].includes(undefined)) throw new Error("Provide lower, base and upper downtime values.");
    inputs.failure_downtime_hours = {low, base: inputs.failure_downtime_hours, high};
  }
  const actions = {};
  for (const action of Object.keys(impactActions)) {
    const values = Object.fromEntries(["direct_cost", "duration_hours", "residual_probability"].map(
      key => [key, numeric(form, action + "_" + key)]));
    if (Object.values(values).some(value => value !== undefined)) actions[action] = values;
  }
  const policy = {};
  if (form.get("basis")) policy.basis = form.get("basis");
  if (form.get("policy_reference")) policy.reference = form.get("policy_reference");
  if (form.get("priority_order")) policy.criticality_order = form.get("priority_order").split(",");
  const maximum = numeric(form, "max_downtime_hours");
  if (maximum !== undefined) policy.max_downtime_hours = maximum;
  const cutoff = numeric(form, "priority_probability_cutoff");
  if (cutoff !== undefined) policy.priority_probability_cutoff = cutoff;
  const probability = form.has("probability_attested") ? {
    kind: "OWNER_ATTESTED_CALIBRATED", equipment_id: form.get("equipment_id").trim(),
    reference: form.get("probability_reference"), horizon: form.get("probability_horizon"),
    baseline_probability: numeric(form, "baseline_probability"),
  } : {};
  const assessment = await post("/api/decision/impact", {
    equipment_id: form.get("equipment_id"), context: form.get("context"), provenance: form.get("provenance"),
    currency: form.get("currency"), criticality: form.get("criticality") || null,
    inputs, actions, policy, probability_evidence: probability,
  });
  latestImpact = assessment;
  byId("impact-export").disabled = false;
  const {failure_impact: impact, currency} = assessment;
  result("impact", [
    ["Equipment and source", assessment.equipment_id + " · " + assessment.provenance],
    ["Context", prettyField(assessment.context)],
    ["Production units lost", range(impact.lost_production_units)],
    ["Downtime cost", range(impact.downtime_cost, currency)],
    ["Failure consequence", range(impact.additional_failure_consequence, currency)],
    ["Missing inputs", assessment.missing_inputs.map(prettyField).join(", ") || "None"],
    ["Criticality priority", assessment.priority_band ?? "No applicable rule"],
    ["Risk-based priority", prettyField(assessment.risk_priority)],
    ["Comparison order", assessment.ranking.map(action => impactActions[action]).join(" → ") || "Insufficient comparable evidence"],
    ["Range sensitivity", assessment.ranking_stable_over_ranges === null ? "Unavailable" :
      assessment.ranking_stable_over_ranges ? "Order holds across supplied bounds" : "Supplied ranges overlap"],
    ["Calculation", Object.values(assessment.formulas).join(" · ")],
    ["Approval", "Technical confirmation and human approval are required."],
  ]);
  byId("impact-comparison-rows").replaceChildren(...assessment.alternatives.map((item) => {
    const row = el("tr");
    const name = el("th", impactActions[item.action]);
    name.scope = "row";
    row.append(name, el("td", range(item.planned_cost, currency)), el("td", range(item.expected_total, currency)),
      el("td", item.constraints.concat(item.missing).map(prettyField).join(", ") || "None recorded"));
    return row;
  }));
  byId("impact-comparison").hidden = !assessment.alternatives.length;
  return assessment.status === "COMPARISON_READY" ? "Cost comparison ready for human review." : "Partial assessment. Check the missing inputs.";
});

byId("impact-export").addEventListener("click", () => {
  if (!latestImpact) return;
  const {equipment_id, provenance, policy, probability_evidence, ...summary} = latestImpact;
  if (summary.context === "OWNER_OPERATING_INPUT") {
    delete summary.inputs;
    delete summary.failure_impact;
    summary.alternatives = summary.alternatives.map(({action, constraints, missing}) => ({action, constraints, missing}));
  }
  const safe = {...summary, policy: {basis: policy.basis},
    probability_evidence: {kind: probability_evidence.kind, horizon_specified: Boolean(probability_evidence.horizon)}};
  const url = URL.createObjectURL(new Blob([JSON.stringify(safe, null, 2)], {type: "application/json"}));
  const download = el("a");
  download.href = url;
  download.download = "maintenance-assessment.json";
  download.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
