#!/usr/bin/env python3
"""Fan and RGB dashboard for the Thunderobot 911 Plus."""
import json
import os
import fcntl
import tempfile
import time
import queue
import threading
import pathlib
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk

CONFIG = pathlib.Path.home() / ".config/thunderobot-control-center"
PROFILE = CONFIG / "profile"
NAMES = {"auto": "Automatic", "power-saver": "Power Saving",
         "balanced": "Medium", "performance": "Maximum"}


def saved():
    try:
        key = PROFILE.read_text().strip()
    except FileNotFoundError:
        return None
    if key not in NAMES:
        raise ValueError("Unknown saved profile. Select a profile again.")
    return key


def save(key):
    if key not in NAMES:
        raise ValueError("Invalid profile")
    with tempfile.NamedTemporaryFile(mode="w", dir=CONFIG, delete=False) as out:
        out.write(key + "\n")
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, PROFILE)


def restore():
    CONFIG.mkdir(parents=True, exist_ok=True, mode=0o700)
    for delay in (0, 3, 8, 15):
        time.sleep(delay)
        try:
            with (CONFIG / "lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                key = saved()
                if key is None:
                    return 0
                ControlCenter.apply(key)
                return 0
        except Exception as exc:
            error = str(exc)
    print(error, file=sys.stderr)
    if pathlib.Path("/usr/bin/notify-send").exists():
        subprocess.run(["/usr/bin/notify-send", "Thunderobot profile restore failed", error])
    return 1

RGB_GUI = pathlib.Path.home() / ".local/lib/thunderobot-rgb/thunderobot_rgb_gui_background.py"
if not RGB_GUI.exists():
    RGB_GUI = pathlib.Path.home() / "Downloads/tuxedo-keyboard/thunderobot_rgb_gui.py"
COLORS = {
    "bg": "#10141b", "panel": "#191f29", "panel2": "#202938",
    "fg": "#edf2fa", "muted": "#9daabd", "accent": "#67a5ff",
    "green": "#6ed6a0", "amber": "#ffc56d",
}


class ControlCenter:
    def __init__(self, root):
        self.root = root
        self.root.title("Thunderobot Control Center")
        self.root.geometry("840x700")
        self.root.minsize(740, 610)
        self.root.configure(bg=COLORS["bg"])
        self.busy = False
        self.last_temps = {}
        self.results = queue.Queue()
        self.fan_request = None
        self.profile_error = ""
        self._style()
        self._layout()
        self.refresh_job = self.root.after(300, self.refresh)

    def _style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", background=COLORS["bg"], foreground=COLORS["fg"],
                        font=("Sans", 10))
        style.configure("TFrame", background=COLORS["bg"])
        style.configure("Card.TFrame", background=COLORS["panel"])
        style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["fg"])
        style.configure("Card.TLabel", background=COLORS["panel"], foreground=COLORS["fg"])
        style.configure("Muted.TLabel", background=COLORS["panel"], foreground=COLORS["muted"])
        style.configure("Title.TLabel", font=("Sans", 21, "bold"))
        style.configure("CardTitle.TLabel", background=COLORS["panel"], font=("Sans", 12, "bold"))
        style.configure("TButton", padding=(12, 8))

    def _layout(self):
        outer = ttk.Frame(self.root, padding=22)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Thunderobot Control Center", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="911 Plus  ·  NH79HX-H  ·  CachyOS",
                  foreground=COLORS["muted"]).pack(anchor="w", pady=(3, 17))

        self.notice = tk.Label(outer, text="Connecting to fan controller…", anchor="w",
                               bg="#192a38", fg=COLORS["accent"], padx=13, pady=9)
        self.notice.pack(fill="x", pady=(0, 15))
        row = ttk.Frame(outer)
        row.pack(fill="x")
        self.fan_cards = []
        for index, label in enumerate(("Fan 1 · CPU", "Fan 2 · GPU")):
            card = ttk.Frame(row, style="Card.TFrame", padding=17)
            card.pack(side="left", fill="both", expand=True, padx=(0 if index == 0 else 8, 0))
            ttk.Label(card, text=label, style="CardTitle.TLabel").pack(anchor="w")
            rpm = ttk.Label(card, text="— °C", style="Card.TLabel",
                            font=("Sans", 22, "bold"))
            rpm.pack(anchor="w", pady=(13, 2))
            duty = ttk.Label(card, text="EC duty —", style="Muted.TLabel")
            duty.pack(anchor="w")
            self.fan_cards.append((rpm, duty))

        self.build_profiles(outer)
        temp_card = ttk.Frame(outer, style="Card.TFrame", padding=16)
        temp_card.pack(fill="both", expand=True, pady=15)
        ttk.Label(temp_card, text="Temperatures", style="CardTitle.TLabel").pack(anchor="w")
        self.temp_text = tk.Label(temp_card, text="Waiting for sensor readings…", height=4,
                                  bg=COLORS["panel"], fg=COLORS["fg"],
                                  justify="left", anchor="nw", font=("Sans", 11))
        self.temp_text.pack(fill="both", expand=True, pady=(12, 5))
        ttk.Label(temp_card, text="Temperatures are read from Linux hwmon sensors.",
                  style="Muted.TLabel").pack(anchor="w")

        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(13, 0))
        ttk.Label(footer, text="Fan status refreshes every 3 seconds",
                  foreground=COLORS["muted"]).pack(side="left")
        ttk.Button(footer, text="Keyboard RGB", command=self.open_rgb).pack(side="right")

    def build_profiles(self, outer):
        panel = ttk.Frame(outer, style="Card.TFrame", padding=14)
        panel.pack(fill="x", pady=(15, 0))
        ttk.Label(panel, text="Power and cooling", style="CardTitle.TLabel").pack(anchor="w")
        row = ttk.Frame(panel, style="Card.TFrame")
        row.pack(fill="x", pady=9)
        self.buttons = {}
        for i, (key, name, hint) in enumerate([
                ("auto", "Automatic", "Firmware fans"),
                ("power-saver", "Power Saving", "Low power · Auto"),
                ("balanced", "Medium", "Balanced · Auto"),
                ("performance", "Maximum", "Full cooling")]):
            row.columnconfigure(i, weight=1, uniform="profile")
            btn = tk.Button(row, text=name + "\n" + hint, font=("Sans", 10),
                            bg=COLORS["panel2"], fg=COLORS["fg"], relief="flat",
                            activebackground=COLORS["accent"], pady=10, cursor="hand2",
                            command=lambda k=key: self.run(k))
            btn.grid(row=0, column=i, sticky="ew", padx=3)
            self.buttons[key] = btn
        self.summary = ttk.Label(panel, text="Reading system power mode…",
                                 style="Muted.TLabel", wraplength=610)
        self.summary.pack(anchor="w")
        self.login = ttk.Label(panel, text="", style="Card.TLabel")
        self.login.pack(anchor="w", pady=(4, 0))

    @staticmethod
    def power(*args):
        result = subprocess.run(["/usr/bin/powerprofilesctl", *args],
                                text=True, capture_output=True, timeout=5)
        if result.returncode:
            raise RuntimeError(result.stderr.strip().splitlines()[-1][:150]
                               if result.stderr.strip() else "Power mode unavailable")
        return result.stdout.strip()

    @staticmethod
    def helper(request):
        command = [
            "pkexec", "/usr/local/libexec/thunderobot-fans",
        ]
        result = subprocess.run(command, input=json.dumps(request) + "\n",
                                text=True, capture_output=True, timeout=12)
        if result.returncode:
            detail = result.stderr.strip() or result.stdout.strip()
            if result.returncode == 126 or result.returncode == 127:
                raise RuntimeError("Administrator authorization was cancelled.")
            raise RuntimeError(detail or "Fan controller command failed.")
        return json.loads(result.stdout)

    def refresh(self):
        self.refresh_job = None
        self.run("state")

    def run(self, key):
        if self.busy:
            return
        if self.refresh_job is not None:
            self.root.after_cancel(self.refresh_job)
            self.refresh_job = None
        self.busy = True
        if key != "state":
            self.summary.configure(text="Applying settings…")
        threading.Thread(target=self.worker, args=(key,), daemon=True).start()
        self.root.after(75, self.finish)

    @classmethod
    def apply(cls, key):
        if key not in NAMES:
            raise ValueError("Invalid profile")
        maximum = key == "performance"
        data = cls.helper({"action": "speed", "value": 100} if maximum
                          else {"action": "auto"})
        if key == "auto":
            return data, None
        try:
            cls.power("set", key)
            if cls.power("get") != key:
                raise RuntimeError("The system kept a different power mode.")
        except Exception:
            if maximum:
                cls.helper({"action": "auto"})
            raise
        return data, key

    def worker(self, key):
        data = power = requested = None
        errors = []
        try:
            if key == "state":
                data = self.helper({"action": "state"})
            else:
                CONFIG.mkdir(parents=True, exist_ok=True, mode=0o700)
                with (CONFIG / "lock").open("a") as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX)
                    data, power = self.apply(key)
                    requested = "Maximum" if key == "performance" else "Automatic"
                    save(key)
        except Exception as exc:
            errors.append(str(exc)[-160:] or "Profile change failed")
        if power is None:
            try:
                power = self.power("get")
            except Exception as exc:
                if key != "auto":
                    errors.append(str(exc)[:120])
        self.results.put((key, data, power, requested, errors))

    def finish(self):
        try:
            key, data, power, requested, errors = self.results.get_nowait()
        except queue.Empty:
            self.root.after(75, self.finish)
            return
        self.busy = False
        if data:
            self._show_state(data)
        if key != "state":
            self.fan_request = requested
            self.profile_error = " ".join(errors)
        if not data:
            self.fan_request = None
            for temp, duty in self.fan_cards:
                temp.configure(text="— °C")
                duty.configure(text="Reading unavailable")
            self.temp_text.configure(text="Sensor readings unavailable")
        try:
            pref = saved()
        except (OSError, ValueError) as exc:
            pref = None
            errors.append(str(exc))
        self.login.configure(text="Restore at login · " + NAMES.get(pref, "Choose a profile"))
        for mode, btn in self.buttons.items():
            fan = "Maximum" if mode == "performance" else "Automatic"
            selected = pref == mode and (mode == "auto" or power == mode) and self.fan_request == fan
            btn.configure(bg="#235388" if selected else COLORS["panel2"])
        self.summary.configure(text=f"System power · {power or 'Unavailable'}     Fan request · {self.fan_request or 'Unknown'}")
        issue = " ".join(errors) or self.profile_error
        self.notice.configure(text=issue or "Fan controller connected", wraplength=610,
                              bg="#30251c" if issue else "#172b24",
                              fg=COLORS["amber"] if issue else COLORS["green"])
        self.refresh_job = self.root.after(3000, self.refresh)

    def _show_state(self, data):
        for (rpm, duty), fan in zip(self.fan_cards, data.get("fans", [])):
            rpm.configure(text=f"{fan['temperature']} °C (EC)")
            duty.configure(text=f"Duty byte {fan['duty_raw']} · raw {fan['raw']}")
        self.last_temps = data.get("temperatures", {})
        if self.last_temps:
            lines = [f"{label}  {value:.1f} °C" for label, value in
                     self.last_temps.items() if not label.startswith("Core ")]
            cores = [v for k, v in self.last_temps.items() if k.startswith("Core ")]
            if cores:
                lines.insert(0, f"Hottest core  {max(cores):.1f} °C")
            lines = ["      ".join(lines[i:i+2]) for i in range(0, len(lines), 2)]
            self.temp_text.configure(text="\n".join(lines), fg=COLORS["fg"])
        else:
            self.temp_text.configure(text="No temperature sensors found.",
                                     fg=COLORS["muted"])

    def open_rgb(self):
        if not RGB_GUI.exists():
            messagebox.showinfo("Keyboard RGB",
                                "Could not find the existing RGB app at\n" + str(RGB_GUI))
            return
        subprocess.Popen([sys.executable, str(RGB_GUI)])


def main():
    if sys.argv[1:] == ["--restore"]:
        raise SystemExit(restore())
    root = tk.Tk()
    ControlCenter(root)
    root.mainloop()


if __name__ == "__main__":
    main()
