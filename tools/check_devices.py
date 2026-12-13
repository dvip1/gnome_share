#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare paired, reachable devices via D-Bus, the app and optionally the CLI."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

from gi.repository import Gio, GLib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gnome_share.client import ROOT, SERVICE, Client


def cli_devices():
    result = subprocess.run(
        ["kdeconnect-cli", "--list-available", "--id-only"],
        capture_output=True, text=True, timeout=6, check=True,
    )
    return set(result.stdout.split())


def bus_devices():
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    reply = bus.call_sync(
        SERVICE, ROOT, SERVICE + ".daemon", "devices",
        GLib.Variant("(bb)", (True, True)), GLib.VariantType.new("(as)"),
        Gio.DBusCallFlags.NONE, 5000, None,
    )
    return set(reply.unpack()[0])


def app_devices(report):
    loop = GLib.MainLoop()
    complete = False

    def changed():
        nonlocal complete
        if loop.is_running():
            complete = True
            loop.quit()

    client = Client(changed, lambda message: None)
    try:
        client.start()
        timer = GLib.timeout_source_new_seconds(16)
        timer.set_callback(lambda *_: loop.quit())
        timer.attach()
        loop.run()
        timer.destroy()
        if not complete or client.status:
            report["client_status"] = client.status if complete else "Timed out"
            return None
        online = [d for d in client.devices.values() if d.paired and d.reachable]
        report["known"] = len(client.devices)
        report["devices"] = [
            {"battery": d.charge, "actions": sorted(d.capabilities)} for d in online
        ]
        return {d.id for d in online}
    finally:
        client.close()


def main():
    report = {}
    results = []
    for name, query in [("cli", cli_devices), ("dbus", bus_devices),
                        ("app", lambda: app_devices(report))]:
        if name == "cli" and not shutil.which("kdeconnect-cli"):
            report[name] = "not installed"
            continue
        try:
            ids = query()
            report[name] = len(ids) if ids is not None else "unavailable"
            results.append(ids)
        except (OSError, subprocess.SubprocessError, GLib.Error) as error:
            report[name] = type(error).__name__
            results.append(None)

    if None in results:
        report["result"] = "incomplete"
    elif any(ids != results[0] for ids in results[1:]):
        report["result"] = "mismatch"
    else:
        report["result"] = "match" if results[0] else "no paired device online"
    print(json.dumps(report))
    return 0 if report["result"] == "match" else 1


if __name__ == "__main__":
    raise SystemExit(main())
