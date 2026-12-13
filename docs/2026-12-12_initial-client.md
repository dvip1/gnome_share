# Initial GTK client

Build GNOME Share (io.github.dvip1.GnomeShare, GPL-3.0-or-later) as a native
Fedora GNOME application. Follow [the architecture](architecture.md).

Use one adaptive Libadwaita window with separate device lists and details.
Implement a small asynchronous GIO client, independent device state and
an explicitly selected demo mode. Include pairing, battery, ring and sharing.
Use the installed daemon when available. Stop live checks early if the session
bus or devices are inaccessible. Verify offline behavior and staged installation.

Affected files include src/gnome_share, data, tests, Meson configuration,
README, license, launcher and the event log. No new runtime dependency
beyond the approved stack.
