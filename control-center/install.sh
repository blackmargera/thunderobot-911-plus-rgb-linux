#!/usr/bin/env bash
set -euo pipefail
APP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DEST="$HOME/.local/share/thunderobot-control-center"
BIN_DIR="$HOME/.local/bin"
APP_LAUNCHER="$HOME/.local/share/applications/thunderobot-control-center.desktop"
if [[ "$(modinfo -F vermagic "$APP_DIR/tuxedo_io_fans.ko" | awk '{print $1}')" != "$(uname -r)" ]]; then
    printf '%s\n' "The module needs rebuilding for kernel $(uname -r). Run make in $APP_DIR."
    exit 1
fi
sudo -v
# Remove the obsolete rule for a user-writable helper from v1.
sudo rm -f /etc/polkit-1/rules.d/49-thunderobot-control-center.rules
if lsmod | awk '{print $1}' | grep -qx tuxedo_io_fans; then
    sudo modprobe -r tuxedo_io_fans
fi
sudo install -D -m 0644 "$APP_DIR/tuxedo_io_fans.ko" "/usr/lib/modules/$(uname -r)/extra/tuxedo_io_fans.ko"
sudo depmod -a
sudo modprobe tuxedo_io_fans
sudo udevadm settle
sudo test -c /dev/thunderobot-fans
sudo tee /etc/modules-load.d/thunderobot-control-center.conf >/dev/null <<'MODULE'
tuxedo_io_fans
MODULE
sudo install -D -o root -g root -m 0755 "$APP_DIR/fan_backend.py" /usr/local/libexec/thunderobot-fans
sudo tee /etc/polkit-1/rules.d/49-thunderobot-control-center.rules >/dev/null <<RULE
polkit.addRule(function(action, subject) {
    if (action.id == "org.freedesktop.policykit.exec" &&
        subject.user == "$(id -un)" && subject.local && subject.active &&
        action.lookup("program") == "/usr/local/libexec/thunderobot-fans") {
        return polkit.Result.YES;
    }
});
RULE
mkdir -p "$DEST" "$BIN_DIR" "$(dirname "$APP_LAUNCHER")"
install -m 0755 "$APP_DIR/thunderobot-control-center.py" "$DEST/thunderobot-control-center.py"
cat > "$APP_LAUNCHER" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Thunderobot Control Center
Comment=Fan and keyboard control for Thunderobot 911 Plus
Exec=$BIN_DIR/thunderobot-control-center
Icon=preferences-system
Terminal=false
Categories=System;Settings;
StartupNotify=true
DESKTOP
cat > "$BIN_DIR/thunderobot-control-center" <<LAUNCHER
#!/usr/bin/env bash
exec /usr/bin/python3 "$DEST/thunderobot-control-center.py" "\$@"
LAUNCHER
chmod 755 "$BIN_DIR/thunderobot-control-center"
bash "$APP_DIR/enable-login.sh"
printf 'Installed Thunderobot Control Center. Launch from the app menu or run %s\n' "$BIN_DIR/thunderobot-control-center"
