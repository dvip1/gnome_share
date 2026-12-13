# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from pathlib import Path
from xml.etree import ElementTree

from gnome_share.__main__ import Adw, DemoClient, Gtk, Window
from gi.repository import Gdk



class TemplateTest(unittest.TestCase):
    def test_widget_properties(self):
        template = Path(__file__).parents[1] / "src/gnome_share/window.ui"
        for widget in ElementTree.parse(template).iter("object"):
            name = widget.get("class")
            module = Adw if name.startswith("Adw") else Gtk
            cls = getattr(module, name[3:])
            for prop in widget.findall("property"):
                self.assertIsNotNone(cls.find_property(prop.get("name")), name)

    @unittest.skipUnless(Gdk.Display.get_default(), "Needs a graphical session")
    def test_demo_window(self):
        Adw.init()
        window = Window(None, DemoClient, True)
        self.addCleanup(window.destroy)
        self.assertEqual(len(window.rows), 4)
        for row in window.rows.values():
            window._select(row.get_parent(), row)
            self.assertEqual(window.selected, row.device_id)

    @unittest.skipUnless(Gdk.Display.get_default(), "Needs a graphical session")
    def test_pairing_prompt(self):
        Adw.init()
        window = Window(None, DemoClient, True)
        self.addCleanup(window.destroy)
        prompt = window.requests["request"]
        self.assertEqual(window.selected, "mobile")
        window.render()
        self.assertIs(window.requests["request"], prompt)
        prompt.emit("button-clicked")
        self.assertEqual(window.selected, "request")
        self.assertTrue(window.split.get_show_content())
        window.client.perform("request", "cancelPairing")
        self.assertFalse(window.requests)
        window.selected = "mobile"
        prompt.emit("button-clicked")
        self.assertEqual(window.selected, "mobile")
