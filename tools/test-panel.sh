#!/usr/bin/env bash
# Run the new panel client temporarily, then restore the stock UI.
# Run on the printer with: sudo tools/test-panel.sh
# Root is required for systemctl/serial access; cleanup uses pkill as a
# last-resort fail-safe.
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

if systemctl is-active --quiet sv08maxpanel; then
  echo "sv08maxpanel.service is running; stop it first:" >&2
  echo "  sudo systemctl stop sv08maxpanel" >&2
  exit 1
fi

if pgrep -f "[s]v08maxpanel --config" >/dev/null 2>&1; then
  echo "Another sv08maxpanel process is already running; stop it first." >&2
  exit 1
fi

LOG="${LOG:-/tmp/sv08maxpanel.log}"
LOG_LEVEL="${LOG_LEVEL:-DEBUG}"
: > "$LOG"
exec > >(tee -a "$LOG") 2>&1
echo "Logging to $LOG (level $LOG_LEVEL)"

child=""
restored=0
done_file="/tmp/sv08maxpanel-test.$$.restored"
app_pid_file="/tmp/sv08maxpanel-test.$$.app.pid"
rm -f "$done_file" "$app_pid_file"
setsid bash -c '
  parent=$1; log=$2; done_file=$3; app_pid_file=$4
  while kill -0 "$parent" 2>/dev/null; do
    if [[ -f "$app_pid_file" ]]; then
      app=$(cat "$app_pid_file" 2>/dev/null || true)
      if [[ -n "$app" ]] && ! kill -0 "$app" 2>/dev/null; then
        break
      fi
    fi
    sleep 1
  done
  sleep 2
  if [[ -e "$done_file" ]]; then
    rm -f "$done_file" "$app_pid_file"
    exit 0
  fi
  {
    echo "$(date "+%F %T") test-panel parent/app gone without cleanup; forcing restore"
    pkill -KILL -f "[s]v08maxpanel --config" 2>/dev/null || true
    systemctl start makerbase-client || true
  } >>"$log" 2>&1
  rm -f "$done_file" "$app_pid_file"
' _ "$$" "$LOG" "$done_file" "$app_pid_file" >/dev/null 2>&1 &
restore_stock() {
  trap - EXIT INT TERM HUP
  if [[ $restored -ne 0 ]]; then
    return
  fi
  restored=1

  if [[ -n "$child" ]] && kill -0 "$child" 2>/dev/null; then
    echo
    echo "Stopping sv08maxpanel..."
    kill -INT "$child" 2>/dev/null || true
    sleep 1
    if kill -0 "$child" 2>/dev/null; then
      kill -TERM "$child" 2>/dev/null || true
      sleep 1
    fi
    if kill -0 "$child" 2>/dev/null; then
      kill -KILL "$child" 2>/dev/null || true
    fi
  fi

  # Fail-safe: catch a stuck/extra instance even if the PID was lost.
  if pgrep -f "[s]v08maxpanel --config" >/dev/null 2>&1; then
    echo "Force-killing leftover sv08maxpanel..."
    pkill -KILL -f "[s]v08maxpanel --config" 2>/dev/null || true
  fi

  echo "Restoring stock UI (makerbase-client)..."
  systemctl start makerbase-client || true
  touch "$done_file"
  rm -f "$app_pid_file"
}
trap restore_stock EXIT
trap 'restore_stock; exit 130' INT TERM HUP

cd "$REPO_DIR"

echo "Stopping stock UI (makerbase-client)..."
systemctl stop makerbase-client

echo "Starting sv08maxpanel. Press Ctrl+C to stop and restore the stock UI."
status=0
args=(--config "$CONFIG" --log-level "$LOG_LEVEL")
if [[ ${FAKE_PRINT:-0} == 1 ]]; then
  args+=(--fake-print)
fi
if [[ ${DRY_RUN:-0} == 1 || ${FAKE_PRINTER:-0} == 1 ]]; then
  args+=(--dry-run)
fi
if [[ ${REAL_GCODE:-0} == 1 ]]; then
  args+=(--real-gcode)
fi
if [[ -n ${START_PAGE:-} ]]; then
  args+=(--start-page "$START_PAGE")
fi
"$PYTHON" -m sv08maxpanel "${args[@]}" &
child=$!
printf "%s\n" "$child" >"$app_pid_file"
wait "$child" || status=$?

echo "sv08maxpanel exited with status $status"
exit "$status"
