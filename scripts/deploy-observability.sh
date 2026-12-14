#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="${1:---deploy}"

check_stack() {
  systemctl is-active --quiet prometheus
  systemctl is-active --quiet haproxy
  systemctl is-active --quiet grafana-server
  curl -fsS http://127.0.0.1:9090/-/ready >/dev/null
  curl -fsS http://127.0.0.1:3000/api/health >/dev/null
  sudo haproxy -c -f /etc/haproxy/haproxy.cfg >/dev/null
  sudo test -S /run/haproxy/admin.sock
  test "$(sudo stat -c '%a %G' /run/haproxy/admin.sock)" = '660 elasticocr-controller'
  printf 'Observability services are healthy.\n'
}

if [[ "$MODE" == "--check" ]]; then
  check_stack
  exit 0
fi
if [[ "$MODE" != "--deploy" ]]; then
  printf 'Usage: %s [--deploy|--check]\n' "$0" >&2
  exit 2
fi

: "${OS_AUTH_URL:?Source the demo OpenStack environment before deployment}"
: "${OS_USERNAME:?Missing OS_USERNAME}"
: "${OS_PASSWORD:?Missing OS_PASSWORD}"
: "${OS_PROJECT_NAME:?Missing OS_PROJECT_NAME}"
export OS_AUTH_URL OS_USERNAME OS_PASSWORD OS_PROJECT_NAME
export OS_USER_DOMAIN_NAME="${OS_USER_DOMAIN_NAME:-Default}"
export OS_PROJECT_DOMAIN_NAME="${OS_PROJECT_DOMAIN_NAME:-Default}"
export OS_REGION_NAME="${OS_REGION_NAME:-RegionOne}"
command -v openstack >/dev/null || { printf 'OpenStack CLI is required.\n' >&2; exit 1; }
project_id="$(openstack token issue -f value -c project_id)"
export ELASTICOCR_DEPLOY_PROJECT_ID="$project_id"
umask 077
staging="$(mktemp -d)"
trap 'rm -rf "$staging"' EXIT
python3 - "$ROOT/infra/prometheus/prometheus.yml" "$staging" <<'PY'
import json
import os
import pathlib
import sys
from uuid import UUID

source, directory = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
project_id = str(UUID(os.environ["ELASTICOCR_DEPLOY_PROJECT_ID"]))
region = os.environ["OS_REGION_NAME"]
if not region or any(
    character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
    for character in region
):
    raise ValueError("OS_REGION_NAME contains unsupported characters")
template = source.read_text(encoding="utf-8")
values = {
    "__ELASTICOCR_PROJECT_ID__": project_id,
    "__ELASTICOCR_REGION__": region,
    "__ELASTICOCR_AUTH_URL__": os.environ["OS_AUTH_URL"],
    "__ELASTICOCR_USERNAME__": os.environ["OS_USERNAME"],
    "__ELASTICOCR_PASSWORD__": os.environ["OS_PASSWORD"],
    "__ELASTICOCR_USER_DOMAIN__": os.environ["OS_USER_DOMAIN_NAME"],
    "__ELASTICOCR_PROJECT_NAME__": os.environ["OS_PROJECT_NAME"],
}
for placeholder, value in values.items():
    if template.count(placeholder) != 2:
        raise ValueError(f"Expected two occurrences of {placeholder}")
    template = template.replace(placeholder, json.dumps(value))
(directory / "prometheus.yml").write_text(template, encoding="utf-8")
PY

sudo apt-get update
sudo apt-get install -y prometheus haproxy ca-certificates curl gnupg
if ! dpkg-query -W -f='${Status}' grafana 2>/dev/null | grep -q 'install ok installed'; then
  sudo install -d -m 0755 /etc/apt/keyrings
  curl -fsSL https://apt.grafana.com/gpg.key |
    sudo gpg --batch --dearmor -o /etc/apt/keyrings/grafana.gpg
  printf '%s\n' 'deb [signed-by=/etc/apt/keyrings/grafana.gpg] https://apt.grafana.com stable main' |
    sudo tee /etc/apt/sources.list.d/grafana.list >/dev/null
  sudo apt-get update
  sudo apt-get install -y grafana
fi

if ! getent group elasticocr-controller >/dev/null; then
  sudo groupadd --system elasticocr-controller
fi
sudo promtool check config "$staging/prometheus.yml"
sudo haproxy -c -f "$ROOT/infra/haproxy/haproxy.cfg"
prometheus_changed=0
haproxy_changed=0
if ! sudo cmp -s "$staging/prometheus.yml" /etc/prometheus/prometheus.yml; then
  prometheus_changed=1
fi
if ! sudo cmp -s "$ROOT/infra/haproxy/haproxy.cfg" /etc/haproxy/haproxy.cfg; then
  haproxy_changed=1
fi
if [[ "$haproxy_changed" == 1 ]] && systemctl is-active --quiet haproxy; then
  sudo python3 - <<'PY'
import csv
import io
import socket
import sys

with socket.socket(socket.AF_UNIX) as client:
    client.settimeout(5)
    client.connect("/run/haproxy/admin.sock")
    client.sendall(b"show stat\n")
    chunks = []
    while chunk := client.recv(65536):
        chunks.append(chunk)
lines = b"".join(chunks).decode()
if not lines.startswith("# pxname,"):
    sys.exit("Cannot inspect existing HAProxy worker slots; refusing configuration reload")
rows = csv.DictReader(io.StringIO(lines.removeprefix("# ")))
if any(row["pxname"] == "ocr_workers" and row["svname"].startswith("worker")
       and not row["status"].startswith("MAINT") for row in rows):
    sys.exit("Refusing HAProxy config reload with active worker slots; drain the pool first")
PY
fi
sudo install -o root -g prometheus -m 0640 "$staging/prometheus.yml" /etc/prometheus/prometheus.yml
sudo install -o root -g root -m 0644 "$ROOT/infra/haproxy/haproxy.cfg" /etc/haproxy/haproxy.cfg
sudo install -d -o root -g grafana -m 0755 /etc/grafana/provisioning/datasources /etc/grafana/provisioning/dashboards
sudo install -d -o grafana -g grafana -m 0755 /var/lib/grafana/dashboards/elasticocr
sudo install -o root -g grafana -m 0644 "$ROOT/infra/grafana/datasource.yaml" /etc/grafana/provisioning/datasources/elasticocr.yaml
sudo install -o root -g grafana -m 0644 "$ROOT/infra/grafana/dashboard-provider.yaml" /etc/grafana/provisioning/dashboards/elasticocr.yaml
sudo install -o grafana -g grafana -m 0644 "$ROOT/infra/grafana/elasticocr-dashboard.json" /var/lib/grafana/dashboards/elasticocr/elasticocr-dashboard.json

sudo systemctl enable --now prometheus haproxy grafana-server
if [[ "$prometheus_changed" == 1 ]]; then sudo systemctl restart prometheus; fi
if [[ "$haproxy_changed" == 1 ]]; then sudo systemctl reload-or-restart haproxy; fi
sudo systemctl restart grafana-server
check_stack
