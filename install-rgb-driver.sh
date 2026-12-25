#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
project=$PWD
source_dir=${1:-"$HOME/Downloads/tuxedo-keyboard"}
kernel=$(uname -r)
headers=/usr/lib/modules/$kernel/build
package=thunderobot-rgb
version=3.2.14.1
if (( EUID == 0 )); then
    echo "Run as your desktop user. The installer calls sudo when needed." >&2
    exit 1
fi
if [[ ! -f "$headers/Makefile" ]]; then
    echo "Missing headers for $kernel. Check the installed kernel and headers before continuing." >&2
    exit 1
fi
if [[ ! -f "$source_dir/src/tuxedo_keyboard.c" || ! -f "$source_dir/src/clevo_wmi.c" ]]; then
    echo "Pass the absolute path of your trusted tuxedo-keyboard checkout." >&2
    exit 1
fi
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
stage=$work/$package-$version
mkdir -p "$stage/src"
cp "$source_dir"/src/*.h "$source_dir/src/tuxedo_keyboard.c" "$source_dir/src/clevo_wmi.c" "$stage/src/"
if [[ -f "$source_dir/LICENSE" ]]; then cp "$source_dir/LICENSE" "$stage/"; fi
printf '%s\n' 'obj-m := src/tuxedo_keyboard.o src/clevo_wmi.o' > "$stage/Makefile"
cat > "$stage/dkms.conf" <<'DKMS'
PACKAGE_NAME="thunderobot-rgb"
PACKAGE_VERSION="3.2.14.1"
MAKE[0]="make -C /usr/lib/modules/${kernelver}/build M=${dkms_tree}/${PACKAGE_NAME}/${PACKAGE_VERSION}/build LLVM=1 modules"
BUILT_MODULE_NAME[0]="tuxedo_keyboard"
BUILT_MODULE_LOCATION[0]="src/"
DEST_MODULE_LOCATION[0]="/updates/dkms"
BUILT_MODULE_NAME[1]="clevo_wmi"
BUILT_MODULE_LOCATION[1]="src/"
DEST_MODULE_LOCATION[1]="/updates/dkms"
AUTOINSTALL="yes"
DKMS
if command -v dkms >/dev/null; then
    saved=/usr/src/$package-$version
    if [[ -e "$saved" ]]; then
        for file in Makefile dkms.conf src; do
            sudo diff -qr "$stage/$file" "$saved/$file" || {
                echo "Existing DKMS source differs. Review it before replacing it." >&2
                exit 1
            }
        done
    else
        sudo install -d -m 0755 "$saved/src"
        sudo install -m 0644 "$stage"/src/* "$saved/src/"
        sudo install -m 0644 "$stage/Makefile" "$stage/dkms.conf" "$saved/"
        if [[ -f "$stage/LICENSE" ]]; then sudo install -m 0644 "$stage/LICENSE" "$saved/"; fi
    fi
    if [[ ! -L /var/lib/dkms/$package/$version/source ]]; then
        sudo dkms add -m "$package" -v "$version"
    fi
    sudo dkms install -m "$package" -v "$version" -k "$kernel"
    sudo dkms status -m "$package" -v "$version"
else
    echo "DKMS unavailable. Installing for $kernel only. Rerun after installing dkms."
    make -C "$headers" M="$stage" LLVM=1 modules
    sudo bash "$project/install-driver-modules.sh" "$stage/src/tuxedo_keyboard.ko" "$stage/src/clevo_wmi.ko"
fi
sudo depmod -a "$kernel"
for name in tuxedo_keyboard clevo_wmi; do
    modinfo -n "$name"
    sudo modprobe "$name"
done
led=/sys/class/leds/rgb:kbd_backlight
for attempt in {1..20}; do
    if [[ -e "$led/multi_intensity" && -e "$led/brightness" && -e "$led/max_brightness" ]]; then
        sudo install -d -m 0755 /etc/modules-load.d
        config=/etc/modules-load.d/thunderobot-rgb.conf
        if [[ ! -f "$config" ]] || ! grep -qx tuxedo_keyboard "$config" || ! grep -qx clevo_wmi "$config"; then
            printf '%s\n' tuxedo_keyboard clevo_wmi | sudo tee "$config" >/dev/null
        fi
        echo "RGB interface ready. Boot loading configured. Reopen the GUI."
        exit 0
    fi
    sleep 0.25
done
echo "Modules loaded but RGB device missing. Check the kernel log before rebooting." >&2
exit 1
