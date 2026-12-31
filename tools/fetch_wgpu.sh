#!/bin/sh
# Fetch the pinned wgpu-native release, verify it, and place the static lib + headers in vendor/.
# Usage: fetch_wgpu.sh PACKAGE_DIR
set -eu
URL=https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1/wgpu-macos-aarch64-release.zip
SHA=a5797a37b1adf720bcd5dcffb291edbbd5b7b14be0a3874c28e6393a655a7a3e
PKG=${1:?package dir}
TMP=$(mktemp -d)
curl -fsSL -o "$TMP/wgpu.zip" "$URL"
echo "$SHA  $TMP/wgpu.zip" | shasum -a 256 -c -
mkdir "$TMP/x"; unzip -q "$TMP/wgpu.zip" -d "$TMP/x"
mkdir -p "$PKG/vendor/lib" "$PKG/vendor/include"
# Only the .a: if the .dylib is also on the search path ld prefers it, and then there is no usable rpath.
cp "$TMP/x/lib/libwgpu_native.a" "$PKG/vendor/lib/"
cp -R "$TMP/x/include/webgpu" "$PKG/vendor/include/"
echo "vendored into $PKG/vendor (temp files left in $TMP)"
