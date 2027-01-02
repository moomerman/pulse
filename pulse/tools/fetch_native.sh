#!/bin/sh
# Fetch the pinned wgpu-native, GLFW and miniaudio, verify them, and place static libraries and headers in vendor/.
# Usage: fetch_native.sh PACKAGE_DIR [TARGET]
#   TARGET: macos-arm64, macos-x86_64, linux-arm64, linux-x86_64 or windows-x86_64 (default: this machine)
# On Windows, run it from Git Bash. Libraries land in vendor/<os>/lib, so one checkout can hold several
# systems, but only one architecture of each.
set -eu
PKG=${1:?package dir}

case "$(uname -s)" in
    Darwin) HOST_OS=macos ;;
    Linux) HOST_OS=linux ;;
    MINGW* | MSYS* | CYGWIN*) HOST_OS=windows ;;
    *) HOST_OS=unknown ;;
esac
case "$(uname -m)" in
    arm64 | aarch64) HOST_ARCH=arm64 ;;
    *) HOST_ARCH=$(uname -m) ;;
esac
TARGET=${2:-$HOST_OS-$HOST_ARCH}

WGPU=https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1
GLFW=https://github.com/glfw/glfw/releases/download/3.5.1
MINIAUDIO=https://raw.githubusercontent.com/mackron/miniaudio/0.11.25/miniaudio.h
MINIAUDIO_SHA=ac7af4de748b7e26b777f37e01cee313a308a7296a3eb080e2906b320cc55c89
case "$TARGET" in
    macos-arm64)
        WGPU_ZIP=wgpu-macos-aarch64-release.zip
        WGPU_SHA=a5797a37b1adf720bcd5dcffb291edbbd5b7b14be0a3874c28e6393a655a7a3e
        GLFW_LIB=lib-arm64/libglfw3.a ;;
    macos-x86_64)
        WGPU_ZIP=wgpu-macos-x86_64-release.zip
        WGPU_SHA=8e2f7378548ddd0e2cf21e7d864dda46e953f0af724855a33778b85ead206d41
        GLFW_LIB=lib-x86_64/libglfw3.a ;;
    linux-arm64)
        WGPU_ZIP=wgpu-linux-aarch64-release.zip
        WGPU_SHA=015fcdf1dbae82e614a783cc38017e5399ae0927a889fe9b69c9b664bc61b47a ;;
    linux-x86_64)
        WGPU_ZIP=wgpu-linux-x86_64-release.zip
        WGPU_SHA=95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a ;;
    windows-x86_64)
        WGPU_ZIP=wgpu-windows-x86_64-msvc-release.zip
        WGPU_SHA=7e67d7445c42aeb85e30f88930fd8d7d83ee769e3390aeb1ada75ebf3cf78132
        # Built against the DLL C runtime (/MD), which is also what Blood links.
        GLFW_LIB=lib-vc2022/glfw3.lib ;;
    *) echo "fetch_native.sh: no pinned builds for $TARGET" >&2; exit 1 ;;
esac
OS=${TARGET%%-*}
case "$OS" in
    macos)
        GLFW_ZIP=glfw-3.5.1.bin.MACOS.zip
        GLFW_SHA=c927b1bb63bfbe97322d8ee2556aae8b7ec5b173bd9bcfd2b15c618bc4a3eaca ;;
    windows)
        GLFW_ZIP=glfw-3.5.1.bin.WIN64.zip
        GLFW_SHA=34c6766043e09ad9c6e88b5636a5f34d1f2857aae828768c5bf2016dc8821a93 ;;
    linux)
        # GLFW publishes no Linux builds, so this one is the source.
        GLFW_ZIP=glfw-3.5.1.zip
        GLFW_SHA=ea79bc5feffc254c87291980c2d0bce9acebb68c4983b79f961dcd2cb8a611a0
        if [ "$TARGET" != "$HOST_OS-$HOST_ARCH" ]; then
            echo "fetch_native.sh: GLFW for $TARGET is built from source, so run this on $TARGET" >&2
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
        echo "fetch_native.sh: checksum mismatch for $1: got ${got%% *}, want $2" >&2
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
fetch "$GLFW/$GLFW_ZIP" "$GLFW_SHA" glfw
download "$MINIAUDIO" "$MINIAUDIO_SHA" "$TMP/miniaudio.h"

LIB=$PKG/vendor/$OS/lib
mkdir -p "$LIB"
# Only the static libraries: with a shared one of the same name beside it, the linker would pick that.
case "$OS" in
    windows) cp "$TMP/wgpu/lib/wgpu_native.lib" "$LIB/" ;;
    *) cp "$TMP/wgpu/lib/libwgpu_native.a" "$LIB/" ;;
esac
if [ "$OS" = linux ]; then
    # X11 and Wayland are both on by default; GLFW loads their client libraries when it starts.
    # GLFW gives every table of Wayland's protocols a name of its own but this one, which Blood's ui has too since 0.0.29,
    # so the editor would not link.
    fractional=wp_fractional_scale_manager_v1_interface
    cmake -S "$TMP/glfw/glfw-3.5.1" -B "$TMP/build" -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF \
        -DGLFW_BUILD_X11=ON -DGLFW_BUILD_WAYLAND=ON -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
        -DCMAKE_C_FLAGS="-D$fractional=_glfw_$fractional" \
        -DGLFW_BUILD_EXAMPLES=OFF -DGLFW_BUILD_TESTS=OFF -DGLFW_BUILD_DOCS=OFF
    cmake --build "$TMP/build"
    cp "$TMP/build/src/libglfw3.a" "$LIB/"
else
    cp "$TMP/glfw/${GLFW_ZIP%.zip}/$GLFW_LIB" "$LIB/"
fi
# miniaudio is one file of C, with native/audio.c around it. It finds the system's sound libraries when it starts, so nothing
# else has to be linked.
case "$TARGET" in
    macos-arm64) cc -arch arm64 -mmacosx-version-min=11.0 -O2 -fPIC -I"$TMP" -c "$PKG/native/audio.c" -o "$TMP/audio.o" ;;
    macos-x86_64) cc -arch x86_64 -mmacosx-version-min=11.0 -O2 -fPIC -I"$TMP" -c "$PKG/native/audio.c" -o "$TMP/audio.o" ;;
    linux-*) cc -O2 -fPIC -I"$TMP" -c "$PKG/native/audio.c" -o "$TMP/audio.o" ;;
    windows-*) clang --target=x86_64-pc-windows-msvc -D_DLL -D_MT -O2 -I"$TMP" -c "$PKG/native/audio.c" -o "$TMP/audio.o" ;;
esac
if [ "$OS" = windows ]; then
    llvm-ar rcs "$LIB/pulse_audio.lib" "$TMP/audio.o"
else
    rm -f "$LIB/libpulse_audio.a"
    ar rcs "$LIB/libpulse_audio.a" "$TMP/audio.o"
fi
# The headers are the same for every target, but the Windows zip has CRLF line endings.
mkdir -p "$PKG/vendor/include/webgpu"
for h in webgpu.h wgpu.h; do tr -d '\r' <"$TMP/wgpu/include/webgpu/$h" >"$PKG/vendor/include/webgpu/$h"; done
echo "vendored wgpu-native v29.0.1.1, GLFW 3.5.1 and miniaudio 0.11.25 for $TARGET into $LIB"
