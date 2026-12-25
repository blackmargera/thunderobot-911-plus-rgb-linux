#!/usr/bin/env python3
"""Native RGB keyboard controller for Thunderobot/Clevo laptops using tuxedo_keyboard.

The GUI runs as the logged-in user. A small pkexec-authorized helper process
performs validated writes to /sys/class/leds/rgb:kbd_backlight.
"""
import colorsys
import fcntl
import stat
import tempfile
import math
import time
import json
import os
import shutil
import subprocess
import sys
import tkinter as tk
from tkinter import colorchooser, messagebox, ttk

LED_DIR = "/sys/class/leds/rgb:kbd_backlight"
BRIGHTNESS_FILE = os.path.join(LED_DIR, "brightness")
MAX_FILE = os.path.join(LED_DIR, "max_brightness")
MULTI_FILE = os.path.join(LED_DIR, "multi_intensity")
CONFIG_DIR = os.path.join(
    os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")),
    "thunderobot-rgb",
)
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")
EFFECTS = (
    "Breathing", "Rainbow", "Color cycle", "Pulse", "Heartbeat",
    "Color fade", "Candle flicker", "Wave (whole keyboard)", "Static",
)
SPEEDS = ("Slow", "Medium", "Fast")

PRESETS = [
    ("Red", "#ff0000"), ("Green", "#00ff00"), ("Blue", "#0000ff"),
    ("Cyan", "#00ffff"), ("Purple", "#ff00ff"), ("Yellow", "#ffff00"),
    ("Orange", "#ff8000"), ("Pink", "#ff69b4"), ("White", "#ffffff"),
]


def helper_main():
    """Privileged JSON-lines helper. Only accepts brightness and RGB values."""
    def read_state():
        with open(BRIGHTNESS_FILE, "r", encoding="ascii") as f:
            brightness = int(f.read().strip())
        with open(MAX_FILE, "r", encoding="ascii") as f:
            maximum = int(f.read().strip())
        with open(MULTI_FILE, "r", encoding="ascii") as f:
            rgb = [int(x) for x in f.read().split()[:3]]
        return {"brightness": brightness, "maximum": maximum, "rgb": rgb}

    if not all(os.path.exists(p) for p in (BRIGHTNESS_FILE, MAX_FILE, MULTI_FILE)):
        print(json.dumps({"ok": False, "error": "RGB keyboard interface not found. Load tuxedo_keyboard and clevo_wmi first."}), flush=True)
        return 1

    print(json.dumps({"ok": True, "state": read_state()}), flush=True)
    for line in sys.stdin:
        try:
            command = json.loads(line)
            if "brightness" in command:
                value = max(0, min(255, int(command["brightness"])))
                with open(BRIGHTNESS_FILE, "w", encoding="ascii") as f:
                    f.write(f"{value}\n")
            if "rgb" in command:
                rgb = command["rgb"]
                if (not isinstance(rgb, list) or len(rgb) != 3 or
                    any(not isinstance(v, int) or v < 0 or v > 255 for v in rgb)):
                    raise ValueError("RGB values must be three integers from 0 to 255.")
                with open(MULTI_FILE, "w", encoding="ascii") as f:
                    f.write("{} {} {}\n".format(*rgb))
            print(json.dumps({"ok": True, "state": read_state()}), flush=True)
        except Exception as exc:
            print(json.dumps({"ok": False, "error": str(exc)}), flush=True)
    return 0


def load_preferences():
    """Load small, validated per-user UI preferences; use safe defaults on error."""
    defaults = {
        "color": "#ffffff",
        "brightness": 128,
        "effect": "Breathing",
        "speed": "Medium",
    }
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            saved = json.load(f)
        color = saved.get("color", defaults["color"])
        brightness = saved.get("brightness", defaults["brightness"])
        effect = saved.get("effect", defaults["effect"])
        speed = saved.get("speed", defaults["speed"])
        if (not isinstance(color, str) or len(color) != 7 or color[0] != "#"
                or any(c not in "0123456789abcdefABCDEF" for c in color[1:])):
            color = defaults["color"]
        if not isinstance(brightness, int) or isinstance(brightness, bool):
            brightness = defaults["brightness"]
        brightness = max(0, min(255, brightness))
        if effect not in EFFECTS:
            effect = defaults["effect"]
        if speed not in SPEEDS:
            speed = defaults["speed"]
        return {
            "color": color.lower(),
            "brightness": brightness,
            "effect": effect,
            "speed": speed,
        }
    except (OSError, ValueError, TypeError, AttributeError):
        return defaults


