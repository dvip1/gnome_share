# Send clipboard text on explicit request to a paired device
Sun Dec 13 08:04:19 UTC 2026

Use the existing share plugin with asynchronous device checks. This keeps background clipboard monitoring disabled. Tests use mock clipboards.

- docs/2026-12-13_clipboard-send-plan.md
- src/gnome_share/sync.py
- tests/test_sync.py
- src/gnome_share/window.py
