This is a game, `starter`, written in Blood with the library `pulse`, which is in `engine/pulse`. Run every command in this folder.
Run `blood guide` for the language, `blood guide std` for the standard library, and `blood map --sig 'pulse.*' | grep pub` for all that `pulse` offers. `engine/pulse/src/pulse/readme_tests.blood` has short examples of most of it.
The game is `src/game.blood`. Split it into more files of `namespace starter` when it grows. `src/hot.blood`, `src/web.blood` and `src/main.blood` only run it, and stay as they are.

## After a change

`blood check` finds mistakes, in a second.
`blood test starter` runs the game's own tests. Without the name it also runs those of the engine, which open windows.
Look at a picture before you say that something looks right: `blood build starter.main -o starter && ./starter --snapshot /tmp/a.png --time 3` plays three seconds with nobody at the keys, without a window.
The editor can play it without a window too, with keys and the mouse, and says how the build went and whether the game died: `@EDITOR@ . --offscreen --do "until running; down right; wait 30; up right; screenshot /tmp/b.png; print"`. `--do help` lists what else it can do.
Never open a window that nobody closes: `./starter` needs `--frames N`, and so does the editor.
If the user has the editor open, it builds and shows every change that you save, and the game goes on where it was. So save only what compiles, if you can.

## State and art

Everything that changes while the game runs is in `State`, and nothing else is: the editor saves it as text and puts it into the next build. A test can start from any `State` too.
Every field of `State` needs a default. A state that was saved before the field was there gets it, and without one the state is lost when you add the field.
A struct or enum inside `State` needs `@derive(std.Json)`, and its new fields defaults as well.
Renaming a field, or changing its type, loses its value. That is fine while you work on the game.
Textures and sounds never go in `State`. They are fields of `World`, loaded in `World.new`, which runs again whenever a build or its assets are loaded.
Random numbers come from something in `State`, as `dropped` does here: then a test, and a game that goes on from a snapshot, see the same.

## Rules of pulse

`update` changes the game, once for each picture; `dt` is the time since the last one, in seconds. Multiply speeds with it.
`draw` only draws. It may run at any time, twice, or right after `load`, so it never changes anything or decides anything.
Units are points, with y down, and `Vec2`, `Rect` and `dt` are `f32`. `Window.time` is an `f64`.
A new file in `assets/` goes in `ASSETS` too, by its name, unless a `.scene`, `.sprite` or `.sound` file names it: it comes with that. Only PNG pictures can be drawn. The editor shows a picture as soon as it is saved, and other assets too.
A picture with frames gets a `.sprite` file beside it: `assets.sprite("cat.sprite")?` in `World.new`, and `c.sprite(g.cat, at, play: "walk", time: g.state.time)` in `draw`. `engine/pulse/src/pulse/sprite.blood` begins with what is in such a file. The user can draw it in the editor, or make it from a photo, which saves every stroke: read these files again before you change them.
A place with walls, or with many things in it, can be a scene: `assets.scene("cave.scene")?` in `World.new`, `c.scene(g.cave, time: g.state.time)` in `draw`, and `g.cave.slide(box, step)` for whatever must not go through walls. A tile with `"solid": true` is a wall, and one with `"ledge": true` only holds what comes down on it; a sprite in the scene may be `solid` or a `ledge` as well, such as a door or a raft; somebody stands on something if `g.cave.slide(box, .{ x: 0.0, y: 1.0 }).y < 0.5`. `engine/pulse/src/pulse/scene.blood` begins with what is in such a file, and its tiles are the animations of a `.sprite` file. If the player moves somebody in it, do not write that first: `"does": [{ "use": "walker", "speed": 150 }]` in the file, or `platformer` with a `jump`, does it with keys, a gamepad, the mouse and fingers, and the user can move its settings in the editor. It needs `pub actors: pulse.Actors = pulse.Actors {}` in `State`, `g.state.actors.update(mut g.cave, w, dt)` in `update` and `g.state.actors.arrange(mut g.cave)` at the end of `load`, each once. `engine/pulse/src/pulse/behaviours.blood` has all settings, and what to do for a behaviour of the game's own. What else moves in it is in `State` too: put it into the scene with `edit` after each update and in `load`.
A game is played with keys, a gamepad or a finger, and `w.controls()` says which was used last. `w.pads.direction()` is where the player pushes and `w.pads.pressed(.South)` the lowest button. `w.touches` has the fingers, the first of which is also `w.mouse`; `pulse.TouchStick` is a stick on the screen. `engine/pulse/src/pulse/pads.blood` and `touches.blood` have the rest.
Darkness is a `c.lights(NIGHT) { mut c => ... }` block after all that it is to cover and before the points and texts: everything drawn in it is light, above all `c.glow(at, radius, color)`. With `g.cave.seen_from(at, radius, 8.0)` as a fourth argument the solid tiles of a scene throw shadows, and `g.cave.sees(from, to)` tells `update` whether a wall is between two points. Keep the colour of the night light enough to see where the floor is.

