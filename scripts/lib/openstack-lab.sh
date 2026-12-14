#!/usr/bin/env bash
set -euo pipefail

readonly ELASTICOCR_PROJECT="${ELASTICOCR_PROJECT:-demo}"
readonly ELASTICOCR_PROXY_URL="${ELASTICOCR_PROXY_URL:-http://172.24.4.1:8888}"
readonly ELASTICOCR_POOL_ID="${ELASTICOCR_POOL_ID:-elasticocr-workers}"

require_command() {
  command -v "$1" >/dev/null 2>&1 || {
    printf 'Required command not found: %s\n' "$1" >&2
    return 1
  }
}

require_openstack_context() {
  require_command openstack
  : "${OS_AUTH_URL:?Source the demo OpenStack environment before running this script}"
  local project
  project="$(openstack token issue -f value -c project_id)"
  test -n "$project"
}

worker_floating_ip() {
  local server="$1"
  openstack server show "$server" -f json -c addresses |
    python3 -c 'import json,re,sys; value=next(iter(json.load(sys.stdin).values())); ips=re.findall(r"(?:[0-9]{1,3}\\.){3}[0-9]{1,3}", str(value)); print(ips[-1] if ips else "")'
}

proxy_environment() {
  export HTTP_PROXY="$ELASTICOCR_PROXY_URL"
  export HTTPS_PROXY="$ELASTICOCR_PROXY_URL"
  export http_proxy="$ELASTICOCR_PROXY_URL"
  export https_proxy="$ELASTICOCR_PROXY_URL"
}
