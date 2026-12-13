#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compact ADB diagnostics for the dedicated GNOME Share emulator."""
import argparse
import base64
import json
import re
import subprocess
import sys
from xml.etree import ElementTree

PACKAGE = "org.kde.kdeconnect_tp"
AVD = "GnomeShareTest"


def adb(*args):
    result = subprocess.run(["adb", "-s", "emulator-5580", *args],
                            capture_output=True, text=True, timeout=20, check=True)
    return result.stdout.strip()


def nodes(xml):
    root = ElementTree.fromstring(xml[xml.index("<"):xml.rindex("</hierarchy>") + 12])
    for element in root.iter("node"):
        a = element.attrib
        if a.get("package") != PACKAGE or a.get("enabled") == "false":
            continue
        label = a.get("text") or a.get("content-desc", "")
        if not label and a.get("clickable") != "true":
            continue
        x, y, right, bottom = map(int, re.findall(r"-?\d+", a["bounds"]))
        if right > x and bottom > y:
            yield [label[:100], a.get("resource-id", "").split("/")[-1],
                   (x + right) // 2, (y + bottom) // 2]


def discover():
    """Relay the local daemon's announcement across emulator NAT."""
    import ast
    import socket

    daemon = [
        "gdbus", "call", "--session", "--dest", "org.kde.kdeconnect",
        "--object-path", "/modules/kdeconnect", "--method",
    ]
    identity = subprocess.check_output(daemon + ["org.kde.kdeconnect.daemon.selfId"],
                                       text=True, timeout=5)
    local_id, = ast.literal_eval(identity)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("255.255.255.255", 1716))
        listener.settimeout(6)
        subprocess.run(daemon + ["org.kde.kdeconnect.daemon.forceOnNetworkChange"],
                       capture_output=True,
                       timeout=8, check=True)
        for _ in range(12):
            packet = json.loads(listener.recv(16384))
            if (packet.get("type") == "kdeconnect.identity" and
                    packet["body"].get("deviceId") == local_id):
                break
        else:
            raise ValueError("No local KDE Connect announcement")
    port = int(packet["body"]["tcpPort"])
    if not 1714 <= port <= 1764:
        raise ValueError("Unexpected KDE Connect port")
    reverse = f"tcp:1717 tcp:{port}"
    if not any(line.endswith(" " + reverse) for line in adb("reverse", "--list").splitlines()):
        adb("reverse", "--no-rebind", "tcp:1717", f"tcp:{port}")
    packet["body"]["tcpPort"] = 1717
    # Supply the datagram locally so adb stdin closure cannot race nc startup.
    data = base64.b64encode((json.dumps(packet) + "\n").encode()).decode()
    adb("shell", f"echo {data} | base64 -d | timeout 4 nc -u -q 1 127.0.0.1 1716")
    return {"announcement_sent": True}


def run(command, target=None):
    if adb("emu", "avd", "name").splitlines()[:1] != [AVD]:
        raise ValueError("Expected GnomeShareTest on emulator-5580")
    if command == "discover":
        return discover()
    if command == "state":
        battery = adb("shell", "dumpsys", "battery")
        return dict(avd=AVD, booted=adb("shell", "getprop", "sys.boot_completed") == "1",
                    installed=bool(adb("shell", "pm", "path", PACKAGE)),
                    battery=dict(re.findall(r"^\s*(level|status|AC powered): (\S+)", battery, re.M)))
    if command == "reset":
        adb("shell", "dumpsys", "battery", "reset")
        return {"battery": "reset"}
    if command == "logs":
        pid = adb("shell", "pidof", PACKAGE).split()[0]
        return list(dict.fromkeys(line[:200] for line in adb(
            "logcat", "-d", "--pid=" + pid, "-t", "40", "-v", "brief").splitlines()))
    items = list(nodes(adb("exec-out", "uiautomator", "dump", "/dev/tty")))
    if command == "ui":
        return items[:40]
    matches = [item for item in items if target and target in item[:2]]
    if len(matches) != 1:
        raise ValueError(f"Expected one exact match, found {len(matches)}")
    adb("shell", "input", "tap", *map(str, matches[0][2:]))
    return {"tapped": target}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["discover", "state", "ui", "tap", "logs", "reset"],
                        help="reset restores simulated battery only")
    parser.add_argument("target", nargs="?")
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.command, args.target), separators=(",", ":")))
    except (OSError, subprocess.SubprocessError, ValueError, ElementTree.ParseError, IndexError) as exc:
        print(json.dumps({"error": str(exc)}))
        sys.exit(1)
