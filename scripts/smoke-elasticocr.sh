#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GATE="${1:-worker}"
ENDPOINT="${ELASTICOCR_ENDPOINT:-http://127.0.0.1:8080}"
WORKER_ENDPOINT="${ELASTICOCR_WORKER_ENDPOINT:-http://172.24.4.97:8000}"
FIXTURE="${ELASTICOCR_FIXTURE:-$ROOT/tests/fixtures/elasticocr-vie-eng.png}"

verify_fixture() {
  python3 - "$ROOT" "$ROOT/tests/fixtures/manifest.yaml" "$FIXTURE" <<'PY'
import hashlib
import pathlib
import sys
import yaml

root = pathlib.Path(sys.argv[1])
manifest = yaml.safe_load(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))
fixture = pathlib.Path(sys.argv[3]).resolve()
entry = next(
    (item for item in manifest["fixtures"]
     if (root / item["path"]).resolve() == fixture),
    None,
)
if entry is None or hashlib.sha256(fixture.read_bytes()).hexdigest() != entry["sha256"]:
    raise SystemExit("fixture path or SHA256 does not match versioned manifest")
PY
}

assert_ocr() {
  local endpoint="$1"
  verify_fixture
  curl -fsS --max-time 40 \
    -F "file=@$FIXTURE;type=image/png" \
    -F 'language=vie' \
    "$endpoint/api/ocr" | python3 -c '
import json
import pathlib
import sys
import yaml

root = pathlib.Path(sys.argv[1])
manifest = yaml.safe_load(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))
fixture = pathlib.Path(sys.argv[3]).resolve()
entry = next(item for item in manifest["fixtures"]
             if (root / item["path"]).resolve() == fixture)
result = json.load(sys.stdin)
assert result["status"] == "success" and result["request_id"] and result["worker_id"]
assert all(fragment in result["text"] for fragment in entry["expected_substrings"])
' "$ROOT" "$ROOT/tests/fixtures/manifest.yaml" "$FIXTURE"
}
assert_two_workers() {
  local seen=""
  local worker
  for _ in $(seq 1 12); do
    worker="$(curl -fsS --max-time 10 "$ENDPOINT/readyz" |
      python3 -c 'import json,sys; print(json.load(sys.stdin)["worker_id"])')"
    seen="$seen $worker"
  done
  printf 'HAProxy READY worker identities:%s\n' "$seen"
  test "$(printf '%s\n' "$seen" | tr ' ' '\n' | sort -u | sed '/^$/d' | wc -l)" -ge 2
}

assert_only_worker() {
  local expected="$1"
  local current
  for _ in $(seq 1 10); do
    current="$(curl -fsS --max-time 10 "$ENDPOINT/readyz" |
      python3 -c 'import json,sys; print(json.load(sys.stdin)["worker_id"])')"
    test "$current" = "$expected" || return 1
  done
}
inventory_count() {
  openstack server list -f json -c ID |
    env ELASTICOCR_INVENTORY_PROJECT="$ELASTICOCR_INVENTORY_PROJECT" \
      ELASTICOCR_INVENTORY_POOL="$ELASTICOCR_INVENTORY_POOL" python3 -c '
import json, os, re, subprocess, sys
project, pool = os.environ["ELASTICOCR_INVENTORY_PROJECT"], os.environ["ELASTICOCR_INVENTORY_POOL"]
count = 0
for server in json.load(sys.stdin):
    detail = json.loads(subprocess.check_output(
        ["openstack", "server", "show", server["ID"], "-f", "json",
         "-c", "project_id", "-c", "properties", "-c", "status"], text=True))
    properties = detail["properties"]
    if isinstance(properties, str):
        properties = dict(re.findall(r"(\w+)=(?:\x27|\x22)?([^,\x27\x22 ]+)", properties))
    if (detail["project_id"] == project and detail["status"] == "ACTIVE"
            and str(properties.get("elasticocr_managed", "")).lower() == "true"
            and properties.get("elasticocr_pool") == pool):
        count += 1
print(count)
'
}

await_count() {
  local desired="$1"
  local deadline="$((SECONDS + ${ELASTICOCR_SCALE_TIMEOUT_SECONDS:-900}))"
  while (( SECONDS < deadline )); do
    if [[ "$(inventory_count)" == "$desired" ]]; then return 0; fi
    sleep 15
  done
  printf 'Timed out waiting for %s ACTIVE owned workers (observed %s).\n' "$desired" "$(inventory_count)" >&2
  return 1
}

