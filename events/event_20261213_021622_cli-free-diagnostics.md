# cli free diagnostics

2026-12-13 02:16:22 UTC

Changed discovery to call the daemon over D-Bus and made the CLI comparison optional so diagnostics work with just the packaged service. Added regression coverage for discovery and mismatched devices. The RPM build passed.

Files

- docs/2026-12-13_backend-rpm.md
- packaging/build.sh
- tests/test_diagnostics.py
- tests/test_droid.py
- tools/check_devices.py
- tools/droid.py
