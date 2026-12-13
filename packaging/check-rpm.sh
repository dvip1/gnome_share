#!/usr/bin/bash
# Audit the produced artifact, including automatically generated dependencies.
set -euo pipefail
rpmfile=${1:?expected an RPM path}
rpm -K --nosignature "$rpmfile"
files=$(rpm -qpl "$rpmfile")
diff -u <(printf '%s\n' \
    /usr/bin/gnome-share /usr/bin/kdeconnectd \
    /usr/lib64/qt6/plugins/kdeconnect/kdeconnect_{battery,findmyphone,share}.so \
    /usr/share/applications/io.github.dvip1.GnomeShare.desktop \
    /usr/share/dbus-1/services/org.kde.kdeconnect.service | LC_ALL=C sort) \
    <(grep -E '^/usr/bin/|/qt6/plugins/.*\.so$|\.desktop$|\.service$' <<<"$files" | LC_ALL=C sort)
requires=$(rpm -qpR "$rpmfile")
if grep -E '^(kde-connect|kdeconnectd)' <<<"$requires"; then
    echo 'Unexpected dependency on the desktop suite' >&2
    exit 1
fi
events=$(rpm2cpio "$rpmfile" | cpio -i --quiet --to-stdout ./usr/share/knotifications6/kdeconnect.notifyrc)
grep -Fxq '[Event/pairingRequest]' <<<"$events"
awk '/^\[Event\//{events++} /^Action=/{if ($0 != "Action=None") exit 1; actions++}
     END {if (!events || actions != events) exit 1}' <<<"$events"
grep -Fxq '/usr/libexec/gnome-share-clipboard-backend' <<<"$files"
service=$(rpm2cpio "$rpmfile" | cpio -i --quiet --to-stdout ./usr/share/dbus-1/services/org.kde.kdeconnect.service)
grep -Fxq 'Exec=/usr/libexec/gnome-share-clipboard-backend' <<<"$service"
