# GNOME Share packaging and backend review

**Status** — The [Fedora Podman experiment](2026-12-13_fedora-podman.md) led to a [local single-launcher RPM](2026-12-13_backend-rpm.md). The local build bundles selected, version-matched Fedora binaries. A Fedora-maintained split remains the long-term recommendation. GNOME login and reduced-install Android testing remain open.

## Product goal

A fresh installation should give a GNOME user one launcher, one place to pair and share, and one background service handling phone connections. Existing KDE Connect users should retain their identity, trust records, configuration and desktop tools. Leave protocol changes, Android compatibility, networking, encryption and plugin maintenance with upstream. A Qt dependency is acceptable if it avoids maintaining a separate implementation. Hiding someone else's launchers or removing their packages is outside scope.

## Evidence and limits

- The Python GTK app uses GIO on the session bus. The current client watches org.kde.kdeconnect with AUTO_START. Closing the window leaves the daemon running. The CLI is used by diagnostic tools. A minimal installation should support normal app operation without the CLI.
- On the inspected Fedora 45 x86_64 host, version 26.12.0-1.fc45, kdeconnectd requires kde-connect-libs, which requires kde-connect. The daemon desktop entry has NoDisplay=true. The libraries package contains the battery, sharing and find-my-phone plugins. The main package supplies the GUI launchers and CLI. Requiring only kdeconnectd still pulls in the desktop suite. Check the [Fedora package metadata](https://packages.fedoraproject.org/pkgs/kde-connect/kde-connect-libs/) and repeat the local queries below for each target release.
- The user reported bundled installations on Arch and Ubuntu. Verify the exact package versions, dependency closure, optional dependencies and launchers on clean systems before making a cross-distribution claim.
- [GSConnect](https://github.com/GSConnect/gnome-shell-extension-gsconnect) implements the protocol in GJS and maintains its own background service and plugins. Its [extension listing](https://extensions.gnome.org/extension/1319/gsconnect/) warns about coexistence with KDE Connect. Both use overlapping [LAN discovery ports](https://github.com/GSConnect/gnome-shell-extension-gsconnect/blob/main/src/service/backends/lan.js). The project describes community-led maintenance. Copying that implementation strategy would place the protocol burden on us.
- The [GSConnect Nautilus integration](https://github.com/GSConnect/gnome-shell-extension-gsconnect/blob/main/nautilus-extension/nautilus-gsconnect.py) demonstrates Python access through D-Bus ObjectManager and Gio.DBusActionGroup, including shareFile. It does not establish a stable API or parity for pairing, verification keys, battery signals, ring, text or error reporting.

```sh
rpm -q kdeconnectd kde-connect-libs kde-connect
rpm -q --requires kdeconnectd kde-connect-libs
rpm -qf /usr/share/applications/org.kde.kdeconnect.app.desktop /usr/bin/kdeconnect-cli
rpm -ql kde-connect-libs | grep /plugins/kdeconnect/
```

## Recommended direction

1. Keep KDE Connect primary. Preserve the working client and test coverage. A frontend-only release for users with an existing service is feasible while the fresh-install problem remains open.
2. Test a valid Fedora package split from the normal upstream build. The libraries explicitly require the main package. The [Podman results and remaining checks](2026-12-13_fedora-podman.md#remaining-validation-plan) identify assets to reassign and a likely runtime fix for the pairing notification. No CMake changes are currently indicated.
3. If necessary, propose optional desktop components to KDE upstream. Keep the default build unchanged. Seek upstream ownership of the build configuration and distro ownership of the packages. A build switch alone cannot change dependencies in already published packages.
4. Consider a GSConnect adapter only if a small read-only prototype confirms adequate coverage and maintainers can support the additional API. It would serve existing GSConnect users. It would still require a separate service on a fresh install.

A private bundled daemon would add update, security, licensing and conflict-management work. A permanent fork or independent protocol implementation would impose even more maintenance. The local build accepts responsibility for pinned updates while evaluating native packaging. Avoid a protocol fork. A Flatpak frontend would still need host service access, scoped D-Bus permissions and proof that the daemon can read portal-selected files.

## Proposed service selection if a second backend is added

Inspect owned and activatable bus names without starting either service. Current AUTO_START behavior must be reviewed before implementing this. Installed, activatable and running are distinct states.

| Session state | Proposed behavior |
| --- | --- |
| KDE Connect running alone | Attach to the existing owner and preserve pairings. |
| GSConnect running alone | Use a verified adapter if supported. Otherwise explain the limitation without launching KDE Connect. |
| Both running | Explain the conflict and let the user resolve it. Choosing a UI adapter alone cannot free network ports. |
| Neither running | Offer an installed compatible service or explain installation. Ask for a choice when ambiguous. |

Never copy pairing keys or silently stop services. Bind pending operations to the original service owner and device. On owner loss discard stale replies, refresh capabilities and avoid retrying a transfer automatically.

## Upstream build findings

Inspected upstream master at commit `54cc2d2074bc9b27338ba79e17e9c7d0e666753c` on 13 December 2026. This was a source reading only. Nothing was built.

- **Directories are separate, switches are not.** The [root build file](https://github.com/KDE/kdeconnect-kde/blob/54cc2d2074bc9b27338ba79e17e9c7d0e666753c/CMakeLists.txt) adds core, plugins, daemon, app, smsapp, indicator, cli, urlhandler, nautilus-extension and fileitemactionplugin. It adds kio and plasmoid only under `NOT WIN32 AND NOT APPLE`. Existing options are WITH_X11, WITH_PULSEAUDIO, INSTALL_UFW_APPLICATION_RULE, BLUETOOTH_ENABLED, LOOPBACK_ENABLED and BUILD_TESTING. BUILD_GUI, BUILD_SMS_APP and BUILD_INDICATOR do not exist.
- **The daemon is not headless.** kdeconnectd links Qt Widgets, QuickControls2, KIOWidgets, KF6 ColorScheme, WindowSystem and Notifications. It still needs a graphical session. Describe the request as optional desktop applications for third-party frontends, not a headless build.
- **Skipping directories does not drop dependencies.** The root file requires Kirigami, KirigamiAddons, KF6 People, QQC2DesktopStyle and Qt Quick unconditionally. Before making any dependency conditional, trace its remaining consumers. For example, the [presenter plugin](https://github.com/KDE/kdeconnect-kde/blob/54cc2d2074bc9b27338ba79e17e9c7d0e666753c/plugins/presenter/CMakeLists.txt) uses Qt Quick. A distro can still split runtime packages while using the complete build environment.
- **The daemon launches GUI executables.** The pairing notification's Open action starts kdeconnect-app through `core/openconfig.cpp`. Accept and Reject call the device directly. Their GNOME Shell behavior still needs testing. The runcommand plugin also opens settings through the app, and the SMS plugin looks for kdeconnect-sms. The eight plugin configuration QML files are shown only by the app. Each needs a fallback when the app is absent.
- **The indicator hosts the daemon on Windows and macOS.** The [standalone daemon target](https://github.com/KDE/kdeconnect-kde/blob/54cc2d2074bc9b27338ba79e17e9c7d0e666753c/daemon/CMakeLists.txt) uses `UNIX AND NOT APPLE`. Preserve the [embedded daemon](https://github.com/KDE/kdeconnect-kde/blob/54cc2d2074bc9b27338ba79e17e9c7d0e666753c/indicator/main.cpp) on Windows and macOS. Only allow omitting the indicator where a standalone daemon is built.
- **Packaging remains the first lever.** Fedora's dependency chain from kdeconnectd through kde-connect-libs to kde-connect comes from the package split. A new CMake option cannot change it. Ask distribution packagers whether the daemon and plugins can be split from a normal build before proposing upstream options.

## Fedora experiment and next decision

**Completed.** The [two-peer comparison](2026-12-13_fedora-podman.md#method-and-observed-results) used the existing Fedora build. After forced removal of the GUI package, GNOME Share activated the daemon, paired in either direction and sent text and files. Trust survived container restarts. Restoring `kdeconnect.notifyrc` enabled a mock notification receiver to observe Open, Accept and Reject.

**Pending.** Forced removal left an unsatisfied RPM dependency and retained previously installed libraries. Follow the [candidate split and validation plan](2026-12-13_fedora-podman.md#remaining-validation-plan) for clean installs, translated notifications, icons, helper fallbacks, full-suite upgrades and Android battery and ring checks. A small upstream runtime change is likely to prevent Open from launching a missing `kdeconnect-app`. Reconsider build switches only if the package split and runtime fixes prove insufficient.

## Review checklist before build edits

- Use the inspected [upstream CMake revision](https://github.com/KDE/kdeconnect-kde/blob/54cc2d2074bc9b27338ba79e17e9c7d0e666753c/CMakeLists.txt). Trace core, daemon, plugins, D-Bus interfaces, data, activation files, notifications, translations and helpers. Identify features that invoke a desktop executable, particularly incoming pairing, plugin settings and opening received files.
- Evaluate grouping app, indicator, SMS, Plasma and file manager integrations. BUILD_GUI, BUILD_SMS_APP and BUILD_INDICATOR are illustrative proposals only. None exist upstream. See the findings above.
- Test the normal and reduced builds in separate staging roots. Compare installed files, dependency closure, disk footprint and visible launchers. Check activation after login, incoming and outgoing pairing, transfer receipt, ring, reconnect, upgrades and removal. Record any remaining KDE dialogs.
- Test clean Fedora, Ubuntu and Arch environments plus existing KDE Connect and GSConnect installations. Ensure a single active service and no lost pairings. Keep the development host unchanged.
- Return a recommendation with versions, package files involved, smallest proposed diff, risks and rollback. Review before implementation. No upstream submission is authorized by this note.

## Potentially affected files

Distribution specs or manifests are the first review target. Optional upstream changes would involve KDE Connect's root and component CMakeLists.txt files. GNOME Share's meson.build cannot split another project's RPMs. A future adapter would affect src/gnome_share/client.py, application startup, backend tests and installation docs. No local build or runtime changes are required for this proposal.
