#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="${1:---deploy}"
REQUESTED_MODE=""
if [[ "$MODE" == "--mode" ]]; then
  REQUESTED_MODE="${2:-}"
  if [[ "$REQUESTED_MODE" != "observe" && "$REQUESTED_MODE" != "elastic" || "$#" != 2 ]]; then
    printf 'Usage: %s --mode observe|elastic\n' "$0" >&2
    exit 2
  fi
  MODE="--deploy"
fi
CONFIG_SOURCE="${ELASTICOCR_CONTROLLER_CONFIG:-$ROOT/configs/controller.example.yaml}"

if [[ "$MODE" == "--check" ]]; then
  sudo systemctl is-active --quiet elasticocr-controller
  sudo -u elasticocr-controller /opt/elasticocr-controller/venv/bin/elasticocr-controller \
    --config /etc/elasticocr-controller/config.yaml --check-config
  printf 'Controller service active and config valid (not proof of scaling).\n'
  exit 0
fi
if [[ "$MODE" != "--deploy" ]]; then
  printf 'Usage: %s [--deploy|--check|--mode observe|--mode elastic]\n' "$0" >&2
  exit 2
fi
: "${ELASTICOCR_CLOUDS_FILE:?Set ELASTICOCR_CLOUDS_FILE to an external clouds.yaml with elasticocr-controller auth; never commit credentials}"
test -f "$ELASTICOCR_CLOUDS_FILE"
test -f "$CONFIG_SOURCE"
command -v python3.12 >/dev/null
sudo apt-get update
sudo apt-get install -y python3.12-venv

sudo groupadd --system elasticocr-controller 2>/dev/null || getent group elasticocr-controller >/dev/null
if ! id -u elasticocr-controller >/dev/null 2>&1; then
  sudo useradd --system --no-create-home --home-dir /var/lib/elasticocr-controller \
    --shell /usr/sbin/nologin --gid elasticocr-controller elasticocr-controller
fi
sudo install -d -o root -g elasticocr-controller -m 0750 /etc/elasticocr-controller
sudo install -d -o elasticocr-controller -g elasticocr-controller -m 0700 /var/lib/elasticocr-controller
sudo install -d -o root -g root -m 0755 /opt/elasticocr-controller
sudo install -o root -g elasticocr-controller -m 0640 "$ELASTICOCR_CLOUDS_FILE" /etc/elasticocr-controller/clouds.yaml
if [[ -n "$REQUESTED_MODE" ]]; then
  render_dir="$(mktemp -d)"
  trap 'rm -rf "$render_dir"' EXIT
  python3 - "$CONFIG_SOURCE" "$render_dir/config.yaml" "$REQUESTED_MODE" <<'PY'
import pathlib
import re
import sys

source, target, mode = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
content = source.read_text(encoding="utf-8")
content, count = re.subn(r"(?m)^mode:\s*(?:observe|elastic)\s*$", f"mode: {mode}", content)
if count != 1:
    raise ValueError("controller config must have exactly one top-level mode: observe|elastic")
target.write_text(content, encoding="utf-8")
PY
  sudo install -o root -g elasticocr-controller -m 0640 \
    "$render_dir/config.yaml" /etc/elasticocr-controller/config.yaml
else
  sudo install -o root -g elasticocr-controller -m 0640 \
    "$CONFIG_SOURCE" /etc/elasticocr-controller/config.yaml
fi
sudo install -o root -g root -m 0644 "$ROOT/infra/cloud-init/ocr-worker.yaml" /opt/elasticocr-controller/ocr-worker.yaml

if [[ ! -x /opt/elasticocr-controller/venv/bin/python ]]; then
  sudo python3.12 -m venv /opt/elasticocr-controller/venv
fi
sudo /opt/elasticocr-controller/venv/bin/python -m pip install --upgrade "$ROOT/services/controller"
sudo -u elasticocr-controller /opt/elasticocr-controller/venv/bin/elasticocr-controller \
  --config /etc/elasticocr-controller/config.yaml --check-config
sudo install -o root -g root -m 0644 \
  "$ROOT/infra/systemd/elasticocr-controller.service" /etc/systemd/system/elasticocr-controller.service
sudo systemctl daemon-reload
sudo systemctl enable elasticocr-controller
sudo systemctl restart elasticocr-controller
printf 'Controller deployed. Check mode in config and inspect journalctl -u elasticocr-controller; no scale proof implied.\n'
