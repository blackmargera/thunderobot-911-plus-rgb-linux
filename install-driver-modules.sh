#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
    echo "Run with sudo: sudo $0 /path/to/tuxedo_keyboard.ko /path/to/clevo_wmi.ko" >&2
    exit 1
fi
if [[ $# -ne 2 ]]; then
    echo "Usage: sudo $0 /path/to/tuxedo_keyboard.ko /path/to/clevo_wmi.ko" >&2
    exit 2
fi

keyboard_module=$1
wmi_module=$2
kernel_release=$(uname -r)
module_root="/usr/lib/modules/${kernel_release}/extra/thunderobot-rgb"
module_config="/etc/modules-load.d/thunderobot-rgb.conf"

for module_file in "$keyboard_module" "$wmi_module"; do
    if [[ ! -f "$module_file" ]]; then
        echo "Module file not found: $module_file" >&2
        exit 1
    fi
    if ! command -v modinfo >/dev/null 2>&1; then
        echo "modinfo is required; install kmod first." >&2
        exit 1
    fi
    module_kernel=$(modinfo -F vermagic "$module_file" | awk '{print $1}')
    if [[ "$module_kernel" != "$kernel_release" ]]; then
        echo "Kernel mismatch for $module_file" >&2
        echo "  module: ${module_kernel:-unknown}" >&2
        echo "  running: $kernel_release" >&2
        echo "Build both modules for the currently running kernel, then rerun." >&2
        exit 1
    fi
done

keyboard_name=$(modinfo -F name "$keyboard_module")
wmi_name=$(modinfo -F name "$wmi_module")
if [[ "$keyboard_name" != "tuxedo_keyboard" || "$wmi_name" != "clevo_wmi" ]]; then
    echo "Unexpected module names: got '$keyboard_name' and '$wmi_name'." >&2
    exit 1
fi

install -d -o root -g root -m 0755 "$module_root"
install -o root -g root -m 0644 "$keyboard_module" "$module_root/tuxedo_keyboard.ko"
install -o root -g root -m 0644 "$wmi_module" "$module_root/clevo_wmi.ko"
depmod -a "$kernel_release"
install -d -o root -g root -m 0755 "$(dirname "$module_config")"
printf '%s\n' tuxedo_keyboard clevo_wmi > "$module_config"
chmod 0644 "$module_config"

if [[ ! -d /sys/class/leds/rgb:kbd_backlight ]]; then
    echo "Installed modules for $kernel_release and enabled boot loading."
    echo "Reboot, then verify /sys/class/leds/rgb:kbd_backlight exists."
else
    echo "Installed modules for $kernel_release and enabled boot loading."
    echo "The LED interface is present now; reboot once to verify automatic loading."
fi
