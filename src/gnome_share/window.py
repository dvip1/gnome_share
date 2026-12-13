# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk, Pango

from . import APP_ID, packet
from .commands import CommandError
from .preferences import DraftDialog, clipboard_dialog
from .model import Device
from .sync import send_clipboard

ICONS = {"tablet": "tablet", "desktop": "computer", "laptop": "computer",
         "tv": "video-display"}
ACTIONS = [
    ("shareUrl", "Send File…", "document-send"),
    ("shareText", "Share Text…", "edit-paste"),
    ("ring", "Ring Phone", "preferences-system-notifications"),
]


def icon(name):
    return Gtk.Image.new_from_icon_name(name + "-symbolic")


def button(text, callback, style=None):
    widget = Gtk.Button(label=text)
    if style:
        widget.add_css_class(style)
    widget.connect("clicked", lambda *_: callback())
    return widget


def column(spacing, margin):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing,
                   margin_top=margin, margin_bottom=margin,
                   margin_start=margin, margin_end=margin)


@Gtk.Template(filename=str(Path(__file__).with_name("window.ui")))
class Window(Adw.ApplicationWindow):
    __gtype_name__ = "ShareWindow"
    overlay = Gtk.Template.Child()
    split = Gtk.Template.Child()
    sidebar = Gtk.Template.Child()
    detail = Gtk.Template.Child()
    list_scroll = Gtk.Template.Child()
    options = Gtk.Template.Child()
    body = Gtk.Template.Child()

    def __init__(self, app, client_type, demo):
        super().__init__(application=app)
        self.demo = demo
        self.selected = None
        self.previous_list = None
        self.previous_detail = None
        self.rows = {}
        self.requests = {}
        self.closed = False
        self.client = client_type(self.render, self.notify_user)
        if demo:
            self.sidebar.set_title("GNOME Share (Demo)")
            self.set_title("GNOME Share (Demo)")
        for name, handler in [("refresh", self._refresh), ("unpair", self._unpair),
                              ("quick-share", self._quick_share), ("commands", self._commands),
                              ("clipboard", self._clipboard), ("about", self._about)]:
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", handler)
            self.add_action(action)
            if demo and name in ("quick-share", "commands", "clipboard"):
                action.set_enabled(False)
        self.connect("close-request", self._close)
        self.client.start()

    def _close(self, *_):
        self.closed = True
        self.client.close()
        return False

    def _refresh(self, *_):
        if self.client.status and not self.client.devices:
            self.client.start()
        else:
            self.client.refresh()

    def _commands(self, *_):
        device = self.client.devices.get(self.selected)
        if device and device.paired:
            try:
                DraftDialog(device).present(self)
            except CommandError as error:
                self.notify_user(str(error))

    def _clipboard(self, *_):
        if not Path("/usr/libexec/gnome-share-clipboard-backend").is_file():
            self.notify_user("This option needs the updated GNOME Share RPM.")
            return
        clipboard_dialog(self)

    def _quick_share(self, *_):
        if not packet.available():
            dialog = Adw.AlertDialog(heading="Get Packet",
                                     body="Install Packet to use Android Quick Share on this computer.")
            dialog.set_extra_child(Gtk.LinkButton(
                uri="https://flathub.org/en/apps/io.github.nozwock.Packet",
                label="View Packet on Flathub"))
            dialog.add_response("close", "Close")
            dialog.present(self)
            return
        dialog = Adw.AlertDialog(
            heading="Quick Share",
            body="Choose a recipient in Packet. Turn on Bluetooth and connect both devices "
                 "to the same Wi-Fi network. For files outside Downloads, open Packet directly.")
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("open", "Open Packet")
        dialog.add_response("choose", "Choose Files…")
        dialog.set_response_appearance("choose", Adw.ResponseAppearance.SUGGESTED)

        def respond(_, response):
            if response == "choose":
                Gtk.FileDialog(title="Quick Share").open_multiple(self, None, self._packet_files)
            elif response == "open":
                try:
                    packet.launch(self.get_display().get_app_launch_context())
                except packet.PacketError as error:
                    self.notify_user(str(error))

        dialog.connect("response", respond)
        dialog.present(self)

    def _packet_files(self, dialog, result):
        if self.closed:
            return
        try:
            files = dialog.open_multiple_finish(result)
        except GLib.Error as error:
            if not error.matches(Gtk.DialogError.quark(), Gtk.DialogError.DISMISSED):
                self.notify_user("Couldn’t open the selected files.")
            return
        packet.send_files(list(files), lambda error: self.notify_user(
            str(error) if error else "Choose a recipient in Packet."))

    def _about(self, *_):
        Adw.AboutDialog(application_name="GNOME Share", developer_name="dvip1",
                        application_icon=APP_ID, version="0.1.0",
                        license_type=Gtk.License.GPL_3_0).present(self)

    def notify_user(self, message):
        if not self.closed:
            self.overlay.add_toast(Adw.Toast.new(message))

    def render(self):
        devices = sorted(self.client.devices.values(),
                         key=lambda d: (not d.paired, not d.reachable, d.name.casefold(), d.id))
        if self.selected not in self.client.devices:
            self.selected = devices[0].id if devices else None
            self.split.set_show_content(False)

        # Preserve focus and scroll position on battery-only updates.
        listing = (self.client.status, [(d.id, d.name, d.kind, d.status, d.paired) for d in devices])
        if listing != self.previous_list:
            self.previous_list = listing
            self._sidebar(devices)
        if self.selected in self.rows:
            row = self.rows[self.selected]
            row.get_parent().select_row(row)
        self._detail(self.client.devices.get(self.selected))

        self._pairing_prompts(devices)

    def _pairing_prompts(self, devices):
        incoming = {d.id for d in devices if d.incoming and d.reachable and not d.paired}
        for device_id in self.requests.keys() - incoming:
            self.requests.pop(device_id).dismiss()
        for device in devices:
            if device.id not in incoming or device.id in self.requests:
                continue
            prompt = Adw.Toast(title=f"Pairing request from {device.name}", use_markup=False,
                               button_label="Review", timeout=8)
            prompt.connect("button-clicked", self._review_request, device.id)
            self.requests[device.id] = prompt
            self.overlay.add_toast(prompt)

    def _review_request(self, prompt, device_id):
        row = self.rows.get(device_id)
        if row and self.requests.get(device_id) is prompt:
            row.get_parent().select_row(row)
            self._select(row.get_parent(), row)

    def _sidebar(self, devices):
        self.rows.clear()
        if not devices:
            status = self.client.status
            page = Adw.StatusPage(
                title="Device Service" if status else "No Devices Found",
                description=status or "Open KDE Connect on your phone and join the same Wi-Fi network.",
                icon_name="network-offline-symbolic" if status else "phone-symbolic",
            )
            page.set_child(button("Retry" if status else "Refresh", self._refresh))
            page.get_child().set_halign(Gtk.Align.CENTER)
            self.list_scroll.set_child(page)
            return

        listing = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        listing.add_css_class("navigation-sidebar")
        listing.connect("row-activated", self._select)
        group = None
        for device in devices:
            row = Adw.ActionRow(title=device.name, subtitle=device.status, use_markup=False,
                                title_lines=1, activatable=True)
            row.add_prefix(icon(ICONS.get(device.kind, "phone")))
            row.device_id = device.id
            listing.append(row)
            if group != device.paired:
                group = device.paired
                label = Gtk.Label(label="Paired Devices" if group else "Available Devices",
                                  xalign=0, margin_start=12, margin_top=16, margin_bottom=6,
                                  css_classes=["heading", "dim-label"])
                row.set_header(label)
            self.rows[device.id] = row
        self.list_scroll.set_child(listing)

    def _select(self, listing, row):
        self.selected = row.device_id
        self._detail(self.client.devices[self.selected])
        self.split.set_show_content(True)

    def _detail(self, device: Device | None):
        busy = self.selected in self.client.pending
        if (device, busy) == self.previous_detail:
            return
        self.previous_detail = (device, busy)
        self.options.set_visible(bool(device and device.paired))
        self.options.set_sensitive(not busy)
        if not device:
            self.detail.set_title("Devices")
            self.body.set_child(Adw.StatusPage(title="Select a Device", icon_name="phone-symbolic"))
            return
        self.detail.set_title(device.name)
        content = column(24, 18)
        summary = Adw.PreferencesGroup()
        row = Adw.ActionRow(title=device.kind.capitalize(), subtitle=device.status, use_markup=False)
        row.add_prefix(icon(ICONS.get(device.kind, "phone")))
        if device.charge is not None:
            suffix = "-charging" if device.charging and device.charge < 100 else ""
            battery = icon(f"battery-level-{device.charge // 10 * 10}{suffix}")
            if device.charging:
                battery.set_tooltip_text("Charging")
            row.add_suffix(battery)
            row.add_suffix(Gtk.Label(label=f"{device.charge}%"))
        summary.add(row)
        content.append(summary)
        if not device.reachable:
            content.append(Gtk.Label(label="Open KDE Connect on the other device to reconnect.",
                                     wrap=True, css_classes=["dim-label"]))
        elif not device.paired:
            content.append(self._pairing(device))
        else:
            content.append(self._actions(device))
        content.set_sensitive(not busy)
        self.body.set_child(Adw.Clamp(child=content, maximum_size=580))

    def _pairing(self, device):
        group = Adw.PreferencesGroup(title="Pairing Request" if device.incoming else "Pair Device")
        buttons = Gtk.Box(spacing=12, homogeneous=True)

        def add(label, method, style=None):
            buttons.append(button(label, lambda: self.client.perform(device.id, method), style))

        if device.incoming or device.outgoing:
            group.set_description("Compare the verification key on both devices before accepting.")
            if device.key:
                key = Gtk.Label(label=device.key, selectable=True, wrap=True,
                                wrap_mode=Pango.WrapMode.CHAR, css_classes=["monospace"], margin_bottom=16)
                group.add(key)
            add("Decline" if device.incoming else "Cancel", "cancelPairing")
            if not device.key:
                group.set_description("Waiting for a verification key…")
            if device.allows("acceptPairing"):
                add("Accept", "acceptPairing", "suggested-action")
        else:
            group.set_description("Send a pairing request to connect to this device.")
            add("Request Pairing", "requestPairing", "suggested-action")
        group.add(buttons)
        return group

    def _actions(self, device):
        group = Adw.PreferencesGroup(title="Actions")
        for method, title, image in ACTIONS:
            if device.allows(method):
                row = Adw.ActionRow(title=title, activatable=True)
                row.add_prefix(icon(image))
                row.connect("activated", lambda _, action=method: self._activate(device, action))
                group.add(row)
        if not self.demo and device.allows("shareText"):
            row = Adw.ActionRow(title="Send Clipboard Text", activatable=True,
                                subtitle="Share the text currently copied on this computer.")
            row.add_prefix(icon("edit-copy"))
            row.connect("activated", lambda _: send_clipboard(
                self.client, self.get_display().get_clipboard(), device.id))
            group.add(row)
        if not device.capabilities:
            group.set_description("No supported actions. Check the plugins on the other device.")
        return group

    def _activate(self, device, action):
        if action == "shareUrl":
            Gtk.FileDialog(title=f"Send File to {device.name}").open(
                self, None, self._file_selected, (device.id, self.client.owner))
        elif action == "shareText":
            self._share_text(device)
        else:
            self.client.perform(device.id, action)

    def _file_selected(self, dialog, result, target):
        try:
            file = dialog.open_finish(result)
        except GLib.Error as error:
            if not error.matches(Gtk.DialogError.quark(), Gtk.DialogError.DISMISSED):
                self.notify_user("Couldn’t open the selected file.")
            return
        if not file.is_native():
            self.notify_user("Choose a local file.")
            return
        if self.closed:
            return
        file.query_info_async(
            "standard::type,access::can-read", Gio.FileQueryInfoFlags.NONE,
            GLib.PRIORITY_DEFAULT, None, self._file_checked, target,
        )

    def _file_checked(self, file, result, target):
        device_id, owner = target
        try:
            info = file.query_info_finish(result)
        except GLib.Error:
            self.notify_user("Couldn’t read the selected file.")
            return
        if self.closed:
            return
        if self.client.owner != owner:
            self.notify_user("The device service restarted. Choose the file again.")
            return
        if (info.get_file_type() != Gio.FileType.REGULAR
                or not info.get_attribute_boolean("access::can-read")):
            self.notify_user("Choose a readable, regular file.")
            return
        self.client.perform(device_id, "shareUrl", file.get_uri())

    def _share_text(self, device):
        dialog = Adw.AlertDialog(heading=f"Share Text with {device.name}")
        editor = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=10, bottom_margin=10,
                              left_margin=10, right_margin=10)
        scroll = Gtk.ScrolledWindow(child=editor, min_content_height=110, has_frame=True)
        dialog.set_extra_child(scroll)
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("send", "Send")
        dialog.set_response_appearance("send", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_response_enabled("send", False)
        buffer = editor.get_buffer()
        buffer.connect("changed", lambda buf: dialog.set_response_enabled(
            "send", bool(buf.props.text.strip())))

        def respond(_, response):
            if response == "send":
                self.client.perform(device.id, "shareText", buffer.props.text)

        dialog.connect("response", respond)
        dialog.present(self)
        editor.grab_focus()

    def _unpair(self, *_):
        device = self.client.devices.get(self.selected)
        if not device:
            return
        dialog = Adw.AlertDialog(heading=f"Unpair {device.name}?",
                                 body="You’ll need to pair again to reconnect.")
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("unpair", "Unpair")
        dialog.set_response_appearance("unpair", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")
        dialog.connect("response", lambda _, response: self.client.perform(device.id, "unpair")
                       if response == "unpair" else None)
        dialog.present(self)
