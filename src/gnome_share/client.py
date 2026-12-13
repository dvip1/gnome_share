# SPDX-License-Identifier: GPL-3.0-or-later
"""Session bus transport. Only this module knows the KDE object hierarchy."""
from dataclasses import replace
from xml.etree import ElementTree

from gi.repository import Gio, GLib

from .model import Device, battery_level

SERVICE = "org.kde.kdeconnect"
ROOT = "/modules/kdeconnect"
DEVICES = ROOT + "/devices/"
DEVICE = SERVICE + ".device"
PROPERTIES = "org.freedesktop.DBus.Properties"
PLUGINS = {"shareUrl": "share", "shareText": "share", "ring": "findmyphone"}


class Client:
    def __init__(self, changed, notify):
        self.changed = changed
        self.notify = notify
        self.devices: dict[str, Device] = {}
        self.pending: set[str] = set()
        self.status = "Starting KDE Connect…"
        self.watch = None
        self.bus = None
        self.owner = None
        self.subscription = None
        self.cancel = Gio.Cancellable()
        self.reading = False
        self.dirty = False
        self.refresh_source = None

    def start(self):
        self.close()
        self.status = "Starting KDE Connect…"
        self.changed()
        self.watch = Gio.bus_watch_name(
            Gio.BusType.SESSION, SERVICE, Gio.BusNameWatcherFlags.AUTO_START,
            self._appeared, self._vanished,
        )

    def _reset(self):
        self.cancel.cancel()
        self.cancel = Gio.Cancellable()
        if self.subscription is not None:
            self.bus.signal_unsubscribe(self.subscription)
            self.subscription = None
        if self.refresh_source is not None:
            GLib.source_remove(self.refresh_source)
            self.refresh_source = None
        self.owner = None
        self.devices.clear()
        self.pending.clear()
        self.reading = self.dirty = False

    def close(self):
        if self.watch is not None:
            Gio.bus_unwatch_name(self.watch)
            self.watch = None
        self._reset()

    def _vanished(self, bus, name):
        self._reset()
        self.status = ("KDE Connect is unavailable. Check that it is installed and running."
                       if bus else "Cannot access the desktop session bus.")
        self.changed()

    def _appeared(self, bus, name, owner):
        self._reset()
        self.bus, self.owner = bus, owner
        self.subscription = bus.signal_subscribe(
            owner, None, None, None, None, Gio.DBusSignalFlags.NONE, self._signal,
        )
        self.refresh()

    def _signal(self, bus, sender, path, interface, signal, args):
        if sender != self.owner or not path.startswith(ROOT):
            return
        if signal == "refreshed" and interface == DEVICE + ".battery" and not self.reading:
            device_id = path.split("/")[-2]
            device = self.devices.get(device_id)
            if device and device.charge is not None and args.get_type_string() == "(bi)":
                charging, charge = args.unpack()
                if 0 <= charge <= 100:
                    self.devices[device_id] = replace(device, charge=charge, charging=charging)
                    self.changed()
                    return
        if signal == "pairingFailed":
            self.notify("Pairing failed. Check both devices and try again.")
        if signal in {
            "deviceAdded", "deviceRemoved", "deviceListChanged", "deviceVisibilityChanged",
            "pairingRequestsChanged", "pairStateChanged", "pairingFailed", "pluginsChanged",
            "nameChanged", "reachableChanged", "refreshed", "PropertiesChanged",
        } and self.refresh_source is None:
            self.refresh_source = GLib.timeout_add(120, self._refresh_once)

    def _refresh_once(self):
        self.refresh_source = None
        self.refresh()
        return GLib.SOURCE_REMOVE

    def _call(self, path, interface, method, args, callback):
        # A cancellable belongs to exactly one daemon owner.
        session = self.cancel

        def finish(bus, result):
            try:
                value = bus.call_finish(result).unpack()
                error = None
            except GLib.Error as exc:
                value, error = (), exc
            if not session.is_cancelled():
                callback(value, error)

        self.bus.call(self.owner, path, interface, method, args, None,
                      Gio.DBusCallFlags.NONE, 5000, session, finish)

    def refresh(self):
        if not self.owner:
            return
        if self.reading:
            self.dirty = True
            return
        self.reading = True
        self._call(ROOT, SERVICE + ".daemon", "devices",
                   GLib.Variant("(bb)", (False, False)), self._listed)

    def _listed(self, result, error):
        self.status = ""
        if error or not result or not isinstance(result[0], list):
            self.status = "Could not read devices. Check the KDE Connect service and version."
            self._publish({})
            return
        ids = set(result[0])
        if not ids:
            self._publish({})
            return
        snapshot = {}

        def received(device_id, device):
            if device:
                snapshot[device_id] = device
            ids.remove(device_id)
            if not ids:
                self._publish(snapshot)

        for device_id in list(ids):
            self._read_device(device_id, received)

    def _publish(self, snapshot):
        self.devices = snapshot
        self.reading = False
        self.changed()
        if self.dirty:
            self.dirty = False
            self.refresh()

    def _read_device(self, device_id, received):
        path = DEVICES + device_id

        def loaded(result, error):
            if error:
                self.status = "Could not load all device details. Try refreshing."
                received(device_id, None)
                return
            props = result[0]
            device = Device(
                device_id, props.get("name") or "Unnamed device", props.get("type", "phone"),
                paired=props.get("isPaired", False), reachable=props.get("isReachable", False),
                incoming=props.get("isPairRequestedByPeer", False),
                outgoing=props.get("isPairRequested", False),
                key=props.get("verificationKey", ""),
            )
            if device.reachable and device.paired:
                self._plugins(device, received)
            else:
                received(device_id, device)

        self._call(path, PROPERTIES, "GetAll", GLib.Variant("(s)", (DEVICE,)), loaded)

    def _plugins(self, device, received):
        path = DEVICES + device.id
        remaining = {"battery", "share", "findmyphone"}
        capabilities = set()
        battery = {}

        def loaded(plugin, result, error):
            if not error and plugin == "battery":
                battery.update(result[0])
            elif not error:
                try:
                    xml = ElementTree.fromstring(result[0])
                except ElementTree.ParseError:
                    xml = ElementTree.Element("node")
                interface = xml.find(f"interface[@name='{DEVICE}.{plugin}']")
                if interface is not None:
                    for method in interface.findall("method"):
                        name = method.get("name")
                        if PLUGINS.get(name) == plugin:
                            capabilities.add(name)
            remaining.remove(plugin)
            if not remaining:
                received(device.id, replace(
                    device, capabilities=frozenset(capabilities),
                    charge=battery_level(battery), charging=battery.get("isCharging", False),
                ))

        self._call(path + "/battery", PROPERTIES, "GetAll",
                   GLib.Variant("(s)", (DEVICE + ".battery",)),
                   lambda result, error: loaded("battery", result, error))
        for plugin in ("share", "findmyphone"):
            self._call(path + "/" + plugin, "org.freedesktop.DBus.Introspectable",
                       "Introspect", None,
                       lambda result, error, name=plugin: loaded(name, result, error))

    def perform(self, device_id: str, action: str, value: str | None = None):
        device = self.devices.get(device_id)
        if not device or not device.allows(action) or device_id in self.pending:
            self.notify("This action is no longer available.")
            return
        plugin = PLUGINS.get(action)
        path = DEVICES + device_id
        interface = DEVICE
        if plugin:
            path += "/" + plugin
            interface += "." + plugin
        args = GLib.Variant("(s)", (value,)) if value is not None else None
        self.pending.add(device_id)
        self.changed()

        def finished(result, error):
            self.pending.discard(device_id)
            if error:
                self.notify("Couldn’t confirm the request. Check the device before retrying.")
            elif plugin:
                self.notify("Ring requested" if action == "ring" else "Transfer requested")
            self.changed()
            self.refresh()

        self._call(path, interface, action, args, finished)
