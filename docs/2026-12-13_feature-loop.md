# First implementation pass

Build and test three user-visible additions against the plans for [clipboard](2026-12-13_clipboard-analysis.md), [Packet](2026-12-13_packet-plan.md) and [commands](2026-12-13_commands-plan.md).

- Add an optional per-user compatibility preference for incoming shared text. Package a daemon-only activation wrapper and verify its effect in the disposable GNOME guest. Automatic clipboard mirroring stays off until we have per-peer consent.
- Add a Quick Share dialog that delegates recipient choice to Packet. Handle absent installs, unsupported files and failed activation without a transfer claim.
- Allow local command list preparation per paired device, including offline editing. Test separately with disposable settings. Avoid activating pre-existing receiver configurations or executing drafts.

Affected files include the GTK window and template, new Python adapters, tests, tools, packaging scripts and documentation. Keep the installed host service unchanged. Run unit tests, review the changes, build the RPM and verify its contents.

## Results for 0.1.0-2

The unsigned Fedora 45 x86_64 RPM is in `dist/`. The host installation was left intact. All 45 tests passed with a graphical session. The build audited the plugin allowlist, launcher, notification policy and service entry. The disposable GNOME VM upgraded from release 1 using DNF and passed RPM verification.

### Incoming text

The main menu’s **Receive Shared Text** setting stores a per-user preference. On the next D-Bus activation, the packaged launcher tries Qt xcb first when both displays are available and falls back to Wayland. This choice affects the daemon, including its interaction with other X11 clients. No application-wide or desktop-wide Qt environment is changed.

After a guest reboot the daemon loaded libqxcb. In a new key-verified Android 14 pairing, the emulator sent a generated text marker through KDE Connect’s Share action. An active native GTK Wayland window read the exact marker. Removing the preference and reactivating loaded libqwayland. A separate trial with an invalid X display and the same Qt fallback order still exported the daemon D-Bus tree. The temporary pairing was removed, the emulator stopped and the guest snapshot discarded.

The separate clipboard plugin is still omitted. Before adding it, address its automatic sharing and password defaults and test consent for each device, including older profiles. Android also restricts background clipboard access.

### Commands

Use **Command Drafts** from a paired device’s menu. Names and shell text are stored in private per-device JSON files in the GNOME Share configuration directory. Drafts persist after unpairing. No secrets should be stored in them. Edits preserve IDs and stale writes are rejected. Tests exercised saving and removing a draft for an offline device.

The optional developer check `bash tools/check_command_config.sh` verified the Qt byte array and KConfig flag format in a temporary profile. The current RPM omits the receiver. The next milestone is a separate per-device grant that cannot activate legacy lists, with revocation tests against a real peer and cached shortcuts.

### Quick Share

A mock D-Bus application cold-started and received the selected path with spaces and accented characters. In a guest without Packet the first build raised a PyGObject constructor error. The corrected build displayed **Get Packet**. The installed host Flatpak metadata identifies Packet 0.7.3. No personal phone or real Packet transfer was used. Test the recipient picker and both directions on physical devices before claiming compatibility.

## Two-peer regression checks

Run `make integration` for the normal package. Both peers passed launcher, pairing, text and file checks with zero notification calls, including after restarting the sessions. The container build selects the current release so the older local RPM can stay in `dist/`.

For a separate command experiment after that build, run the following from the project root.

```sh
bash packaging/lab/test.sh localhost/gnome-share-test:45 --commands
```

This check verifies the cached Fedora inputs and copies the stock receiver into one disposable container and the remote controller into another. The peers use an internal network and fresh profiles. The test [reads the commands property and requests a saved key](https://github.com/KDE/kdeconnect-kde/blob/v26.12.0/plugins/remotecommands/remotecommandsplugin.h). Only the fixed marker fixture is available. The receiver created the expected file after pairing and again after restarting both sessions. The standard RPM includes neither plugin. Android command handling, revocation and live editor publication remain unverified.
