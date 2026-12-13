# SPDX-License-Identifier: GPL-3.0-or-later
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


path = Path(__file__).resolve().parents[1] / "tools" / "clipboard-backend"
loader = importlib.machinery.SourceFileLoader("clipboard_backend", str(path))
spec = importlib.util.spec_from_loader(loader.name, loader)
backend = importlib.util.module_from_spec(spec)
loader.exec_module(backend)


class ClipboardBackendTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = Path(self.tmp.name) / "config"
        self.pref = self.config / "gnome-share" / "clipboard-backend"
        self.env = {"HOME": self.tmp.name, "XDG_CONFIG_HOME": str(self.config),
                    "WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":99"}

    def select(self, contents):
        self.pref.parent.mkdir(parents=True, exist_ok=True)
        self.pref.write_bytes(contents)

    def launch(self, env):
        calls = []
        with patch.dict(os.environ, env, clear=True), patch.object(backend.sys, "argv", ["launcher", "--test"]), \
                patch.object(backend.os, "execv", side_effect=lambda executable, args: calls.append(
                    (executable, args, dict(os.environ)))):
            backend.main()
        self.assertEqual(calls[0][:2], ("/usr/bin/kdeconnectd", ["/usr/bin/kdeconnectd", "--test"]))
        return calls[0][2]

    def test_default_and_invalid_preserve_environment(self):
        self.env["QT_QPA_PLATFORM"] = "wayland"
        self.assertEqual(self.launch(self.env)["QT_QPA_PLATFORM"], "wayland")
        for value in (b"x11 ", b"x11\nextra", b"xcb\n", b"x11\n" + b"a" * 40):
            with self.subTest(value=value):
                self.select(value)
                self.assertEqual(self.launch(self.env)["QT_QPA_PLATFORM"], "wayland")

    def test_opt_in_applies_only_to_child_environment(self):
        self.select(b"x11\n")
        self.assertEqual(self.launch(self.env)["QT_QPA_PLATFORM"], "xcb;wayland")
        self.assertNotIn("QT_QPA_PLATFORM", self.env)
        self.pref.unlink()
        self.assertNotIn("QT_QPA_PLATFORM", self.launch(self.env))

    def test_no_wayland_or_x_display_preserves_environment(self):
        self.select(b"x11")
        for key in ("WAYLAND_DISPLAY", "DISPLAY"):
            with self.subTest(missing=key):
                env = dict(self.env, QT_QPA_PLATFORM="original")
                del env[key]
                with patch.object(backend.sys, "stderr"):
                    self.assertEqual(self.launch(env)["QT_QPA_PLATFORM"], "original")

    def test_xdg_config_fallback_and_unreadable_preference(self):
        env = {"HOME": self.tmp.name, "XDG_CONFIG_HOME": "relative"}
        self.assertEqual(backend.preference_path(env), Path(self.tmp.name) / ".config/gnome-share/clipboard-backend")
        self.pref.mkdir(parents=True)
        self.assertFalse(backend.use_x11(self.env))


if __name__ == "__main__":
    unittest.main()