def save_preferences(color, brightness, effect, speed):
    """Atomically save non-sensitive display preferences for this user."""
    try:
        os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
        temp_path = os.path.join(CONFIG_DIR, f".settings-{os.getpid()}.tmp")
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "color": color,
                    "brightness": int(brightness),
                    "effect": effect,
                    "speed": speed,
                },
                f,
            )
            f.write("\n")
        os.chmod(temp_path, 0o600)
        os.replace(temp_path, CONFIG_FILE)
    except OSError:
        # Preferences are optional; keyboard control should still work if the
        # user's config directory is read-only or unavailable.
        pass


class BackgroundInstance:
    """One desktop controller per user, with a private reopen marker."""

    def __init__(self):
        base = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
        self.directory = os.path.join(base, f"thunderobot-rgb-{os.getuid()}")
        os.makedirs(self.directory, mode=0o700, exist_ok=True)
        info = os.lstat(self.directory)
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                or info.st_mode & 0o077):
            raise RuntimeError("RGB runtime directory must be private and owned by you.")
        self.path = os.path.join(self.directory, "reopen.request")
        lock_path = os.path.join(self.directory, "instance.lock")
        self.lock = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        self.owner = False
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.owner = True
        except BlockingIOError:
            pass
        except Exception:
            self.close()
            raise

    def reopen_existing(self):
        # A marker in the private directory is enough to request reopening.
        # No network listener, additional dependency or root access is needed.
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            os.close(fd)
            return True
        except OSError:
            return False

    def poll(self, root, show_window):
        if not self.owner:
            return
        try:
            os.unlink(self.path)
        except FileNotFoundError:
            pass
        else:
            show_window()
        root.after(200, self.poll, root, show_window)

    def close(self):
        if self.owner:
            try:
                os.unlink(self.path)
            except FileNotFoundError:
                pass
            self.owner = False
        if self.lock is not None:
            os.close(self.lock)
            self.lock = None


