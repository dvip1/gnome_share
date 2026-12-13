# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from unittest.mock import Mock

from gi.repository import GLib

from gnome_share.model import Device
from gnome_share.sync import send_clipboard


class SendClipboardTest(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.client.owner = ":1.23"
        self.client.devices = {"phone": Device("phone", "Phone", paired=True,
                                               capabilities=frozenset({"shareText"}))}
        self.clipboard = Mock()
        self.marker = "private example\nsecond line"
        self.clipboard.read_text_finish.return_value = self.marker

    def request(self):
        send_clipboard(self.client, self.clipboard, "phone")
        return self.clipboard.read_text_async.call_args.args[1]

    def test_sends_exact_text_to_requested_device(self):
        callback = self.request()
        self.client.perform.assert_not_called()
        callback(self.clipboard, object())
        self.client.perform.assert_called_once_with("phone", "shareText", self.marker)
        self.client.notify.assert_not_called()

    def test_ignores_restarted_service_or_disconnected_device(self):
        for change in ("owner", "removed", "offline"):
            with self.subTest(change=change):
                self.setUp()
                callback = self.request()
                if change == "owner":
                    self.client.owner = ":1.24"
                elif change == "removed":
                    self.client.devices.clear()
                else:
                    self.client.devices["phone"] = Device("phone", "Phone", paired=True, reachable=False)
                callback(self.clipboard, object())
                self.client.perform.assert_not_called()
                self.client.notify.assert_called_once()

    def test_unavailable_or_empty_clipboard(self):
        for text in (None, ""):
            with self.subTest(text=text):
                self.setUp()
                self.clipboard.read_text_finish.return_value = text
                self.request()(self.clipboard, object())
                self.client.perform.assert_not_called()
                self.client.notify.assert_called_once()
        self.setUp()
        self.clipboard.read_text_finish.side_effect = GLib.Error("read failed")
        self.request()(self.clipboard, object())
        self.client.perform.assert_not_called()
        self.client.notify.assert_called_once()

    def test_missing_device_or_clipboard_do_not_start_read(self):
        self.client.devices.clear()
        send_clipboard(self.client, self.clipboard, "phone")
        self.clipboard.read_text_async.assert_not_called()
        self.client.notify.assert_called_once()
        self.setUp()
        send_clipboard(self.client, None, "phone")
        self.client.perform.assert_not_called()
        self.client.notify.assert_called_once()


if __name__ == "__main__":
    unittest.main()
