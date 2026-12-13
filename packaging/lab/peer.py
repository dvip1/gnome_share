# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise two installed copies inside an isolated Podman network only."""
import sys
import time
from pathlib import Path

from gnome_share.__main__ import Adw, Client, Gdk, Gio, GLib, Window
from gnome_share.client import ROOT, SERVICE
from gi.repository import GioUnix


def wait(condition, label):
    end = time.monotonic() + 25
    context = GLib.MainContext.default()
    while time.monotonic() < end:
        while context.pending():
            context.iteration(False)
        if condition():
            return
        time.sleep(0.025)
    raise TimeoutError(label)


def monitor_notifications(bus):
    name = "org.freedesktop.Notifications"
    replies = {
        "GetCapabilities": ([], GLib.Variant("(as)", (["actions", "body"],))),
        "GetServerInformation": ([], GLib.Variant("(ssss)", ("lab", "lab", "1", "1.2"))),
        "Notify": ("s u s s s as a{sv} i".split(), GLib.Variant("(u)", (1,))),
        "CloseNotification": (["u"], GLib.Variant("()", ())),
    }
    xml = f'<node><interface name="{name}">'
    for method, (inputs, reply) in replies.items():
        xml += f'<method name="{method}">'
        for typ in inputs:
            xml += f'<arg direction="in" type="{typ}"/>'
        for index in range(reply.n_children()):
            typ = reply.get_child_value(index).get_type_string()
            xml += f'<arg direction="out" type="{typ}"/>'
        xml += '</method>'
    interface = Gio.DBusNodeInfo.new_for_xml(xml + '</interface></node>').interfaces[0]
    notifications = []

    def receive(conn, sender, path, iface, method, args, invocation):
        if method == "Notify":
            notifications.append(sender)
        invocation.return_value(replies[method][1])

    bus.register_object("/org/freedesktop/Notifications", interface, receive, None, None)
    result = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                           "org.freedesktop.DBus", "RequestName",
                           GLib.Variant("(su)", (name, 4)), None, 0, 3000, None)
    assert result.unpack() == (1,)
    return notifications


def main(side, stage):
    assert Path("/run/.containerenv").exists() and Path("/work").is_mount()
    other = "b" if side == "a" else "a"
    Adw.init()
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    notifications = monitor_notifications(bus)
    desktop = GioUnix.DesktopAppInfo.new("io.github.dvip1.GnomeShare.desktop")
    assert desktop.should_show() and desktop.launch([], None)

    def has_owner(name):
        return bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                             "org.freedesktop.DBus", "NameHasOwner",
                             GLib.Variant("(s)", (name,)), None, 0, 3000, None).unpack()[0]

    wait(lambda: has_owner("io.github.dvip1.GnomeShare"), "desktop launch")
    wait(lambda: has_owner(SERVICE), "desktop activation of daemon")
    window = Window(None, Client, False)
    window.present()
    client = window.client
    wait(lambda: client.owner and not client.status, "D-Bus activation")

    def call(method):
        return bus.call_sync(SERVICE, ROOT, SERVICE + ".daemon", method, None, None,
                             0, 4000, None).unpack()

    def exchange(suffix, value):
        local = Path(side + suffix)
        temp = local.with_suffix(".tmp")
        temp.write_text(value)
        temp.rename(local)
        remote = Path(other + suffix)
        wait(remote.exists, suffix)
        return remote.read_text()

    identity = call("selfId")[0]
    peer = exchange(".id", identity)
    assert peer and peer != identity

    def device():
        return client.devices.get(peer)

    check_commands = Path("/lab/test-commands").exists()
    if check_commands:
        import commands
        if side == "a" and stage == "fresh":
            commands.prepare(peer)
    call("forceOnNetworkChange")
    wait(lambda: device() and device().reachable, "discovery")
    if stage == "restart":
        assert device().paired
    else:
        assert not device().paired
        if side == "b":
            client.perform(peer, "requestPairing")
        wait(lambda: device().key and (device().incoming if side == "a" else device().outgoing),
             "pairing request")
        key = device().key
        assert len(key) >= 6 and exchange(".key", key) == key
        if side == "a":
            window.requests[peer].emit("button-clicked")
            assert window.selected == peer
            client.perform(peer, "acceptPairing")
    wait(lambda: device().paired and device().allows("shareText") and device().allows("shareUrl"),
         "paired actions")
    if check_commands:
        commands.exercise(side, bus, peer, wait, exchange)
    marker = "GNOME Share " + stage
    path = Path.home() / "Downloads" / (marker + ".txt")
    if side == "a":
        source = Path.home() / path.name
        source.write_text(marker)
        for action, payload in (("shareText", marker), ("shareUrl", source.as_uri())):
            wait(lambda: peer not in client.pending, "ready")
            client.perform(peer, action, payload)
            wait(lambda: peer not in client.pending, action)
    else:
        wait(lambda: path.exists() and path.read_bytes() == marker.encode(), "file bytes")
        clipboard = Gdk.Display.get_default().get_clipboard()
        matches = []
        clipboard.read_text_async(None, lambda cb, res: matches.append(cb.read_text_finish(res) == marker))
        wait(lambda: matches, "clipboard")
        assert matches == [True]
    assert exchange(".done", "ok") == "ok"
    wait_until = time.monotonic() + 1
    wait(lambda: time.monotonic() > wait_until, "notification grace period")
    assert not notifications, f"received {len(notifications)} notifications"
    client.close()
    window.destroy()
    print(f"PASS {stage} {side} launcher, pairing, transfers, zero notifications")


if __name__ == "__main__":
    main(*sys.argv[1:])