case "$GATE" in
  worker)
    curl -fsS "$WORKER_ENDPOINT/healthz" >/dev/null
    curl -fsS "$WORKER_ENDPOINT/readyz" >/dev/null
    assert_ocr "$WORKER_ENDPOINT"
    worker_host="$(python3 -c 'import sys,urllib.parse; print(urllib.parse.urlsplit(sys.argv[1]).hostname)' "$WORKER_ENDPOINT")"
    test -n "$worker_host"
    ssh -i "${ELASTICOCR_SSH_KEY:-/opt/stack/.ssh/ocr-worker}" \
      -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=accept-new \
      ubuntu@"$worker_host" \
      'sudo test -z "$(sudo find /var/lib/elasticocr/tmp -maxdepth 1 -type f -name "ocr-*" -print -quit)"'
    ;;
  discovery)
    curl -fsS http://127.0.0.1:9090/-/ready >/dev/null
    curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' |
      python3 -c 'import json,sys; targets=json.load(sys.stdin)["data"]["activeTargets"]; assert all(any(t["labels"].get("job") == job and t["health"] == "up" and t["labels"].get("instance_id") for t in targets) for job in ("elasticocr-app", "elasticocr-node"))'
    ;;
  load-balancer)
    assert_two_workers
    assert_ocr "$ENDPOINT"
    ;;
  browser)
    curl -fsS --max-time 10 "$ENDPOINT/demo" |
      python3 -c 'import sys; assert "ElasticOCR" in sys.stdin.read()'
    assert_ocr "$ENDPOINT"
    ;;
  failure-removal)
    : "${ELASTICOCR_UNHEALTHY_HOST:?Set the floating IP of an owned worker to stop temporarily}"
    : "${ELASTICOCR_SSH_KEY:?Set the SSH key for that worker}"
    : "${ELASTICOCR_UNHEALTHY_SERVER:?Set the owned OpenStack server name for the worker}"
    command -v openstack >/dev/null
    assert_two_workers
    failing_id="$(curl --noproxy '*' -fsS "http://$ELASTICOCR_UNHEALTHY_HOST:8000/readyz" |
      python3 -c 'import json,sys; print(json.load(sys.stdin)["worker_id"])')"
    openstack server show "$ELASTICOCR_UNHEALTHY_SERVER" -f json \
      -c id -c project_id -c properties -c addresses -c status |
      env ELASTICOCR_EXPECTED_WORKER="$failing_id" \
        ELASTICOCR_EXPECTED_PROJECT="$(openstack token issue -f value -c project_id)" \
        ELASTICOCR_EXPECTED_POOL="${ELASTICOCR_POOL_ID:-elasticocr-workers}" \
        ELASTICOCR_EXPECTED_HOST="$ELASTICOCR_UNHEALTHY_HOST" python3 -c '
import json, os, re, sys
server = json.load(sys.stdin)
properties = server["properties"]
if isinstance(properties, str):
    properties = dict(re.findall(r"(\w+)=(?:\x27|\x22)?([^,\x27\x22 ]+)", properties))
