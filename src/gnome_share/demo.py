# SPDX-License-Identifier: GPL-3.0-or-later
"""Explicit offline preview. No connection to the user's session service."""
from dataclasses import replace

from .model import Device

FEATURES = frozenset({"ring", "shareUrl", "shareText"})


class DemoClient:
    status = ""
    owner = "demo"

    def __init__(self, changed, notify):
        self.changed = changed
        self.notify = notify
        self.pending = set()
        examples = [
            Device("mobile", "Pixel 9", paired=True, charge=87, capabilities=FEATURES),
            Device("tablet", "Galaxy Tab", "tablet", paired=True, reachable=False),
            Device("nearby", "OnePlus 12"),
            Device("request", "Fairphone", incoming=True, key="42 AF 19 B7"),
        ]
        self.devices = {device.id: device for device in examples}

    def start(self):
        self.changed()

    def refresh(self):
        self.changed()

    def close(self):
        pass

    def perform(self, device_id, action, value=None):
        device = self.devices[device_id]
        if not device.allows(action):
            return
        if action in FEATURES:
            self.notify("Demo only. No request was sent.")
            return
        if action in {"requestPairing", "acceptPairing"}:
            updated = replace(device, paired=True, incoming=False, capabilities=FEATURES,
                              charge=62, key="")
        else:
            updated = Device(device.id, device.name, device.kind, reachable=device.reachable)
        self.devices[device_id] = updated
        self.changed()
