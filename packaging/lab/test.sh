#!/usr/bin/bash
# Pass a Fedora test image containing the built RPM, dbus-daemon and Xvfb.
set -euo pipefail
cd "$(dirname "$0")"
image=${1:?pass the local Fedora test image}
lab="gnome-share-test-$(cat /proc/sys/kernel/random/uuid)"
podman network create --internal "$lab"
trap 'podman network rm "$lab"' EXIT
volume=$(podman volume create "$lab")
cleanup() {
    if (( ${#peers[@]} )); then
        podman stop --time 1 "${peers[@]}" >/dev/null
    fi
    podman volume rm "$volume"
    podman network rm "$lab"
}
peers=()
trap cleanup EXIT
for side in a b; do
    container=$(podman run --pull=never --init --rm -d --network "$lab" -v "$volume:/work" "$image" sleep infinity)
    peers+=("$container")
    podman cp "$PWD" "$container:/lab"
    podman exec "$container" rpm -q gnome-share
    if podman exec "$container" rpm -qa --qf '%{NAME}\n' | grep -Ex 'kde-connect(-libs)?|kdeconnectd'; then
        echo 'Unexpected Fedora desktop suite in test image' >&2
        exit 1
    fi
done
for stage in fresh restart; do
    podman exec "${peers[0]}" bash /lab/run.sh a "$stage" &
    first=$!
    # Stagger isolated peers to avoid simultaneous bridge discovery races.
    sleep 5
    podman exec "${peers[1]}" bash /lab/run.sh b "$stage" &
    second=$!
    result=0
    wait "$first" || result=1
    wait "$second" || result=1
    if (( result )); then exit 1; fi
done
