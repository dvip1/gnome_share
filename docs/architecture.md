# A GTK4 client for KDE Connect

Build one Python application with PyGObject and Libadwaita that talks directly to the existing **kdeconnectd** service. The client exits when its last window closes. The daemon keeps its pairings and continues to handle the phone connection.

```text
GTK4 views ↔ GIO client ↔ session D-Bus ↔ kdeconnectd ↔ phone
```

Only the daemon talks to the phone. The two desktop processes communicate over the user’s session bus.

## What to build and where to stop

**First release goal.** Open GNOME Share, find a phone, pair it, check its battery, ring it and send it a local file. Reopen the app tomorrow and see the same pairing. A user who already paired through KDE Connect should skip setup entirely.

The important constraint is the installed daemon’s D-Bus API. A feature belongs in the first release when the app can request it, observe enough state to describe the result honestly and recover from a disconnect. For example, sending a file qualifies even if the only feedback we can offer is “Transfer requested”. A reliable progress bar requires a way to correlate a transfer with progress and completion events.

- **Build now** — One foreground window, an adaptive device list, pairing prompts while open, a battery readout and two remote actions. Reuse the daemon’s identity, paired devices and existing plugin settings.

- **Inherit from KDE** — Discovery, trust, networking, incoming files, service activation and any background notifications. Users may see KDE dialogs or an extra launcher if their distribution bundles the full desktop package. Accept that trade-off initially.

- **Defer** — Quick Settings, Nautilus actions, SMS, remote input and GNOME-specific clipboard handling. A new GTK window cannot fix a background service’s access to the Wayland clipboard. Keep these issues independent of basic sharing.

### Why use the daemon directly?

The CLI is useful for diagnostics. A UI built around repeated CLI calls would need to parse output and keep checking for changes. GIO can subscribe to the same session bus used by the daemon, send typed requests and receive events. Adding a second background process would introduce another lifecycle and another API to maintain.

