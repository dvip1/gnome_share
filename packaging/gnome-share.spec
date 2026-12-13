# Keep the signed Fedora ELF payload intact.
%global debug_package %{nil}
%global __brp_strip %{nil}
%global __brp_strip_comment_note %{nil}
%global __brp_strip_static_archive %{nil}
%global backend 26.12.0-1.fc45
Name:           gnome-share
Version:        0.1.0
Release:        3%{?dist}
Summary:        GNOME device sharing with a minimal KDE Connect service
License:        GPL-3.0-or-later AND GPL-2.0-or-later
Source0:        client.tar.gz
Source1:        kdeconnectd-%{backend}.x86_64.rpm
Source2:        kde-connect-libs-%{backend}.x86_64.rpm
Source3:        kde-connect-%{backend}.x86_64.rpm
ExclusiveArch:  x86_64
Requires:       python3-gobject
Requires:       gtk4 >= 4.10
Requires:       libadwaita >= 1.5
Requires:       qt6-qtbase-gui
Provides:       bundled(kde-connect) = %{backend}
Conflicts:      kdeconnectd
Conflicts:      kde-connect-libs
Conflicts:      kde-connect

%description
Pair devices, check battery, ring a phone and share files or text.
Includes the Fedora KDE Connect daemon with three device plugins.

%prep
%setup -q -c -T
tar -xzf %{SOURCE0}

%build
meson setup out --prefix=/usr
meson compile -C out

%install
meson install -C out --destdir=%{buildroot}
install -Dm755 tools/clipboard-backend %{buildroot}%{_libexecdir}/gnome-share-clipboard-backend
cd %{buildroot}
set -o pipefail
rpm2cpio %{SOURCE1} | cpio -idm ./usr/bin/kdeconnectd \
    ./usr/share/dbus-1/services/org.kde.kdeconnect.service
rpm2cpio %{SOURCE2} | cpio -idm './usr/lib64/libkdeconnectcore.so.*' \
    ./usr/lib64/qt6/plugins/kdeconnect/kdeconnect_{battery,findmyphone,share}.so
rpm2cpio %{SOURCE3} | cpio -idm './usr/share/licenses/kde-connect/*' \
    './usr/share/locale/*/LC_MESSAGES/kdeconnect-'{kded,core,plugins}'.mo' \
    ./usr/share/knotifications6/kdeconnect.notifyrc
sed -i 's|^Exec=/usr/bin/kdeconnectd$|Exec=/usr/libexec/gnome-share-clipboard-backend|' usr/share/dbus-1/services/org.kde.kdeconnect.service
sed -i 's/^Action=.*/Action=None/' usr/share/knotifications6/kdeconnect.notifyrc
for plugin in battery findmyphone share; do
    test -f usr/lib64/qt6/plugins/kdeconnect/kdeconnect_$plugin.so
done

%check
meson test -C out --print-errorlogs

%files
%license LICENSE
%license %{_datadir}/licenses/kde-connect
%{_bindir}/gnome-share
%{_datadir}/gnome-share
%{_datadir}/applications/io.github.dvip1.GnomeShare.desktop
%{_datadir}/icons/hicolor/scalable/apps/io.github.dvip1.GnomeShare.svg
%{_bindir}/kdeconnectd
%{_libexecdir}/gnome-share-clipboard-backend
%{_datadir}/dbus-1/services/org.kde.kdeconnect.service
%{_libdir}/libkdeconnectcore.so.*
%{_libdir}/qt6/plugins/kdeconnect
%{_datadir}/locale/*/LC_MESSAGES/kdeconnect-*.mo
%{_datadir}/knotifications6/kdeconnect.notifyrc

%changelog
* Sun Dec 13 2026 GNOME Share contributors - 0.1.0-3
- Offer editable command suggestions for paired devices.

* Sun Dec 13 2026 GNOME Share contributors - 0.1.0-2
- Add opt-in clipboard compatibility, Packet handoff and command drafts.

* Sun Dec 13 2026 GNOME Share contributors - 0.1.0-1
- Package the GNOME client and selected Fedora KDE Connect components.
