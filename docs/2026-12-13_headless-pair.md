# Headless Fedora and Android validation

## Goal

Exercise the installed RPM with the dedicated GnomeShareTest Android guest. Avoid the host daemon, host trust records and personal devices.

## Approach

Run a disposable Android session and the existing private Fedora VM. Forward the VM discovery announcement through ADB after checking the VM identity. Tunnel control and payload connections over loopback SSH. Check both verification keys. Exercise pairing, live GTK battery and connection changes, share, ring and cleanup. Record evidence and limitations.

## Affected files

This report, temporary checks in ignored build/vm, test notes and an event record. No new runtime dependencies.

## Actual setup

The SSH port forward failed. The working setup used the QEMU monitor on the existing private socket to map host loopback TCP 23716 and 23739 to guest 1716 and 1739. SSH served only to run checks in the guest. The GnomeShareTest AVD on emulator-5580 ran with -read-only -no-snapshot -no-window -no-audio. ADB reverse mapped Android 1720 and 1739 to 23716 and 23739. Capture the guest's broadcast inside its session using the identity check from tools/droid.py, set tcpPort to 1720 and inject the announcement into the emulator's local UDP 1716 listener. Repeat discovery after app restart or guest reboot. Never use the host daemon's announcement.

For the Android-to-VM payload, first release the Android reverse mapping on 1739. It occupies the port the Android sender needs. Forward host 1739 to emulator 1739 only during that test. Confirm the actual payload port on future runs. These mappings are lab-specific.

## Results

Tested the Fedora 45 RPM 0.1.0-1.fc45 under GNOME Wayland and Android 14. Checked the known emulator ID in the guest and the guest name on Android. Compared the incoming eight-character key with the Android UI and checked both again before accepting. Used the installed Python client and GTK window for assertions and action requests, without the desktop KDE CLI.

| Check | Observation |
| --- | --- |
| Pairing | Android requested pairing. The guest accepted matching keys. Trust persisted through a full guest reboot and relayed rediscovery. |
| Live GTK | Displayed 42% unplugged then charging. Stopping the Android app hid readings and actions. Relaunch restored them with selection retained. The first restoration assertion expected unplugged at 100%. A rerun with the original charging state passed all steps. |
| Text to Android | The generated text matched the Android clipboard overlay exactly. |
| File in both directions | A 28-byte text file with spaces in its name matched after adb pull and matched again after Android sent it back to the guest Downloads folder. A first shell read was inconclusive and the initial return attempt timed out with the reverse mapping still active. |
| Ring | Android opened FindMyPhoneActivity with an active alarm. FOUND IT stopped playback. Android notification permission was enabled in the disposable session. Audible sound was not tested. |
| Native chooser | The file dialog rendered. Escape returned with zero dispatches. With the Android app stopped during selection, choosing a generated file returned “This action is no longer available.” The first long-path keyboard attempt timed out. A short-path retry confirmed the guard. |
| Unpair and cancel | Removed only this run's VM pairing. The VM cancelled an outgoing request and declined an incoming one. Android confirmed both cancellations. |

### Open issue

Android-to-GNOME plain text failed the end-to-end check. The first attempt hit a locked desktop. After a reboot the session was unlocked, the comparison window had focus and GTK reported no compatible clipboard format. The daemon logged that WaylandClipboard initialization failed and it fell back to QtClipboard. This points to a clipboard integration issue. Packet receipt was not independently instrumented. Investigate an explicit GNOME-side receive action before claiming bidirectional text support.

The tests cover application loss over forwarded connections. Physical Wi-Fi loss, normal LAN discovery, large transfers, hardware audio and a complete manual send through the chooser remain unverified. The emulator battery was restored to 100% on AC. Temporary forwards were removed or closed on shutdown. Both guests stopped. The VM retains the generated download. The Android session discarded its changes. The clean VM snapshot remains available.
