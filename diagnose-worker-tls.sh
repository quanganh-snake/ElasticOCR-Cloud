#!/usr/bin/env bash
set -eo pipefail

FIP=172.24.4.97
TARGET=1.1.1.1
KEY=/opt/stack/.ssh/ocr-worker
KNOWN=/opt/stack/.ssh/ocr-worker-known-hosts

rm -f /tmp/tls-enp0s18.log /tmp/tls-br-ex.log
sudo timeout 18 tcpdump -nn -i enp0s18 "host $TARGET and tcp port 443" -vvv > /tmp/tls-enp0s18.log 2>&1 &
p1=$!
sudo timeout 18 tcpdump -nn -i br-ex "host $TARGET and tcp port 443" -vvv > /tmp/tls-br-ex.log 2>&1 &
p2=$!
sleep 2
ssh -i "$KEY" \
  -o BatchMode=yes \
  -o ConnectTimeout=10 \
  -o StrictHostKeyChecking=yes \
  -o UserKnownHostsFile="$KNOWN" \
  ubuntu@"$FIP" \
  "curl -4 -vk --max-time 10 -o /dev/null https://$TARGET" || true
wait "$p1" || true
wait "$p2" || true

printf '%s\n' '=== enp0s18 ==='
cat /tmp/tls-enp0s18.log
printf '%s\n' '=== br-ex ==='
cat /tmp/tls-br-ex.log
printf '%s\n' '=== offload enp0s18 ==='
sudo ethtool -k enp0s18
printf '%s\n' '=== offload br-ex ==='
sudo ethtool -k br-ex
