# Android live checks

2026-12-12T18:15:28Z

Added a dedicated headless Android test workflow to exercise the GTK window without manipulating the paired Galaxy. The helper targets GnomeShareTest and relays desktop discovery over ADB. Repeated runs exposed a notification prompt, resolved by keeping Android notifications disabled and waiting for the listener.

All 16 tests and two consecutive live runs passed. The emulator's battery returned to 100%. Actual Wi-Fi loss and successful delivery of shared content remain unverified.

Files changed

- docs/2026-12-12_android-testing.md
- tools/droid.py
- tools/check_live.py
- tests/test_droid.py
- curr.txt
- events/event_20261212_181528_android-live-checks.md
