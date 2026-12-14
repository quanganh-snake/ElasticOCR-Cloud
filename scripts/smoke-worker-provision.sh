#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/lib/openstack-lab.sh
source "$ROOT/scripts/lib/openstack-lab.sh"
require_openstack_context

SERVER="${ELASTICOCR_SMOKE_SERVER:-elasticocr-worker-smoke}"
NETWORK="${ELASTICOCR_NETWORK:-private}"
KEY="${ELASTICOCR_KEY_NAME:-ocr-key}"
KEY_FILE="${ELASTICOCR_KEY_FILE:-/opt/stack/.ssh/ocr-worker}"
SECURITY_GROUP="${ELASTICOCR_SECURITY_GROUP:-ocr-workers}"
PROJECT_ID="$(openstack token issue -f value -c project_id)"

if ! openstack server show "$SERVER" >/dev/null 2>&1; then
  openstack server create \
    --image ubuntu-noble-amd64 \
    --flavor ocr.small \
    --network "$NETWORK" \
    --security-group "$SECURITY_GROUP" \
    --key-name "$KEY" \
    --property elasticocr_pool="$ELASTICOCR_POOL_ID" \
    --property elasticocr_managed=true \
    --user-data "$ROOT/infra/cloud-init/ocr-worker.yaml" \
    --wait "$SERVER" >/dev/null
fi

openstack server show "$SERVER" -f json -c id -c project_id -c properties -c status |
  env ELASTICOCR_SMOKE_PROJECT_ID="$PROJECT_ID" ELASTICOCR_SMOKE_POOL_ID="$ELASTICOCR_POOL_ID" python3 -c '
import json, os, sys
server = json.load(sys.stdin)
props = server["properties"]
if isinstance(props, str):
    import re
    props = dict(re.findall(r"(\w+)=(?:\x27|\x22)?([^,\x27\x22 ]+)", props))
assert server["status"] == "ACTIVE"
assert server["project_id"] == os.environ["ELASTICOCR_SMOKE_PROJECT_ID"]
assert str(props.get("elasticocr_managed", "")).lower() == "true"
assert props.get("elasticocr_pool") == os.environ["ELASTICOCR_SMOKE_POOL_ID"]
'
fip="$(openstack floating ip list -f json -c 'Floating IP Address' -c 'Fixed IP Address' |
  python3 -c '
import json, re, subprocess, sys
addresses = json.loads(subprocess.check_output(
    ["openstack", "server", "show", sys.argv[1], "-f", "json", "-c", "addresses"],
    text=True))["addresses"]
fixed_ips = set(re.findall(r"(?:[0-9]{1,3}\.){3}[0-9]{1,3}", str(addresses)))
matches = [entry["Floating IP Address"] for entry in json.load(sys.stdin)
           if entry["Fixed IP Address"] in fixed_ips]
if len(matches) > 1:
    raise ValueError("Smoke server has multiple floating IPs")
print(matches[0] if matches else "")
' "$SERVER")"
if [[ "$fip" == *$'\n'* ]]; then
  printf 'Expected only one floating IP on %s.\n' "$SERVER" >&2
  exit 1
fi
if [[ -z "$fip" ]]; then
  fip="$(openstack floating ip create public -f value -c floating_ip_address)"
  openstack server add floating ip "$SERVER" "$fip"
fi

for _ in $(seq 1 120); do
  if ssh -i "$KEY_FILE" -o BatchMode=yes -o ConnectTimeout=5 \
    -o StrictHostKeyChecking=accept-new ubuntu@"$fip" \
    'cloud-init status --wait >/dev/null && systemctl is-active --quiet elasticocr-worker'; then
    break
  fi
  sleep 5
done
test -n "$fip"
curl --noproxy '*' -fsS --max-time 10 "http://$fip:8000/readyz" |
  python3 -c 'import json,sys; data=json.load(sys.stdin); assert data["status"] == "ready"; assert data["worker_id"] == sys.argv[1]' \
    "$(openstack server show "$SERVER" -f value -c id)"
printf 'Provisioning smoke passed: %s (%s)\n' "$SERVER" "$fip"
