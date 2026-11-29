---
name: ocr-document-processing
description: 'Use this skill when implementing, reviewing, or fixing ElasticOCR Cloud document recognition: turn uploaded PNG/JPEG images into Vietnamese or English text, build the FastAPI multipart OCR endpoint or upload/download UI, integrate local Tesseract/PyTesseract, Pillow/OpenCV preprocessing, bound image size and concurrent OCR, or diagnose garbled text, missing vie/eng data, timeout, and upload validation (nhận dạng văn bản, ảnh sang chữ). Do not use for VM bootstrap alone, JMeter benchmark design, or scaling decisions.'
---

# OCR document processing

1. Read `.agents/context/ocr-workload.md` and `contracts.md`. Inspect existing app and tests; use local CPU Tesseract, no paid API. Do not expand to PDF, handwritten text, queue or database without approval.
2. Verify Tesseract version and language data; test a permitted Vietnamese and English fixture directly before integrating Python. See [implementation runbook](references/runbook.md).
3. Implement bounded multipart input, decode checks, pixel cap, concurrency semaphore and engine timeout. Use stateless per-request state; release resources and decrement in-flight on every exit. Use [API fixture](assets/ocr-response.example.json) only as example, not live evidence.
4. Add lightweight readiness, instance identity, bounded-cardinality metrics and safe UI upload/preview/TXT download. Do not log uploaded text or filenames; render OCR text as plain text, not HTML.
5. Test success in both languages, corrupt/spoofed image, oversize/pixel bomb, invalid language, timeout, busy/429, cleanup, no data leakage and readiness. Use synthetic or permitted fixtures; record normalized matching and actual timings, not fabricated accuracy. Hand off package requirements to `worker-provisioning`, traffic test to `load-testing`, metrics to `resource-monitoring`.

## Gotchas
- PyTesseract is a wrapper, not the native engine. Installed executable alone does not guarantee vie/eng traineddata.
- CPU-bound OCR must not block the async event loop; bound process/thread concurrency for 1 vCPU. Cancellation of HTTP alone may not terminate subprocess.
- Compressed bytes limit is not a decoded pixel limit; inspect dimensions safely before expensive operations.
- Never silently fall back to a commercial API or a different language. Health probes should not run expensive OCR each time.
- A single local worker cannot establish scaling performance; use measured A/B experiment separately.
