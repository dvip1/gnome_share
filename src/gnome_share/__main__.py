# SPDX-License-Identifier: GPL-3.0-or-later
import argparse
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from . import APP_ID
from .client import Client
from .demo import DemoClient
from .window import Window


def main():
    parser = argparse.ArgumentParser(description="Share files with KDE Connect devices")
    parser.add_argument("--demo", action="store_true", help="Preview with simulated devices")
    demo = parser.parse_args().demo
    if Gdk.Display.get_default() is None:
        print("GNOME Share needs access to a graphical desktop session.", file=sys.stderr)
        return 1
    GLib.set_application_name("GNOME Share")
    Gtk.Window.set_default_icon_name(APP_ID)
    app = Adw.Application(application_id=APP_ID + (".Demo" if demo else ""))

    def activate(app):
        window = app.get_active_window()
        if window is None:
            window = Window(app, DemoClient if demo else Client, demo)
        window.present()

    app.connect("activate", activate)
    quit_action = Gio.SimpleAction.new("quit", None)
    quit_action.connect("activate", lambda *_: app.get_active_window().close())
    app.add_action(quit_action)
    app.set_accels_for_action("app.quit", ["<Control>q"])
    app.set_accels_for_action("win.refresh", ["<Control>r", "F5"])
    return app.run([])


if __name__ == "__main__":
    raise SystemExit(main())
