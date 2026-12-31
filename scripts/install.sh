#!/bin/bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALL_DIR="/opt/internet-monitor"
BIN_PATH="/usr/local/bin/internet-monitor"
SERVICE_PATH="/etc/systemd/system/internet-monitor.service"

mkdir -p "${INSTALL_DIR}"
rsync -a --delete \
  --exclude '__pycache__' \
  --exclude '.pytest_cache' \
  --exclude 'database/' \
  --exclude 'logs/' \
  "${ROOT_DIR}/" "${INSTALL_DIR}/"

install -m 0755 "${INSTALL_DIR}/scripts/internet-monitor" "${BIN_PATH}"
install -d -m 0755 "${INSTALL_DIR}/database" "${INSTALL_DIR}/logs"
install -m 0644 "${INSTALL_DIR}/systemd/internet-monitor.service" "${SERVICE_PATH}"

systemctl daemon-reload
systemctl enable --now internet-monitor.service
