"use strict";

const form = document.querySelector("#ocr-form");
const image = document.querySelector("#image");
const uploadZone = document.querySelector("#upload-zone");
const fileName = document.querySelector("#file-name");
const preview = document.querySelector("#preview-image");
const previewEmpty = document.querySelector("#preview-empty");
const imageDetails = document.querySelector("#image-details");
const button = document.querySelector("#submit");
const clearButton = document.querySelector("#clear");
const copyButton = document.querySelector("#copy");
const status = document.querySelector("#status");
const text = document.querySelector("#text");
const worker = document.querySelector("#worker");
const elapsed = document.querySelector("#elapsed");
const processing = document.querySelector("#processing");
const requestId = document.querySelector("#request-id");
const readyWorkers = document.querySelector("#ready-workers");
const vmState = document.querySelector("#vm-state");
const simulationStatus = document.querySelector("#simulation-status");
const simulationEvents = document.querySelector("#simulation-events");
const topology = document.querySelector("#topology");
const topologyStatus = document.querySelector("#topology-status");
const worker01State = document.querySelector("#worker01-state");
const vm2Branch = document.querySelector("#vm2-branch");
const vm2Empty = document.querySelector("#vm2-empty");
const vm2NodeState = document.querySelector("#vm2-node-state");
const cloudTarget = document.querySelector("#cloud-target");

let selectedFile = null;
let previewUrl = null;
let recognizedText = "";
let activeRequest = null;
let simulationTimer = null;
let simulationRun = 0;

function resetOutput() {
  recognizedText = "";
  text.textContent = "Your recognized text will appear here.";
  worker.textContent = "—";
  elapsed.textContent = "—";
  processing.textContent = "—";
  requestId.textContent = "—";
  copyButton.disabled = true;
}
function setTopology(phase, message) {
  topology.dataset.phase = phase;
  topologyStatus.textContent = message;
}

function resetSimulation() {
  simulationRun += 1;
  clearTimeout(simulationTimer);
  simulationTimer = null;
  readyWorkers.textContent = "1";
  vmState.textContent = "Baseline · no VM requested";
  simulationStatus.textContent = "Waiting for a successful OCR upload.";
  simulationEvents.replaceChildren();
  vm2Branch.hidden = true;
  vm2Empty.hidden = false;
  vm2Branch.classList.remove("is-routable");
  worker01State.textContent = "Local · ready";
  cloudTarget.textContent = "No additional VM";
  setTopology("idle", "Idle · logical routes only. This diagram is not live OpenStack or HAProxy telemetry.");
}

function renderSimulation(snapshot) {
  readyWorkers.textContent = String(snapshot.ready_workers);
  vmState.textContent = `Simulated VM: ${snapshot.vm_state}`;
  const state = snapshot.vm_state;
  vm2Branch.hidden = state === "DELETED";
  vm2Empty.hidden = state !== "DELETED";
  vm2Branch.classList.toggle("is-routable", state === "ACTIVE");
  vm2NodeState.textContent = state === "ACTIVE" ? "READY · simulated" : `${state} · simulated`;
  cloudTarget.textContent = state === "DELETED" ? "No additional VM" : `VM 02 · ${state}`;
  if (state === "BUILD") {
    setTopology("building", "Simulated Nova create: VM 02 is BUILD. The completed OCR ran on worker 01.");
  } else if (state === "ACTIVE") {
    setTopology("ready", "VM 02 simulated READY. The branch indicates capacity for future requests, not this upload.");
  } else if (state === "DELETING") {
    setTopology("deleting", "Simulated idle drain and delete: route to VM 02 is off.");
  } else {
    setTopology("idle", "Simulated VM 02 removed. Logical capacity returned to one worker.");
  }
  simulationStatus.textContent = snapshot.complete
    ? "Simulation complete: 1 → 2 → 1 ready workers. No real VM was changed."
    : "Simulation running: Nova calls below are illustrative, not real requests.";
  const rows = snapshot.events.map((event) => {
    const row = document.createElement("li");
    const api = document.createElement("code");
    const detail = document.createElement("span");
    api.textContent = `+${event.at_second}s · ${event.api}`;
    detail.textContent = event.detail;
    row.append(api, detail);
    return row;
  });
  simulationEvents.replaceChildren(...rows);
}

