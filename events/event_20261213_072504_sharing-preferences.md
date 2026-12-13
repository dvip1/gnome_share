# GNOME Share feature pass

2026-12-13T07:25:04.208138+00:00

Added opt-in incoming text compatibility, a Packet handoff and per-device command drafts. These address the Wayland paste failure and missing sharing and command setup options while keeping automatic clipboard sharing and remote execution disabled. The Fedora RPM now selects a daemon backend at activation. The lab can independently verify the stock command plugins.

All 45 tests, the signed-input and local package audits, both Podman scenarios, the disposable Qt configuration check and the Android-to-VM text check passed. Packet handoff used a mock. See the [results](../docs/2026-12-13_feature-loop.md).

## Changed files

- Makefile
- README.md
- curr.txt
- packaging/build.sh
- packaging/check-rpm.sh
- packaging/gnome-share.spec
- packaging/lab/Containerfile
- packaging/lab/peer.py
- packaging/lab/test.sh
- src/gnome_share/window.py
- src/gnome_share/window.ui
- docs/2026-12-13_clipboard-analysis.md
- docs/2026-12-13_commands-plan.md
- docs/2026-12-13_feature-loop.md
- docs/2026-12-13_packet-plan.md
- docs/2026-12-13_status.html
- packaging/lab/commands.py
- src/gnome_share/commands.py
- src/gnome_share/packet.py
- src/gnome_share/preferences.py
- tests/test_clipboard_backend.py
- tests/test_commands.py
- tests/test_packet.py
- tests/test_preferences.py
- tools/check_command_config.sh
- tools/clipboard-backend
