# Fedora daemon and plugin experiment

## Goal

Evaluate Path A, a GNOME frontend using the upstream KDE Connect service with a single visible launcher on a fresh Fedora install. Keep build edits deferred.

## Approach

Compare Fedora RPM requirements and file ownership with a rootless Fedora 45 container. Use a private graphical display, session bus, configuration and network. Check the full install before removing the main package inside the container only. Verify service activation, plugin availability, GNOME Share startup and persistence across session restarts. Use a separate test peer if feasible. Record gaps that need a VM, particularly graphical login and autostart.

## Affected files

This report and temporary test files only. Leave host packages, device identities, build files and application code unchanged.

## Verdict

Proceed with Path A for device testing. GNOME Share can activate the packaged daemon, pair in either direction and transfer data with KDE's main application package absent. This supports a Fedora packaging proposal. A clean installation with a valid dependency graph and a full GNOME login remain release gates. Keep the [upstream build review](2026-12-12_packaging-review.md) deferred.

## Fedora evidence

Tested Fedora 45 x86_64, kde-connect, kde-connect-libs and kdeconnectd 26.12.0-1.fc45. The [Fedora f45 spec](https://src.fedoraproject.org/rpms/kde-connect/raw/f45/f/kde-connect.spec) explicitly requires the main package in the libraries subpackage. The comment immediately above the requirement already raises dropping it because it pulls the main package into daemon installations. The daemon requires the libraries, which own the core shared object and plugins.

The main package also owns notification definitions, translations, icons, plugin settings, the CLI and helper applications. It requires qca-qt6-ossl and fuse-sshfs. In the reduced container the installed recursive provider list for kdeconnectd included qca-qt6-ossl via the installed stack, including kf6-kwallet. Check the actual minimal dependency resolution before relying on it. Review optional SSHFS dependencies separately.

## Method and observed results

Rootless Podman ran two Fedora 45 containers on an internal bridge, each with its own IP, Xvfb, dbus-run-session, HOME and KDE identity. No host display, bus, phone, emulator or pairing directories were shared. The peers compared verification codes via a private lab volume. A simultaneous start caused dropped discovery connections even with both full packages installed. Starting the second peer five seconds later worked. Use the same timing for both conditions.

The full-package control passed pairing, exact clipboard text and file bytes. The sender then ran an RPM erase with dependency checks disabled for kde-connect only, inside the disposable container. This deliberately left an unsatisfied RPM requirement. It retained already installed dependencies. Do not use this method on a user's desktop.

| Check after removing the main package | Observation |
| --- | --- |
| Launcher | Staged the existing desktop file and configured launcher against the source copy. GIO reported GNOME Share visible and the daemon hidden. Launching the entry acquired both bus names. |
| Pairing | New identities paired in both directions using the GTK window's client and matching verification codes. No KDE CLI was present on the reduced side. |
| Sharing | The full peer received the exact generated text on its private X clipboard and a byte-identical file with spaces in the name. |
| Ring | The receiver lacked its default ringtone. With a test Ogg supplied on the receiver, Qt opened that file and identified its Vorbis stream after the request. No audio sink was available to verify audible playback. |
| Persistence | After restarting both containers and starting fresh display and bus sessions, the paired devices reconnected and both transfers passed again. |
| Regression | All 16 existing tests passed on the reduced sender under Xvfb. |

### Pairing notifications

Incoming pairing succeeded in GNOME Share but KDE logged a missing pairingRequest event configuration. Restoring only /usr/share/knotifications6/kdeconnect.notifyrc from the full peer eliminated that warning. A simulated freedesktop notification service then received Open, Accept and Reject. This verifies notification submission, not GNOME Shell rendering or button activation. The [Open handler](https://github.com/KDE/kdeconnect-kde/blob/54cc2d2074bc9b27338ba79e17e9c7d0e666753c/core/openconfig.cpp) still expects kdeconnect-app.

## Recommended next experiment

1. In a separate packaging review, test dropping the main-package requirement from the libraries and assigning kdeconnect.notifyrc to the daemon. Audit common assets, licenses, translations and plugin helpers. Preserve full-suite installs and upgrades. Check whether Open can be omitted or redirected when the app is missing.
2. Install the candidate packages into a clean Fedora environment with normal dependency checking. Verify the actual dependency closure, including the crypto provider, and run the two-peer checks again. No CMake changes are indicated by this experiment.
3. Use a Fedora GNOME VM for the final login, reboot, Wayland clipboard, notification actions, file chooser, Shell launcher and upgrade tests. A virtual display can run in a VM with no viewer attached. The container test did not exercise systemd login, logind, UPower or an Android peer.

The stopped gshare-lab-a and gshare-lab-b containers retain the temporary /lab harness. The gshare-f45-results volume holds the staged logs under stagger, reduced, restart1, incoming, notifyfix and notifymock. The sender now contains the restored notification definition. Use fresh stage names and fresh identities for new pairing runs. Do not publish raw logs or pairing data. Host RPMs remained installed. No distro submission or app build edits were made.
