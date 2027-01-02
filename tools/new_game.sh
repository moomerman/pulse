#!/bin/sh
# Makes a game project from templates/game, which the editor can open at once. It can be anywhere.
#
# usage: sh tools/new_game.sh PATH
#
# The last part of PATH is the game's name. The project is a workspace and a Git repository of its own, unless PATH is in one. Pulse is
# in engine/, as a submodule at the version that is checked out here: README.md says why it is none of Blood's packages.
set -eu

fail() { echo "new_game.sh: $1" >&2; exit 1; }

[ $# = 1 ] || fail "usage: sh tools/new_game.sh PATH"
root=$(cd "$(dirname "$0")/.." && pwd)
path=$1
address=https://github.com/moomerman/pulse.git
name=$(basename "$path")
echo "$name" | LC_ALL=C grep -Eq '^[a-z][a-z0-9_]*$' || fail "\"$name\" cannot be a package's name: use small letters, digits and _, with a letter first"
case $name in
    pulse|wire|player|image|std|cli|bind|abi|wgpu|glfw|starter|engine|test|main) fail "\"$name\" is taken: choose another name" ;;
esac
[ ! -e "$path" ] || fail "$path is there already"
at=$(git -C "$root" rev-parse HEAD 2>/dev/null) || fail "$root is no Git repository, so the game cannot name a version of it"
[ -z "$(git -C "$root" status --porcelain pulse wire player)" ] || echo "new_game.sh: the game gets Pulse as it was last committed, without your changes since" >&2

mkdir -p "$(dirname "$path")"
mkdir "$path"
cp -R "$root/templates/game/." "$path/"
rm -rf "$path/.editor" "$path/.blood" "$path/starter" "$path"/web/*.wasm

for file in "$path"/package.blood "$path"/AGENTS.md "$path"/.gitignore "$path"/web/index.html "$path"/src/*.blood; do
    sed -e "s#\.\./\.\./\.\./pulse#../engine/pulse#g" -e "s#\.\./\.\./pulse#engine/pulse#g" -e "s#templates/game/assets#assets#g" \
        -e "s#@EDITOR@#$root/editor/editor#g" -e "s#starter#$name#g" "$file" > "$file.new"
    mv "$file.new" "$file"
done
printf '/// The game, and Pulse, which it is made with.\nWorkspace { members: [".", "engine/pulse", "engine/wire", "engine/player"] }\n' > "$path/workspace.blood"

# From here, so that it needs no network, and with the address for everybody else.
git -C "$path" rev-parse --git-dir >/dev/null 2>&1 || git -C "$path" init -q
git clone -q --no-checkout "$root" "$path/engine" 2>/dev/null
git -C "$path/engine" checkout -q --detach "$at"
git -C "$path/engine" remote set-url origin "$address"
(cd "$path" && git submodule --quiet add "$address" engine && git submodule --quiet absorbgitdirs engine)
(cd "$path" && blood pkg lock && blood check)
version=$(git -C "$root" describe --tags --exact-match --match 'v*' 2>/dev/null || echo "$at, which is no version with a number: git -C engine checkout one before you give the game to others")
echo "made $path, with Pulse $version"
echo "Open it with: $root/editor/editor $path"