class RGBController:
    def __init__(self, root, autostart=False):
        self.root = root
        self.autostart = autostart
        self.preferences = load_preferences()
        self.root.title("Thunderobot Keyboard RGB")
        self.root.geometry("500x760")
        self.root.minsize(440, 700)
        self.root.configure(bg="#171a21")
        self.proc = None
        self.current_color = self.preferences["color"]
        self.maximum = 255
        self.rainbow_job = None
        self.effect_start = 0
        self.effect = tk.StringVar(value=self.preferences["effect"])
        self.speed = tk.StringVar(value=self.preferences["speed"])
        self.last_frame = None
        self._style()
        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_background)
        self.root.after(100, self.connect)

    def _style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#171a21")
        style.configure("Card.TFrame", background="#222733")
        style.configure("TLabel", background="#171a21", foreground="#edf0f6", font=("Sans", 10))
        style.configure("Card.TLabel", background="#222733", foreground="#edf0f6", font=("Sans", 10))
        style.configure("Title.TLabel", background="#171a21", foreground="#ffffff", font=("Sans", 17, "bold"))
        style.configure("Muted.TLabel", background="#171a21", foreground="#aab2c0", font=("Sans", 9))
        style.configure("TButton", padding=(10, 7), font=("Sans", 10))
        style.configure("Horizontal.TScale", background="#222733")

    def _build(self):
        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Keyboard RGB Control", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Thunderobot 911 Plus · TUXEDO/Clevo LED interface",
                  style="Muted.TLabel").pack(anchor="w", pady=(3, 14))

        card = ttk.Frame(outer, style="Card.TFrame", padding=15)
        card.pack(fill="x", pady=(0, 12))
        self.status = ttk.Label(card, text="Connecting to keyboard controller…", style="Card.TLabel")
        self.status.pack(anchor="w", pady=(0, 12))

        ttk.Label(card, text="Brightness", style="Card.TLabel").pack(anchor="w")
        self.brightness = tk.IntVar(value=self.preferences["brightness"])
        self.brightness_scale = tk.Scale(
            card, from_=0, to=255, orient="horizontal", variable=self.brightness,
            command=self.on_brightness, showvalue=True, resolution=1,
            bg="#222733", fg="#edf0f6", troughcolor="#414b60",
            highlightthickness=0, activebackground="#70a5ff", bd=0
        )
        self.brightness_scale.pack(fill="x", pady=(0, 12))

        ttk.Label(card, text="Selected color", style="Card.TLabel").pack(anchor="w")
        colorrow = tk.Frame(card, bg="#222733")
        colorrow.pack(fill="x", pady=(5, 0))
        self.swatch = tk.Label(colorrow, text="      ", bg=self.current_color,
                               relief="solid", bd=1, width=7)
        self.swatch.pack(side="left", padx=(0, 10))
        self.color_text = ttk.Label(colorrow, text=self.current_color.upper(), style="Card.TLabel")
        self.color_text.pack(side="left")
        ttk.Button(colorrow, text="Choose color…", command=self.choose_color).pack(side="right")

        presets = ttk.Frame(outer, style="Card.TFrame", padding=15)
        presets.pack(fill="x", pady=(0, 12))
        ttk.Label(presets, text="Color presets", style="Card.TLabel").pack(anchor="w", pady=(0, 9))
        grid = tk.Frame(presets, bg="#222733")
        grid.pack(fill="x")
        for i, (name, color) in enumerate(PRESETS):
            btn = tk.Button(grid, text=name, bg=color,
                            fg="#10131a" if name in ("Yellow", "Cyan", "White", "Green", "Pink") else "#ffffff",
                            activebackground=color, relief="flat", padx=5, pady=7,
                            command=lambda c=color: self.set_color(c))
            btn.grid(row=i // 3, column=i % 3, sticky="ew", padx=3, pady=3)
        for col in range(3):
            grid.columnconfigure(col, weight=1)

        effects = ttk.Frame(outer, style="Card.TFrame", padding=12)
        effects.pack(fill="x", pady=(0, 12))
        ttk.Label(effects, text="Lighting effects", style="Card.TLabel").pack(anchor="w")
        effect_picker = ttk.Combobox(
            effects, textvariable=self.effect, state="readonly", values=EFFECTS
        )
        effect_picker.pack(fill="x", pady=5)
        effect_picker.bind("<<ComboboxSelected>>", self.save_current_preferences)
        ttk.Label(effects, text="Effect speed", style="Card.TLabel").pack(anchor="w")
        speed_picker = ttk.Combobox(
            effects, textvariable=self.speed, state="readonly", values=SPEEDS
        )
        speed_picker.pack(fill="x", pady=5)
        speed_picker.bind("<<ComboboxSelected>>", self.save_current_preferences)
        actions = ttk.Frame(outer)
        actions.pack(fill="x")
        ttk.Button(actions, text="Turn on", command=self.turn_on).pack(side="left", expand=True, fill="x", padx=(0, 5))
        ttk.Button(actions, text="Turn off", command=self.turn_off).pack(side="left", expand=True, fill="x", padx=5)
        ttk.Button(actions, text="Start effect", command=self.start_rainbow).pack(side="left", expand=True, fill="x", padx=5)
        ttk.Button(actions, text="Stop effect", command=self.stop_rainbow).pack(side="left", expand=True, fill="x", padx=(5, 0))

        background_actions = ttk.Frame(outer)
        background_actions.pack(fill="x", pady=(12, 0))
        ttk.Button(background_actions, text="Hide window (keep effects)",
                   command=self.hide_to_background).pack(side="left", expand=True, fill="x", padx=(0, 5))
        ttk.Button(background_actions, text="Exit completely",
                   command=self.close).pack(side="left", expand=True, fill="x", padx=(5, 0))
        ttk.Label(outer, text="Closing the window keeps the effect running. Reopen from the app menu.",
                  style="Muted.TLabel", wraplength=440, justify="center").pack(anchor="center", pady=(9, 0))

    def connect(self):
        if not shutil.which("pkexec"):
            self.status.configure(text="pkexec not found — install polkit to authorize LED access.")
            return
        try:
            self.proc = subprocess.Popen(
                ["pkexec", sys.executable, "-I", os.path.abspath(__file__), "--helper"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, bufsize=1
            )
            line = self.proc.stdout.readline()
            if not line:
                err = self.proc.stderr.read().strip()
                raise RuntimeError(err or "Authorization was cancelled or helper did not start.")
            response = json.loads(line)
            if not response.get("ok"):
                raise RuntimeError(response.get("error", "Could not connect to keyboard."))
            state = response["state"]
            self.maximum = state["maximum"]
            self.brightness_scale.configure(to=self.maximum)
            if self.autostart:
                self.brightness.set(min(self.preferences["brightness"], self.maximum))
                rgb = [
                    int(self.current_color[i:i + 2], 16)
                    for i in (1, 3, 5)
                ]
                self.send({"rgb": rgb, "brightness": self.brightness.get()})
            else:
                self.brightness.set(state["brightness"])
                self.set_color_from_rgb(state["rgb"])
            self.status.configure(text=f"Connected · {LED_DIR.rsplit('/', 1)[-1]}")
            if self.autostart:
                self.start_rainbow()
                if self.rainbow_job is not None or self.effect.get() == "Static":
                    self.root.withdraw()
        except Exception as exc:
            self.status.configure(text=f"Not connected: {exc}")
            messagebox.showerror(
                "Keyboard controller unavailable",
                f"{exc}\n\nMake sure the tuxedo_keyboard and clevo_wmi modules are loaded."
            )

    def send(self, command):
        if not self.proc or self.proc.poll() is not None:
            self.status.configure(text="Controller disconnected. Close and reopen the app.")
            return
        try:
            self.proc.stdin.write(json.dumps(command) + "\n")
            self.proc.stdin.flush()
            response = json.loads(self.proc.stdout.readline())
            if not response.get("ok"):
                raise RuntimeError(response.get("error", "Unknown error"))
            self.status.configure(text=f"Connected · Brightness {response['state']['brightness']}/{response['state']['maximum']}")
            return True
        except Exception as exc:
            self.status.configure(text=f"Control error: {exc}")
            print(f"Thunderobot RGB write failed: {exc}", file=sys.stderr, flush=True)

    def set_color_from_rgb(self, rgb):
        self.set_color("#{:02x}{:02x}{:02x}".format(*rgb), apply=False)

    def set_color(self, color, apply=True):
        self.current_color = color.lower()
        self.swatch.configure(bg=self.current_color)
        self.color_text.configure(text=self.current_color.upper())
        self.save_current_preferences()
        if apply:
            self.stop_rainbow(restore=False)
            rgb = [int(self.current_color[i:i+2], 16) for i in (1, 3, 5)]
            self.send({"rgb": rgb, "brightness": self.brightness.get()})

    def choose_color(self):
        result = colorchooser.askcolor(color=self.current_color, title="Choose keyboard color")
        if result and result[1]:
            self.stop_rainbow()
            self.set_color(result[1])

    def on_brightness(self, value):
        self.save_current_preferences()
        if self.rainbow_job is None:
            self.send({"brightness": int(float(value))})

    def save_current_preferences(self, _event=None):
        save_preferences(
            self.current_color,
            self.brightness.get(),
            self.effect.get(),
            self.speed.get(),
        )

    def turn_on(self):
        self.stop_rainbow(restore=False)
        self.brightness.set(self.maximum)
        self.send({"brightness": self.maximum})

    def turn_off(self):
        self.stop_rainbow(restore=False)
        self.brightness.set(0)
        self.send({"brightness": 0})

    def start_rainbow(self):
        self.save_current_preferences()
        self.stop_rainbow(restore=False)
        if not self.proc or self.proc.poll() is not None:
            self.status.configure(text="Controller disconnected.")
            return
        if self.effect.get() == "Static":
            self.restore_static()
            return
        self.write_failures = 0
        self.next_refresh = 0
        self.effect_start = time.monotonic()
        print(f"Thunderobot RGB starting {self.effect.get()} {self.current_color} "
              f"brightness={self.brightness.get()} speed={self.speed.get()}",
              file=sys.stderr, flush=True)
        self.last_frame = None
        self._rainbow_step()

    def restore_static(self):
        rgb = [int(self.current_color[i:i+2], 16) for i in (1, 3, 5)]
        self.send({"rgb": rgb, "brightness": self.brightness.get()})

    def _rainbow_step(self):
        self.rainbow_job = None
        if not self.proc or self.proc.poll() is not None:
            self.status.configure(text="Controller disconnected. Exit completely and restart.")
            self.show_window()
            return
        period = {"Slow": 8.0, "Medium": 4.0, "Fast": 2.0}[self.speed.get()]
        t = (time.monotonic() - self.effect_start) / period
        p = t % 1.0
        effect = self.effect.get()
        rgb = [int(self.current_color[i:i+2], 16) for i in (1, 3, 5)]
        level = 1.0
        if effect == "Breathing":
            level = (1 - math.cos(2 * math.pi * p)) / 2
        elif effect == "Pulse":
            level = max(0.05, (1 - p) ** 4)
        elif effect == "Heartbeat":
            level = max(0.03, math.exp(-((p-.15)/.055)**2), .7*math.exp(-((p-.34)/.07)**2))
        elif effect == "Candle flicker":
            level = .65 + .17*math.sin(t*37) + .12*math.sin(t*71)
        elif effect in ("Rainbow", "Color cycle", "Wave (whole keyboard)"):
            rgb = [round(v*255) for v in colorsys.hsv_to_rgb(p, 1, 1)]
            if effect == "Color cycle":
                rgb = [round(v*255) for v in colorsys.hsv_to_rgb(int(p*6)/6, 1, 1)]
            elif effect == "Wave (whole keyboard)":
                level = .25 + .75*(1-math.cos(2*math.pi*p))/2
        elif effect == "Color fade":
            level = (1-math.cos(4*math.pi*p))/2
            if p >= .5:
                rgb = [255-v for v in rgb]
        elif effect == "Static":
            self.restore_static()
            return
        brightness = round(self.brightness.get()*max(0,min(1,level)))
        frame = (tuple(rgb), brightness)
        # Another login component or firmware can restore white after startup.
        # Refresh the full frame even for effects that only vary brightness.
        now = time.monotonic()
        if now >= self.next_refresh:
            self.last_frame = None
            self.next_refresh = now + 2.0
        if frame != self.last_frame:
            command = {}
            if self.last_frame is None or frame[0] != self.last_frame[0]:
                command["rgb"] = rgb
            if self.last_frame is None or frame[1] != self.last_frame[1]:
                command["brightness"] = brightness
            if not self.send(command):
                self.last_frame = None
                self.write_failures += 1
                if self.write_failures <= 10 and self.proc.poll() is None:
                    self.rainbow_job = self.root.after(1000, self._rainbow_step)
                else:
                    self.show_window()
                return
            self.write_failures = 0
            self.last_frame = frame
        self.rainbow_job = self.root.after(80, self._rainbow_step)

    def stop_rainbow(self, restore=True):
        if self.rainbow_job is not None:
            self.root.after_cancel(self.rainbow_job)
            self.rainbow_job = None
            if restore:
                self.restore_static()

    def hide_to_background(self):
        # Do not cancel the Tk animation timer or close the authorized helper.
        self.root.withdraw()

    def show_window(self):
        self.root.deiconify()
        self.root.lift()

    def close(self):
        self.stop_rainbow()
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.close()
                self.proc.wait(timeout=2)
            except Exception:
                self.proc.terminate()
        self.root.destroy()


if __name__ == "__main__":
    if "--helper" in sys.argv:
        raise SystemExit(helper_main())
    instance = None
    try:
        instance = BackgroundInstance()
        if not instance.owner:
            if not instance.reopen_existing():
                raise RuntimeError("The controller is already running but could not be reopened.")
            raise SystemExit(0)
        root = tk.Tk()
        app = RGBController(root, autostart="--autostart" in sys.argv)
        instance.poll(root, app.show_window)
        root.mainloop()
    except Exception as exc:
        print(f"Thunderobot RGB: {exc}", file=sys.stderr)
        try:
            messagebox.showerror("Thunderobot RGB", str(exc))
        except tk.TclError:
            pass
        raise SystemExit(1)
    finally:
        if instance is not None:
            instance.close()