async function pollSimulation(id, run) {
  if (run !== simulationRun) return;
  try {
    const response = await fetch(`/demo/simulations/${encodeURIComponent(id)}`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const snapshot = await response.json();
    if (run !== simulationRun) return;
    renderSimulation(snapshot);
    if (!snapshot.complete) {
      simulationTimer = setTimeout(() => { void pollSimulation(id, run); }, 700);
    }
  } catch (error) {
    if (run === simulationRun) {
      simulationStatus.textContent = `Simulation status unavailable: ${error instanceof Error ? error.message : String(error)}`;
    }
  }
}

async function startSimulation(imageBytes, run) {
  simulationStatus.textContent = "Checking demo threshold for simulated scale-out…";
  try {
    const response = await fetch("/demo/simulations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image_bytes: imageBytes }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const snapshot = await response.json();
    if (run !== simulationRun) return;
    if (!snapshot.triggered) {
      simulationStatus.textContent = snapshot.message;
      setTopology("idle", "Below 1 MiB · no simulated Nova create; local worker remains ready.");
      return;
    }
    renderSimulation(snapshot);
    simulationTimer = setTimeout(() => { void pollSimulation(snapshot.simulation_id, run); }, 700);
  } catch (error) {
    if (run === simulationRun) {
      simulationStatus.textContent = `Simulation unavailable: ${error instanceof Error ? error.message : String(error)}`;
      setTopology("idle", "Simulation unavailable; OCR result is still real, but no VM change was confirmed.");
    }
  }
}


function selectFile(file) {
  if (!file || button.disabled) return;
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
  preview.hidden = true;
  preview.removeAttribute("src");
  previewEmpty.hidden = false;
  imageDetails.textContent = "No image";
  selectedFile = null;
  resetOutput();
  resetSimulation();
  if (!["image/png", "image/jpeg"].includes(file.type)) {
    fileName.textContent = "Unsupported file";
    status.textContent = "Only PNG and JPEG images are supported.";
    return;
  }
  selectedFile = file;
  fileName.textContent = file.name;
  imageDetails.textContent = `${(file.size / 1024).toFixed(1)} KB`;
  previewUrl = URL.createObjectURL(file);
  preview.src = previewUrl;
  preview.alt = `Preview of ${file.name}`;
  preview.hidden = false;
  previewEmpty.hidden = true;
  status.textContent = "Image ready. Select Extract text to begin.";
}

preview.addEventListener("error", () => {
  preview.hidden = true;
  previewEmpty.hidden = false;
  status.textContent = "This image cannot be previewed. Choose another file.";
});
preview.addEventListener("load", () => {
  imageDetails.textContent = `${preview.naturalWidth} × ${preview.naturalHeight} px`;
});
image.addEventListener("change", () => selectFile(image.files[0]));

for (const eventName of ["dragenter", "dragover"]) {
  uploadZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    if (!button.disabled) uploadZone.classList.add("dragging");
  });
}
for (const eventName of ["dragleave", "drop"]) {
  uploadZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    uploadZone.classList.remove("dragging");
    if (eventName === "drop") selectFile(event.dataTransfer?.files[0]);
  });
}

clearButton.addEventListener("click", () => {
  if (activeRequest) activeRequest.abort();
  activeRequest = null;
  form.reset();
  selectedFile = null;
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
  preview.hidden = true;
  preview.removeAttribute("src");
  previewEmpty.hidden = false;
  fileName.textContent = "No file selected";
  imageDetails.textContent = "No image";
  status.textContent = "Choose an image to begin.";
  button.disabled = false;
  image.disabled = false;
  resetOutput();
  resetSimulation();
});

copyButton.addEventListener("click", async () => {
  if (!recognizedText) return;
  try {
    await navigator.clipboard.writeText(recognizedText);
    status.textContent = "Text copied to clipboard.";
  } catch {
    status.textContent = "Clipboard unavailable. Select the text to copy it.";
  }
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!selectedFile || button.disabled) {
    status.textContent = "Choose a PNG or JPEG image first.";
    return;
  }
  resetOutput();
  resetSimulation();
  const uploadedBytes = selectedFile.size;
  const run = simulationRun;
  setTopology("uploading", "Uploading to the local OCR worker · the animated dashed route is illustrative.");
  worker01State.textContent = "Local · processing";
  status.textContent = "Uploading and recognizing…";
  const data = new FormData();
  data.append("file", selectedFile);
  button.disabled = true;
  image.disabled = true;
  const controller = new AbortController();
  activeRequest = controller;
  const started = performance.now();
  try {
    const response = await fetch("/api/ocr", {
      method: "POST", body: data, signal: controller.signal,
    });
    let payload;
    try {
      payload = await response.json();
    } catch {
      status.textContent = `OCR API returned an invalid response (HTTP ${response.status}).`;
      return;
    }
    requestId.textContent = payload?.request_id || "—";
    if (!response.ok || payload?.status !== "success") {
      status.textContent = payload?.error?.message || `OCR request failed (HTTP ${response.status}).`;
      return;
    }
    recognizedText = payload.text || "";
    text.textContent = recognizedText || "(No text detected)";
    copyButton.disabled = !recognizedText;
    worker.textContent = payload.worker_id || "—";
    if (typeof payload.duration_ms === "number" && Number.isFinite(payload.duration_ms)) {
      processing.textContent = `${payload.duration_ms.toFixed(0)} ms`;
    }
    status.textContent = "Recognition complete.";
    setTopology("idle", "OCR completed on worker 01. Checking whether the simulated scaling threshold applies.");
    void startSimulation(uploadedBytes, run);
  } catch (error) {
    if (controller.signal.aborted) return;
    status.textContent = `Could not reach the OCR API: ${error instanceof Error ? error.message : String(error)}`;
  } finally {
    if (activeRequest === controller) {
      elapsed.textContent = `${((performance.now() - started) / 1000).toFixed(2)} s`;
      worker01State.textContent = "Local · ready";
      if (topology.dataset.phase === "uploading") {
        setTopology("idle", "Upload finished without simulated scale-out; OCR did not complete successfully.");
      }
      activeRequest = null;
      button.disabled = false;
      image.disabled = false;
    }
  }
});
