# Changes

Each version is a tag, which a game names to have just that one: see [A game of its own](README.md#in-a-package-of-its-own). While they begin with 0, a new second number may ask for changes in a game, and a new third one does not. What to change is said here.

## The next one

- `w.show_pointer(false)` hides the mouse's pointer over the game.

## 0.1.0

The first version with a number. It has all that README.md tells of.

- A game takes Pulse in as a Git submodule at a tag, and `tools/new_game.sh` sets that up. Before, each had a copy of the folders.
- Blood downloads wgpu-native, GLFW and miniaudio by itself when it builds a game. `pulse/tools/fetch_native.sh` is gone, and a folder `pulse/vendor` from it can be deleted.
- Pulse is under the MIT licence. A Mac app that `share_game.py` makes has the licences of everything in it.

To change a game that has a copy: delete the copy, and follow [Taking Pulse in](README.md#in-a-package-of-its-own).
