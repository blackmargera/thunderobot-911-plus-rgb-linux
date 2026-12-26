#!/usr/bin/env bash
set -euo pipefail
dir="$HOME/.config/autostart"
mkdir -p "$dir"
cat > "$dir/thunderobot-control-center.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Thunderobot cooling profile
Exec=/usr/bin/python3 "$HOME/.local/share/thunderobot-control-center/thunderobot-control-center.py" --restore
Terminal=false
X-GNOME-Autostart-enabled=true
DESKTOP
