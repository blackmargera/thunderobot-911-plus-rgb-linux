# Thunderobot Control Center for CachyOS

Experimental fan and power control for the Thunderobot 911 Plus with Clevo board NH79HX-H. The two firmware reads returned data on this board. Maximum speed, automatic mode, sensor scaling and login restoration still need hardware confirmation.

| Profile | CachyOS power mode | Fan request |
| --- | --- | --- |
| Automatic | Leave the current mode alone | Firmware automatic |
| Power Saving | Power saver | Firmware automatic |
| Medium | Balanced | Firmware automatic |
| Maximum | Performance | Full cooling |

Automatic keeps your existing system power selection, including performance if you just used Maximum. Choose Medium to return to balanced power. The dashboard displays firmware readings, not calibrated RPM. The highlighted selection reflects requests made in this window.

## Update an existing installation

Close the window. From this folder run `bash update-profiles.sh`. This updates the desktop app and enables login restoration. Select a profile once. A successful selection replaces the saved preference in `~/.config/thunderobot-control-center/profile`. If the helper version differs, follow the full installation steps below.

## First installation

Install Python with Tk, polkit, power-profiles-daemon, make, LLVM and the running kernel's headers. Check that `powerprofilesctl list` works. The matching TUXEDO keyboard driver must export clevo_evaluate_method and clevo_wmi must be active. The Makefile expects the matching built driver source and Module.symvers in ~/Downloads/tuxedo-keyboard. Adjust both paths for other locations.

From the repository root run

```bash
cd control-center
make
bash install.sh
~/.local/bin/thunderobot-control-center
```

The installer uses sudo to install the board-specific kernel module, configure boot loading and install a root-owned helper. An active local session for the installing user can invoke that helper via polkit. The RGB shortcut uses the separately installed keyboard app. Rebuild with `make clean`, `make` and `bash install.sh` after changing kernels. The fan module is not registered with DKMS.

## Login behavior

The desktop autostart entry runs the app once with `--restore` at graphical login, without opening a window. It retries temporary failures and attempts a desktop notification if all retries fail. No selection means no fan or power change. Closing the app leaves the requested settings in place. If the performance request fails after a maximum fan request, the app requests automatic fans again. A failed selection leaves the previous login preference intact.

To stop restoring at login, remove only `~/.config/autostart/thunderobot-control-center.desktop`. Choose Automatic before closing if you want firmware control immediately.
