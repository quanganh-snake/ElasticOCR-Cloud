# ElasticOCR fixed vs elastic evidence report

Status: **not evaluated** until both real lab runs and raw artifacts exist. Do not paste screenshots in place of source data.

| Evidence | Fixed (one worker) | Elastic (1–3 workers) |
|---|---|---|
| Git commit / wheel SHA256 / image SHA256 | | |
| Fixture path / SHA256 / MIME / language | | |
| Load generators, version, clocks and threads | | |
| Offered requests/s (attempted) | | |
| Completed successful requests/s | | |
| Successful responses and total requests | | |
| 429 / timeout / 5xx / assertion failures | | |
| Successful latency p95 (ms) | | |
| CPU and RAM peaks per owned worker | | |
| READY worker count min/max | | |
| Nova UUID scale-out/in timestamps | | |
| Provisioning request → READY interval | | |
| HAProxy distribution and unhealthy ejection | | |
| JTL, metrics, controller events and Nova snapshots | | |

Both modes must use the same fixture SHA256, OCR config, instance flavor, JMeter client pair and load profile; mode is the only intended variable. Record observed errors, even if they weaken the comparison. JMeter closed-loop threads do not establish a fixed offered arrival rate; report observed attempt rate as well as successful throughput. A larger image beyond the upload limit demonstrates validation, not CPU-triggered scaling.

Evidence checklist:

- [ ] Both raw JTLs from each independent client and merged result retained; assertion failures visible.
- [ ] Both deployment manifests and fixture checksums retained, with no credential or document PII.
- [ ] Prometheus query-range export with timestamps and target coverage retained.
- [ ] Controller structured decision/event log and Nova inventory UUID snapshots at start, during transitions, and after cooldown retained.
- [ ] Browser `/demo` upload result and worker ID verified through the common HAProxy endpoint.
- [ ] Scale 1→2→1 on real Nova instances and drain/inflight safety verified; otherwise explicitly mark FAIL or unverified.

Use `load-testing/README.md` to create comparable runs and `scripts/summarize-experiment.py` for calculations. Attach gaps and failure reasons rather than inferring unavailable values. The current gate state is recorded in `docs/deployment-manifest.yaml`.
