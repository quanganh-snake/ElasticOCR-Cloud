#!/usr/bin/env bash
set +e
rm -f /opt/stack/logs/demo-bootstrap.exit
date --iso-8601=seconds > /opt/stack/logs/demo-bootstrap.started
/opt/stack/openstack-demo-bootstrap.sh > /opt/stack/logs/demo-bootstrap.log 2>&1
rc=$?
printf '%s\n' "$rc" > /opt/stack/logs/demo-bootstrap.exit
date --iso-8601=seconds > /opt/stack/logs/demo-bootstrap.finished
exit "$rc"
