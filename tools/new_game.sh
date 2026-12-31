#!/bin/sh
# Makes a game project from templates/game, which the editor can open at once. It can be anywhere.
#
# usage: sh tools/new_game.sh PATH
#
# The last part of PATH is the game's name. The project is a workspace of its own, with copies of pulse, wire and player in
# engine/, because Blood takes only packages inside the workspace.
set -eu

fail() { echo "new_game.sh: $1" >&2; exit 1; }

[ $# = 1 ] || fail "usage: sh tools/new_game.sh PATH"
root=$(cd "$(dirname "$0")/.." && pwd)
path=$1
name=$(basename "$path")
echo "$name" | LC_ALL=C grep -Eq '^[a-z][a-z0-9_]*$' || fail "\"$name\" cannot be a package's name: use small letters, digits and _, with a letter first"
case $name in
    pulse|wire|player|image|std|cli|bind|abi|wgpu|glfw|starter|engine|test|main) fail "\"$name\" is taken: choose another name" ;;
esac
[ ! -e "$path" ] || fail "$path is there already"
[ -d "$root/pulse/vendor" ] || fail "fetch the native libraries first: sh pulse/tools/fetch_native.sh pulse"

mkdir -p "$(dirname "$path")"
# On macOS a clone takes no room.
copy=-R
[ "$(uname)" != Darwin ] || copy=-Rc
mkdir "$path"
cp "$copy" "$root/templates/game/." "$path/"
rm -rf "$path/.editor" "$path/.blood" "$path/starter" "$path"/web/*.wasm
mkdir "$path/engine"
for part in pulse wire player; do cp "$copy" "$root/$part" "$path/engine/$part"; done
rm -f "$path/engine/player/player"

for file in "$path"/package.blood "$path"/AGENTS.md "$path"/.gitignore "$path"/web/index.html "$path"/src/*.blood; do
    sed -e "s#\.\./\.\./\.\./pulse#../engine/pulse#g" -e "s#\.\./\.\./pulse#engine/pulse#g" -e "s#templates/game/assets#assets#g" \
        -e "s#@EDITOR@#$root/editor/editor#g" -e "s#starter#$name#g" "$file" > "$file.new"
    mv "$file.new" "$file"
done
printf '/// The game, and copies of the packages that it is made with.\nWorkspace { members: [".", "engine/*"] }\n' > "$path/workspace.blood"
(cd "$path" && blood pkg lock && blood check)
echo "made $path. Open it with: $root/editor/editor $path"
