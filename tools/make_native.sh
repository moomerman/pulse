#!/bin/sh
# Makes the archive with the native libraries of one system, which Blood downloads when somebody builds a game: pulse/package.blood
# names them by address and checksum. The workflow "Native libraries" runs this for every system and puts them in a release.
#
# usage: sh tools/make_native.sh OUT [TARGET]    makes OUT/pulse-native-TARGET.tar.gz
#
#   TARGET: macos-arm64, macos-x64, linux-arm64, linux-x64, windows-x64 or wasm32-unknown (default: this machine)
#
# In it are lib/, with wgpu-native and GLFW as static libraries, include/, with the headers of wgpu-native and miniaudio, and
# LICENCES.txt. For a browser there are only the headers: Blood wants an archive for each system, and there is nothing to link.
#
# After changing anything here count NATIVE up, and after a version also run tools/native_licences.py. Once that is merged, the
# workflow makes the release, and its notes have the checksums for pulse/package.blood.
set -eu
NATIVE=1
WGPU_VERSION=29.0.1.1
GLFW_VERSION=3.5.1
MINIAUDIO_VERSION=0.11.25

root=$(cd "$(dirname "$0")/.." && pwd)
OUT=${1:?usage: sh tools/make_native.sh OUT [TARGET]}
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)

case "$(uname -s)" in
    Darwin) HOST_OS=macos ;;
    Linux) HOST_OS=linux ;;
    MINGW* | MSYS* | CYGWIN*) HOST_OS=windows ;;
    *) HOST_OS=unknown ;;
esac
case "$(uname -m)" in
    arm64 | aarch64) HOST_ARCH=arm64 ;;
    x86_64) HOST_ARCH=x64 ;;
    *) HOST_ARCH=$(uname -m) ;;
esac
TARGET=${2:-$HOST_OS-$HOST_ARCH}

WGPU=https://github.com/gfx-rs/wgpu-native/releases/download/v$WGPU_VERSION
GLFW=https://github.com/glfw/glfw/releases/download/$GLFW_VERSION
MINIAUDIO=https://raw.githubusercontent.com/mackron/miniaudio/$MINIAUDIO_VERSION/miniaudio.h
MINIAUDIO_SHA=ac7af4de748b7e26b777f37e01cee313a308a7296a3eb080e2906b320cc55c89
case "$TARGET" in
    macos-arm64)
        WGPU_ZIP=wgpu-macos-aarch64-release.zip
        WGPU_SHA=a5797a37b1adf720bcd5dcffb291edbbd5b7b14be0a3874c28e6393a655a7a3e
        GLFW_LIB=lib-arm64/libglfw3.a ;;
    macos-x64)
        WGPU_ZIP=wgpu-macos-x86_64-release.zip
        WGPU_SHA=8e2f7378548ddd0e2cf21e7d864dda46e953f0af724855a33778b85ead206d41
        GLFW_LIB=lib-x86_64/libglfw3.a ;;
    linux-arm64)
        WGPU_ZIP=wgpu-linux-aarch64-release.zip
        WGPU_SHA=015fcdf1dbae82e614a783cc38017e5399ae0927a889fe9b69c9b664bc61b47a ;;
    linux-x64)
        WGPU_ZIP=wgpu-linux-x86_64-release.zip
        WGPU_SHA=95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a ;;
    windows-x64)
        WGPU_ZIP=wgpu-windows-x86_64-msvc-release.zip
        WGPU_SHA=7e67d7445c42aeb85e30f88930fd8d7d83ee769e3390aeb1ada75ebf3cf78132
        # Built against the DLL C runtime (/MD), which is also what Blood links.
        GLFW_LIB=lib-vc2022/glfw3.lib ;;
    wasm32-unknown)
        # Any of them, for the headers.
        WGPU_ZIP=wgpu-linux-x86_64-release.zip
        WGPU_SHA=95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a ;;
    *) echo "make_native.sh: no pinned builds for $TARGET" >&2; exit 1 ;;
