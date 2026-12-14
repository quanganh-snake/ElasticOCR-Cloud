"use strict";

const MAX_FILE_BYTES = 5 * 1024 * 1024;
const form = document.getElementById("ocr-form");
const image = document.getElementById("image");
const language = document.getElementById("language");
const fileDetails = document.getElementById("file-details");
const submit = document.getElementById("submit");
const status = document.getElementById("status");
const result = document.getElementById("result");
const download = document.getElementById("download");
let recognizedText = null;
let currentRequest = null;
let requestVersion = 0;

function clearResult() {
  recognizedText = null;
  download.disabled = true;
  result.textContent = "Your OCR text will appear here.";
}

function formatSize(bytes) {
  return bytes < 1024 ? `${bytes} B` : bytes < 1024 * 1024
    ? `${(bytes / 1024).toFixed(1)} KiB`
    : `${(bytes / (1024 * 1024)).toFixed(2)} MiB`;
}

function showSelectedFile() {
  requestVersion += 1;
  if (currentRequest) {
    currentRequest.abort();
    currentRequest = null;
  }
  submit.disabled = false;
  clearResult();
  const file = image.files[0];
  fileDetails.textContent = file
    ? `${file.name} · ${formatSize(file.size)} (${file.size.toLocaleString()} bytes)`
    : "No image selected.";
  status.textContent = file ? "Ready to extract text." : "Select an image to get started.";
}

image.addEventListener("change", showSelectedFile);
language.addEventListener("change", () => {
  if (image.files.length) showSelectedFile();
});

function errorMessage(code) {
  switch (code) {
    case 400:
    case 415:
      return "The image or language was not accepted. Choose a valid PNG or JPEG and try again.";
    case 413:
      return "The image exceeds the 5 MiB or 12-megapixel limit.";
    case 429:
      return "The OCR worker is busy. Please try again shortly.";
    case 504:
      return "OCR timed out. Please try again.";
    default:
      return "OCR could not be completed. Please try again later.";
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = image.files[0];
  clearResult();
  if (!file) {
    status.textContent = "Choose an image first.";
    return;
  }
  if (file.type !== "image/png" && file.type !== "image/jpeg") {
    status.textContent = "Choose a PNG or JPEG image.";
    return;
  }
  if (file.size === 0 || file.size > MAX_FILE_BYTES) {
    status.textContent = file.size === 0
      ? "The selected image is empty. Choose another image."
      : "The image is too large. Choose one no larger than 5 MiB.";
    return;
  }

  const version = ++requestVersion;
  const controller = new AbortController();
  currentRequest = controller;
  submit.disabled = true;
  status.textContent = "Recognizing text…";
  const payload = new FormData();
  payload.append("file", file);
  payload.append("language", language.value);
  try {
    const response = await fetch("/api/ocr", {
      method: "POST",
      body: payload,
      signal: controller.signal,
    });
    if (version !== requestVersion) return;
    if (!response.ok) {
      status.textContent = errorMessage(response.status);
      return;
    }
    const data = await response.json();
    if (version !== requestVersion) return;
    if (data?.status !== "success" || typeof data.text !== "string") {
      status.textContent = "The OCR response was invalid. Please try again.";
      return;
    }
    recognizedText = data.text;
    result.textContent = recognizedText;
    download.disabled = false;
    status.textContent = "OCR complete. Your text is ready to download.";
  } catch (error) {
    if (version === requestVersion && error.name !== "AbortError") {
      status.textContent = "Could not reach the OCR service. Please try again.";
    }
  } finally {
    if (version === requestVersion) {
      currentRequest = null;
      submit.disabled = false;
    }
  }
});

download.addEventListener("click", () => {
  if (recognizedText === null) return;
  const url = URL.createObjectURL(new Blob([recognizedText], { type: "text/plain;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "ocr-result.txt";
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
});
