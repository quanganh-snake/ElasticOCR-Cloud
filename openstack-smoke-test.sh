#!/usr/bin/env bash
set -eo pipefail

test "$(id -un)" = stack
source /opt/stack/devstack/openrc demo demo

SERVER=ocr-smoke
NETWORK=private

if ! openstack server show "$SERVER" >/dev/null 2>&1; then
  openstack server create \
    --image ubuntu-noble-amd64 \
    --flavor ocr.small \
    --network "$NETWORK" \
    --security-group ocr-workers \
    --key-name ocr-key \
    --wait "$SERVER"
fi

status="$(openstack server show "$SERVER" -f value -c status)"
test "$status" = ACTIVE

port_id="$(openstack port list --server "$SERVER" --network "$NETWORK" -f value -c ID | head -n 1)"
test -n "$port_id"
fip="$(openstack floating ip list --port "$port_id" -f value -c 'Floating IP Address' | head -n 1)"
if [[ -z "$fip" ]]; then
  fip="$(openstack floating ip create public -f value -c floating_ip_address)"
  openstack server add floating ip "$SERVER" "$fip"
fi
printf '%s\n' "$fip" > /opt/stack/logs/ocr-smoke.fip

ip route get "$fip"

ssh_ready=false
for _ in $(seq 1 90); do
  if ssh \
      -i /opt/stack/.ssh/ocr-worker \
      -o BatchMode=yes \
      -o ConnectTimeout=5 \
      -o StrictHostKeyChecking=accept-new \
      -o UserKnownHostsFile=/opt/stack/.ssh/ocr-worker-known-hosts \
      ubuntu@"$fip" true; then
    ssh_ready=true
    break
  fi
  sleep 5
done
test "$ssh_ready" = true

ssh \
  -i /opt/stack/.ssh/ocr-worker \
  -o BatchMode=yes \
  -o ConnectTimeout=10 \
  -o StrictHostKeyChecking=yes \
  -o UserKnownHostsFile=/opt/stack/.ssh/ocr-worker-known-hosts \
  ubuntu@"$fip" \
  'set -e; cloud-init status --wait; uname -m; hostname; ip -br address; ip route; export HTTP_PROXY=http://172.24.4.1:8888 HTTPS_PROXY=http://172.24.4.1:8888 http_proxy=http://172.24.4.1:8888 https_proxy=http://172.24.4.1:8888; curl -4 -fsSI --max-time 20 https://ubuntu.com >/dev/null; echo HTTPS_PROXY_PASS'

printf '%s\n' 'Nested VM smoke test passed.'
