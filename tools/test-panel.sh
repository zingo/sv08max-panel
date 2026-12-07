#!/usr/bin/env bash
# Run the new panel client temporarily, then restore the stock UI.
# Run on the printer with: sudo tools/test-panel.sh
set -euo pipefail

REPO_DIR="${REPO_DIR:-/home/sovol/sv08maxpanel}"
CONFIG="${CONFIG:-$REPO_DIR/sv08maxpanel.toml}"
PYTHON="${PYTHON:-$REPO_DIR/venv/bin/python}"

if [[ ${EUID} -ne 0 ]]; then
  echo "Run with sudo: sudo $0" >&2
  exit 1
fi

if [[ ! -x "$PYTHON" ]]; then
  echo "Missing $PYTHON" >&2
  echo "Run ./install.sh in $REPO_DIR first." >&2
  exit 1
fi

if [[ ! -f "$CONFIG" ]]; then
  echo "Missing $CONFIG" >&2
  echo "Copy sv08maxpanel.toml.example to sv08maxpanel.toml and edit it." >&2
  exit 1
fi

restored=0
restore_stock() {
  if [[ $restored -eq 0 ]]; then
    restored=1
    echo
    echo "Restoring stock UI (makerbase-client)..."
    systemctl start makerbase-client || true
  fi
}
trap restore_stock EXIT
trap 'exit 130' INT TERM

cd "$REPO_DIR"

echo "Stopping stock UI (makerbase-client)..."
systemctl stop makerbase-client

echo "Starting sv08maxpanel. Press Ctrl+C to stop and restore the stock UI."
status=0
"$PYTHON" -m sv08maxpanel --config "$CONFIG" || status=$?

echo "sv08maxpanel exited with status $status"
exit "$status"
