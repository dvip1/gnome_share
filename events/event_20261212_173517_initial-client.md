# Initial GNOME Share client

UTC 2026-12-12T17:35:17Z

Implemented a foreground Libadwaita client using the KDE Connect session bus
for pairing, status, ringing and file/text requests. Added an offline demo
so development can proceed without access to a phone. Used immutable device
snapshots and a grouped list to keep state handling small.

Changed files

- .gitignore, README.md, LICENSE, meson.build
- docs/2026-12-12_initial-client.md
- data/gnome-share.in, data/io.github.dvip1.GnomeShare.desktop, data/io.github.dvip1.GnomeShare.svg
- src/gnome_share/{__init__.py,__main__.py,client.py,demo.py,model.py,window.py,window.ui}
- tests/test_client.py, tests/test_window.py

Meson build, staged install, desktop entry and 12 offline checks passed.
The graphical smoke test skipped without display access. Live D-Bus
and phone behavior remain unverified. Ruff and pytest were unavailable.
