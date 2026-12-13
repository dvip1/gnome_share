# GNOME Share

A GTK4 and Libadwaita app for pairing devices, checking phone battery,
ringing a phone and sharing text or files through KDE Connect.
Application ID `io.github.dvip1.GnomeShare`. Licensed under GPL-3.0-or-later.

## Build one RPM for Fedora 45 x86_64

Use Fedora's system Python with python3-gobject, gtk4 and libadwaita.
Building also needs Make, Meson, Ninja, rpm-build, DNF with download support,
tar, gzip, coreutils, sed, awk, diffutils and cpio. Run as a regular user.

```sh
make build
```

The result is `dist/gnome-share-0.1.0-1.fc45.x86_64.rpm`. The first build
downloads three signed Fedora RPMs into `build/rpm-input/`. Each build
checks their signatures and pinned hashes, runs Meson tests and audits
the output. The local output RPM is unsigned.

On a **fresh Fedora 45 GNOME desktop** without KDE Connect installed, use

```sh
sudo dnf install ./dist/gnome-share-0.1.0-1.fc45.x86_64.rpm
```

Open GNOME Share and run KDE Connect on your phone on the same network.
Keep the window open to review pairing requests. Compare the key on both
screens before accepting. Ringing may require Android notification permission.

The RPM supplies the upstream daemon, core and battery, Find My Phone and
sharing plugins. D-Bus starts the service on demand. Only GNOME Share has
a launcher. The package disables KDE Connect notification actions by default,
omits notification mirroring and installs no login autostart. The daemon
can stay running after the window closes. Qt and KDE Frameworks are still
runtime dependencies.

**Already have Fedora KDE Connect installed?** The single-app RPM conflicts
with its packages because they own the same files and D-Bus service. It
doesn't uninstall them or change your desktop settings. Use the checkout
below with the existing service to keep that setup. Existing per-user
KDE notification settings may override packaged defaults.

This is a local build. The bundled backend needs a new GNOME Share RPM
when Fedora updates KDE Connect. See the [packaging notes](docs/2026-12-13_backend-rpm.md)
for validation and maintenance.

## Try the checkout on Fedora GNOME

Run from the repository root in a graphical session with Python 3.10+,
PyGObject, GTK 4.10+ and Libadwaita 1.5+. On Fedora use the system Python
with the `python3-gobject`, `gtk4` and `libadwaita` packages.

Preview the interface without a phone or KDE Connect. Demo devices are
simulated in memory. Pairing changes reset on exit and no data is sent.

```sh
PYTHONPATH=src python3 -m gnome_share --demo
```

For real devices, run in the same session as a compatible KDE Connect
service. The single-app RPM above includes one.

```sh
PYTHONPATH=src python3 -m gnome_share
```

The app uses the session bus to list devices, pair, unpair, show battery
status, request a ring and share a file or text. A transfer request does
not confirm receipt.

Use Ctrl+R or F5 to refresh the device list. Use the device menu to unpair.
Ctrl+Q closes the frontend. The daemon manages background operations.

## Tests

`make test` runs the Python suite. GTK window tests need a display.
`make integration` builds the RPM and uses rootless Podman to install it
on Fedora 45, then pairs two isolated graphical sessions and checks transfers,
notification traffic and session restart. It needs network access for Fedora
packages. Test devices and clipboards are private to the containers.

## Install just the frontend with Meson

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
