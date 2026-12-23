#!/bin/bash
# Builds every package into dist/. Needs docker and pip. Usage: packaging/build.sh VERSION
set -euo pipefail
cd "$(dirname "$0")/.."
export VERSION=$1
rm -rf build dist
mkdir -p build/app dist
install -m755 starvpn starvpn-gui build/app/
install -m644 starvpn.svg build/app/

fetch() {  # URL SHA256 FILE
    curl -sSfL --retry 5 --retry-all-errors -o "$3" "$1"
    echo "$2  $3" | sha256sum -c --quiet
}

github=https://github.com
fetch $github/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage \
    ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0 build/appimagetool & downloads=($!)
fetch $github/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64 \
    2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d build/runtime & downloads+=($!)
fetch $github/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.14.11%2B20261215-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz \
    af8720bd1e0d71d84f3da6cbf0d8ac93fc1bc381e868f173c880a3f134bd0b19 build/python.tar.gz & downloads+=($!)

# PySide6, less what the app does not use
python3 -m pip install --quiet --disable-pip-version-check --target build/vendor --no-deps --no-compile \
    --only-binary=:all: --platform manylinux_2_34_x86_64 --python-version 3.11 \
    PySide6_Essentials==6.12.1 shiboken6==6.12.1
cp packaging/VENDOR.txt build/vendor/README.txt
rm -r build/vendor/bin
(
    cd build/vendor/PySide6
    find . -maxdepth 1 -mindepth 1 ! -name '*.py' ! -name 'libpyside6.abi3.so*' ! -name Qt \
        $(printf '! -name %s.abi3.so ' QtCore QtDBus QtGui QtNetwork QtSvg QtWidgets) -exec rm -r {} +
    cd Qt
    rm -r qml translations metatypes libexec
    rm -r plugins/{designer,egldeviceintegrations,printsupport,qmltooling,sqldrivers,vectorimageformats}
    rm -r plugins/{wayland-graphics-integration-server,platforms/libqeglfs.so,imageformats/libqpdf.so}
    rm plugins/platforminputcontexts/libqtvirtualkeyboardplugin.so
    rm lib/libQt6{Concurrent,Designer,EglFS,EglFs,Help,Labs,Lottie,PrintSupport,Qml,Quick,Sql,Test,UiTools,Xml}*
    rm lib/libQt6Wayland*Compositor*
)
for pid in "${downloads[@]}"; do wait "$pid"; done  # one at a time, so that a failed one ends the build

nfpm() {  # FORMAT ARCH
    docker run --rm -u "$(id -u):$(id -g)" -v "$PWD:/w" -w /w -e VERSION -e ARCH="$2" \
        goreleaser/nfpm:v2.49.2@sha256:e99e1949b642d2062086ad5d26e83259ff063ee5e05d7dfec2d031af6d3e9c61 \
        package --config packaging/nfpm.yaml --packager "$1" --target dist/
}
nfpm deb amd64
nfpm rpm all
nfpm archlinux all

# The AppImage also brings Python, and the X11 libraries that not every desktop has
dir=build/AppDir
mkdir -p $dir/usr/share
cp -r build/app $dir/usr/share/starvpn
cp -r build/vendor $dir/usr/share/starvpn/vendor
install -m755 packaging/AppRun $dir/
install -m644 starvpn.desktop starvpn.svg LICENSE $dir/
tar -xzf build/python.tar.gz -C $dir
rm -rf $dir/python/{include,share} $dir/python/lib/{tcl,tk,itcl,thread}* \
    $dir/python/lib/python3.14/{ensurepip,idlelib,tkinter,turtledemo,site-packages}
docker run --rm -v "$PWD/$dir/usr/share/starvpn/vendor/PySide6/Qt/lib:/out" debian:12 sh -ec "
    { apt-get update; apt-get install -y --no-install-recommends patchelf libxcb-cursor0 libxcb-icccm4 \
        libxcb-keysyms1 libxcb-xinerama0 libxcb-xkb1 libxkbcommon-x11-0; } > /tmp/log 2>&1 || { cat /tmp/log; exit 1; }
    cd /usr/lib/x86_64-linux-gnu
    for lib in libxcb-cursor.so.0 libxcb-icccm.so.4 libxcb-image.so.0 libxcb-keysyms.so.1 libxcb-render-util.so.0 \
        libxcb-util.so.1 libxcb-xinerama.so.0 libxcb-xkb.so.1 libxkbcommon.so.0 libxkbcommon-x11.so.0; do
        cp -L \$lib /out/
        patchelf --set-rpath '\$ORIGIN' /out/\$lib
        chown $(id -u):$(id -g) /out/\$lib
    done"
chmod +x build/appimagetool
ARCH=x86_64 build/appimagetool --appimage-extract-and-run --no-appstream --runtime-file build/runtime $dir \
    "dist/StarVPN-$VERSION-x86_64.AppImage" > build/appimagetool.log 2>&1 || { cat build/appimagetool.log; exit 1; }
ls -lh dist
