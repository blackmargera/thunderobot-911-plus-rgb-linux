# Thunderobot 911 Plus RGB keyboard control for Linux

A small Python/Tkinter desktop utility for controlling the RGB keyboard backlight of the Thunderobot 911 Plus (Clevo platform). This project documents the successful CachyOS setup and includes the GUI used to control it.

This is an independent community project, not an official Thunderobot, Clevo, or TUXEDO product.

## Tested configuration

| Component | Reported working setup |
|---|---|
| Laptop | Thunderobot 911 Plus |
| DMI board | NH79HX-H |
| Operating system | CachyOS (Arch Linux based) |
| Kernel | `7.3.8-1-cachyos` |
| Keyboard driver | `tuxedo_keyboard` 3.2.14 |
| WMI driver | `clevo_wmi` 0.1.1 |
| LED interface | `/sys/class/leds/rgb:kbd_backlight` |
| Channel order | `red green blue` |
| Maximum brightness | 255 |

The physical keyboard was confirmed to light up white and red through sysfs, and the original GUI was confirmed working. Other hardware and kernel versions have not been verified.

## Features

- Brightness slider and on/off controls
- Custom RGB colors and presets
- Breathing, rainbow, color cycle, pulse, heartbeat, color fade, candle flicker, and whole-keyboard wave effects
- Adjustable effect speed
- Polkit authorization for backlight writes, with the GUI itself running as your desktop user

The LED interface controls the **whole keyboard**. Per-key and multi-zone effects are not supported by this implementation.

## Choose a version

| File | Status and behavior |
|---|---|
| [`thunderobot_rgb_gui.py`](thunderobot_rgb_gui.py) | Baseline GUI confirmed working on the reported laptop. Closing the window stops software effects. |
| [`thunderobot_rgb_gui_background.py`](thunderobot_rgb_gui_background.py) | Background version. It can restore saved color, brightness and effect settings at login, and keep the animation running when the window is closed. The background behavior has not yet been verified after reboot on physical hardware. |

## Installation

### 1. Get the required driver working

Follow [Driver setup](docs/driver-setup.md) first. This GUI cannot create the LED device if the kernel driver has not registered it.

Check:

```bash
test -d /sys/class/leds/rgb:kbd_backlight && echo "RGB interface available"
cat /sys/class/leds/rgb:kbd_backlight/multi_index
```

Expected channel order for this laptop: `red green blue`.

### 2. Install the desktop dependencies on Arch/CachyOS

```bash
sudo pacman -Syu --needed git python tk polkit
python3 -c "import tkinter; print('Tkinter OK')"
command -v pkexec
```

A graphical Polkit authentication agent and a desktop session with Tk support are needed. Do not run the GUI itself as root.

### 3. Install a reviewed copy of the GUI

```bash
git clone https://github.com/blackmargera/thunderobot-911-plus-rgb-linux.git
cd thunderobot-911-plus-rgb-linux

# Review both scripts before installing. They invoke an authorized helper.
sudo install -d -o root -g root -m 0755 /usr/local/lib/thunderobot-rgb
sudo install -o root -g root -m 0644 thunderobot_rgb_gui.py \
    /usr/local/lib/thunderobot-rgb/thunderobot_rgb_gui.py
sudo install -o root -g root -m 0644 thunderobot_rgb_gui_background.py \
    /usr/local/lib/thunderobot-rgb/thunderobot_rgb_gui_background.py
```

Installing in this root-owned directory prevents ordinary user changes to a script that may subsequently be executed through `pkexec`. Only install code you trust; review updates before replacing the installed copy.

### 4. Run it

For the confirmed baseline:

```bash
/usr/bin/python3 /usr/local/lib/thunderobot-rgb/thunderobot_rgb_gui.py
```

Or try the background version (close the baseline first):

```bash
/usr/bin/python3 /usr/local/lib/thunderobot-rgb/thunderobot_rgb_gui_background.py
```

Authorize the helper when your desktop prompts for administrator authentication. Select a color, set a nonzero brightness, and start an effect if desired.

### 5. Optional desktop menu shortcut (background version)

Create `~/.local/share/applications/thunderobot-rgb.desktop` with:

```ini
[Desktop Entry]
Type=Application
Name=Thunderobot Keyboard RGB
Comment=Control keyboard backlight and lighting effects
Exec=/usr/bin/python3 /usr/local/lib/thunderobot-rgb/thunderobot_rgb_gui_background.py
Icon=preferences-desktop-keyboard
Terminal=false
Categories=Settings;HardwareSettings;
```

Launch it from the application menu. The background version is designed to reopen the existing window on a second launch. The desktop menu shortcut alone does not configure login autostart; use `install-autostart.sh` below for that.

## Troubleshooting and limitations

See [Troubleshooting](docs/troubleshooting.md) for missing interfaces, zero brightness, Tkinter errors, module loading, and background-effects behavior.

The kernel modules are **not** bundled. The exact driver checkout and any local modifications used during the original troubleshooting are not available in this repository.

## Make it start after reboot

Run this from the RGB project folder as your regular user. Use your trusted, locally adapted TUXEDO 3.2.14 checkout. The installer copies the driver sources into a clean build directory and builds only `tuxedo_keyboard` and `clevo_wmi`. It skips the incompatible `clevo_acpi` target and ignores stale binaries.

```bash
bash install-rgb-driver.sh ~/Downloads/tuxedo-keyboard
```

For automatic rebuilds install `dkms` and matching kernel headers before running this command. On standard CachyOS with the linux-cachyos kernel the header package is `linux-cachyos-headers`. If updating the kernel, boot the matching kernel first. With DKMS installed, the script registers `thunderobot-rgb/3.2.14.1` with autoinstall enabled. Future builds depend on compatible kernel APIs, headers and the LLVM toolchain. Without DKMS the script explicitly falls back to the current kernel only. Rerun it after installing DKMS.

Wait for **RGB interface ready**. Exit the previous controller completely and launch the GUI again. No reboot is needed for the initial check. This procedure has not been verified on the physical machine.

For desktop login effects, run `bash install-autostart.sh` once as your desktop user. Polkit may request authorization at login.

## Credits and licensing

The device access relies on TUXEDO's open-source keyboard drivers and the Linux LED class. Upstream driver projects retain their own copyright and licenses. This repository contains a standalone GUI and setup notes, not copies of the upstream driver. No independent license for the GUI has yet been specified.
