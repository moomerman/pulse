#!/bin/sh
# Prints the folder where Blood has unpacked the native libraries for this machine, and has it download them first if need be. Their
# headers are in include/: the generators of the bindings read them, and on Linux the editor is built with them (see README.md).
#
# usage: sh tools/native_path.sh
set -eu
cd "$(dirname "$0")/.."
case "$(uname -s)" in Darwin) os=macos ;; Linux) os=linux ;; *) os=windows ;; esac
case "$(uname -m)" in arm64 | aarch64) arch=arm64 ;; *) arch=x64 ;; esac
sum=$(sed -n "s/.*target: \"$os-$arch\".*sha256: \"\([0-9a-f]*\)\".*/\1/p" pulse/package.blood)
[ -n "$sum" ] || { echo "native_path.sh: pulse/package.blood has no libraries for $os-$arch" >&2; exit 1; }
blood pkg fetch >&2
path=${BLOOD_PKG_CACHE:-$HOME/.cache/blood/v1/pkgs}/native/$sum
[ -d "$path/include" ] || { echo "native_path.sh: Blood has not put them in $path" >&2; exit 1; }
echo "$path"
