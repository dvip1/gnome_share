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

## Local build and maintenance

`make build` targets Fedora 45 x86_64. It verifies input RPM signatures with the host RPM keyring and checks the exact byte hashes in [fedora45.sha256](../packaging/fedora45.sha256). The main package is a build input for catalogs, license notices and notification metadata only. The [spec](../packaging/gnome-share.spec) extracts the packaged binaries and three plugin files from the matched daemon and libraries RPMs. The result owns the upstream service name, paths and plugin directory. Explicit conflicts protect existing Fedora installations. No application replacement or host package removal is scripted.

The locally built RPM has no signing key. Its digest and contents are audited by [check-rpm.sh](../packaging/check-rpm.sh). It is intended for local evaluation. Before publishing binaries, prepare the matching corresponding source including the Fedora source RPM, patches, GNOME Share source and packaging scripts, review license obligations and establish signing and update procedures.

The backend is pinned to Fedora's kde-connect-26.12.0-1.fc45.src.rpm build. Normal Fedora library updates still apply. Backend fixes require rebuilding this package. A retired mirror version can also require refreshing the pin. Obtain the matching three signed Fedora builds, verify signatures, review changed files and dependencies, update the spec's backend and release, regenerate the hash manifest and rerun the lab. Never bypass a mismatching signature or hash. A Fedora-maintained split would allow dropping this bundling responsibility.

## Repeating the lab

Use `make integration` with rootless Podman. The [Containerfile](../packaging/lab/Containerfile) installs the app before test tools. The [runner](../packaging/lab/test.sh) uses two temporary containers on an internal network, each with private Xvfb, session bus, HOME and clipboard. Only these test peers share the temporary synchronization volume. The runner discards temporary peers, network and volume at exit. The local image stays available for `bash packaging/lab/test.sh localhost/gnome-share-test:45`. Rebuild it when the RPM changes.

Both peers launch the installed desktop entry. The test uses the installed window and client to compare keys and exercise pairing, text and file transfer. A fake notification server on each bus counts Notify requests. The second pass starts fresh graphical sessions using the same HOME directories. The five-second launch stagger is specific to bridge discovery in the lab.

## Results on 13 December 2026

A clean Fedora 45 x86_64 rootless container installed the first RPM with normal DNF dependency resolution before adding Xvfb and dbus-daemon. The transaction downloaded about 338 MiB on the minimal base. The final RPM with in-window prompts was reinstalled there with repositories disabled. Both DNF dependency checks passed and rpm verification found no mismatches. Only GNOME Share appeared in the desktop file check. No Fedora kde-connect, kde-connect-libs or kdeconnectd package was installed. The binary /usr/bin/kdeconnectd belongs to GNOME Share. QCA's OpenSSL provider arrived transitively, so this does not establish whether it is required.

The two-peer runner used a local image of the validated installation. Both desktop launches acquired the GNOME Share app name and activated the daemon. Incoming in-window review, matching verification keys, pairing, exact clipboard text, exact file bytes with spaces in the name and trust after a session restart passed. Neither notification server received Notify during either round. The first run passed its assertions but cleanup tried to remove an already discarded anonymous volume. The runner now uses a unique named volume. The rerun passed including cleanup. The separate Containerfile automates the equivalent provisioning steps for future runs. The stopped staging container gshare-rpm45 and local image localhost/gnome-share-test:45 remain available.

These results cover Xvfb and clean profiles. The lab has no functioning desktop file portal, audio server or real GNOME login. Check GNOME Shell, Wayland clipboard, real file chooser, boot, migration from prior settings and longer transfers on a workstation or VM. The reduced-to-reduced test has no phone battery or receiving alarm. Repeat Android battery, ring and transfer checks against this RPM before release. Earlier Android tests used the full desktop installation.