addresses = re.findall(r"(?:[0-9]{1,3}\.){3}[0-9]{1,3}", str(server["addresses"]))
assert server["status"] == "ACTIVE"
assert server["id"] == os.environ["ELASTICOCR_EXPECTED_WORKER"]
assert server["project_id"] == os.environ["ELASTICOCR_EXPECTED_PROJECT"]
assert os.environ["ELASTICOCR_EXPECTED_HOST"] in addresses
assert str(properties.get("elasticocr_managed", "")).lower() == "true"
assert properties.get("elasticocr_pool") == os.environ["ELASTICOCR_EXPECTED_POOL"]
'
    healthy_id="$(curl -fsS "$ENDPOINT/readyz" |
      python3 -c 'import json,sys; print(json.load(sys.stdin)["worker_id"])')"
    for _ in $(seq 1 12); do
      if [[ "$healthy_id" != "$failing_id" ]]; then break; fi
      healthy_id="$(curl -fsS "$ENDPOINT/readyz" |
        python3 -c 'import json,sys; print(json.load(sys.stdin)["worker_id"])')"
    done
    test "$healthy_id" != "$failing_id"
    restart_worker() {
      ssh -i "$ELASTICOCR_SSH_KEY" -o BatchMode=yes \
        -o StrictHostKeyChecking=accept-new ubuntu@"$ELASTICOCR_UNHEALTHY_HOST" \
        'sudo systemctl start elasticocr-worker'
    }
    trap restart_worker EXIT
    ssh -i "$ELASTICOCR_SSH_KEY" -o BatchMode=yes \
      -o StrictHostKeyChecking=accept-new ubuntu@"$ELASTICOCR_UNHEALTHY_HOST" \
      'sudo systemctl stop elasticocr-worker'
    removed=0
    for _ in $(seq 1 30); do
      if assert_only_worker "$healthy_id"; then removed=1; break; fi
      sleep 2
    done
    test "$removed" = 1
    assert_ocr "$ENDPOINT"
    restart_worker
    trap - EXIT
    ;;
  controller-observe)
    command -v openstack >/dev/null
    sudo systemctl is-active --quiet elasticocr-controller
    sudo python3 -c '
import pathlib, re
config = pathlib.Path("/etc/elasticocr-controller/config.yaml").read_text()
assert re.search(r"(?m)^mode:\s*observe\s*(?:#.*)?$", config), "observe mode required"
'
    ELASTICOCR_INVENTORY_PROJECT="$(openstack token issue -f value -c project_id)"
    ELASTICOCR_INVENTORY_POOL="${ELASTICOCR_POOL_ID:-elasticocr-workers}"
    before="$(inventory_count)"
    sudo systemctl restart elasticocr-controller
    sudo systemctl is-active --quiet elasticocr-controller
    after="$(inventory_count)"
    test "$before" = "$after"
    assert_ocr "$ENDPOINT"
    ;;
  scale-cycle)
    : "${ELASTICOCR_HEAVY_IMAGE:?Set an actual heavy PNG path before scaling smoke}"
    test -f "$ELASTICOCR_HEAVY_IMAGE"
    command -v jmeter >/dev/null
    command -v openstack >/dev/null
    sudo systemctl is-active --quiet elasticocr-controller
    sudo python3 -c '
import pathlib, re
config = pathlib.Path("/etc/elasticocr-controller/config.yaml").read_text()
assert re.search(r"(?m)^mode:\s*elastic\s*(?:#.*)?$", config), "controller must be in elastic mode"
'
    ELASTICOCR_INVENTORY_PROJECT="$(openstack token issue -f value -c project_id)"
    ELASTICOCR_INVENTORY_POOL="${ELASTICOCR_POOL_ID:-elasticocr-workers}"
    test "$(inventory_count)" = 1
    results_dir="${ELASTICOCR_RESULTS_DIR:-$(mktemp -d)}"
    mkdir -p "$results_dir"
    printf 'Scale smoke evidence directory: %s\n' "$results_dir"
    openstack server list --long -f json > "$results_dir/inventory-before.json"
    jmeter -n -t "$ROOT/load-testing/elasticocr.jmx" \
      -Jhost=127.0.0.1 -Jport=8080 \
      -Jimage="$ELASTICOCR_HEAVY_IMAGE" -Jmime=image/png \
      -Jthreads="${ELASTICOCR_LOAD_THREADS:-4}" -Jramp=10 \
      -Jduration="${ELASTICOCR_LOAD_DURATION:-900}" \
      -l "$results_dir/results.jtl" -j "$results_dir/jmeter.log" &
    load_pid=$!
    trap 'kill "$load_pid" 2>/dev/null || :; wait "$load_pid" 2>/dev/null || :' EXIT
    await_count 2
    kill -0 "$load_pid" 2>/dev/null || { printf 'Load ended before scale-out.\n' >&2; exit 1; }
    openstack server list --long -f json > "$results_dir/inventory-scaled.json"
    assert_two_workers
    wait "$load_pid"
    trap - EXIT
    await_count 1
    openstack server list --long -f json > "$results_dir/inventory-after.json"
    assert_ocr "$ENDPOINT"
    ;;
  *)
    printf 'Unknown gate: %s\n' "$GATE" >&2
    exit 2
    ;;
esac

printf 'ElasticOCR smoke gate passed: %s\n' "$GATE"
