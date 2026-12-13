# SPDX-License-Identifier: GPL-3.0-or-later
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from gi.repository import Gio, GLib

from gnome_share import packet


class PacketTest(unittest.TestCase):
    def setUp(self):
        desktop = patch.object(packet.GioUnix.DesktopAppInfo, "new").start()
        self.addCleanup(patch.stopall)
        self.desktop = desktop
        self.app = desktop.return_value
        self.app.get_is_hidden.return_value = False
        self.app.get_string.return_value = None
        self.app.launch.return_value = True
        self.bus = Mock()
        self.get_bus = patch.object(packet.Gio, "bus_get").start()
        patch.object(packet.Gio, "bus_get_finish", return_value=self.bus).start()
        self.callback = Mock()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.downloads = self.home / "Downloads"
        self.downloads.mkdir()
        self.file = self.downloads / "été photo.jpg"
        self.file.write_bytes(b"photo")

    def handoff(self, path=None):
        packet.send_files([Gio.File.new_for_path(str(path or self.file))], self.callback)

    def reply(self, signature, *values):
        self.bus.call_finish.return_value = GLib.Variant(signature, values)
        self.bus.call.call_args.args[-1](self.bus, None)

    def test_missing_packet_is_optional(self):
        self.desktop.side_effect = TypeError("constructor returned NULL")
        self.assertFalse(packet.available())
        with self.assertRaisesRegex(packet.PacketError, "Install Packet"):
            packet.launch()
        self.handoff()
        self.assertIsInstance(self.callback.call_args.args[0], packet.PacketError)
        self.get_bus.assert_not_called()

    def test_launch_installed_app(self):
        self.assertTrue(packet.available())
        packet.launch()
        self.desktop.assert_called_with("io.github.nozwock.Packet.desktop")
        self.app.launch.assert_called_once_with([], None)

    def test_reports_launch_error(self):
        self.app.launch.side_effect = GLib.Error("Activation failed")
        with self.assertRaisesRegex(packet.PacketError, "Could not open Packet"):
            packet.launch()

    def test_sandbox_handoff_accepts_downloads_and_checks_the_remote_action(self):
        self.app.get_string.return_value = packet.APP_ID
        with patch.object(GLib, "get_user_special_dir", return_value=str(self.downloads)):
            self.handoff()
        self.get_bus.call_args.args[-1](None, None)
        self.assertEqual(self.bus.call.call_args.args[:4], (packet.APP_ID, packet.APP_PATH,
                                                           "org.freedesktop.Application", "Activate"))
        self.reply("()")
        self.assertEqual(self.bus.call.call_args.args[:4], (packet.APP_ID, packet.SHARE_PATH,
                                                           "org.gtk.Actions", "Describe"))
        self.reply("((bgav))", (True, "as", []))
        args = self.bus.call.call_args.args
        self.assertEqual(args[:4], (packet.APP_ID, packet.SHARE_PATH, "org.gtk.Actions", "Activate"))
        self.assertEqual(args[4].unpack(), (packet.ACTION, [[str(self.file)]], {}))
        self.callback.assert_not_called()
        self.reply("()")
        self.callback.assert_called_once_with(None)

    def test_sandbox_rejects_symlink_outside_downloads(self):
        self.app.get_string.return_value = packet.APP_ID
        outside = self.home / "private.txt"
        outside.write_bytes(b"private")
        link = self.downloads / "photo.txt"
        link.symlink_to(outside)
        with patch.object(GLib, "get_user_special_dir", return_value=str(self.downloads)):
            self.handoff(link)
        self.assertIn("outside Downloads", str(self.callback.call_args.args[0]))
        self.get_bus.assert_not_called()

    def test_empty_files_and_remote_uris_are_rejected(self):
        empty_file = self.downloads / "empty"
        empty_file.touch()
        self.handoff(empty_file)
        self.assertIn("nonempty", str(self.callback.call_args.args[0]))
        packet.send_files([Gio.File.new_for_uri("https://example.org/file")], self.callback)
        self.assertIn("local file", str(self.callback.call_args.args[0]))
        self.get_bus.assert_not_called()

    def test_incompatible_action_is_not_activated(self):
        self.handoff()
        self.get_bus.call_args.args[-1](None, None)
        self.reply("()")
        self.reply("((bgav))", (True, "s", []))
        self.assertEqual(self.bus.call.call_count, 2)
        self.assertIsInstance(self.callback.call_args.args[0], packet.PacketError)

    def test_action_failure_does_not_retry_a_potential_handoff(self):
        self.handoff()
        self.get_bus.call_args.args[-1](None, None)
        self.reply("()")
        self.reply("((bgav))", (True, "as", []))
        self.bus.call_finish.side_effect = GLib.Error("Timed out")
        self.bus.call.call_args.args[-1](self.bus, None)
        self.assertEqual(self.bus.call.call_count, 3)
        self.assertIsInstance(self.callback.call_args.args[0], packet.PacketError)


if __name__ == "__main__":
    unittest.main()
