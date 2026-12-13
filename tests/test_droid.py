# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from unittest.mock import patch

from tools import droid


class EmulatorTest(unittest.TestCase):
    def test_prune_and_locate(self):
        xml = f"""<hierarchy>
          <node package="other" text="Accept"/>
          <node package="{droid.PACKAGE}" clickable="false"/>
          <node package="{droid.PACKAGE}" text="Accept" resource-id="pkg:id/accept"
                bounds="[2,4][10,20]"/>
        </hierarchy>dumped to /dev/tty"""
        self.assertEqual(list(droid.nodes(xml)), [["Accept", "accept", 6, 12]])

    @patch.object(droid, "adb", return_value="OtherDevice\nOK")
    def test_wrong_emulator(self, adb):
        with self.assertRaises(ValueError):
            droid.run("reset")
        adb.assert_called_once_with("emu", "avd", "name")

    @patch.object(droid, "adb")
    def test_ambiguous_tap(self, adb):
        node = f'<node package="{droid.PACKAGE}" text="OK" bounds="[0,0][8,8]"/>'
        adb.side_effect = [droid.AVD, f"<hierarchy>{node}{node}</hierarchy>"]
        with self.assertRaises(ValueError):
            droid.run("tap", "OK")
        self.assertEqual(adb.call_count, 2)

    @patch.object(droid, "adb", return_value="")
    @patch("socket.socket")
    @patch("subprocess.run")
    @patch("subprocess.check_output", return_value="('local',)")
    def test_discovery_without_cli(self, identity, run, socket, adb):
        listener = socket.return_value.__enter__.return_value
        listener.recv.return_value = b'{"type":"kdeconnect.identity","body":{"deviceId":"local","tcpPort":1716}}'
        self.assertTrue(droid.discover()["announcement_sent"])
        command = run.call_args.args[0]
        self.assertEqual(command[0], "gdbus")
        self.assertEqual(command[-1], "org.kde.kdeconnect.daemon.forceOnNetworkChange")
        adb.assert_any_call("reverse", "--no-rebind", "tcp:1717", "tcp:1716")
