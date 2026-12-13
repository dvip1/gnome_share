# SPDX-License-Identifier: GPL-3.0-or-later
"""Explicit foreground clipboard-to-device text sharing."""
from gi.repository import GLib


def send_clipboard(client, clipboard, device_id):
    """Read clipboard once and share text with the original device if still available.

    Call in response to a user action while the application is in the foreground.
    The clipboard read and resulting device action are asynchronous.
    """
    device = client.devices.get(device_id)
    owner = client.owner
    if not owner or not device or not device.allows("shareText"):
        client.notify("This device can’t receive shared text right now.")
        return
    if clipboard is None:
        client.notify("The clipboard is unavailable.")
        return

    def received(source, result):
        try:
            text = source.read_text_finish(result)
        except GLib.Error:
            client.notify("Couldn’t read text from the clipboard.")
            return
        if client.owner != owner:
            client.notify("The device service changed. Try sending again.")
            return
        device = client.devices.get(device_id)
        if not device or not device.allows("shareText"):
            client.notify("This device can’t receive shared text right now.")
            return
        if not text:
            client.notify("The clipboard doesn’t contain text to send.")
            return
        client.perform(device_id, "shareText", text)

    clipboard.read_text_async(None, received)
