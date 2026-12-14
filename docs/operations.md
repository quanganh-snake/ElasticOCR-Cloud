# ElasticOCR lab operations

For a step-by-step environment checklist and both local-preview and OpenStack
demo commands, see [demo-setup.md](demo-setup.md).

The browser preview is served at `http://<lab-host>:8080/demo` through the same HAProxy endpoint as `/api/ocr`. The default HAProxy bind is loopback: on the Ubuntu host use `http://127.0.0.1:8080/demo`; on Windows use an SSH local tunnel (`ssh -L 8080:127.0.0.1:8080 <ubuntu-host>`) and open `http://127.0.0.1:8080/demo`. Replace `<ubuntu-host>` with the address from the local lab, not a guessed public URL. Do not bind HAProxy to a public interface without TLS, access control, and a restricted security group: uploads can contain private documents.

The application contract UI is `http://127.0.0.1:8080/`: upload PNG/JPEG (up to 5 MiB and 12 megapixels), choose `vie` or `eng`, then download the recognized text as TXT. `/demo` remains a separate illustrative preview. `GET /health` requires the configured Tesseract language data; `GET /instance` returns the worker identity. Keep `/metrics` on the restricted lab network. An unavailable OCR engine returns 503 rather than an apparently healthy application.

## Start and gates

1. Start the Ubuntu/DevStack lab and run `./run-openstack-smoke-test.sh` on the Ubuntu host. Source the `demo` project credentials **outside Git**. Confirm project, image, flavor, network, keypair and security group match `docs/deployment-manifest.example.yaml`.
2. On Ubuntu install `python3-venv` and `python3-yaml` for the versioned artifact builder; stage a wheel, pinned requirements and worker unit with `./scripts/bootstrap-worker-image.sh --prepare-host`, verify checksums and artifact HTTP service. Create a worker with `./scripts/smoke-worker-provision.sh`; set `ELASTICOCR_WORKER_ENDPOINT=http://<worker-FIP>:8000` and `ELASTICOCR_SSH_KEY` to its authorized lab key, then run `./scripts/smoke-elasticocr.sh worker` to check OCR fixture checksum and temp cleanup. SSH is for inspection only; never install software manually inside a worker.
3. Run `./scripts/deploy-observability.sh --deploy` once and `--check` thereafter. Inspect Prometheus `/api/v1/targets`, Grafana dashboard and HAProxy socket before enabling mutation.
4. Deploy controller in observe mode first (`./scripts/deploy-controller.sh --mode observe`): it reconciles READY-owned workers into HAProxy but never creates/deletes VMs. Inspect structured decisions, inventory ownership and metrics freshness/coverage. Create a second owned worker using the provisioning smoke, then run `./scripts/smoke-elasticocr.sh discovery` and `load-balancer`; return to one worker. Enable elastic mode only after these checks and run `./scripts/smoke-elasticocr.sh scale-cycle` if a real lab is reachable.
5. Open `/demo` via the tunnel. In the left tools sidebar choose or drop a known PNG/JPEG, then select **Extract text**; on the right verify the source preview, recognized text, worker ID and request timings. **Copy text** copies only the recognized result; **Clear workspace** resets both panels and aborts an in-flight browser request. An image larger than the configured limit is a rejection, **not** evidence for scale-out. Use a large but permitted fixture and multiple clients for CPU-based scaling; retain each client's raw JTL and Prometheus/Nova timelines. See `load-testing/README.md`.

### Demo-only OpenStack scaling simulation

