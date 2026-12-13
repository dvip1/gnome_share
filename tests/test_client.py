# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from unittest.mock import Mock

from gi.repository import GLib

from gnome_share.client import Client, DEVICE, DEVICES
from gnome_share.demo import DemoClient
from gnome_share.model import Device, battery_level


class ClientTest(unittest.TestCase):
    def setUp(self):
        self.notify = Mock()
        self.client = Client(Mock(), self.notify)
        self.bus = Mock()
        self.client.bus = self.bus
        self.client.owner = ":1.42"
        self.addCleanup(self.client.close)

    def reply(self, signature, *values):
        self.bus.call_finish.return_value = GLib.Variant(signature, values)
        self.bus.call.call_args.args[-1](self.bus, None)

    def test_empty_list_is_ready(self):
        self.client.refresh()
        self.assertEqual(self.bus.call.call_args.args[4].unpack(), (False, False))
        self.reply("(as)", [])
        self.assertEqual(self.client.status, "")
        self.assertFalse(self.client.devices)

    def test_refresh_coalesces(self):
        for _ in range(4):
            self.client.refresh()
        self.assertEqual(self.bus.call.call_count, 1)
        self.reply("(as)", [])
        self.assertEqual(self.bus.call.call_count, 2)
        self.reply("(as)", [])
        self.assertFalse(self.client.reading)

    def test_stale_response_after_shutdown(self):
        self.client.refresh()
        self.client.close()
        self.reply("(as)", ["old"])
        self.assertEqual(self.bus.call.call_count, 1)

    def test_paired_offline_device(self):
        self.client.refresh()
        self.reply("(as)", ["a"])
        self.reply("(a{sv})", {"isPaired": GLib.Variant("b", True),
                              "isReachable": GLib.Variant("b", False)})
        device = self.client.devices["a"]
        self.assertTrue(device.paired)
        self.assertEqual(device.status, "Offline")
        self.assertFalse(device.allows("ring"))
        self.assertEqual(self.bus.call.call_count, 2)

    def test_plugins_complete_out_of_order(self):
        self.client.refresh()
        self.reply("(as)", ["a"])
        self.reply("(a{sv})", {"isPaired": GLib.Variant("b", True),
                              "isReachable": GLib.Variant("b", True)})
        replies = {
            "battery": GLib.Variant("(a{sv})", ({"hasBattery": GLib.Variant("b", True),
                                                 "charge": GLib.Variant("i", 0)},)),
            "share": GLib.Variant("(s)", (f'<node><interface name="{DEVICE}.share">'
                                          '<method name="shareUrl"/></interface></node>',)),
            "findmyphone": GLib.Variant("(s)", ("<node/>",)),
        }
        for call in reversed(self.bus.call.call_args_list[-3:]):
            self.bus.call_finish.return_value = replies[call.args[1].split("/")[-1]]
            call.args[-1](self.bus, None)
        device = self.client.devices["a"]
        self.assertEqual(device.charge, 0)
        self.assertEqual(device.capabilities, {"shareUrl"})
        self.client._signal(self.bus, self.client.owner, DEVICES + "a/battery",
                            DEVICE + ".battery", "refreshed", GLib.Variant("(bi)", (True, 31)))
        self.assertEqual(self.client.devices["a"].charge, 31)

    def test_send_once_to_original_target(self):
        self.client.devices["a"] = Device("a", "Phone", paired=True,
                                          capabilities=frozenset({"shareUrl"}))
        for _ in range(2):
            self.client.perform("a", "shareUrl", "file:///tmp/a%20b")
        self.assertEqual(self.bus.call.call_count, 1)
        args = self.bus.call.call_args.args
        self.assertEqual(args[1:4], (DEVICES + "a/share", DEVICE + ".share", "shareUrl"))
        self.assertEqual(args[4].unpack(), ("file:///tmp/a%20b",))
        self.reply("()")
        self.notify.assert_called_with("Transfer requested")
        self.assertFalse(self.client.pending)

    def test_missing_device(self):
        self.client.perform("missing", "ring")
        self.bus.call.assert_not_called()

    def test_uncertain_result_is_not_retried(self):
        self.client.devices["a"] = Device("a", "Phone")
        self.client.perform("a", "requestPairing")
        self.bus.call_finish.side_effect = GLib.Error("Timeout")
        self.bus.call.call_args.args[-1](self.bus, None)
        self.assertEqual([c.args[3] for c in self.bus.call.call_args_list],
                         ["requestPairing", "devices"])
        self.assertFalse(self.client.pending)
        self.assertFalse(self.client.devices["a"].paired)


class ModelTest(unittest.TestCase):
    def test_pairing_direction(self):
        waiting = Device("a", "Phone", incoming=True)
        self.assertFalse(waiting.allows("acceptPairing"))
        self.assertTrue(waiting.allows("cancelPairing"))
        incoming = Device("a", "Phone", incoming=True, key="123456")
        outgoing = Device("b", "Phone", outgoing=True)
        self.assertTrue(incoming.allows("acceptPairing"))
        self.assertFalse(outgoing.allows("acceptPairing"))
        self.assertTrue(outgoing.allows("cancelPairing"))

    def test_missing_battery(self):
        self.assertIsNone(battery_level({}))
        self.assertIsNone(battery_level({"hasBattery": True, "charge": -1}))

    def test_demo_pair_and_unpair(self):
        client = DemoClient(Mock(), Mock())
        client.perform("request", "acceptPairing")
        self.assertTrue(client.devices["request"].allows("ring"))
        client.perform("request", "unpair")
        self.assertFalse(client.devices["request"].paired)
