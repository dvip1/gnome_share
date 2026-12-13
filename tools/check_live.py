#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise live GTK updates on the paired GnomeShareTest emulator."""
import json
import sys
import time
from pathlib import Path

import droid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gnome_share.__main__ import Adw, Client, GLib, Gtk, Window
from gnome_share.window import ACTIONS


def widgets(root):
    yield root
    child = root.get_first_child()
    while child:
        yield from widgets(child)
        child = child.get_next_sibling()


def wait(step, predicate):
    end = time.monotonic() + 18
    context = GLib.MainContext.default()
    while time.monotonic() < end:
        while context.pending():
            context.iteration(False)
        if predicate():
            checks.append(step)
            return
        time.sleep(.03)
    raise TimeoutError(step)


def reconnect():
    droid.adb("shell", "am", "start", "-W", "-n",
              droid.PACKAGE + "/org.kde.kdeconnect.ui.MainActivity")
    for _ in range(20):
        if "*:1716" in droid.adb("shell", "ss", "-lun"):
            break
        time.sleep(.5)
    else:
        raise TimeoutError("Android KDE Connect listener")
    droid.run("discover")


def exercise(window):
    wait("loaded", lambda: any(d.name == "Emulator" and d.paired and d.reachable
                               for d in window.client.devices.values()))
    device, = [d for d in window.client.devices.values() if d.name == "Emulator" and d.paired]
    row = window.rows[device.id]
    window._select(row.get_parent(), row)

    def visible(level, charging=False):
        if window.selected != device.id:
            raise RuntimeError("Lost selection")
        items = list(widgets(window.body))
        readings = [w.get_label() for w in items if isinstance(w, Gtk.Label)
                    and w.get_label().endswith("%")]
        actions = {w.get_title() for w in items if isinstance(w, Adw.ActionRow)}
        expected = {title for _, title, _ in ACTIONS}
        plugged = any(w.get_tooltip_text() == "Charging" for w in items)
        if level is None:
            return (not window.client.devices[device.id].reachable and not readings
                    and not actions.intersection(expected))
        return readings == [f"{level}%"] and plugged == charging and expected <= actions

    stopped = False
    try:
        droid.adb("shell", "dumpsys", "battery", "unplug")
        droid.adb("shell", "dumpsys", "battery", "set", "status", "3")
        droid.adb("shell", "dumpsys", "battery", "set", "level", "42")
        wait("42% unplugged", lambda: visible(42))
        droid.adb("shell", "dumpsys", "battery", "set", "ac", "1")
        droid.adb("shell", "dumpsys", "battery", "set", "status", "2")
        wait("charging", lambda: visible(42, True))
        droid.adb("shell", "am", "force-stop", droid.PACKAGE)
        stopped = True
        wait("offline", lambda: visible(None))
        reconnect()
        stopped = False
        wait("reconnected", lambda: visible(42, True))
    finally:
        droid.run("reset")
        if stopped:
            reconnect()


def main():
    if not droid.run("state")["installed"]:
        raise RuntimeError("KDE Connect missing")
    Adw.init()
    window = Window(None, Client, False)
    try:
        window.present()
        exercise(window)
    finally:
        window.client.close()
        window.destroy()


if __name__ == "__main__":
    checks = []
    try:
        main()
    except Exception as error:
        print(json.dumps({"passed": False, "checks": checks, "error": str(error)}))
        sys.exit(1)
    print(json.dumps({"passed": True, "checks": checks}))
