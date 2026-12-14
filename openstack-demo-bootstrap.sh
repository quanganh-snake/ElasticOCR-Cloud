#!/usr/bin/env bash
set -eo pipefail

test "$(id -un)" = stack
source /opt/stack/devstack/openrc admin admin

IMAGE_DIR=/opt/stack/cloud-images
IMAGE_NAME=ubuntu-noble-amd64
IMAGE_FILE=noble-server-cloudimg-amd64.img
BASE=https://cloud-images.ubuntu.com/noble/current

mkdir -p "$IMAGE_DIR"
cd "$IMAGE_DIR"
wget -q --show-progress -c "$BASE/$IMAGE_FILE"
wget -q -O SHA256SUMS "$BASE/SHA256SUMS"
wget -q -O SHA256SUMS.gpg "$BASE/SHA256SUMS.gpg"
gpgv --keyring /usr/share/keyrings/ubuntu-cloudimage-keyring.gpg SHA256SUMS.gpg SHA256SUMS
grep "$IMAGE_FILE$" SHA256SUMS | sha256sum -c -
qemu-img info "$IMAGE_FILE"

if ! openstack image show "$IMAGE_NAME" >/dev/null 2>&1; then
  openstack image create "$IMAGE_NAME" \
    --disk-format qcow2 \
    --container-format bare \
    --public \
    --file "$IMAGE_FILE"
fi

if ! openstack flavor show ocr.small >/dev/null 2>&1; then
  openstack flavor create --vcpus 1 --ram 2048 --disk 10 ocr.small
fi

source /opt/stack/devstack/openrc demo demo
mkdir -p /opt/stack/.ssh
chmod 700 /opt/stack/.ssh
if [[ ! -f /opt/stack/.ssh/ocr-worker ]]; then
  ssh-keygen -q -t ed25519 -N '' -f /opt/stack/.ssh/ocr-worker
fi
if ! openstack keypair show ocr-key >/dev/null 2>&1; then
  openstack keypair create --public-key /opt/stack/.ssh/ocr-worker.pub ocr-key >/dev/null
fi

if ! openstack security group show ocr-workers >/dev/null 2>&1; then
  openstack security group create ocr-workers >/dev/null
  monitor_ip="$(ip -4 -o addr show dev br-ex scope global | sed -n 's#.* inet \([0-9.]*\)/.*#\1/32#p' | head -n 1)"
  test -n "$monitor_ip"
  for port in 22 8000 9100; do
    openstack security group rule create \
      --ingress --ethertype IPv4 --protocol tcp \
      --dst-port "$port" --remote-ip "$monitor_ip" ocr-workers >/dev/null
  done
  openstack security group rule create \
    --ingress --ethertype IPv4 --protocol icmp \
    --remote-ip "$monitor_ip" ocr-workers >/dev/null
fi

printf '%s\n' 'Demo resources prepared.'
