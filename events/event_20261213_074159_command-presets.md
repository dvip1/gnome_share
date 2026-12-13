# Editable command suggestions and sharing design

2026-12-13T07:41:59.398984+00:00

Added eleven opt-in presets to Command Drafts to reduce typing for common desktop tasks. The editor checks for missing tools and filters suggestions already saved. No commands were executed. Kept the current Quick Share entry point and documented a proposed sidebar action with separate recipient selection.

All 46 tests passed in a graphical session. Built and audited RPM 0.1.0-3. Reviewed the HTML preview in headless Firefox. The new RPM was not installed and the sharing proposal was not tested on a physical phone.

## Changed files

- src/gnome_share/preferences.py
- tests/test_preferences.py
- packaging/gnome-share.spec
- README.md
- docs/2026-12-13_sharing-agents.md
- docs/2026-12-13_sharing.html
