# GNOME Share

A GTK4 and Libadwaita frontend for the installed KDE Connect daemon.
Application ID `io.github.dvip1.GnomeShare`. Licensed under GPL-3.0-or-later.

## Try it on Fedora GNOME

Run from the repository root in a graphical session with Python 3.10+,
PyGObject, GTK 4.10+ and Libadwaita 1.5+. On Fedora use the system Python
with the `python3-gobject`, `gtk4` and `libadwaita` packages.

Preview the interface without a phone or KDE Connect. Demo devices are
simulated in memory. Pairing changes reset on exit and no data is sent.

```sh
PYTHONPATH=src python3 -m gnome_share --demo
```

For real devices, install your distribution's KDE Connect desktop service.
Run in the same desktop session as that service.

```sh
PYTHONPATH=src python3 -m gnome_share
```

The app uses the session bus to list devices, pair, unpair, show battery
status, request a ring and share a file or text. A transfer request does
not confirm receipt. Real-device behavior still needs verification.

Use Ctrl+R or F5 to refresh the device list. Use the device menu to unpair.
Ctrl+Q closes the frontend. The daemon manages background operations.

## Build, test and install

Meson and Ninja are needed for installation. A checkout works directly
without installation. Configure a fresh local build for a per-user install.

```sh
meson setup build-local --prefix="$HOME/.local"
meson compile -C build-local
meson test -C build-local --print-errorlogs
meson install -C build-local
```

The installed executable is `~/.local/bin/gnome-share`. For verbose tests
without Meson use `PYTHONPATH=src python3 -m unittest discover -s tests -v`.
Tests use simulated replies. The window test runs only with a display.

## Code map

- `src/gnome_share/__main__.py` starts the application and selects the client.
- `window.ui` defines the responsive window. `window.py` builds device rows,
  dialogs and actions from the current snapshot.
- `client.py` watches the service owner and handles async D-Bus calls.
- `model.py` defines immutable device state and action availability.
- `demo.py` supplies offline examples. It never contacts KDE Connect.
- `data/` contains the desktop launcher, icon and installation script template.

See the [architecture proposal](docs/architecture.md) for design rationale.
This first version uses immutable snapshots keyed by device ID and a small
Gtk.ListBox instead of a GObject list model. It calls Gio.DBusConnection
directly and batches refreshes triggered by service signals.
