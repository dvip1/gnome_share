# Clipboard sync and incoming shared text

See the [implementation and test report](2026-12-13_feature-loop.md) for the current 0.1.0-2 build.

## What the Android lab established on 13 December 2026

There are two independent problems. The local RPM lacks the clipboard sync plugin. For manual sharing from Android, the desktop daemon attempts to publish text, but the new selection never becomes readable in a focused GNOME app under the default Wayland backend.

We repeated the [isolated Android procedure](2026-12-13_headless-pair.md) with the Fedora 45 GNOME Wayland guest, installed GNOME Share RPM and disposable Android 14 GnomeShareTest emulator. We checked the VM identity, matched pairing keys, and used Android’s KDE Connect ShareActivity with a different generated plain-text marker each time. Only the guest daemon changed backend. The reader was a native GTK 4 Wayland window in the unlocked guest throughout. It checked focus and compared strings without printing clipboard contents. An initial unfocused check in the GNOME overview was discarded.

| Guest daemon | What the focused GTK reader saw |
| --- | --- |
| Default Wayland | No compatible transfer format |
| Qt xcb under XWayland | Exact second marker |
| Default Wayland again | Still the second marker, even after sending the third |

On both default runs, immediately after the Android send, the daemon’s Wayland trace showed a new data source offering plain text and UTF-8 text, then `wl_data_device.set_selection` with serial 0. The daemon logged a failed WaylandClipboard initialization and a QtClipboard fallback. The trace showed the ordinary data device manager and no ext or wlr data-control manager. The repeat failure with stale content localizes the problem to background clipboard publication. The trace establishes the write attempt without inspecting the decrypted payload. It does not establish exactly which compositor check prevented the change.

To reproduce, start the guest daemon in a transient user unit with `WAYLAND_DEBUG=client` before D-Bus activation. Relay discovery again after each daemon restart. Use `QT_QPA_PLATFORM=xcb` only for the middle daemon run. Keep the reader on Wayland, exit GNOME overview, verify window focus and compare each new marker. Remove the test pairing and shut down both guests. These cleanup steps completed. No host service configuration or personal pairings changed.

The xcb result is a diagnostic workaround for manual sharing on this VM. It depends on XWayland and changes the daemon’s isolation. Keep it out of the default deployment. It establishes nothing about continuous sync. The next product experiment should let the user copy received text from a focused GNOME window.

## Source findings

The bundled RPM cannot provide KDE Connect clipboard synchronization: [the spec](../packaging/gnome-share.spec) extracts only `battery`, `findmyphone`, and `share`, omitting `kdeconnect_clipboard.so`. The frontend's [plugin map](../src/gnome_share/client.py) exposes Share Text through `share`; it has no clipboard controls. This conclusion applies to the bundled RPM, not necessarily to a checkout using an independently installed full KDE Connect service.

**Share Text is a different feature from clipboard sync.** Desktop Share Text sends a `kdeconnect.share.request` with a `text` field. Android receives it in its Share plugin and sets its clipboard; the desktop's Share plugin does the converse. The separate Clipboard plugin uses `kdeconnect.clipboard` and `kdeconnect.clipboard.connect`. Thus the successful desktop-to-Android Share Text test is not evidence of automatic clipboard sync, and adding the missing clipboard plugin does not by itself fix the failed Android-to-desktop Share Text test. See [desktop share source, v26.12.0](https://github.com/KDE/kdeconnect-kde/blob/v26.12.0/plugins/share/shareplugin.cpp), [desktop clipboard source, v26.12.0](https://github.com/KDE/kdeconnect-kde/blob/v26.12.0/plugins/clipboard/clipboardplugin.cpp), and [Android Share plugin, v1.37.6](https://github.com/KDE/kdeconnect-android/blob/v1.37.6/src/main/java/org/kde/kdeconnect/plugins/share/SharePlugin.kt).

Both desktop receive paths nevertheless use `KSystemClipboard`: the share plugin writes received text directly; the clipboard plugin's listener calls `setMimeData`. Their common desktop backend is therefore a plausible point of failure. The earlier Xvfb two-peer test exercised shared text only.

[KDE bug 525616](https://bugs.kde.org/show_bug.cgi?id=525616) reports the same fallback and failed Android-to-desktop clipboard publication on Fedora 44/GNOME 50.4, with neither `ext_data_control_manager_v1` nor `zwlr_data_control_manager_v1` advertised. It reports an XWayland/X clipboard workaround on that system; that is an independent user report, not proof of this project's failure or an automatic fix for every session. A background Wayland client cannot assume the privileges or focus needed for system-wide clipboard observation and publication; merely running a GTK window does not grant the daemon background clipboard access. Test the actual compositor and backend before choosing a workaround.

On Android 10 and later, [Android restricts clipboard reads](https://developer.android.com/about/versions/10/privacy/changes#clipboard-data) to the focused app or default input method. The [Android v1.37.6 clipboard plugin](https://github.com/KDE/kdeconnect-android/blob/v1.37.6/src/main/java/org/kde/kdeconnect/plugins/clipboard/ClipboardPlugin.kt) provides an explicit Send Clipboard action when automatic sync is unavailable, and checks `READ_LOGS` for its optional automatic workaround on Android 10+. Do not promise unattended phone-to-desktop synchronization or assume this permission is available. Explicit Android Share Text is a separate route and does not require background clipboard observation.

The packaging also sets all bundled KDE notification event actions to `None`. In the upstream Share code, the incoming text notification contains the text and an editor action, but the incoming-text branch does not emit `shareReceived` at receipt; the signal is emitted only in certain later actions. The current silent packaging therefore removes a potential visible recovery path, and the frontend cannot assume it can retrieve incoming text from that signal. This follows from source inspection; exact notification delivery should be verified in a future test.

## Proposed next steps

1. Turn the three-run experiment above into a regression check. Seed an old value and require an exact match for the incoming marker so stale clipboard data cannot count as success.
2. For explicit text reception, evaluate an upstream-compatible way to expose received Share text to the foreground application, with an explicit Copy action. The current upstream D-Bus share signal is not a reliable receipt channel for plain text; this may require an upstream service change or a maintained patch. Verify focused GTK clipboard ownership and lifetime, and provide readable in-window text if clipboard publication fails. Preserve existing notification preferences and do not silently change user configuration.
3. If clipboard sync is in scope, add the upstream clipboard plugin to the RPM and its manifest/checks, inspect its runtime dependencies and default enablement, and expose clear per-device consent/settings. Upstream desktop `autoShare` defaults to true and can include content marked as passwords by default; enabling it changes privacy behavior. Test each direction and explicit Send Clipboard independently. The package addition alone cannot bypass Android or Wayland restrictions.
4. Investigate a maintained upstream `KSystemClipboard`/GNOME-compatible backend for background operation, including advertised compositor protocols and availability across supported sessions. The bug's XWayland workaround is a candidate experiment, not a supported fix until ownership lifetime, native and XWayland paste, selection changes, loop prevention, missing XWayland, startup, dependencies and privacy are checked. Prefer upstream collaboration over a permanent private protocol fork.
