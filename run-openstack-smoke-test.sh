#!/usr/bin/env bash
set +e
rm -f /opt/stack/logs/smoke.exit
date --iso-8601=seconds > /opt/stack/logs/smoke.started
/opt/stack/openstack-smoke-test.sh > /opt/stack/logs/smoke.log 2>&1
rc=$?
printf '%s\n' "$rc" > /opt/stack/logs/smoke.exit
date --iso-8601=seconds > /opt/stack/logs/smoke.finished
exit "$rc"
