# Fedora 45 single-launcher RPM

## Goal

Build a local GNOME Share RPM with upstream device support, one GNOME launcher and silent KDE Connect events. Preserve the source checkout's existing Meson workflow.

## Approach

Use existing Fedora build tools. Download matching signed Fedora KDE Connect RPMs to a local cache and verify them before extraction. Package an explicit subset of daemon, core, plugins, D-Bus activation, catalogs and licenses alongside the Meson install. Disable popup actions in the packaged event definitions and exclude notification mirroring, autostart and unrelated plugins. Keep pairing controls in the window. Use automatic ELF requirements and explicit GTK runtime dependencies. Refuse concurrent installation with Fedora's competing service and plugins. Leave existing installations and user settings untouched.

Run the test suite, audit the artifact, install with normal DNF resolution on clean Fedora and check the launcher, D-Bus activation, incoming pairing, notification traffic, transfers and restart in an isolated lab. Document update responsibilities and remaining graphical and phone checks.

## Affected files

Makefile, packaging assets, validation scripts, README, project status and event logs. No new third-party software outside the existing Fedora, KDE Connect and GNOME stack.

## Diagnostics

The packaged system lacks kdeconnect-cli. Use the same daemon refresh call in tools/droid.py and make that CLI an optional cross-check in tools/check_devices.py. Add offline tests for both paths and include the test imports in the build archive. Keep ADB and diagnostic tools outside the installed application.
