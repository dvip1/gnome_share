# SPDX-License-Identifier: GPL-3.0-or-later
"""Open an optional Packet installation and hand it local files."""
import os
import stat
from collections.abc import Callable, Sequence
from pathlib import Path

import gi

gi.require_version("GioUnix", "2.0")
from gi.repository import Gio, GioUnix, GLib

APP_ID = "io.github.nozwock.Packet"
APP_PATH = "/io/github/nozwock/Packet"
SHARE_PATH = APP_PATH + "/Share"
ACTION = "send-files"
TIMEOUT_MS = 5000


class PacketError(Exception):
    """The optional Packet integration could not complete the request."""


def _app():
    try:
        app = GioUnix.DesktopAppInfo.new(APP_ID + ".desktop")
    except TypeError:
        # PyGObject can raise when the constructor returns NULL for a missing entry.
        return None
    return app if app and not app.get_is_hidden() else None


def available() -> bool:
    return _app() is not None


def launch(context: Gio.AppLaunchContext | None = None) -> None:
    app = _app()
    if app is None:
        raise PacketError("Install Packet to use Quick Share.")
    try:
        launched = app.launch([], context)
    except GLib.Error as error:
        raise PacketError("Could not open Packet. Try opening it from the app menu.") from error
    if not launched:
        raise PacketError("Could not open Packet. Try opening it from the app menu.")


def _file_paths(files: Sequence[Gio.File], flatpak: bool) -> list[str]:
    if not files:
        raise PacketError("Choose at least one file for Quick Share.")
    downloads = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) if flatpak else None
    paths = []
    for file in files:
        try:
            filename = file.get_path()
            if filename is None:
                raise PacketError("Choose a local file for Quick Share.")
            filename.encode("utf-8")
            path = Path(filename)
            info = path.stat()
            if not stat.S_ISREG(info.st_mode) or not info.st_size or not os.access(path, os.R_OK):
                raise PacketError("Choose readable, nonempty files for Quick Share.")
            if flatpak and (
                not downloads or not path.is_relative_to(downloads)
                or not path.resolve().is_relative_to(Path(downloads).resolve())
            ):
                raise PacketError("Open Packet and choose files outside Downloads there.")
        except (OSError, UnicodeError) as error:
            raise PacketError("Choose readable local files for Quick Share.") from error
        paths.append(filename)
    return paths


def send_files(files: Sequence[Gio.File], callback: Callable[[PacketError | None], None]) -> None:
    """Ask Packet to choose a recipient. The callback reports the handoff."""
    try:
        app = _app()
        if app is None:
            raise PacketError("Install Packet to use Quick Share.")
        paths = _file_paths(files, app.get_string("X-Flatpak") == APP_ID)
    except PacketError as error:
        callback(error)
        return

    def connected(_source, result):
        try:
            bus = Gio.bus_get_finish(result)
        except GLib.Error:
            callback(PacketError("Could not connect to Packet. Open it and choose files there."))
            return

        def call(path, interface, method, args, reply_type, done):
            def finish(connection, result):
                try:
                    reply = connection.call_finish(result)
                except GLib.Error:
                    callback(PacketError("Could not hand files to Packet. Open it and choose files there."))
                    return
                done(reply)

            bus.call(APP_ID, path, interface, method, args, GLib.VariantType.new(reply_type),
                     Gio.DBusCallFlags.NONE, TIMEOUT_MS, None, finish)

        def described(reply):
            ((enabled, parameter_type, _state),) = reply.unpack()
            if not enabled or parameter_type != "as":
                callback(PacketError("Open Packet and choose files there."))
                return
            args = GLib.Variant("(sava{sv})", (ACTION, [GLib.Variant("as", paths)], {}))
            call(SHARE_PATH, "org.gtk.Actions", "Activate", args, "()", lambda _: callback(None))

        def activated(_reply):
            call(SHARE_PATH, "org.gtk.Actions", "Describe", GLib.Variant("(s)", (ACTION,)),
                 "((bgav))", described)

        call(APP_PATH, "org.freedesktop.Application", "Activate", GLib.Variant("(a{sv})", ({},)),
             "()", activated)

    Gio.bus_get(Gio.BusType.SESSION, None, connected)
