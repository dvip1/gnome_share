#!/usr/bin/bash
# Run only inside the disposable test peers.
set -euo pipefail
export HOME=/tmp/test-home XDG_RUNTIME_DIR=/tmp/test-runtime DISPLAY=:91
export GDK_BACKEND=x11 GSK_RENDERER=cairo GTK_A11Y=none QT_QPA_PLATFORM=xcb
export PYTHONPATH=/usr/share/gnome-share XDG_CURRENT_DESKTOP=GNOME
mkdir -pm700 "$HOME/Downloads" "$XDG_RUNTIME_DIR" "/work/$2"
cd "/work/$2"
Xvfb "$DISPLAY" -screen 0 1024x768x24 -nolisten tcp &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
sleep 1
timeout 100 dbus-run-session -- python3 -u /lab/peer.py "$1" "$2"
