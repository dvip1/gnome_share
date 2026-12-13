# Repeatable Android checks

## Goal

Verify live battery, charging and reachability changes in GNOME Share without using the paired Galaxy.

## Approach

Use a dedicated headless x86_64 Android Virtual Device with KVM and KDE Connect. Confirm SDK installation approval and license acceptance before provisioning. Use an explicit emulator serial for every ADB operation. Keep the existing phone, pairing keys and host networking unchanged.

First confirm discovery and pairing with the desktop. Try the emulator's host alias 10.0.2.2 for manual discovery and verify the return connection independently. A successful ADB connection alone does not establish KDE Connect reachability.

Use Python's standard library and ADB for compact JSON results. Observe the app's selected device before and after changing the virtual battery and disconnecting and reconnecting the emulator. Verify charging, hidden offline readings, restored actions and retained selection without refreshing. Restore battery simulation in cleanup. Use bounded, app-specific logs or filtered UI nodes only for diagnostics.

## Affected files

- tools/droid.py for emulator checks
- tools/check_live.py for GTK assertions and emulator cleanup
- tests/test_droid.py for offline checks of targeting and output
- events/ for implementation records

Keep Android tools optional and outside the desktop app's runtime dependencies.

## Running the installed setup

The local test environment uses Android 14, emulator 37.3.10 and KDE Connect 1.37.6 from F-Droid. It needs the host graphical session, KVM, Fedora ADB and KDE Connect. Run from the repository root.

```sh
python3 tools/droid.py state
python3 tools/check_live.py
```

The test expects a unique paired device named Emulator. It changes the virtual battery, stops and relaunches KDE Connect on Android, and resets the battery. The GTK window stays open throughout. The offline check simulates app loss, not Wi-Fi loss. Notifications are disabled for the Android app to avoid repeated onboarding prompts.

If the emulator is stopped, start it in a separate terminal.

```sh
base="$HOME/.local/share/gnome-share-android"
export ANDROID_HOME="$base/sdk" ANDROID_AVD_HOME="$base/avd"
"$ANDROID_HOME/emulator/emulator" -avd GnomeShareTest -port 5580 -no-window -no-audio -no-boot-anim -gpu software -cores 2 -memory 2048 -no-metrics
```

After boot, launch KDE Connect and restore discovery.

```sh
adb -s emulator-5580 shell am start -W -n org.kde.kdeconnect_tp/org.kde.kdeconnect.ui.MainActivity
python3 tools/droid.py discover
python3 tools/check_devices.py
```

The 10.0.2.2 entry alone did not work. The helper listens for the local daemon's IPv4 broadcast, checks its device ID, and passes the announcement to Android with the TCP port mapped through ADB reverse on 1717. This requires an active network supporting the desktop broadcast. Discovery alone does not prove connection. Verify with check_devices.py.

Use tools/droid.py with ui, tap 'Exact label', logs or reset for diagnostics. Reset only restores the battery. Stop the emulator with `adb -s emulator-5580 emu kill`. Pairing remains stored on disk.

## Action results · 12–13 December 2026

The user approved these actions for GnomeShareTest only. A temporary test harness called the GNOME Share Client.perform method with the paired emulator ID. The GTK buttons and native file chooser were not driven end to end. Confirm the AVD name, paired ID and reachability before any further sends. Leave the Galaxy pairing untouched.

| Test | Android evidence | Conditions |
| --- | --- | --- |
| shareText | Exact generated string appeared in Android's automatic clipboard overlay. | Match the generated string in an immediate all-windows UI dump. No clipboard paste needed. |
| shareUrl | Downloaded file with spaces in its name matched the original byte for byte. | The first attempt failed with ECONNREFUSED on TCP 1739. Temporarily forwarding that payload port via ADB reverse allowed delivery. Check the actual port on each run. Use adb shell with a quoted path or adb pull for comparison. |
| ring | FindMyPhoneActivity appeared and Android reported active alarm playback. FOUND IT stopped playback. | The headless emulator runs without audio output. The Android plugin ignored the first request while notification permission was disabled. Temporarily allowing POST_NOTIFICATIONS and restarting KDE Connect enabled it. |

The desktop advertised all three methods even when Android ignored the ring request. Preserve the distinction between a request and confirmed receipt. Avoid automatic retries. Consider explaining the Android notification requirement in troubleshooting.

The temporary TCP 1739 mapping was removed and notifications were restored to disabled. Only the normal ADB reverse mapping on 1717 remained. CLI, D-Bus and app agreed on two paired online devices out of three known. The 16 tests and live battery/reconnect check passed again. Simulated chooser dismissal and an offline target at file validation both produced no send. A real disconnect during the native chooser remains untested.

The [local RPM](2026-12-13_backend-rpm.md) omits the KDE CLI. Discovery now uses the daemon’s forceOnNetworkChange method and check_devices.py skips the CLI comparison when unavailable. The Android results above used the full Fedora installation.
