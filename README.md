# GNOME Share

Pair an Android phone with GNOME, check its battery, ring it, and share
text and files through KDE Connect. Licensed under GPL-3.0-or-later.

![GNOME Share showing a connected Galaxy A34 5G, its battery level, and actions to send files, share text, and ring the phone](docs/gnome-share.png)

## Run from the checkout

On Fedora GNOME, use system Python with `python3-gobject`, `gtk4` and
`libadwaita`. Run from the repository root in a graphical session.

```sh
PYTHONPATH=src python3 -m gnome_share --demo  # Simulated devices
PYTHONPATH=src python3 -m gnome_share         # Requires a KDE Connect service
```

## Build and install on Fedora 45 x86_64

**The local RPM conflicts with Fedora KDE Connect.** If you already have
KDE Connect installed, use the checkout with your existing service.

On a fresh GNOME desktop, install Make, Meson, Ninja, rpm-build, DNF with
download support, tar, gzip, coreutils, sed, awk, diffutils and cpio.
Build as a regular user, then install the unsigned RPM.

```sh
make build
sudo dnf install ./dist/gnome-share-0.1.0-3.fc45.x86_64.rpm
```

Open GNOME Share and KDE Connect on your phone on the same network.
Keep GNOME Share open for pairing requests. Compare the keys on both
screens before accepting. Press Ctrl+R or F5 to refresh the device list.

## New in the local 0.1.0-3 build

- **Receive Shared Text…** in the main menu lets the packaged device service
  use XWayland. Save, sign out and back in, then share text from Android
  through KDE Connect and paste it in GNOME. This worked in the Android lab.
  X11 apps have less isolation. To revert, turn it off and sign in again.
  Automatic clipboard sync remains disabled.
- **Quick Share…** opens [Packet](https://flathub.org/en/apps/io.github.nozwock.Packet).
  Select files in Downloads, then choose the recipient in Packet. For other
  folders use **Open Packet** and its own chooser. The handoff passed with a
  mock service. Physical Android transfers still need verification.
- **Command Drafts…** in a paired device’s menu lets you prepare names and
  shell commands offline. Choose a preset for screen lock, suspend, audio,
  media playback or brightness, then review it before saving. Drafts stay in
  your local GNOME Share configuration directory after unpairing. They cannot run on a phone’s request. Delete
  unwanted drafts before unpairing and keep secrets out of commands.

Demo mode disables these actions. See the [sharing guide](docs/2026-12-13_sharing.html)
and [previous test report](docs/2026-12-13_feature-loop.md).

## Done

- Bundled the on-demand KDE Connect service and three plugins in one RPM.
  GNOME Share is the only launcher. Pairing requests appear in the window
  and KDE Connect popups are off by default.
- Passed 46 tests and the RPM audit. Verified installation and reboot in a
  [GNOME Wayland VM](docs/2026-12-13_gnome-vm.md).
- Verified pairing across reboots, cancellation, rejection, unpairing,
  battery updates, reconnection, desktop-to-phone text, files both ways
  and a virtual ring in the [Android lab](docs/2026-12-13_headless-pair.md).

## Still to do

- Test native Wayland clipboard publication and design per-device opt-in
  before enabling clipboard sync or command execution.
- Complete a send through the native file chooser. Test large files,
  service restarts mid-transfer, physical Wi-Fi loss and audible ringing.
- Check narrow windows, keyboard focus and Ctrl+Q.
- Test migration and rollback in a VM, preserving pairings and preferences.
- Before distribution, arrange backend updates, corresponding source and
  signing. Pursue a [Fedora daemon package](docs/2026-12-13_backend-rpm.md).

Run `make test` for the Python suite or `make integration` for the rootless
Podman lab. See the [handoff](docs/2026-12-13_handoff.md) for test details.
