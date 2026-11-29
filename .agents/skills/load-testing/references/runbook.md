# OCR load testing runbook

Validate `haproxy -c -f <config>` before reload; check `/health`, `/instance`, and actual OCR worker identity. Keep controller ownership of dynamic membership. Timeouts must allow bounded OCR and upload overhead; never set unlimited timeout.

JMeter: HTTP Request Defaults lab host/port, Thread Group or supported arrival profile, HTTP POST `/api/ocr` with multipart/form-data enabled, Files Upload path from a permitted fixture, parameter name `file`, MIME `image/png` or `image/jpeg`, regular parameter `language=vie` or `eng`. Use JSON assertions for success, worker identity and known fixture text (avoid logging text), timeouts, JTL summary. Do not manually override multipart boundary. Use fixture manifest hashes; avoid remote URLs. Parameterize via `__P` where configured in JMX.

```bash
jmeter -n -t <plan.jmx> -Jhost=<lab-host> -Jport=8080 -Jthreads=<pilot-threads> -l <new-results.jtl> -e -o <new-empty-report-dir>
```

Replace placeholders; no JMX implementation is shipped. Pilot from low load; hold enough for CPU window, readiness and cooldown. Ramp down and observe scale-in. Stop on host thermal throttling/swap or agreed error limit. Compare fixed 1 VM vs auto scaling with identical corpus/arrival schedule and warm-up; if closed-loop report actual arrivals and limitation. Save UTC JTL without response bodies, throughput, p95, errors/429, worker distribution, CPU host/guest, scale timeline. Do not claim linear speedup on a single physical CPU. Check OCR requests complete during drain and new backend actually processes documents.

Docs: https://jmeter.apache.org/usermanual/ ; https://docs.haproxy.org/ .
