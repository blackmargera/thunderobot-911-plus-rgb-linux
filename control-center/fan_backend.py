#!/usr/bin/python3 -I
"""Validated access to the Thunderobot 911 Plus Clevo fan driver."""
import fcntl
import glob
import os
import struct

DEVICE = "/dev/thunderobot-fans"
READ_MAGIC = 0xED
WRITE_MAGIC = 0xEE


def ioc(direction, kind, number, size=4):
    return (direction << 30) | (size << 16) | (kind << 8) | number


READ_FAN1 = ioc(2, READ_MAGIC, 0x10)
READ_FAN2 = ioc(2, READ_MAGIC, 0x11)
SET_SPEED = ioc(1, WRITE_MAGIC, 0x10)
SET_AUTO = ioc(1, WRITE_MAGIC, 0x11)


def _query(command):
    value = bytearray(4)
    with open(DEVICE, "rb", buffering=0) as handle:
        fcntl.ioctl(handle.fileno(), command, value, True)
    return struct.unpack("=I", value)[0]


def _write(command, value):
    data = struct.pack("=I", value)
    with open(DEVICE, "rb", buffering=0) as handle:
        fcntl.ioctl(handle.fileno(), command, data)


def fan_status(raw):
    # Clevo FANINFO reports an EC temperature byte and duty-related bytes.
    # The tachometer and scaling are model-specific; don't claim RPM.
    return {"temperature": (raw >> 16) & 0xFF,
            "duty_raw": (raw >> 8) & 0xFF, "raw": f"{raw:08x}"}


def read_temperatures():
    result = {}
    for path in glob.glob("/sys/class/hwmon/hwmon*/temp*_input"):
        directory = os.path.dirname(path)
        stem = os.path.basename(path).removesuffix("_input")
        try:
            with open(path, encoding="ascii") as stream:
                milli_c = int(stream.read().strip())
            label_path = os.path.join(directory, stem + "_label")
            try:
                with open(label_path, encoding="ascii") as stream:
                    label = stream.read().strip()
            except OSError:
                with open(os.path.join(directory, "name"), encoding="ascii") as stream:
                    label = stream.read().strip() + " " + stem
            result[label] = milli_c / 1000
        except (OSError, ValueError):
            continue
    return result


def get_state():
    return {
        "fans": [fan_status(_query(READ_FAN1)), fan_status(_query(READ_FAN2))],
        "temperatures": read_temperatures(),
    }


def set_speed(percent):
    if type(percent) is not int or percent != 100:
        raise ValueError("Only maximum cooling is enabled until this firmware is verified.")
    _write(SET_SPEED, percent)


def automatic():
    _write(SET_AUTO, 1)


def main():
    """Private pkexec helper protocol: one JSON request per invocation."""
    import json
    import sys
    if os.geteuid() != 0:
        raise PermissionError("Run through pkexec.")
    if not os.path.exists(DEVICE):
        raise RuntimeError("Fan driver is not loaded. See README.md.")
    request = json.load(sys.stdin)
    action = request.get("action")
    if action == "state":
        response = get_state()
    elif action == "speed":
        set_speed(request.get("value"))
        response = get_state()
    elif action == "auto":
        automatic()
        response = get_state()
    else:
        raise ValueError("Unknown fan command.")
    print(json.dumps(response))


if __name__ == "__main__":
    main()
