#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARTIFACT_DIR="${ELASTICOCR_ARTIFACT_DIR:-/opt/stack/elasticocr-artifacts}"
MODE="${1:---validate-only}"

command -v python3 >/dev/null
python3 -c 'import sys; assert sys.version_info >= (3, 12)'
python3 - "$ROOT/infra/cloud-init/ocr-worker.yaml" <<'PY'
import sys
import yaml

with open(sys.argv[1], encoding="utf-8") as config:
    yaml.safe_load(config)
PY

build_dir="$(mktemp -d)"
trap 'rm -rf "$build_dir"' EXIT
python3 -m venv "$build_dir/venv"
"$build_dir/venv/bin/python" -m pip wheel --no-deps --wheel-dir "$build_dir" \
  "$ROOT/services/worker" >/dev/null
wheel="$(find "$build_dir" -maxdepth 1 -name 'elasticocr_worker-*.whl' -print -quit)"
test -n "$wheel"
test -s "$ROOT/services/worker/requirements.lock"

if [[ "$MODE" == "--validate-only" ]]; then
  python3 -m zipfile -l "$wheel" | grep -q 'elasticocr_worker/main.py'
  python3 -m zipfile -l "$wheel" | grep -q 'elasticocr_worker/demo_assets/index.html'
  printf 'Worker artifact and cloud-init validation passed: %s\n' "$(basename "$wheel")"
  exit 0
fi

if [[ "$MODE" != "--prepare-host" ]]; then
  printf 'Usage: %s [--validate-only|--prepare-host]\n' "$0" >&2
  exit 2
fi

sudo install -d -o stack -g stack -m 0755 "$ARTIFACT_DIR"
sudo install -o stack -g stack -m 0644 "$wheel" "$ARTIFACT_DIR/elasticocr-worker.whl"
sudo install -o stack -g stack -m 0644 \
  "$ROOT/infra/systemd/elasticocr-worker.service" \
  "$ARTIFACT_DIR/elasticocr-worker.service"
sudo install -o stack -g stack -m 0644 \
  "$ROOT/services/worker/requirements.lock" \
  "$ARTIFACT_DIR/elasticocr-worker.requirements"
(
  cd "$ARTIFACT_DIR"
  for artifact in elasticocr-worker.whl elasticocr-worker.service elasticocr-worker.requirements; do
    sha256sum "$artifact" | sudo tee "$artifact.sha256" >/dev/null
  done
)
sudo install -o root -g root -m 0644 \
  "$ROOT/infra/systemd/elasticocr-artifacts.service" \
  /etc/systemd/system/elasticocr-artifacts.service
sudo systemctl daemon-reload
sudo systemctl enable --now elasticocr-artifacts.service
for artifact in elasticocr-worker.whl elasticocr-worker.service elasticocr-worker.requirements; do
  curl --noproxy '*' -fsSI "http://172.24.4.1:8090/$artifact" >/dev/null
  curl --noproxy '*' -fsS "http://172.24.4.1:8090/$artifact.sha256" |
    cmp - "$ARTIFACT_DIR/$artifact.sha256"
done
printf 'Worker artifact and hardened unit ready with SHA256 checksums.\n'
