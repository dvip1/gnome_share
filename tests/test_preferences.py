# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import os
from unittest.mock import patch

from gnome_share.__main__ import Adw, Gdk, DemoClient, Window
from gnome_share.commands import CommandDrafts
from gnome_share.preferences import DraftDialog, backend_path, clipboard_dialog, set_x11, use_x11


class PreferenceTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "gnome-share" / "clipboard-backend"

    def test_relative_config_home(self):
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": "relative"}):
            self.assertEqual(backend_path(), Path.home() / ".config/gnome-share/clipboard-backend")

    def test_opt_in_and_revert(self):
        self.assertFalse(use_x11(self.path))
        set_x11(self.path, True)
        self.assertTrue(use_x11(self.path))
        self.assertEqual(self.path.read_bytes(), b"x11\n")
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        set_x11(self.path, False)
        self.assertFalse(self.path.exists())

    @unittest.skipUnless(Gdk.Display.get_default(), "Needs a graphical session")
    def test_dialogs(self):
        Adw.init()
        window = Window(None, DemoClient, True)
        self.addCleanup(window.destroy)
        for action in ("commands", "quick-share", "clipboard"):
            self.assertFalse(window.lookup_action(action).get_enabled())
        with patch("gnome_share.preferences.backend_path", return_value=self.path):
            clipboard_dialog(window)
            dialog = window.get_visible_dialog()
            dialog.get_extra_child().set_active(True)
            dialog.emit("response", "save")
            self.assertTrue(use_x11(self.path))
            dialog.force_close()
        with patch("gnome_share.window.packet.available", return_value=False):
            window._quick_share()
            dialog = window.get_visible_dialog()
            self.assertEqual(dialog.get_heading(), "Get Packet")
            dialog.force_close()
        with patch("gnome_share.window.packet.available", return_value=True), \
                patch("gnome_share.window.packet.launch") as launch:
            window._quick_share()
            dialog = window.get_visible_dialog()
            dialog.emit("response", "open")
            launch.assert_called_once()
            dialog.force_close()

    @unittest.skipUnless(Gdk.Display.get_default(), "Needs a graphical session")
    def test_edit_draft(self):
        Adw.init()
        window = Window(None, DemoClient, True)
        self.addCleanup(window.destroy)
        store = CommandDrafts(root=self.path.parent / "drafts")
        drafts = DraftDialog(window.client.devices["tablet"], store)
        drafts.present(window)
        drafts.edit()
        editor = window.get_visible_dialog()
        fields = editor.get_extra_child()
        fields.get_row_at_index(0).set_text("Check")
        fields.get_row_at_index(1).set_text("echo example")
        self.assertTrue(editor.get_response_enabled("save"))
        editor.emit("response", "save")
        editor.force_close()
        item, = store.load("tablet")
        self.assertEqual(item.command, "echo example")
        drafts.edit(item)
        editor = window.get_visible_dialog()
        editor.emit("response", "remove")
        self.assertEqual(store.load("tablet"), ())

    @unittest.skipUnless(Gdk.Display.get_default(), "Needs a graphical session")
    def test_presets_are_reviewed_before_saving(self):
        def rows(widget):
            if isinstance(widget, Adw.ActionRow):
                yield widget
            child = widget.get_first_child()
            while child:
                yield from rows(child)
                child = child.get_next_sibling()

        Adw.init()
        window = Window(None, DemoClient, True)
        self.addCleanup(window.destroy)
        store = CommandDrafts(root=self.path.parent / "drafts")
        with patch("gnome_share.preferences.which", return_value=None):
            drafts = DraftDialog(window.client.devices["mobile"], store)
        drafts.present(window)
        options = {row.get_title(): row for row in rows(drafts.suggestions)}
        self.assertIn("Requires playerctl", options["Play or Pause"].get_subtitle())
        options["Suspend"].emit("activated")
        editor = window.get_visible_dialog()
        fields = editor.get_extra_child()
        self.assertEqual(fields.get_row_at_index(1).get_text(), "systemctl suspend")
        editor.emit("response", "cancel")
        editor.force_close()
        self.assertEqual(store.load("mobile"), ())
        options["Lock Screen"].emit("activated")
        editor = window.get_visible_dialog()
        fields = editor.get_extra_child()
        self.assertEqual(fields.get_row_at_index(0).get_text(), "Lock Screen")
        fields.get_row_at_index(0).set_text("Lock laptop")
        editor.emit("response", "save")
        editor.force_close()
        item, = store.load("mobile")
        self.assertEqual(item.name, "Lock laptop")
        self.assertTrue(item.command.endswith("org.gnome.ScreenSaver.Lock"))
        self.assertEqual(store.load("tablet"), ())
        self.assertNotIn("Lock Screen", [r.get_title() for r in rows(drafts.suggestions)])
        drafts.edit(item)
        window.get_visible_dialog().emit("response", "remove")
        self.assertIn("Lock Screen", [r.get_title() for r in rows(drafts.suggestions)])
