# SPDX-License-Identifier: GPL-3.0-or-later
from dataclasses import dataclass


@dataclass(frozen=True)
class Device:
    id: str
    name: str
    kind: str = "phone"
    paired: bool = False
    reachable: bool = True
    incoming: bool = False
    outgoing: bool = False
    key: str = ""
    charge: int | None = None
    charging: bool = False
    capabilities: frozenset[str] = frozenset()

    @property
    def status(self) -> str:
        if not self.reachable:
            return "Offline"
        if self.incoming:
            return "Pairing request"
        if self.outgoing:
            return "Waiting for pairing"
        return "Connected" if self.paired else "Available"

    def allows(self, action: str) -> bool:
        if action == "unpair":
            return self.paired
        if not self.reachable:
            return False
        if self.paired:
            return action in self.capabilities
        if self.incoming:
            return action == "cancelPairing" or (action == "acceptPairing" and bool(self.key))
        if self.outgoing:
            return action == "cancelPairing"
        return action == "requestPairing"


def battery_level(properties: dict) -> int | None:
    level = properties.get("charge", -1)
    if properties.get("hasBattery") and 0 <= level <= 100:
        return level
    return None
