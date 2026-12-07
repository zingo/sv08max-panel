#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

python3 -m venv "$DIR/venv"
"$DIR/venv/bin/pip" install --upgrade pip
"$DIR/venv/bin/pip" install -r "$DIR/requirements.txt"

if [ ! -f "$DIR/sv08maxpanel.toml" ]; then
    cp "$DIR/sv08maxpanel.toml.example" "$DIR/sv08maxpanel.toml"
    echo "Created $DIR/sv08maxpanel.toml — edit it before starting."
fi

echo "Python environment ready: $DIR/venv"
echo "Install the systemd unit from $DIR/systemd/sv08maxpanel.service if needed."
