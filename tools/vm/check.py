# SPDX-License-Identifier: GPL-3.0-or-later
"""Run as tester inside the disposable guest's graphical session."""
import json
import os
from pathlib import Path
import subprocess
import time

from gi.repository import Gio, GLib

APP = "io.github.dvip1.GnomeShare"
BACKEND = "org.kde.kdeconnect"
BUS = "org.freedesktop.DBus"


def request(method, name):
    return bus.call_sync(BUS, "/org/freedesktop/DBus", BUS, method,
                         GLib.Variant("(s)", (name,)), None,
                         Gio.DBusCallFlags.NONE, 5000, None).unpack()[0]


def owned(name):
    return request("NameHasOwner", name)


def sample(pid):
    proc = Path("/proc") / str(pid)
    ticks = (proc / "stat").read_text().rsplit(")", 1)[1].split()
    rss = int((proc / "statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    return int(ticks[11]) + int(ticks[12]), rss / 1024**2


def check():
    assert os.environ.get("USER") == "tester" and os.environ.get("WAYLAND_DISPLAY")
    assert owned("org.gnome.Shell") and owned("org.freedesktop.Notifications")
    assert not owned(APP) and not owned(BACKEND), "Start with a fresh graphical login"
    entries = {item.get_id(): item for item in Gio.AppInfo.get_all()
               if item.should_show() and item.get_id() and
               any(term in item.get_id().lower() for term in ("kdeconnect", "gnomeshare"))}
    assert list(entries) == [APP + ".desktop"], list(entries)
    monitor = subprocess.Popen(
        ["stdbuf", "-oL", "dbus-monitor", "--session", "--profile",
         "type='method_call',interface='org.freedesktop.Notifications',member='Notify'"],
        stdout=subprocess.PIPE, text=True)
    try:
        time.sleep(0.5)
        assert monitor.poll() is None, "Notification monitor unavailable"
        # Give the application its own lifetime beyond this transient test unit.
        subprocess.run(["systemd-run", "--user", "--collect", "--property=ExitType=cgroup",
                        "gio", "launch", entries[APP + ".desktop"].get_filename()], check=True)
        for _ in range(120):
            if owned(APP) and owned(BACKEND):
                break
            time.sleep(0.25)
        owners = {name: request("GetNameOwner", name) for name in (APP, BACKEND)}
        pids = {name: request("GetConnectionUnixProcessID", owner) for name, owner in owners.items()}
        time.sleep(8)
        initial = {name: sample(pid)[0] for name, pid in pids.items()}
        start = time.monotonic()
        time.sleep(10)
        elapsed = time.monotonic() - start
        usage = {}
        for name, pid in pids.items():
            assert owners[name] == request("GetNameOwner", name)
            ticks, rss = sample(pid)
            cpu = 100 * (ticks - initial[name]) / os.sysconf("SC_CLK_TCK") / elapsed
            usage[name] = dict(rss_MiB=round(rss, 1), cpu_percent=round(cpu, 2))
        assert monitor.poll() is None
    finally:
        monitor.terminate()
        messages, _ = monitor.communicate(timeout=5)
    count = sum(any(owner in line.split() for owner in owners.values())
                for line in messages.splitlines() if "Notify" in line)
    print(json.dumps(dict(wayland=os.environ["WAYLAND_DISPLAY"], launchers=list(entries),
                          notifications=count, usage=usage)))
    assert count == 0


if __name__ == "__main__":
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    check()