A separate implementation such as [GSConnect](https://github.com/GSConnect/gnome-shell-extension-gsconnect) or [Valent](https://github.com/andyholmes/valent) makes sense if owning the protocol or eliminating KDE dependencies becomes a product goal. For this app, the cost of keeping Qt and KDE libraries installed is preferable to maintaining discovery, trust and transfers ourselves. Test with one desktop backend active to avoid confusing duplicate devices during development.

### Which existing projects are worth borrowing from?

- **[PhoneRelay](https://github.com/wardethan2000-eng/phonelink)** — Closest documented match. Its README describes a Rust GTK4 client using the daemon’s battery and share interfaces, plus a much broader messaging app. Use its interface list as a cross-check. The Rust modules could not be inspected here, so there is no verified reusable library or reason yet to fork the whole app.

- **[indicator-kdeconnect](https://github.com/b4j4/indicator-kdeconnect)** — Useful precedent for pairing, battery status and sending files outside Plasma. Its 37 forks show historic interest. The upstream repo was archived in 2021. Check any fork against current GTK and daemon versions before adopting code.

- **[MConnect extension](https://github.com/andyholmes/gnome-shell-extension-mconnect)** — The author reports restrictive D-Bus access and high maintenance costs for two backends. That 2018 experience is a reason to test every required operation early and support one backend. It does not establish which operations fail today.

**Reuse decision.** Start a small client in this repository. Reconsider a fork if a maintained project can already list, pair, ring and share on our target system, handles daemon restarts, has compatible licensing and lets us separate those features from unrelated ones. Fork count alone answers none of those questions.

## Why Python is the default

Earlier, Rust looked attractive because PhoneRelay might provide a reusable client. Without that evidence, I’d choose Python for the first shippable version. The workload consists mainly of a small device list, occasional signals and user actions. Use type annotations for the client API and keep the variant conversion code in one place.

```text
Send a 5 GB video

Python callback  →  target ID + file URI
GIO / D-Bus      →  a small method call
kdeconnectd      →  opens the file and transfers its contents
Phone            →  receives the data
```

The file bytes never pass through Python in this design. [PyGObject](https://pygobject.gnome.org/) calls native GTK, Libadwaita and GIO libraries. GTK handles layout and drawing. Python still runs custom callbacks, converts values and updates the model. Interpreter startup, memory and frequent callbacks can matter.

- **Python + PyGObject** — Fast to iterate on. Use GIO’s asynchronous APIs on the GLib main loop. Avoid synchronous calls, file reads and repeated whole-list rebuilds on the [GTK thread](https://pygobject.gnome.org/guide/threading.html). No separate asyncio loop is needed here.

- **Rust + gtk-rs** — Prefer this if the team values compile-time checks and native deployment enough to accept more build and ownership work. Use gtk4-rs, libadwaita bindings and gio-rs with the same boundaries. A Rust UI still has to handle stale replies and partial plugin support.

- **Vala or C** — Vala offers typed D-Bus declarations and compiles to C. C gives direct access to GNOME APIs. Both are viable if the team already maintains that stack. Neither changes which methods KDE exposes.

**Measure before switching.** Compare cold and warm time to first window, time to first device, idle memory and responsiveness during a real transfer. Measure the app separately from the daemon. Simulate a slow reply. If the window freezes, fix blocking work first. Consider Rust if profiling still attributes an unacceptable cost to Python or a verified library removes substantial work.

## Keep the client small

Use Meson to install the Python modules, GTK templates, desktop entry and GSettings schema. GIO already handles D-Bus on GTK’s event loop. This keeps the app to one process with no polling loop, CLI parsing or extra service to install.

- **app.py** — Own one `Adw.Application` and one `ConnectClient`. Start the client on first activation. Cancel outstanding reads and disconnect subscriptions on shutdown. Leave daemon startup and lifetime to the system package.

- **client.py** — Wrap `Gio.DBusProxy` calls and translate replies into device updates. Keep bus names, object paths, variant signatures and version differences here. Expose operations such as `pair(id)`, `ring(id)` and `send_file(id, file)`.

- **device.py** — Represent each device as a GObject with an immutable ID, display name, reachability, pairing state, available actions and optional battery data. Store these in a `Gio.ListStore` with an ID lookup for updates. The daemon owns persistent state.

- **window.py + .ui** — Use an `Adw.NavigationSplitView` with a device list and a detail page. Bind properties to widgets and expose actions through `Gio.SimpleAction`. Keep the selection by ID across list updates. On narrow windows, open details as a separate page.

Start with one concrete client. A test double can expose the same small set of operations. Introduce additional backend abstractions only if a second implementation becomes necessary.

## How state reaches the window

The client owns a single collection of live devices. Both the sidebar and the detail view observe the same objects. A button submits an intent with an explicit device ID. Only daemon observations change durable facts such as whether the phone is paired.

```text
window.py     user clicks Ring
    ↓         ring(device_id)
client.py     check current device, capability and pending call
    ↓         async D-Bus request
kdeconnectd   method reply or error
    ↓
client.py     clear pending flag if this device is still current
    ↓         GObject property notification
window.py     update action sensitivity and show any error
```

### Small public interface

These are proposed application types. Only the client knows the KDE object paths. Keep the D-Bus adapter inside `client.py` until it becomes large enough to extract.

```text
ConnectClient
  status          starting | ready | unavailable
  devices         Gio.ListStore of Device
  start(), close(), retry()
  request_pair(id), accept_pair(id), cancel_pair(id), unpair(id)
  ring(id), send_file(id, file)
  action_failed(id, action, reason)      # local signal

Device
  id, name, reachable, paired
  request         none | incoming | outgoing
  battery         unknown | (percent, charging)
  capabilities    subset of {battery, ring, share}
  pending         set of in-flight actions
```

Derive action sensitivity in one place. For example, enable Send only when the service is ready, the phone is paired and reachable, the share method exists and no send request is pending for that device. A pending method call ends when the daemon replies. A transfer may continue long afterward.

- **Starting** — Show the window immediately and a loading indicator while proxies initialize. Avoid flashing an empty-device message before the first snapshot.

- **Unavailable** — Explain whether the service could not start or access was denied. Offer Retry. Keep a separate diagnostic for a running daemon whose API is incompatible.

- **Ready, empty** — Suggest opening KDE Connect on the phone and checking that both devices are on the same network. Refresh the list on demand. A list refresh alone does not trigger network discovery.

- **Nearby** — Offer Pair for a reachable, unpaired phone. Incoming requests show Accept and Decline. Outgoing requests show Waiting and Cancel. Clear stale prompts when the request disappears.

- **Paired, offline** — Retain the row and selection. Show Offline and suppress live readings. Restore actions only after reconnecting and checking plugins.

- **Paired, online** — Show supported actions independently. Failure of the battery plugin leaves file sharing usable. If no actions are available, explain that the relevant plugins may be disabled or unsupported.

### Who stores what?

The daemon owns certificates, pairing records, plugin configuration and transfer jobs. GNOME Share keeps proxies, verification keys and pending requests in memory. Save only local UI preferences such as window size using GSettings. Avoid logging file URIs, pairing keys and message content. Do not edit KDE configuration files.

## Map the session bus

Use the well-known name `org.kde.kdeconnect`. The following map comes from upstream source. Verify the installed version before hard-coding signatures. Each linked interface points to its declaration.

- **[Daemon](https://github.com/KDE/kdeconnect-kde/blob/master/core/daemon.h)** — `org.kde.kdeconnect.daemon` at `/modules/kdeconnect`. Call `devices(false, false)` to include offline and unpaired devices. Reconcile the list on `deviceListChanged`.

- **[Device](https://github.com/KDE/kdeconnect-kde/blob/master/core/device.h)** — `org.kde.kdeconnect.device` at `/modules/kdeconnect/devices/<id>`. Read name, pairing and reachability. Watch `pairStateChanged`, `reachableChanged`, `nameChanged` and `pluginsChanged`. Refresh affected properties when a signal arrives.

- **[Battery](https://github.com/KDE/kdeconnect-kde/blob/master/plugins/battery/batteryplugin.h)** — `org.kde.kdeconnect.device.battery` exposes `hasBattery`, `charge` and `isCharging`. Read the initial values and listen for `refreshed`. Hide unknown readings so an unavailable battery never appears empty.

- **[Find my phone](https://github.com/KDE/kdeconnect-kde/blob/master/plugins/findmyphone/findmyphoneplugin.h)** — `org.kde.kdeconnect.device.findmyphone` offers `ring()`. Disable the action while a request is pending.

- **[Share](https://github.com/KDE/kdeconnect-kde/blob/master/plugins/share/shareplugin.h)** — `org.kde.kdeconnect.device.share` offers `shareUrl(string)` and `shareUrls(string[])`. Start with a single local file. A successful method reply confirms the call returned. Delivery requires separate evidence.

### What goes over the wire

Let `D` be the device path above. These are the upstream plugin object suffixes and GIO tuple shapes to verify. An empty argument list can be passed as `None` in PyGObject.

```text
Daemon             devices          (bb) → (as)
D                  requestPairing   ()   → ()
D                  loadedPlugins    ()   → (as)
D/battery          refreshed        (bi)    signal
D/findmyphone      ring             ()   → ()
D/share            shareUrl         (s)  → ()
```

For example, `(bb)` contains two booleans and `(as)` contains one array of strings. Use `GLib.Variant("(s)", (file.get_uri(),))` for a single URL. Read properties using the proxy cache or `org.freedesktop.DBus.Properties.GetAll`. Treat plugin-specific signals as refresh triggers even if no standard property change arrives.

Check the object paths in KDE’s [battery](https://github.com/KDE/kdeconnect-kde/blob/master/plugins/battery/batteryplugin.cpp), [find-my-phone](https://github.com/KDE/kdeconnect-kde/blob/master/plugins/findmyphone/findmyphoneplugin.cpp) and [share](https://github.com/KDE/kdeconnect-kde/blob/master/plugins/share/shareplugin.cpp) implementations. Cache capability checks for the current connection. Avoid introspecting the whole tree on every click.

### Connect without losing updates

1. Create the daemon proxy asynchronously, allowing normal bus activation. Watch its name owner. Show a distinct service-unavailable page with installation guidance and Retry if activation fails.
2. Subscribe to list changes before requesting the initial snapshot. If a change arrives during a read, schedule one more reconciliation. Diff by device ID and dispose of removed proxies.
3. Subscribe to device signals before reading properties. For reachable, paired devices, check `loadedPlugins()` and resolve the exported plugin objects under the device. Verify their interfaces and methods before enabling actions. Recheck on plugin or connectivity changes.
4. When the owner disappears, disable actions, cancel calls and discard old proxies. Tag requests with an owner generation so late replies cannot overwrite new state. Rebuild from a fresh snapshot when the owner returns.

> **Keep pairing and reachability independent.** A paired phone can be offline. Keep it visible, hide stale battery data and disable actions that need a live connection. An empty device list means the daemon replied successfully.

## What happens when you click?

### Pair a phone

For a reachable, unpaired phone, call `requestPairing()` once. Show a waiting state and the daemon’s verification key when available. Ask the user to compare the key on both devices. For incoming requests, offer `acceptPairing()` or `cancelPairing()`. Only show “Paired” after the daemon reports `isPaired`. Clear pending UI on rejection, expiry or disconnect. Confirm before calling `unpair()`.

### Send a file

Capture the target ID when the file chooser opens. Use `Gtk.FileDialog` asynchronously. On selection, check that the file is local and readable and that the same target still supports sharing. Pass `Gio.File.get_uri()` to the share plugin. The daemon reads the file and handles the transfer.

Dismiss a cancelled chooser quietly. If the device disappeared, explain why sending is unavailable. On a timeout, say “Couldn’t confirm the send request” and leave retry to the user. Automatic retries could send duplicates.

### Handle races and errors

Suppose phone A disconnects while the chooser is open and the user selects B. The chooser callback still belongs to A. If A is unavailable or its proxy has been replaced, cancel the send and ask the user to select the target again. Never redirect the file to B.

- **Old reply** — Capture the service generation and device object with each call. On completion, finish the call, then discard its result if either changed. Serialize refreshes per device so an earlier read cannot replace a newer one.

- **Unknown method** — Recheck that plugin once and disable the affected action if absent. If the root device-list method is missing, report an incompatible daemon version.

- **No reply** — Use bounded timeouts. Retry reads on the next refresh. Avoid automatically repeating side effects such as ringing, pairing or sending. Cancelling a local wait cannot undo a request the daemon already received.

- **Window closed** — Cancel outstanding client work, release proxies and disconnect signals. Test that an already accepted transfer continues. Do not quit the external daemon.

### Leave background features alone

Let the installed daemon handle incoming files, notifications and clipboard behavior according to its settings. Keep GNOME Shell extensions, Wayland workarounds, SMS history and plugin configuration dialogs outside the first release. The frontend inherits the daemon’s desktop compatibility limits.

## Build a working slice first

Start with a native package and the distribution’s KDE Connect dependency. This gives the host daemon access to ordinary local files selected by the app. Before distributing a Flatpak, verify session bus permissions and whether the host daemon can open files selected through the portal.

### Inspect the installed daemon

Run these in a desktop session with KDE Connect installed. The first command may activate the daemon. The second prints device IDs.

```sh
service=org.kde.kdeconnect
root=/modules/kdeconnect
gdbus introspect --session --dest "$service" --object-path "$root"
gdbus call --session --dest "$service" --object-path "$root" \
  --method org.kde.kdeconnect.daemon.devices false false
```

Substitute a paired, connected device ID below. Record plugin paths and method signatures for the target distribution. Monitor changes while the phone disconnects and reconnects.

```sh
id='REPLACE_WITH_DEVICE_ID'
gdbus introspect --session --dest "$service" \
  --object-path "$root/devices/$id" --recurse
gdbus monitor --session --dest "$service"
```

### Decide feasibility before building the full UI

On the first target distribution, record the desktop session, KDE Connect package version, phone app version and introspected methods. Keep a sanitized snapshot as a test fixture. Check both an already paired phone and a fresh pairing. The first milestone is a minimal window showing the device name and a live battery update.

**Go ahead** if the daemon can enumerate devices, complete pairing, ring and send a local file without requiring a Plasma session. If pairing requires an external dialog, document that dependency or let users pair with KDE Connect initially. If sharing fails, reproduce with KDE’s own client and compare the URI and plugin state before changing languages or replacing the backend.

### Implementation order and acceptance checks

1. **Read-only device list.** Compare IDs with the command above. Test zero devices, duplicate names, a paired offline phone and a daemon restart. Confirm the window remains responsive.
2. **Pairing and details.** Exercise both pairing directions, cancellation and expiry. Check that battery changes appear without reopening the page and unsupported features stay hidden.
3. **Ring and send.** Verify the phone actually rings and receives a file with spaces in its name. Disconnect during file selection and check that switching devices never redirects the transfer.
4. **Regression tests.** Use a fake service on a private test bus to simulate delayed replies, lost ownership and disappearing plugins. Run a final smoke test with a real phone and record the daemon version.

---

GNOME Share · Proposed architecture · 12 December 2026

KDE interface references reflect upstream source. Project comparisons use published documentation. Live session behavior still needs verification.
