---
name: deploy-and-test
description: Use when deploying or testing the sv08maxpanel Python client on the Sovol SV08 Max printer over SSH, or when the panel app connects but does not update or keeps disconnecting. Covers rsync deploy, safe test with stock-UI restore, logs, and known Python 3.9/Moonraker pitfalls.
---

# Deploy and test sv08maxpanel

## Printer facts

- App path on printer: `/home/sovol/sv08maxpanel`
- Stock service: `makerbase-client.service`
- New service: `sv08maxpanel.service` — **do not enable while testing**
- Panel: TJC4827X243_011C, 480×272, `/dev/ttyS4` @ 115200 8N1
- Only one process can own `/dev/ttyS4`. The stock and new apps cannot run in
  parallel; Mainsail/Moonraker can.

## Deploy from the PC

```bash
tools/deploy.sh
# optional overrides:
REMOTE=sovol@192.168.0.5 DEST=/home/sovol/sv08maxpanel tools/deploy.sh
```

`tools/deploy.sh` uses rsync when available on both ends and falls back to tar
over ssh. It excludes `.git/`, `venv/`, `__pycache__/`, `*.pyc`, and
`sv08maxpanel.toml` so the printer config is not overwritten.

On the printer, once:

```bash
cd /home/sovol/sv08maxpanel
./install.sh
nano sv08maxpanel.toml
```

## Safe manual test

```bash
cd /home/sovol/sv08maxpanel
sudo tools/test-panel.sh
```

The script:

1. stops `makerbase-client`;
2. runs `venv/bin/python -m sv08maxpanel --config sv08maxpanel.toml`;
3. restores `makerbase-client` on exit, error, or Ctrl+C.

Because `sv08maxpanel.service` is not enabled, a power cycle still boots the
stock UI. Do not enable the new service until the app is verified.

## Automated/remote test (agent use)

Run the test in a new session so it survives the SSH command, wait, then signal
the Python process so the script restores stock:

```bash
ssh -o BatchMode=yes sovol@192.168.0.5 \
  'cd /home/sovol/sv08maxpanel && sudo setsid tools/test-panel.sh >/tmp/sv08test.log 2>&1 &'

sleep 30

ssh -o BatchMode=yes sovol@192.168.0.5 \
  'sudo pkill -INT -f "sv08maxpanel --config" || true; sleep 3; \
   echo "makerbase-client: $(systemctl is-active makerbase-client)"; \
   pgrep -af "sv08maxpanel --config" || true; \
   echo "--- log ---"; cat /tmp/sv08test.log'
```

Expected after cleanup:

- `makerbase-client: active`
- no `sv08maxpanel --config` process
- log ends with `Restoring stock UI...`

If the Python process was already dead, the script has already restored stock.

## Expected startup log

```text
moonraker: connected to ws://localhost:7125/websocket
moonraker: identifying
moonraker: response server.connection.identify id=...
moonraker: listing objects
moonraker: response printer.objects.list id=...
moonraker: subscribing to 7 objects: [...]
moonraker: response printer.objects.subscribe id=...
moonraker: subscribed to 7 objects
```

The stock UI looks unchanged by design: compatibility mode drives the existing
TFT pages/objects. Verify the process is running and values update, not that the
layout looks different.

## Known pitfalls / fixes

- **Python 3.9 asyncio loop binding:** `asyncio.Queue`/`Lock` bind to the loop at
  creation. Build `App` inside `asyncio.run()` via `__main__._run()`. Creating it
  before `asyncio.run()` causes
  `got Future attached to a different loop`.
- **Moonraker WebSocket timeouts:** start the receive task before sending
  requests, or responses are never read and every request times out after 10 s.
- **Subscribe hangs with large object set:** subscribe to the minimal set:
  `extruder`, `heater_bed`, `heater_generic chamber_temp`, `gcode_move`,
  `toolhead`, `print_stats`, `display_status`, `webhooks`. Avoid `configfile`,
  `bed_mesh`, and peripherals in the initial subscription.
- **Shutdown warning:**
  `panel: serial read failed: an integer is required (got type NoneType)`
  can appear when the reader thread is torn down during termination. It is
  harmless during a test exit but should be fixed later.
- **Screen looks unmodified:** expected in compatibility mode. Check
  `pgrep -af sv08maxpanel` and `systemctl is-active makerbase-client`; during a
  test the stock service must be inactive.
- **Still stuck:** run manually with debug logs:

  ```bash
  sudo systemctl stop makerbase-client
  cd /home/sovol/sv08maxpanel
  sudo ./venv/bin/python -m sv08maxpanel --config sv08maxpanel.toml --log-level DEBUG
  ```

## Permanent switch (only after verification)

```bash
# new
sudo systemctl disable --now makerbase-client
sudo systemctl enable --now sv08maxpanel

# back to stock
sudo systemctl disable --now sv08maxpanel
sudo systemctl enable --now makerbase-client
```

## Useful checks

```bash
pgrep -af sv08maxpanel
systemctl is-active makerbase-client
systemctl is-active sv08maxpanel
journalctl -u makerbase-client -b --no-pager | tail
cat /tmp/sv08test.log
```
