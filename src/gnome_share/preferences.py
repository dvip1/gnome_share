# SPDX-License-Identifier: GPL-3.0-or-later
"""User controls for the packaged daemon and local command drafts."""
import os
from shutil import which
from pathlib import Path
from tempfile import NamedTemporaryFile

from gi.repository import Adw, GLib, Gtk

from .commands import Command, CommandDrafts, CommandError, new_command


def backend_path():
    root = Path(os.environ.get("XDG_CONFIG_HOME", ""))
    if not root.is_absolute():
        root = Path.home() / ".config"
    return root / "gnome-share" / "clipboard-backend"


def use_x11(path):
    try:
        with path.open("rb") as config:
            return config.read(33) in (b"x11", b"x11\n")
    except FileNotFoundError:
        return False


def set_x11(path, enabled):
    if not enabled:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(b"x11\n")
            stream.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def clipboard_dialog(window):
    path = backend_path()
    try:
        enabled = use_x11(path)
    except OSError:
        window.notify_user("Couldn’t read clipboard preferences.")
        return
    dialog = Adw.AlertDialog(
        heading="Receive Shared Text",
        body="If text shared from Android doesn’t paste on GNOME Wayland, try XWayland "
             "for the bundled service at next login. This reduces isolation from "
             "other X11 apps. If XWayland is unavailable, the service falls back to Wayland. This option doesn’t enable automatic sync.")
    toggle = Gtk.CheckButton(label="Use XWayland for the device service", active=enabled)
    dialog.set_extra_child(toggle)
    dialog.add_response("cancel", "Cancel")
    dialog.add_response("save", "Save")
    dialog.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)

    def save(_, response):
        if response != "save" or toggle.get_active() == enabled:
            return
        try:
            set_x11(path, toggle.get_active())
        except OSError:
            window.notify_user("Couldn’t save clipboard preferences.")
            return
        window.notify_user("Sign out and back in to apply the change.")

    dialog.connect("response", save)
    dialog.present(window)


# Display these as editable suggestions only. Never run a preset on selection.
PRESETS = (
    ("Lock Screen", "gdbus call --session --dest org.gnome.ScreenSaver "
                    "--object-path /org/gnome/ScreenSaver --method org.gnome.ScreenSaver.Lock",
     "Lock the current GNOME session."),
    ("Suspend", "systemctl suspend", "Put this computer to sleep. The phone will disconnect."),
    ("Mute or Unmute Speakers", "wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle", "Toggle output audio."),
    ("Mute or Unmute Microphone", "wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle",
     "Toggle the default microphone, including during calls."),
    ("Volume Up", "wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+", "Raise volume by 5%, up to 100%."),
    ("Volume Down", "wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-", "Lower volume by 5%."),
    ("Play or Pause", "playerctl play-pause", "Toggle media playback."),
    ("Next Track", "playerctl next", "Skip to the next track."),
    ("Previous Track", "playerctl previous", "Go back one track."),
    ("Brightness Up", "brightnessctl -c backlight set +10%", "Raise display brightness by 10%."),
    ("Brightness Down", "brightnessctl -c backlight -n 1 set 10%-", "Dim the display without turning it off."),
)


class DraftDialog(Adw.PreferencesDialog):
    def __init__(self, device, store=None):
        super().__init__(title="Command Drafts")
        self.device_id = device.id
        self.store = store or CommandDrafts()
        self.commands = self.store.load(device.id)
        self.page = Adw.PreferencesPage()
        self.add(self.page)
        self.group = self.suggestions = None
        self.device_name = device.name
        self.refresh_rows()

    def refresh_rows(self):
        if self.group:
            self.page.remove(self.group)
            self.page.remove(self.suggestions)
        self.group = Adw.PreferencesGroup(
            title=GLib.markup_escape_text(self.device_name),
            description="Saved only on this computer. Your phone can’t run these drafts yet. "
                        "Avoid passwords and other secrets.")
        self.page.add(self.group)
        for command in self.commands:
            row = Adw.ActionRow(title=command.name, subtitle=command.command, use_markup=False,
                                subtitle_lines=1, activatable=True)
            row.add_suffix(Gtk.Image.new_from_icon_name("go-next-symbolic"))
            row.connect("activated", lambda _, item=command: self.edit(item))
            self.group.add(row)
        add = Adw.ActionRow(title="Add Command…", activatable=True)
        add.add_prefix(Gtk.Image.new_from_icon_name("list-add-symbolic"))
        add.connect("activated", lambda _: self.edit())
        self.group.add(add)

        self.suggestions = Adw.PreferencesGroup(
            title="Common Commands", description="Choose a suggestion to review and save as a draft.")
        self.page.add(self.suggestions)
        names = {c.name.casefold() for c in self.commands}
        commands = {c.command.strip() for c in self.commands}
        self.suggestions.set_visible(False)
        for title, text, description in PRESETS:
            if title.casefold() in names or text in commands:
                continue
            program = text.split()[0]
            if not which(program):
                description += f" Requires {program}, which isn’t installed."
            row = Adw.ActionRow(title=title, subtitle=description, activatable=True, use_markup=False)
            row.add_suffix(Gtk.Image.new_from_icon_name("list-add-symbolic"))
            row.connect("activated", self._suggest, title, text)
            self.suggestions.add(row)
            self.suggestions.set_visible(True)

    def _suggest(self, _, title, text):
        self.edit(preset=(title, text))

    def edit(self, item=None, *, preset=("", "")):
        dialog = Adw.AlertDialog(heading="Edit Command" if item else "Add Command")
        fields = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        name = Adw.EntryRow(title="Name", text=item.name if item else preset[0])
        shell = Adw.EntryRow(title="Shell command", text=item.command if item else preset[1])
        fields.append(name)
        fields.append(shell)
        dialog.set_extra_child(fields)
        dialog.add_response("cancel", "Cancel")
        if item:
            dialog.add_response("remove", "Delete")
            dialog.set_response_appearance("remove", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.add_response("save", "Save Draft")
        dialog.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)

        def validate(*_):
            label = name.get_text().strip().casefold()
            unique = all(c == item or c.name.casefold() != label for c in self.commands)
            dialog.set_response_enabled("save", bool(label and shell.get_text().strip() and unique))
            dialog.set_body("Choose a different name." if label and not unique else "")

        def respond(_, response):
            try:
                if response == "remove":
                    result = [c for c in self.commands if c != item]
                elif response == "save":
                    label, text = name.get_text().strip(), shell.get_text()
                    if item:
                        updated = Command(item.id, label, text)
                        result = [updated if c == item else c for c in self.commands]
                    else:
                        result = [*self.commands, new_command(label, text)]
                else:
                    return
                self.commands = self.store.save(self.device_id, result, expected=self.commands)
            except CommandError as error:
                self.add_toast(Adw.Toast(title=str(error), use_markup=False))
                return
            self.refresh_rows()

        for field in (name, shell):
            field.connect("changed", validate)
        validate()
        dialog.connect("response", respond)
        dialog.present(self)
