# Driver setup

The GUI requires a Linux multicolor LED node. On the tested Thunderobot 911 Plus (board NH79HX-H), the required node was exposed by the TUXEDO keyboard driver and Clevo WMI module.

## Upstream and prerequisites

- Legacy driver: [tuxedocomputers/tuxedo-keyboard](https://github.com/tuxedocomputers/tuxedo-keyboard).
- The legacy project's repository notes that development moved to [tuxedo-drivers](https://gitlab.com/tuxedocomputers/development/packages/tuxedo-drivers).
- You need matching running-kernel headers and a compatible compiler/toolchain. The reported successful local build used LLVM.

Check the hardware and running kernel:

```bash
cat /sys/class/dmi/id/product_name
cat /sys/class/dmi/id/board_name
uname -r
ls -ld "/usr/lib/modules/$(uname -r)/build"
```

Install matching CachyOS/Arch kernel headers for your kernel flavor before attempting a build. Do not assume generic Arch headers match a CachyOS kernel. Review upstream build requirements and use a maintained, compatible driver where possible.

## Historical working configuration

The author reported a local `tuxedo-keyboard` checkout, kernel `7.3.8-1-cachyos`, keyboard module version `3.2.14` and Clevo WMI module version `0.1.1`. The exact source commit/local patch set was not captured. The following records the commands used with the successfully built modules; it is not a promise that a fresh checkout of the archived upstream source will build unchanged on the same or a newer kernel.

## Build and install the two RGB modules

Run this from the RGB project folder as your regular user. Use your trusted, locally adapted TUXEDO 3.2.14 checkout. The installer copies the driver sources into a clean build directory and builds only `tuxedo_keyboard` and `clevo_wmi`. It skips the incompatible `clevo_acpi` target and ignores stale binaries.

```bash
bash install-rgb-driver.sh ~/Downloads/tuxedo-keyboard
```

For automatic rebuilds install `dkms` and matching kernel headers before running this command. On standard CachyOS with the linux-cachyos kernel the header package is `linux-cachyos-headers`. If updating the kernel, boot the matching kernel first. With DKMS installed, the script registers `thunderobot-rgb/3.2.14.1` with autoinstall enabled. Future builds depend on compatible kernel APIs, headers and the LLVM toolchain. Without DKMS the script explicitly falls back to the current kernel only. Rerun it after installing DKMS.

Wait for **RGB interface ready**. Exit the previous controller completely and launch the GUI again. No reboot is needed for the initial check. This procedure has not been verified on the physical machine.

The reported working test did not require `clevo_acpi`. If a compatible module is already loaded, do not blindly insert a duplicate. Check `lsmod` first.

The installer checks each module's name and kernel vermagic, copies them into `/usr/lib/modules/$(uname -r)/extra/thunderobot-rgb`, runs `depmod`, and writes `/etc/modules-load.d/thunderobot-rgb.conf`. Reboot to test the automatic load, then check:

```bash
lsmod | grep -Ei 'tuxedo|clevo|led_class_multicolor|sparse_keymap'
test -d /sys/class/leds/rgb:kbd_backlight && echo "RGB interface available"
```

The original machine reported Secure Boot disabled, and the locally built modules were unsigned. If your machine requires signed kernel modules, use the distribution's supported module signing/install procedure. Do not disable Secure Boot just to install this GUI.

## Check the actual LED node

```bash
ls -l /sys/class/leds/
cat /sys/class/leds/rgb:kbd_backlight/max_brightness
cat /sys/class/leds/rgb:kbd_backlight/brightness
cat /sys/class/leds/rgb:kbd_backlight/multi_index
cat /sys/class/leds/rgb:kbd_backlight/multi_intensity
```

The tested outputs were maximum brightness `255`, initial brightness `0`, channel order `red green blue`, and initial channel intensities `255 255 255`.

To verify basic operation manually on that interface:

```bash
printf '255 255 255\n' | sudo tee /sys/class/leds/rgb:kbd_backlight/multi_intensity
printf '255\n' | sudo tee /sys/class/leds/rgb:kbd_backlight/brightness
printf '255 0 0\n' | sudo tee /sys/class/leds/rgb:kbd_backlight/multi_intensity
```

These commands should produce white then red at full brightness on the reported hardware. Start at lower brightness if desired. If the maximum brightness or channel order differs, adapt the test and do not assume this GUI is compatible.

Set brightness to zero to turn the LED off:

```bash
printf '0\n' | sudo tee /sys/class/leds/rgb:kbd_backlight/brightness
```

## Reboots and kernel updates

Check `dkms status` after upgrades. With the manual fallback, rerun the two-module installer for each new kernel.

When updating the kernel, recheck the interface, module version and vermagic. If the driver fails to build, consult the maintained upstream project rather than using an incompatible precompiled `.ko` file.
