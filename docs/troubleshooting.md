# Troubleshooting

## "RGB keyboard interface not found"

Check whether Linux has registered the required LED:

```bash
ls /sys/class/leds/
lsmod | grep -Ei 'tuxedo|clevo'
sudo dmesg | grep -Ei 'tuxedo|clevo|wmi|kbd.backlight' | tail -n 50
```

If the modules are loaded but `rgb:kbd_backlight` is absent, the GUI cannot fix this; the driver must successfully bind to the device. See [driver setup](driver-setup.md). Loading only the keyboard module may be insufficient; the successful setup also loaded `clevo_wmi`.

If only Caps Lock, Num Lock, network or wireless LEDs appear, do not give the GUI access to those unrelated devices.

## The keyboard has the correct colors but is dark

```bash
cat /sys/class/leds/rgb:kbd_backlight/brightness
cat /sys/class/leds/rgb:kbd_backlight/max_brightness
```

The tested machine initially reported brightness `0`. Try a positive brightness in the GUI and select a preset. If needed, perform the manual LED test in the driver notes first.

## Tkinter cannot import, or libtk8.6.so is missing

Check your system Python:

```bash
/usr/bin/python3 -c "import tkinter; print('Tkinter OK')"
pacman -Q python tk
```

On an Arch-based system, update packages together and ensure compatible Python and Tk are installed:

```bash
sudo pacman -Syu --needed python tk
```

If this persists after a full system update, investigate your installed Python's linked Tk library and distribution package versions. Avoid creating a manual symlink from an incompatible Tk ABI or mixing libraries from other distributions.

## Polkit or authentication is unavailable

```bash
command -v pkexec
```

Install the distribution's Polkit package and ensure a graphical authentication agent is available in your desktop session. Launch the application as the desktop user using the trusted, installed copy, not via `sudo python3`. Canceling authentication will prevent the GUI from changing the LED. Exit and reopen to reconnect.

## Effects stop when the GUI is closed

That behavior is expected for the baseline GUI because its effects run in the Tk event loop. Try the experimental background version instead.

1. Exit the baseline GUI.
2. Open the background version and authorize the helper.
3. Select a color, positive brightness and effect.
4. Click **Start effect**.
5. Click **Hide window (keep effects)** or close the window.
6. Launch the exact same background script as the same desktop user again to reopen its existing window.
7. Select **Exit completely** when you want to stop the software effect and exit.

The background process and authorized helper must stay alive. Do not kill the process and expect the animation to continue; the driver only retains the last written state. The background process does not survive logout or reboot by itself. Run `./install-autostart.sh` as your desktop user to start it again on login and restore its saved color, brightness and effect. The first login may require Polkit authorization.

## The GUI stopped working after reboot

Check the driver interface first:

```bash
uname -r
lsmod | grep -Ei 'tuxedo|clevo'
ls -ld /sys/class/leds/rgb:kbd_backlight
```

If the LED directory is missing, the custom modules were not installed for this booted kernel or failed to load. Rebuild both modules for the running kernel and rerun:

```bash
sudo ./install-driver-modules.sh \\
  ~/Downloads/tuxedo-keyboard/tuxedo_keyboard.ko \\
  ~/Downloads/tuxedo-keyboard/clevo_wmi.ko
```

Reboot and check the LED directory again. The module installer rejects a module built for a different kernel. A kernel upgrade requires rebuilding or obtaining compatible modules and rerunning the installer.

If the LED directory exists but the effect did not start, confirm that login autostart is installed:

```bash
test -f "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/thunderobot-rgb.desktop" && echo "RGB autostart installed"
ps -u "$USER" -o pid,args | grep '[t]hunderobot_rgb_gui_background.py'
```

Launch **Thunderobot Keyboard RGB** from the application menu to reopen the background controller. If the initial Polkit prompt was canceled, close the process, launch it again, and approve the prompt.

## Driver module verification failed; kernel tainted

An unsigned, manually loaded kernel module can produce a module-verification/taint warning. This happened on the reported machine. It's not proof that the module failed to load: use `lsmod` and the LED interface to check. Review the kernel log for actual initialization errors. Signed module enforcement may prevent loading on some systems.

## Reporting a new compatibility result

If opening an issue, include your laptop model/board, Linux distribution, `uname -r`, module versions, LED node listing, channel order, and the error message. Remove serial numbers, hostnames, usernames, unrelated logs, and other private data before sharing. Specify the GUI version and whether you tested static colors or software effects.
