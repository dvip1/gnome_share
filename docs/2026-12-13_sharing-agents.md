# Sharing methods and command presets

## Scope

Add editable suggestions to the existing per-device Command Drafts dialog in `src/gnome_share/preferences.py`. Cover save, cancel and device isolation in `tests/test_preferences.py`, bump the local RPM release in `packaging/gnome-share.spec` and update the README. Keep execution disabled. Document the proposed Quick Share UX separately from implemented behavior. See the [reader guide](2026-12-13_sharing.html) and [upstream research](2026-12-13_packet-plan.md).

## Decision for the next UI change

Keep the two send paths explicit. In 0.1.0-3, **Send File…** remains in the paired device’s Actions list and **Quick Share…** remains in the main menu. Promote Quick Share to a persistent button above the device list in a future change. Keep it available with no paired devices and in collapsed navigation. The existing menu item can call the same action. The nearby recipient may be a different person. Never map a KDE Connect ID or a matching display name to a Quick Share recipient.

| Property | Send File | Quick Share |
| --- | --- | --- |
| Target | One paired, reachable device that advertises sharing | Recipient selected in Packet for this transfer |
| Trust | Pairing establishes trust. Android KDE Connect can save files without a prompt per transfer. | Expect recipient approval. Google’s same-account exception does not establish trust for Packet. |
| File access | One local readable regular file, passed as a URI | Local nonempty regular files. Flatpak handoff limited to Downloads. Use Packet’s chooser elsewhere. |
| Completion | Current client can report request errors. It cannot attest to saved bytes. | Packet owns acceptance, progress, cancellation and the final outcome. |
| Incoming | Existing KDE Connect service and its download settings | Open Packet and use its visibility and receive controls. Keep visibility changes explicit. |

## Code paths and failure handling

1. **Paired route.** Keep `Window._activate`, `_file_selected` and `_file_checked` in [window.py](../src/gnome_share/window.py). Capture device ID and service owner before opening the chooser. After validation, recheck the owner, pairing, reachability and `shareUrl` capability. Dispatch through [Client.perform](../src/gnome_share/client.py) to the device’s share object. A selection change must never retarget the request. Dismissal sends nothing.
2. **Nearby route.** Bind the new sidebar button to `win.quick-share` in [window.ui](../src/gnome_share/window.ui). Reuse `_quick_share` and [packet.py](../src/gnome_share/packet.py). Discover the optional desktop entry with GioUnix. A missing entry may raise TypeError. Offer Flathub or direct launch. Keep ordinary sharing usable without Packet or Bluetooth. Allow Quick Share without any KDE Connect pairing.
3. **Handoff.** On the session bus activate `io.github.nozwock.Packet` at `/io/github/nozwock/Packet` via `org.freedesktop.Application.Activate`. At the child path `/Share` appended to that object path, call `org.gtk.Actions.Describe` for `send-files`. Check enabled and parameter type `as`. Invoke `Activate(sava{sv})` with one string-array variant containing absolute local paths. This is a version-specific GTK action. The public Packet1 API exposes name and visibility. It cannot select a peer or track a transfer.
4. **Access and errors.** Keep the Flatpak path and resolved symlink checks. Move file metadata checks off the GTK thread before supporting large batches or slow mounts. Use file-specific portal grants if a future API supports them. Avoid broad filesystem grants, copying files into Downloads, logging paths or retrying a timed-out send automatically. A successful handoff can say “Choose a recipient in Packet.” On failure, offer Open Packet. Never fall back to the other transport without a fresh user choice.
5. **Native option.** First seek a supported Packet interface for ephemeral peer IDs, offers, accept/decline, transfer IDs, byte counts, cancellation and terminal results. Otherwise evaluate a separately packaged Rust service using the pinned rqs_lib described in the [Packet plan](2026-12-13_packet-plan.md). Keep only one nearby receiver active. Require bounded streaming, destination free-space checks, safe filenames, partial-file cleanup, explicit collision handling and atomic completion. Mark a job interrupted on service loss and never infer receipt from bytes queued. No new backend is included here.

## Verification before advising users about large files

Run `make test` in a graphical session and `make build`. The earlier mock verified the action payload. A 28-byte Android file round trip verified the paired route only. Neither result ranks reliability.

- Compare a small control, 100 MiB and 1 GiB files in both directions, three trials each on the same Wi-Fi with adequate storage. Use synthetic data, record sizes and SHA-256 at both ends, and log discovery time, approval delay, transfer duration, failure stage and duplicate or partial files. Record device, Android, Quick Share, Packet and desktop versions.
- Exercise a physical Galaxy and a second Android device. Include a cold Packet launch, unavailable action, missing app, duplicate names, decline, lock, Bluetooth off, blocked multicast, cancellation, low storage, service restart and interrupted Wi-Fi. Packet uses the shared Wi-Fi LAN with mDNS and Bluetooth enabled. Do not assume Wi-Fi Direct or automatic resume.
- Only recommend a size-based preference after comparable results. Keep manual selection even then. Confirm incoming approval on each tested configuration. Test with consent on personal hardware.

## Preset contract

In 0.1.0-3, `PRESETS` supplies names, editable text and descriptions. Selection only opens the existing editor. Save creates a local draft for the device, including offline devices. No handler executes a preset. Missing utilities produce a hint. The lock preset calls the GNOME session screen saver over D-Bus. Suspend depends on system policy and may disconnect the phone. Audio, playback and brightness use wpctl, playerctl and brightnessctl where available. Keep receiver activation and legacy profile migration in the [separate commands plan](2026-12-13_commands-plan.md).

## References

Read the [Android KDE Connect file handler](https://github.com/KDE/kdeconnect-android/blob/v1.37.6/src/main/java/org/kde/kdeconnect/plugins/share/SharePlugin.kt), [Google Quick Share acceptance rules](https://support.google.com/android/answer/9286773?hl=en), [Packet requirements and API](https://github.com/nozwock/packet#requirements) and [Packet 0.7.3 action implementation](https://github.com/nozwock/packet/blob/0.7.3/src/application.rs).
