# ElasticOCR fixed-versus-elastic experiment

Run JMeter 5.6+ against the **same HAProxy origin** used by `/demo` (default lab port 8080). Port 8080 is bound to loopback on the Ubuntu host; from Windows, use `ssh -N -L 8080:127.0.0.1:8080 clouddev@LAB_HOST` and set `-Jhost=127.0.0.1`. Do not publish HAProxy to the Internet. Install JMeter on the load-generator machine; keep its version, CPU and networking identical for both runs.

## Fixture and profile

Prepare a non-sensitive, legible PNG/JPEG with substantial pixel dimensions (for example 2400×3200) **at most 5 MiB and 12 megapixels**. The `tests/fixtures` samples are small functional fixtures, not a convincing heavy-image workload. You may enlarge a synthetic sample with Pillow, but record the resulting artifact and its SHA256. Check that `/api/ocr` can decode the fixture and return 200 before benchmarking. Save the same fixture path/checksum, MIME and language for both runs. Avoid real personal documents.

With a reachable JMeter binary, use an absolute image path (Windows PowerShell example):

```powershell
$Image = (Resolve-Path .\path\to\heavy.png).Path
$JMeter = 'C:\path\to\apache-jmeter\bin\jmeter.bat'
$Run = 'fixed' # then repeat with 'elastic' after resetting worker pool to one READY worker
New-Item -ItemType Directory -Force "results/$Run" | Out-Null
& $JMeter -n -t .\load-testing\elasticocr.jmx -Jhost=127.0.0.1 -Jport=8080 `
  -Jimage="$Image" -Jmime=image/png -Jlanguage=vie -Jthreads=4 -Jramp=10 `
  -Jduration=180 -Jconnect_timeout_ms=5000 -Jresponse_timeout_ms=75000 `
  -Jjmeter.save.saveservice.output_format=csv -Jjmeter.save.saveservice.timestamp_format=ms `
  -Jjmeter.save.saveservice.time=true -Jjmeter.save.saveservice.successful=true `
  -Jjmeter.save.saveservice.response_code=true -l "results/$Run/results.jtl"
```

### Two independent load generators (distributed clients)

On **client A** and **client B**, independently establish the same SSH tunnel `ssh -N -L 8080:127.0.0.1:8080 clouddev@LAB_HOST` (each tunnel is local to its client). Copy the *identical* heavy fixture and JMX to each; verify `Get-FileHash $Image -Algorithm SHA256` on **both** and record matching digests in each run manifest. Synchronize both client clocks (NTP). Launch these commands at the same UTC start time from separate machines; use the same pair of clients, per-client thread count, fixture and durations for both fixed and elastic:

```powershell
# Client A (its own machine, with $Image, $JMeter and $Run set as above)
& $JMeter -n -t .\load-testing\elasticocr.jmx -Jhost=127.0.0.1 -Jport=8080 `
  -Jimage="$Image" -Jmime=image/png -Jthreads=2 -Jramp=10 -Jduration=180 `
  -l "results/$Run/client-a.jtl"
```

```powershell
# Client B (a DIFFERENT machine, same HAProxy tunnel endpoint and fixture SHA256)
& $JMeter -n -t .\load-testing\elasticocr.jmx -Jhost=127.0.0.1 -Jport=8080 `
  -Jimage="$Image" -Jmime=image/png -Jthreads=2 -Jramp=10 -Jduration=180 `
  -l "results/$Run/client-b.jtl"
```

Set the same CSV/millisecond JTL save-service properties used in the single-client example on **both** clients (or place those properties in each client's `user.properties`). Preserve `client-a.jtl` and `client-b.jtl` as raw artifacts; merge by CSV rows without duplicating headers into `results/$Run/results.jtl` before running the summarizer. For example, in PowerShell after transferring B's JTL into A's run directory: `Import-Csv \"results/$Run/client-a.jtl\", \"results/$Run/client-b.jtl\" | Export-Csv \"results/$Run/results.jtl\" -NoTypeInformation`. The merged `load_profile.threads` is **4** (2+2), not 2; record client names and local run start/end in `deployment`. If clocks are not synchronized or the clients did not overlap, do not report a combined requests-per-second comparison.

`duration` includes ramp-up. This is a closed-loop workload: each thread sends the next image after the prior response; offered rate is *observed attempted requests per second*, **not** an independent fixed arrival rate. Increase concurrency/duration only if actual host capacity allows it; document chosen values in both manifests. HTTP 429, 504, all non-200 responses and a 200 without `status: success` are assertion failures. JTL `success` drives the reported successful throughput and p95.

For `fixed`, hold exactly one READY worker by running controller without mutation (or equivalent fixed policy); for `elastic`, start from one READY worker and enable real controller mutation, with pool maximum three. Capture time-stamped **Nova inventory snapshots** before load, during each proposed transition and after cooldown (`openstack server list --long --format json` for the owned pool), plus Prometheus READY worker count/CPU/RAM time series. Capture `journalctl -u elasticocr-controller -o cat --since '...' --until '...' > results/<mode>/events.jsonl` on the Ubuntu host. Include start/end timezone when collecting logs; copy artifacts into the run directory. An observed **1→2→1** gate requires real Nova VM creation and deletion, 2 READY workers in the Prometheus timeline, then return to 1 after drain and low-load window; a controller decision alone does not establish this. If the transition never happens, mark the gate unproven, not passed. The browser `/demo` shows per-request worker ID/timing only—no fabricated VM count or live scaling chart.

## Evidence bundle and report

For each mode, create `results/<mode>/manifest.json` matching `docs/experiment-run.schema.json` (`run_id`, `mode`, `fixture`, `load_profile`, `deployment`, `artifacts`). Paths in `artifacts` are relative to each manifest directory: `results.jtl`, `metrics.json`, `events.jsonl`. Record git commit, actual image checksum, policy configuration (same thresholds except mode), configured worker limit, lab host/version and JMeter version in `deployment`. Keep tokens, real document content and credentials out of artifacts. Confirm fixture SHA256 on the load generator before both runs; a new image invalidates comparability.

Copy the synthetic fixture into each run directory and set `fixture.path` to that
relative filename. Before publishing, verify file checksum, artifact completeness,
JTL outcome columns and credential exclusion:

```bash
uv run --locked python scripts/validate-experiment-artifacts.py results/fixed/manifest.json
uv run --locked python scripts/validate-experiment-artifacts.py results/elastic/manifest.json
```

Export Prometheus samples over each run's actual UTC timestamps (plus enough margin for the 2-minute rate window):

```bash
python scripts/export-experiment-metrics.py --prometheus http://127.0.0.1:9090 \
  --start 2026-12-13T10:00:00Z --end 2026-12-13T10:06:00Z \
  --step 15 --output results/fixed/metrics.json
python scripts/summarize-experiment.py results/fixed/manifest.json \
  results/elastic/manifest.json --output results/comparison.json
```

The comparison refuses mismatched fixture, load profile or deployment. Results contain attempted/offered rate, successful throughput, successful latency p95, error code counts, worker CPU/RAM peaks, READY worker range and **only actual** parsed scaling events. Missing evidence is listed as `evidence_gaps` (no zero-filled metrics or fabricated scaling timeline). Check exported target coverage before drawing conclusions: CPU/RAM peaks are across observed worker-node series, not a fleet average. Review raw JTL, Prometheus JSON, journald and Nova inventory alongside the summary. Keep large result artifacts outside Git.