A shader makes a sprite glow, freeze, bend or crumble. `pulse` has `outline`, `flash`, `sway`, `dissolve`, `shine`, `ghost`, `wobble`, `water` and, for the whole picture, `dusk`, `vignette`, `crt` and `iris`, and one of the game's own is a file `assets/frost.wgsl`, which `engine/pulse/src/pulse/shader.blood` begins with; `engine/pulse/src/pulse/internal/shaders.blood` has all of `pulse`'s to learn from. Load it with `assets.shader("frost.wgsl")?` or `assets.shader("outline")?` in `World.new` and draw in `c.shade(g.frost.with("amount", g.state.cold), time: g.state.time) { mut c => ... }`, or give it to a sprite in a `.scene` file: `"shader": { "use": "frost.wgsl", "amount": 0.4 }`. A tile has the same `shader` in its animation in the `.sprite` file, so all water on all maps moves; a pattern made of `thing.place` runs over its tiles without a seam. The whole picture goes through a shader with `c.shade_picture(g.dusk, time: g.state.time)` after what it is for and before the points and texts, or with `"shaders": [{ "use": "dusk" }]` beside `things` in the `.scene` file; such a one has `// for: picture`, and counts in points. Its comments are its settings, so keep them in that form. `pixel(at)` is the only way to read the picture. For pixel art use `floor(at)` in patterns, or they cut its pixels in pieces. A mistake is told with its line, by a snapshot and by the editor's `print`, which tries every `.wgsl` file in `assets`. A shader that is right still wants a look at a snapshot. In the editor the user sees each version as soon as you save it, on the sprite or tile that is chosen under Arrange, and can put any shader of `assets` on a sprite or a tile there and move its settings: so give a setting to whatever they may want more or less of, with a range in which every value looks right, and say in the first line what the shader does. The user's choices are in the `.scene` file, and those for tiles in the `.sprite` file: read it again before you change it.
A sound is a WAV, MP3 or FLAC file, or a `.sound` file, which says how a recording is played or is an effect made of a few numbers, as `caught.sound` here: `assets.sound("caught.sound")?` in `World.new`, and `w.sounds.play(g.caught)` in `update`. `w.sounds.music(g.tune)` may be called in every update. `engine/pulse/src/pulse/sound.blood` and `effect.blood` begin with what is in such a file. You cannot hear it, so ask the user whether it sounds right.
Test rules of the game with `pulse.Headless`, as `src/game_tests.blood` does: send keys, run some updates, look at `h.game.state`, and at `h.played()` for the names of the sounds.

## What not to do

Do not change anything in `engine/`: it is the repository of Pulse at one version, as a Git submodule. If `pulse` lacks something, say so. If the folder is empty, `git submodule update --init` fills it.
For another version: `git -C engine fetch --tags && git -C engine checkout v0.2.0`, then `blood pkg lock`, and commit `engine` with `package.lock`. `engine/CHANGELOG.md` says what to change in the game. Only do that when the user asks for it.
Do not add an `entry` to `package.blood`, nor a second `@export`.
Do not use `std.sys` in `update`: files, clocks and the network are not there in a browser. The time is `w.time()`.

## In a browser

`blood build starter.web --target wasm32-unknown-unknown --emit cdylib -o web/starter.wasm`, then `python3 -m http.server 8000 --bind 127.0.0.1` and http://127.0.0.1:8000/web/. It needs `wasm-ld`.

## To give it away

`python3 engine/pulse/tools/share_game.py .` makes `share/`: a folder and a zip for any web host, and on a Mac an app and a zip of it. It takes the name from the `<title>` of `web/index.html`, and the icon from a square `icon.png` here, if there is one. Only the user puts it online.
