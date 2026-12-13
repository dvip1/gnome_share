# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from unittest.mock import patch

from tools import check_devices


class DiagnosticsTest(unittest.TestCase):
    @patch("builtins.print")
    @patch.object(check_devices, "cli_devices")
    @patch.object(check_devices, "bus_devices", return_value={"phone"})
    @patch.object(check_devices, "app_devices", return_value={"phone"})
    @patch("shutil.which", return_value=None)
    def test_backend_only(self, which, app, bus, cli, output):
        self.assertEqual(check_devices.main(), 0)
        cli.assert_not_called()
        app.return_value = {"other"}
        self.assertEqual(check_devices.main(), 1)
        self.assertIn("mismatch", output.call_args.args[0])
        app.return_value = None
        self.assertEqual(check_devices.main(), 1)
        self.assertIn("incomplete", output.call_args.args[0])
