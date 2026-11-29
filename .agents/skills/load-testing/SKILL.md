---
name: load-testing
description: 'Use this skill when configuring ElasticOCR Cloud HAProxy traffic forwarding or measuring OCR under load: design or run JMeter multipart image uploads, ramp-up/down, fixed versus elastic VM experiments, throughput, p95 latency, error rate, worker distribution and host capacity (mô phỏng tải OCR, JMX, benchmark). Trigger when healthy registered workers do not share traffic or CPU stays low during uploads. Do not use for implementing OCR recognition or upload UI, scaling policy/lifecycle mutations, dynamic backend membership, or Grafana implementation.'
---

# OCR load testing and traffic

1. Read `.agents/context/contracts.md`, `ocr-workload.md`, `environment.md`; only target authorized local lab and permitted synthetic fixtures. Verify OCR API works first; app implementation belongs to `ocr-document-processing`.
2. Configure HAProxy stable frontend, `/health` check, balancing and timeouts consistent with OCR deadline. Validate config before reload; coordinate controller-owned membership. See [runbook](references/runbook.md).
3. Pilot JMeter multipart POST `/api/ocr` through HAProxy (file + language), validate HTTP/JSON, CPU load and host thermal/RAM. Use CLI JTL, ramp up/hold/down long enough for scaling; no sleep-based or `/compute` synthetic substitution. Tune actual offered load, stop if unstable.
4. Compare A fixed 1 VM vs B autoscaling 1–3 VM with same corpus, arrival profile, durations, warmup, host conditions; record actual offered/completed load and concurrency. Capture p95, throughput, error/429 rates, distribution, CPU/RAM and events. Closed-loop threads may change offered load, report this limitation or use controlled arrival profile.
5. Confirm new VM receives real OCR requests and drain does not kill active OCR; hand off controller changes to scaling skill. Save redacted evidence with fixture hashes, config, UTC and versions. Do not assert performance gain before measurement.

## Gotchas
- JMeter GUI uses resources; CLI for measurements. Do not store response text in JTL.
- A fixed backend IP bypasses scaling; compare through the same HAProxy frontend.
- CPU limits, busy responses, host throttling and OCR image complexity affect results; high requests do not imply high useful throughput.
- No public services, real personal documents or paid load-testing services.