The `/demo` panel starts a **separate, stateless simulation** only after a successful
OCR response for a PNG/JPEG of at least 1 MiB (and below the worker upload limit).
The browser posts its byte count to `/demo/simulations` and polls the returned
time-limited ID; any worker behind HAProxy can reconstruct the same timeline if
their clocks are synchronized. The ID expires after two minutes.
The panel labels illustrative Nova `POST /servers`, `GET /servers/{id}` and
`DELETE /servers/{id}` events with simulated BUILD → ACTIVE/READY → DELETING →
DELETED states over seven seconds; simulated READY capacity is 1→2→1. The
current image was processed by the original worker **before** the simulated
additional capacity; no VM is created, no OpenStack endpoint is contacted, and
the timer is not a measured provisioning/cooldown duration. Files below 1 MiB,
invalid/oversized uploads and failed OCR do not trigger this visualization.
This simulation is a teaching aid, **never Gate D/F scaling evidence**. Real
controller scaling remains based on covered Prometheus CPU samples, Nova
inventory and HAProxy reconciliation—not file size.

The compact tree shows the browser client → **logical** HAProxy gateway →
local OCR process (worker 01), with a separate empty scale-out slot and Nova
control lane. Dashed green segments animate while the browser OCR request is
in flight. After a qualifying successful upload, the Nova segment animates
during simulated BUILD and DELETE; VM 02 replaces the empty slot in BUILD,
gains a green branch marker only when simulated READY, then the empty slot
returns after DELETED. That branch denotes **possible future routing**, not
the current image or observed packets. The panel is always labeled
`LOCAL DEMO · SIMULATED TOPOLOGY`, never live Nova/HAProxy telemetry.
Reduced-motion browser settings keep lines static but preserve state labels.

Gate A–F commands and expected evidence: `specs/001-elasticocr-cloud-mvp/quickstart.md`. Record PASS only with observed VM UUID, metrics and OCR response; missing cloud access means unverified, not success. The host-only preview URL is not an Internet deployment.

## Safe stop and rollback

Stop load first. Switch controller back to observe mode before changing HAProxy/worker configuration; wait until all worker inflight gauges are zero. Leave at least one worker unless deliberately stopping the lab. Back up `/etc/elasticocr/`, `/etc/prometheus/prometheus.yml`, `/etc/haproxy/haproxy.cfg`, `/etc/grafana/provisioning/` and artifact checksum to a protected path before deploying; do **not** back up secrets into the repository. For rollback restore the previous versioned config and artifact wheel, run `promtool check config` and `haproxy -c -f /etc/haproxy/haproxy.cfg`, restart the affected service, recheck `/readyz` and targets, then return controller to elastic only after gate C passes. Reverting a worker wheel requires staging its matching SHA256 and replacing/recreating only managed workers; never delete arbitrary VMs.

## Retention and diagnostics

Worker temp files are deleted after every request; keep `/var/lib/elasticocr/tmp` private and inspect only for orphaned entries after a crash. Do not retain user images or OCR text in logs. Limit journald disk use and rate in host policy; rotate exported JTL/metrics/result artifacts per local retention policy (default recommendation: 7 days in private storage), preserving published experiment evidence separately. For failures inspect `journalctl -u elasticocr-worker`, `-u elasticocr-controller`, `-u prometheus`, `-u haproxy` and cloud-init logs on the VM; never paste credential-bearing lines into reports. If worker is ACTIVE but not READY, investigate provisioning before enabling its backend. If metrics are missing or stale, remain observe-only; do not force scale based on load estimates.

On the Ubuntu host, cap only these service logs without suppressing other DevStack units:
create `/etc/systemd/system/elasticocr-controller.service.d/logging.conf` and
`/etc/systemd/system/elasticocr-worker.service.d/logging.conf` (on each worker) with:

```ini
[Service]
LogRateLimitIntervalSec=30s
LogRateLimitBurst=1000
```

Then run `systemctl daemon-reload` and restart the affected unit during a safe window.
Set journald `SystemMaxUse=500M` and `MaxRetentionSec=7day` only after checking shared
DevStack evidence requirements; this host-wide limit affects *all* units. Keep a
separate protected archive for published experiment runs, rotate scratch JTL/metrics
after 7 days, and do not purge data while a run is under review.
