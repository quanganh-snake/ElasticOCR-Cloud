#!/usr/bin/env bash
set -euo pipefail

DEVSTACK_DIR=/opt/stack/devstack
LOG_DIR=/opt/stack/logs

test "$(id -un)" = stack
test -d "$DEVSTACK_DIR/.git"

cd "$DEVSTACK_DIR"
test "$(git branch --show-current)" = stable/2025.2

secret="$(openssl rand -hex 24)"
umask 077
cat > local.conf <<EOF
[[local|localrc]]
HOST_IP=192.168.119.128
ADMIN_PASSWORD=$secret
DATABASE_PASSWORD=\$ADMIN_PASSWORD
RABBIT_PASSWORD=\$ADMIN_PASSWORD
SERVICE_PASSWORD=\$ADMIN_PASSWORD
LIBVIRT_TYPE=kvm
LOGFILE=/opt/stack/logs/stack.sh.log
LOGDAYS=2
EOF
chmod 600 local.conf
unset secret

mkdir -p "$LOG_DIR"
cat > /opt/stack/run-devstack.sh <<'EOF'
#!/usr/bin/env bash
set +e
mkdir -p /opt/stack/logs
date --iso-8601=seconds > /opt/stack/logs/stack.started
cd /opt/stack/devstack
./stack.sh
rc=$?
printf '%s\n' "$rc" > /opt/stack/logs/stack.exit
date --iso-8601=seconds > /opt/stack/logs/stack.finished
exit "$rc"
EOF
chmod 700 /opt/stack/run-devstack.sh

git rev-parse HEAD > /opt/stack/logs/devstack.commit
printf '%s\n' 'DevStack configuration prepared.'
