#!/usr/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(rpm --eval '%{fedora}-%{_arch}') == 45-x86_64 ]] || {
    echo 'This RPM targets Fedora 45 x86_64.' >&2
    exit 1
}
root=$PWD
mkdir -p build/rpm-input
(
    cd build/rpm-input
    while read -r digest file; do
        if [[ ! -f $file ]]; then
            dnf --repo=fedora --repo=updates download "${file%.rpm}"
        fi
        rpmkeys --checksig "$file"
    done < "$root/packaging/fedora45.sha256"
    sha256sum -c "$root/packaging/fedora45.sha256"
)
tar --exclude=__pycache__ -czf build/rpm-input/client.tar.gz \
    meson.build LICENSE src/gnome_share data tests tools/clipboard-backend tools/droid.py tools/check_devices.py
rpmbuild -bb --define "_topdir $root/build/rpmbuild" \
    --define "_sourcedir $root/build/rpm-input" \
    --define "_tmppath $root/build" packaging/gnome-share.spec
rpm_dir=build/rpmbuild/RPMS/x86_64
artifact="$rpm_dir/$(rpmspec -q --qf '%{NAME}-%{VERSION}-%{RELEASE}.%{ARCH}.rpm' packaging/gnome-share.spec)"
bash packaging/check-rpm.sh "$artifact"
mkdir -p dist
cp "$artifact" dist/
echo "Verified dist/${artifact##*/}"
