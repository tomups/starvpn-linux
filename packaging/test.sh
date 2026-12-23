#!/bin/sh
# Installs a package from dist/ in a container of a distribution and tests what is in it.
# Usage: packaging/test.sh IMAGE [appimage]
set -e
cd "$(dirname "$0")/.."
apt="apt-get -qq update; apt-get -qq install -y"
case "$2 $1" in
    # For the AppImage, only install what every desktop with NetworkManager has.
    "appimage debian:"*) install="$apt network-manager-openvpn openssl iproute2 ca-certificates libegl1 libgl1 \
        libfontconfig1 libdbus-1-3 libglib2.0-0 libwayland-client0 libwayland-cursor0 libwayland-egl1 libx11-xcb1 \
        libxcb-randr0 libxcb-render0 libxcb-shape0 libxcb-shm0 libxcb-sync1 libxcb-xfixes0" ;;
    "appimage fedora:"*) install="dnf -q -y install NetworkManager-openvpn openssl iproute libglvnd-egl libglvnd-glx \
        fontconfig dbus-libs glib2 libwayland-client libwayland-cursor libwayland-egl libX11-xcb" ;;
    # Part of PySide6 from the distribution must not get in the way of the one inside the package.
    " debian:13" | " ubuntu:26.04") install="$apt python3-pyside6.qtcore ./dist/*.deb" ;;
    " debian:"* | " ubuntu:"*) install="$apt ./dist/*.deb" ;;
    " fedora:"*) install="dnf -q -y install ./dist/*.rpm" ;;
    " opensuse/"*) install="zypper -q -n install --recommends --allow-unsigned-rpm ./dist/*.rpm" ;;
    " archlinux:"*) install="pacman -Syu --noconfirm; pacman -U --noconfirm ./dist/*.pkg.tar.zst" ;;
    *) echo "No idea how to install on $1 $2" >&2; exit 1 ;;
esac
if [ "$2" = appimage ]; then
    app=/tmp/squashfs-root/usr/share/starvpn python=/tmp/squashfs-root/python/bin/python3
    # Starts for real, without reaching StarVPN; the message is Python's when it cannot verify certificates.
    more="cp dist/*.AppImage /tmp/app; chmod +x /tmp/app
        (cd /tmp; ./app --appimage-extract > /dev/null)
        HTTPS_PROXY=http://127.0.0.1:1 QT_QPA_PLATFORM=offscreen timeout 8 /tmp/app --appimage-extract-and-run \
            > /tmp/log 2>&1 || test \$? = 124
        ! grep -A9 Traceback /tmp/log || exit 1
        $python -c 'import urllib.request; urllib.request.urlopen(\"https://github.com\", timeout=20)'"
else
    app=/usr/share/starvpn python=python3
    more="starvpn --help > /dev/null; command -v starvpn-gui
        test -s /usr/share/icons/hicolor/scalable/apps/starvpn.svg"
fi
docker run --rm -e DEBIAN_FRONTEND=noninteractive -v "$PWD:/repo:ro" -w /repo "$1" sh -ec "
    # Package servers time out now and then.
    for try in 1 2 3; do
        if ( $install ) > /tmp/log 2>&1; then break; fi
        test \$try != 3 || { tail -40 /tmp/log; exit 1; }
        sleep 5
    done
    command -v nmcli openssl ip
    ls /usr/lib/NetworkManager/VPN/nm-openvpn-service.name
    $more
    cp test_starvpn.py test_gui.py $app/
    $python $app/test_starvpn.py
    $python $app/test_gui.py
    $python packaging/check.py $app
"
echo "$1 $2: ok"
