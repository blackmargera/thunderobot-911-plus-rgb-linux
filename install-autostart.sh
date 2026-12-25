#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -eq 0 ]]; then
    echo "Run this as your desktop user, without sudo." >&2
    exit 1
fi

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
install_dir="${HOME}/.local/lib/thunderobot-rgb"
autostart_dir="${XDG_CONFIG_HOME:-${HOME}/.config}/autostart"
applications_dir="${HOME}/.local/share/applications"

install -d -m 0755 "$install_dir" "$autostart_dir" "$applications_dir"
install -m 0755 "$script_dir/thunderobot_rgb_gui_background.py" \
    "$install_dir/thunderobot_rgb_gui_background.py"

cat > "$autostart_dir/thunderobot-rgb.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Thunderobot Keyboard RGB
Comment=Restore keyboard RGB effects at login
Exec=/usr/bin/python3 "${install_dir}/thunderobot_rgb_gui_background.py" --autostart
Icon=preferences-desktop-keyboard
Terminal=false
X-GNOME-Autostart-enabled=true
DESKTOP
chmod 0644 "$autostart_dir/thunderobot-rgb.desktop"

cat > "$applications_dir/thunderobot-rgb.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Thunderobot Keyboard RGB
Comment=Open the keyboard RGB controls
Exec=/usr/bin/python3 "${install_dir}/thunderobot_rgb_gui_background.py"
Icon=preferences-desktop-keyboard
Terminal=false
Categories=Settings;HardwareSettings;
DESKTOP
chmod 0644 "$applications_dir/thunderobot-rgb.desktop"

echo "Installed the background GUI and enabled login autostart for $USER."
echo "At the next login, it restores the saved color, brightness and effect."
echo "The first start may show a Polkit authorization prompt."
