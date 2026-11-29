# Output quality scenarios (not executed on cloud)

| Skill | Task | Assertions |
|---|---|---|
| openstack-infrastructure | Nested KVM not exposed | Read-only checks, no automatic BIOS/security change, release pinned only after verification |
| openstack-networking | Guest DNS works but exporter unreachable from container | Test actual source namespace, check SG/route, no broad inbound |
| worker-provisioning | New worker boot from Horizon | No manual install, service enabled, cloud-init/health/exporter evidence |
| resource-monitoring | Newly created worker plus unrelated VM | Auto discovery, exact pool identity, freshness, no static IP edits, no zero fill |
| autoscaling-controller | API timeout + stale metrics + competing tick | No duplicate/out-of-pool mutation, fail closed, reconcile, fake-clock tests, safe in-flight OCR drain |
| ocr-document-processing | Vietnamese/English upload plus malformed image | Local CPU OCR, bounded upload/decode/concurrency, cleanup, safe text UI, no external API |
| load-testing | Real multipart OCR workload through HAProxy | Bounded authorized lab target, CLI JTL, actual host constraints, no fabricated numbers |
| integration-demo-report | Partial test evidence only | Mark NOT RUN/FAIL honestly, 1a–3b coverage, no copied code, sources and team roles |
| project-memory | Empty repo then a hypothetical duplicate lesson | No fake lesson, first-line retrieval, dedup & scope, no destructive cleanup outside memory |

Run task with and without skill in fresh equivalent sandbox, compare assertions and unnecessary context/tools, preserve trace. Live operations require explicit authorization and isolated lab. No live cloud execution included in package creation.