esac
OS=${TARGET%%-*}
case "$OS" in
    macos)
        GLFW_ZIP=glfw-$GLFW_VERSION.bin.MACOS.zip
        GLFW_SHA=c927b1bb63bfbe97322d8ee2556aae8b7ec5b173bd9bcfd2b15c618bc4a3eaca ;;
    windows)
        GLFW_ZIP=glfw-$GLFW_VERSION.bin.WIN64.zip
        GLFW_SHA=34c6766043e09ad9c6e88b5636a5f34d1f2857aae828768c5bf2016dc8821a93 ;;
    linux)
        # GLFW publishes no Linux builds, so this one is the source.
        GLFW_ZIP=glfw-$GLFW_VERSION.zip
        GLFW_SHA=ea79bc5feffc254c87291980c2d0bce9acebb68c4983b79f961dcd2cb8a611a0
        if [ "$TARGET" != "$HOST_OS-$HOST_ARCH" ]; then
            echo "make_native.sh: GLFW for $TARGET is built from source, so run this on $TARGET" >&2
            exit 1
        fi ;;
esac

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

# download URL SHA256 FILE
download() {
    curl -fsSL --retry 3 -o "$3" "$1"
    if command -v sha256sum >/dev/null 2>&1; then got=$(sha256sum "$3"); else got=$(shasum -a 256 "$3"); fi
    if [ "${got%% *}" != "$2" ]; then
        echo "make_native.sh: checksum mismatch for $1: got ${got%% *}, want $2" >&2
        exit 1
    fi
}
# fetch URL SHA256 NAME: unpacks the zip into $TMP/NAME
fetch() {
    download "$1" "$2" "$TMP/$3.zip"
    mkdir "$TMP/$3"
    unzip -q "$TMP/$3.zip" -d "$TMP/$3"
}
fetch "$WGPU/$WGPU_ZIP" "$WGPU_SHA" wgpu
download "$MINIAUDIO" "$MINIAUDIO_SHA" "$TMP/miniaudio.h"

made=$TMP/pulse-native-$TARGET
mkdir -p "$made/include/webgpu"
cp "$root/pulse/native/LICENCES.txt" "$made/"
cp "$TMP/miniaudio.h" "$made/include/"
# The headers are the same for every target, but the Windows zip has CRLF line endings.
for h in webgpu.h wgpu.h; do tr -d '\r' <"$TMP/wgpu/include/webgpu/$h" >"$made/include/webgpu/$h"; done

if [ "$OS" != wasm32 ]; then
    fetch "$GLFW/$GLFW_ZIP" "$GLFW_SHA" glfw
    mkdir "$made/lib"
    # Only the static libraries: with a shared one of the same name beside it, the linker would pick that.
    case "$OS" in
        windows) cp "$TMP/wgpu/lib/wgpu_native.lib" "$made/lib/" ;;
        *) cp "$TMP/wgpu/lib/libwgpu_native.a" "$made/lib/" ;;
    esac
    if [ "$OS" = linux ]; then
        # X11 and Wayland are both on by default; GLFW loads their client libraries when it starts.
        # GLFW gives every table of Wayland's protocols a name of its own but this one, which Blood's ui has too since 0.0.29,
        # so the editor would not link.
        fractional=wp_fractional_scale_manager_v1_interface
        cmake -S "$TMP/glfw/glfw-$GLFW_VERSION" -B "$TMP/build" -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF \
            -DGLFW_BUILD_X11=ON -DGLFW_BUILD_WAYLAND=ON -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
            -DCMAKE_C_FLAGS="-D$fractional=_glfw_$fractional" \
            -DGLFW_BUILD_EXAMPLES=OFF -DGLFW_BUILD_TESTS=OFF -DGLFW_BUILD_DOCS=OFF
        cmake --build "$TMP/build"
        cp "$TMP/build/src/libglfw3.a" "$made/lib/"
    else
        cp "$TMP/glfw/${GLFW_ZIP%.zip}/$GLFW_LIB" "$made/lib/"
    fi
fi

archive=$OUT/pulse-native-$TARGET.tar.gz
tar -cf - -C "$TMP" "pulse-native-$TARGET" | gzip -9n >"$archive"
if command -v sha256sum >/dev/null 2>&1; then sha256sum "$archive"; else shasum -a 256 "$archive"; fi
