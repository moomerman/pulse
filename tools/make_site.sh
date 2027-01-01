#!/bin/sh
# Makes the site with the games to play in a browser: site/index.html, and each game that it links to in a folder of its own.
# The workflow Site puts it on GitHub Pages after every change of main. It writes to OUT, and to share/ of the games.
#
# usage: sh tools/make_site.sh OUT
set -eu
cd "$(dirname "$0")/.."
out=${1:?usage: sh tools/make_site.sh OUT}
mkdir -p "$out"
cp site/* "$out/"

# The games are those of the links, so that the page cannot name one that is not there.
games=$(sed -n 's|.*<a href="\([a-z_]*\)/".*|\1|p' site/index.html)
[ -n "$games" ] || { echo "site/index.html links to no game" >&2; exit 1; }

pids=
for game in $games; do
    python3 pulse/tools/share_game.py "examples/$game" web >"$out/$game.log" 2>&1 &
    pids="$pids $!"
done
failed=
for pid in $pids; do wait "$pid" || failed=yes; done
for game in $games; do cat "$out/$game.log"; rm "$out/$game.log"; done
[ -z "$failed" ] || { echo "a game did not build" >&2; exit 1; }
for game in $games; do
    rm -rf "${out:?}/$game"
    cp -R "examples/$game/share/web" "$out/$game"
done
