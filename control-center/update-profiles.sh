#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
dest="$HOME/.local/share/thunderobot-control-center/thunderobot-control-center.py"
if ! cmp -s fan_backend.py /usr/local/libexec/thunderobot-fans; then
    echo "The updated fan driver is required. Run bash install.sh first."
    exit 1
fi
install -m 0755 thunderobot-control-center.py "$dest"
bash ./enable-login.sh
exec /usr/bin/python3 "$dest"
