# Explicitly send clipboard text

## Goal and decision

Provide a user-initiated way to send clipboard text to one selected paired device. The bundled upstream Clipboard plugin is enabled by default and can send on connect; existing KDE device settings may also enable it. Disabling it over D-Bus after the service starts is too late to guarantee per-device consent, while changing its default does not override existing profiles. Keep that plugin out until a service-side consent gate is designed and tested. This feature uses the existing Share plugin and is not automatic sync.

## Approach and scope

A helper in `src/gnome_share/sync.py` asynchronously reads text from the foreground application's GDK clipboard only after an explicit request. It captures the selected device and service owner, revalidates the owner and device capability after the asynchronous read, then sends the exact text through existing `Client.perform(..., "shareText", text)`. Missing, empty or unreadable text and service/device changes produce a user-facing error; content is not logged or saved. The caller supplies the clipboard for testability. `tests/test_sync.py` covers exact send, failure and stale-request cases with temporary in-memory mocks. The window integration belongs to the coordinating agent. No plugin, dependencies, daemon configuration, profile or clipboard will be changed here.
