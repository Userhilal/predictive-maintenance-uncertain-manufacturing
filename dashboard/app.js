"use strict";

const byId = (id) => document.getElementById(id);
const labels = {
  ACADEMIC_INFERENCE_AVAILABLE: "Academic inference ready",
  MODEL_PACKAGE_UNAVAILABLE: "Model package unavailable",
  RELEASE_BLOCKED: "Release blocked",
  CATALOG_METADATA_ONLY: "Metadata only",
  BLOCKED_NO_APPROVED_CORPUS: "No approved corpus",
  HUMAN_REVIEW_ONLY: "Human review only",
  UNOPENED_FOR_MODEL_EVALUATION: "Unopened for model evaluation",
  NO_BENCHMARK_ALERT: "No benchmark alert",
  REVIEW_REQUIRED: "Review required",
};

function badge(id, status, ready = false) {
  const node = byId(id + "-state");
  node.textContent = labels[status] || status;
  node.classList.toggle("ready", ready);
}

function result(id, entries) {
  const node = byId(id + "-result");
  node.replaceChildren(...entries.map(([label, value]) => {
    const wrapper = document.createElement("div");
    const name = document.createElement("dt");
    const detail = document.createElement("dd");
    name.textContent = label;
    detail.textContent = value;
    wrapper.append(name, detail);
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

async function loadStatus() {
  try {
    const data = await request("/api/status");
    const ai4iReady = data.ai4i.status === "ACADEMIC_INFERENCE_AVAILABLE";
    badge("ai4i", data.ai4i.status, ai4iReady);
    badge("scania", data.scania.status);
    badge("vision", data.vision.status, true);
    badge("rag", data.rag.status);
    badge("review", data.decision_support.status);
    byId("ai4i-controls").disabled = !ai4iReady;
    byId("vision-controls").disabled = false;
    byId("connection").textContent = "Connected to the local evidence service.";
    if (!ai4iReady) {
      byId("ai4i-message").textContent = "Start the dashboard with the verified AI4I H1 package to enable inference.";
    }
    result("scania", [
      ["Supported horizons", data.scania.horizons.join(", ") + " " + data.scania.unit],
      ["Joint validation gate", data.scania.release_check.passing_candidates + " of " +
        data.scania.release_check.compared_candidates + " candidates passed"],
      ["Uncertainty", data.scania.uncertainty],
      ["Official Test", labels[data.scania.protected_test]],
      ["Evidence record", data.scania.provenance],
    ]);
  } catch (error) {
    byId("connection").textContent = "Local evidence service unavailable. Reload to retry.";
    for (const id of ["ai4i", "scania", "vision", "rag", "review"]) badge(id, "Unavailable");
  }
}

function bindForm(id, callback) {
  const form = byId(id + "-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const fields = new FormData(form);
    const button = form.querySelector("button");
    const message = byId(id + "-message");
    result(id, []);
    button.disabled = true;
    message.textContent = "Working…";
    try {
      result(id, await callback(fields));
      message.textContent = "Result ready.";
    } catch (error) {
      message.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
}

bindForm("ai4i", async (form) => {
  const record = Object.fromEntries(form);
  delete record.context;
  for (const field of Object.keys(record)) {
    if (field !== "product_type") record[field] = Number(record[field]);
  }
  const data = await request("/api/ai4i", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({context_id: "ai4i:" + form.get("context"), record}),
  });
  const prediction = data.prediction;
  return [
    ["Context", data.context_id],
    ["Model", prediction.model_version],
    ["Frozen release status", data.status],
    ["Failure probability", (prediction.calibrated_failure_probability * 100).toFixed(2) + "%"],
    ["Normalized entropy", prediction.normalized_entropy.toFixed(3)],
    ["Tree dispersion", prediction.tree_dispersion.toFixed(3)],
    ["Support warnings", prediction.support_warnings.join(", ") || "None reported"],
    ["Review", labels[data.review.status]],
    ["Reason", data.review.reasons.join(" ")],
    ["Package integrity SHA-256", data.provenance.integrity_sha256],
  ];
});

bindForm("vision", async (form) => {
  const data = await request("/api/vision?" + new URLSearchParams(form));
  return [
    ["Context", data.context_id],
    ["Original reference", data.original_reference],
    ["Kaggle folder", data.original_folder_labels],
    ["Reuse rights", data.reuse_rights],
    ["Verified failure label", data.verified_failure_label],
    ["Catalog", data.provenance],
  ];
});

loadStatus();
