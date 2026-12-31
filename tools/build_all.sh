#!/bin/sh
# Builds what `blood check` and `blood test` do not link: every example and the template, natively and for a browser, the
# editor, and the demo's code for the other systems. The checks on pull requests run it. It writes only to OUT.
#
# usage: sh tools/build_all.sh OUT [native]
#
# With `native`, only what runs on this system: that needs no wasm-ld.
set -eu
cd "$(dirname "$0")/.."
out=${1:?usage: sh tools/build_all.sh OUT [native]}
only=${2:-all}
mkdir -p "$out"

failed=
# build NAME ARGUMENTS...: goes on after a failure, to report all of them at once.
build() {
    name=$1
    shift
    if blood build "$@" >"$out/$name.log" 2>&1; then echo "ok    $name"; else
        echo "FAIL  $name: blood build $*"
        cat "$out/$name.log"
        failed="$failed $name"
    fi
}
web() { build "$1.wasm" "$2.web" --target wasm32-unknown-unknown --emit cdylib -o "$out/$1.wasm"; }

for file in examples/*/package.blood templates/*/package.blood; do
    folder=$(dirname "$file")
    name=$(basename "$folder")
    [ "$folder" != templates/game ] || name=starter
    build "$name" "$name.main" -o "$out/$name"
    [ "$only" = native ] || web "$name" "$name"
done
build editor editor.main --release -o "$out/editor"
build watch watch.main -o "$out/watch"
if [ "$only" != native ]; then
    web sprites-embedded sprites.embedded
    # Mistakes in the code for another system show only when it is compiled for that. Linking needs the system itself.
    for target in macos-arm64 linux-x64 windows-x64; do
        build "demo-$target" demo.main --target "$target" --emit ir -o "$out/demo-$target"
    done
fi
[ -z "$failed" ] || { echo "did not build:$failed" >&2; exit 1; }
