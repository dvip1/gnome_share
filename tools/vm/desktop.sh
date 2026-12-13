#!/usr/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Executed inside the lab guest only.
set -euo pipefail
[[ $(hostname -s) == gnome-share-lab && $(systemd-detect-virt) == kvm ]]
dnf -y --setopt=max_parallel_downloads=12 --setopt=install_weak_deps=False \
    install gdm gnome-shell gnome-session-wayland-session gnome-settings-daemon \
    gnome-control-center nautilus xdg-desktop-portal-gnome mesa-dri-drivers \
    google-noto-sans-vf-fonts adwaita-icon-theme python3-gobject \
    dbus-tools glib2 dconf gnome-keyring polkit systemd-oomd-defaults
if ! id tester >/dev/null 2>&1; then
    useradd -m tester
    head -c 48 /dev/urandom | base64 | sed 's/^/tester:/' | chpasswd
fi
install -d -o tester -g tester /home/tester/.config
runuser -u tester -- touch /home/tester/.config/gnome-initial-setup-done
cat >/etc/gdm/custom.conf <<'GDM'
[daemon]
AutomaticLoginEnable=True
AutomaticLogin=tester
InitialSetupEnable=False
GDM
systemctl set-default graphical.target
systemctl enable --now gdm
