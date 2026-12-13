# Fedora daemon and plugin experiment

## Goal

Evaluate Path A, a GNOME frontend using the upstream KDE Connect service with a single visible launcher on a fresh Fedora install. This first experiment preceded the [local RPM and clean-install lab](2026-12-13_backend-rpm.md).

## Approach

Compare Fedora RPM requirements and file ownership with a rootless Fedora 45 container. Use a private graphical display, session bus, configuration and network. Check the full install before removing the main package inside the container only. Verify service activation, plugin availability, GNOME Share startup and persistence across session restarts. Use a separate test peer if feasible. Record gaps that need a VM, particularly graphical login and autostart.

## Affected files

This report and temporary test files only. Leave host packages, device identities, build files and application code unchanged.

## Verdict

Proceed with Path A for device testing. GNOME Share can activate the packaged daemon, pair in either direction and transfer data with KDE's main application package absent. This supports a Fedora packaging proposal. A clean installation with a valid dependency graph and a full GNOME login remain release gates. The [packaging review](2026-12-12_packaging-review.md) covers the broader strategy. Upstream build changes remain deferred.

## Fedora evidence

Tested Fedora 45 x86_64, kde-connect, kde-connect-libs and kdeconnectd 26.12.0-1.fc45. The [Fedora f45 spec](https://src.fedoraproject.org/rpms/kde-connect/raw/f45/f/kde-connect.spec) explicitly requires the main package in the libraries subpackage. The comment immediately above the requirement already raises dropping it because it pulls the main package into daemon installations. The daemon requires the libraries, which own the core shared object and plugins.

The main package owns notification definitions, translations, icons, plugin settings, the CLI and helper applications. Of the three KDE Connect RPMs, only the main package explicitly requires `qca-qt6-ossl`. The [core build](https://github.com/KDE/kdeconnect-kde/blob/54cc2d2074bc9b27338ba79e17e9c7d0e666753c/core/CMakeLists.txt#L57) links `OpenSSL::Crypto` directly. Source inspection found no direct QCA use in core or the daemon. The QCA requirement may be historical. The reduced container still had the provider through its installed stack, including `kf6-kwallet`, so this run cannot establish whether it is necessary. Verify in step 2 before moving or dropping any crypto requirement.

## Method and observed results

Rootless Podman ran two Fedora 45 containers on an internal bridge, each with its own IP, Xvfb, dbus-run-session, HOME and KDE identity. No host display, bus, phone, emulator or pairing directories were shared. The peers compared verification codes via a private lab volume. A simultaneous start caused dropped discovery connections even with both full packages installed. The five-second stagger was a lab workaround for both conditions. The control showed the same symptom, so there is no evidence the split caused it. No startup delay is required by the product. Retest simultaneous starts separately.

The full-package control passed pairing, exact clipboard text and file bytes. The sender then ran an RPM erase with dependency checks disabled for kde-connect only, inside the disposable container. This deliberately left an unsatisfied RPM requirement. It retained already installed dependencies. Do not use this method on a user's desktop.

| Check after removing the main package | Observation |
| --- | --- |
| Launcher | Staged the existing desktop file and configured launcher against the source copy. GIO reported GNOME Share visible and the daemon hidden. Launching the entry acquired both bus names. |
| Pairing | New identities paired in both directions using the GTK window's client and matching verification codes. No KDE CLI was present on the reduced side. |
| Sharing | The full peer received the exact generated text on its private X clipboard and a byte-identical file with spaces in the name. |
| Desktop-to-desktop ring | The reduced sender triggered the full desktop peer to open a supplied test Ogg. There was no audio sink. This exercised desktop reception only. The desktop ringtone is irrelevant to ringing an Android phone. |
| Android ring and battery | Untested with the reduced install. Both are required for the first release. Earlier [Android checks](2026-12-12_android-testing.md) used the full desktop installation. |
| Persistence | After restarting both containers and starting fresh display and bus sessions, the paired devices reconnected and both transfers passed again. |
| Regression | All 16 existing tests passed on the reduced sender under Xvfb. |

### Pairing notifications

Incoming pairing succeeded in GNOME Share but KDE logged a missing pairingRequest event configuration. Restoring only /usr/share/knotifications6/kdeconnect.notifyrc from the full peer eliminated that warning. A simulated freedesktop notification service then received Open, Accept and Reject. This verifies notification submission, not GNOME Shell rendering or button activation. The [Open handler](https://github.com/KDE/kdeconnect-kde/blob/54cc2d2074bc9b27338ba79e17e9c7d0e666753c/core/openconfig.cpp) still expects kdeconnect-app.

A small upstream runtime patch is likely. In [desktop_daemon.cpp](https://github.com/KDE/kdeconnect-kde/blob/54cc2d2074bc9b27338ba79e17e9c7d0e666753c/daemon/desktop_daemon.cpp#L31-L53), omit the default Open action when its target is unavailable, or agree on a working fallback through `core/openconfig.cpp`. Preserve the direct Accept and Reject handlers and the normal full-suite behavior. Restoring notification metadata alone leaves Open pointing at a missing executable. No CMake change is indicated.

## Remaining validation plan

### 1. Prepare a candidate Fedora split

Review removing the exact-version dependency on `kde-connect` from `kde-connect-libs` while keeping the daemon and libraries version-matched. Fedora currently puts the combined `%find_lang %{name} --all-name --with-html` manifest and the `kdeconnect*` icon glob in the main package. Split ownership without overlapping manifests.

| Resource | Proposed owner and verification |
| --- | --- |
| `/usr/share/knotifications6/kdeconnect.notifyrc` | Assign to the daemon. This was the only asset restored in the notification experiment. |
| `/usr/share/locale/*/LC_MESSAGES/kdeconnect-kded.mo` | Assign the daemon's message catalog to the daemon for every available language. |
| `kdeconnect-core.mo` and `kdeconnect-plugins.mo` under the same locale paths | Assign to the libraries and plugins package. Plugins share the `kdeconnect-plugins` domain. Audit any additional domains used by retained helpers. |
| `/usr/share/icons/hicolor/scalable/apps/kdeconnect.svg` | Include the shared identity icon with the service or shared data. Audit notification and plugin icon references. Keep indicator-only icons with the indicator. The pairing request itself specifies `dialog-information`. |

Audit licenses, helper programs, optional SSHFS support and settings pages. Compare file lists, test upgrades in both directions and ensure the full suite can still be installed without file conflicts.

### 2. Validate a clean dependency-resolved install

Install the candidate RPMs and GNOME Share in fresh Fedora 45 containers using normal DNF checks. Record the transaction, run `dnf check`, confirm the GUI package and CLI are absent and inspect any transitive provider of `qca-qt6-ossl`. Avoid explicitly adding QCA to the test setup. If dependency resolution permits its absence, verify fresh identity creation, encrypted pairing, reconnect and transfers without it. If pulled transitively, record that independent necessity remains unproven.

Repeat the full and reduced two-peer checks. Verify one visible launcher, activation, pairing in both directions, exact receipt, restart persistence and a non-English locale with translated daemon and plugin messages and intact icons. Test upgrading to the full suite with existing trust records.

### 3. Test Fedora GNOME with an Android peer

Use a Fedora GNOME VM with the clean candidate install. Check login, reboot, Wayland clipboard, Shell launchers, file chooser, actual notification rendering and Open, Accept and Reject behavior. Verify logind and UPower integration. The Xvfb sessions did not cover these.

- Adapt [droid.py](../tools/droid.py) and [check_live.py](../tools/check_live.py) before running them against the VM. Discovery currently calls `kdeconnect-cli --refresh` on the local desktop. Use the VM daemon's D-Bus `forceOnNetworkChange` instead. Run GTK assertions on the VM session bus and route the test AVD's ADB connection and reverse forwarding to that VM. Confirm the VM identity and paired test device before any action. A host-only run would test the wrong daemon.
- Verify initial battery, a change to 42%, charging transitions, hidden offline readings, selection retention and restored actions without manual refresh. Check real network loss separately from restarting Android KDE Connect.
- Add a separate ring assertion. The current live check only inspects action availability. Trigger Find My Phone from the reduced sender to the paired Android device with notification permission enabled. Confirm Android's ring activity and active alarm playback, dismiss it and verify playback stops. Check audible output separately on an audio-capable device. Restore temporary test settings.
- Recheck generated text and file receipt on Android. Compare file bytes and account for the separate payload port. Follow the [emulator test notes](2026-12-12_android-testing.md).

## Lab inventory and cleanup

All five rootless containers were stopped after testing. No host RPMs were removed.

| Container | Purpose and retention |
| --- | --- |
| `gshare-lab-a` | Reduced sender with the restored notification definition and mock notification receiver. Keep for reproduction. |
| `gshare-lab-b` | Full-package peer with the test ringtone. Keep for reproduction. |
| `gshare-f45-test` | Fedora dependency staging and image preparation. |
| `gshare-f45-private` | First isolated baseline, missing Cairo introspection data. |
| `gshare-f45-gtk` | GTK baseline with both sessions sharing one IP during discovery troubleshooting. |

The last three are staging and diagnostic containers. Retain them only if their setup or diagnostic logs are useful. The two lab peers retain the temporary `/lab` harness. The `gshare-f45-results` volume holds logs under `stagger`, `reduced`, `restart1`, `incoming`, `notifyfix` and `notifymock`. Preserve the volume and private network `gshare-lab-private` for reruns. Use fresh stage names and identities for new pairing runs. Keep raw logs and pairing data private. No cleanup, distro submission or build edits were performed as part of this review.
