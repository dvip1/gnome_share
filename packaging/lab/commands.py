# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixed marker fixture for disposable Podman peers. Never use personal drafts."""
from pathlib import Path

from gi.repository import GLib

from gnome_share.client import ROOT, SERVICE


def prepare(peer):
    profile = Path("/tmp/test-home")
    if not (Path("/run/.containerenv").exists() and Path.home() == profile
            and Path("/work").is_mount() and peer.isalnum()):
        raise RuntimeError("Expected a disposable test profile")
    config = profile / ".config/kdeconnect" / peer / "kdeconnect_runcommand/config"
    config.parent.mkdir(exist_ok=True, parents=True)
    with config.open("x") as file:
        file.write(r'''[General]
commands="@ByteArray({\"fixturekey\":{\"command\":\"printf marker > /tmp/gs-proof\",\"name\":\"Write marker\"}})"
''')


def exercise(side, bus, peer, wait, exchange):
    marker = Path("/tmp/gs-proof")
    path = ROOT + "/devices/" + peer
    interface = SERVICE + ".device.remotecommands"

    def trigger():
        bus.call_sync(SERVICE, path + "/remotecommands", interface, "triggerCommand",
                      GLib.Variant("(s)", ("fixturekey",)), None, 0, 3000, None)

    def listed():
        reply = bus.call_sync(SERVICE, path + "/remotecommands", "org.freedesktop.DBus.Properties",
                              "Get", GLib.Variant("(ss)", (interface, "commands")), None, 0, 3000, None)
        return b"fixturekey" in bytes(reply.unpack()[0])

    if side == "b":
        wait(listed, "command list")
        trigger()
    else:
        wait(lambda: marker.exists() and marker.read_text() == "marker", "command marker")
        marker.unlink()
    exchange(".command", "ok")
    print("PASS fixed command marker", side)
