# wgpu

The start of a 2D game library in Blood, `pulse`, with examples: a [demo](#the-examples), a game, Thirst, a page of [textures](#textures), and Garden, a small game to [change while it runs](#changing-a-game-while-it-runs). It draws with [wgpu-native](https://github.com/gfx-rs/wgpu-native) in a GLFW window, and plays [sounds](#sound) with [miniaudio](https://miniaud.io). The same game also runs [in a browser](#in-a-browser), as WebAssembly on the browser's own WebGPU and Web Audio.

## Setup

[Blood](https://github.com/anomalyco/blood), in the version that `package.lock` names, and a C compiler. Nothing has to be fetched by hand: when `blood` builds something for the first time it downloads wgpu-native v29.0.1.1, GLFW 3.5.1 and the header of miniaudio 0.11.25 for the system that it builds for, 14 MB or so, from [this repository's releases](https://github.com/moomerman/pulse/releases), and keeps them for all projects. `pulse/package.blood` has their checksums. `blood` also fetches the one package that `pulse` needs, its own `image`, which reads and writes PNG files.

To make a game, go on to [A game of its own](#in-a-package-of-its-own); what follows is for this repository.

The libraries are linked statically, so the program needs only libraries that come with the system.

| System | Also needed | Status |
|---|---|---|
| macOS arm64 | Xcode command line tools | Built, tested and run |
| macOS x86_64 | the same | Cross-built from arm64, not run |
| Linux arm64, X11 and Wayland | see below | Before `pulse`: built, tested and run in a Debian 13 container, on a software GPU. Since: compiled, not linked or run |
| Linux x86_64 | see below | Built, tested and run in an Ubuntu 24.04 cloud container, on a software GPU and under Xvfb. That GPU, llvmpipe, half fills the pixels just left of a clip and just above it, and the tests allow for that |
| Windows x86_64 | Visual Studio build tools | **Never linked with the real Windows SDK, never run** |

**Linux.** GLFW supports both X11 and Wayland. Sound goes to PulseAudio, ALSA or JACK, whichever is there when the program runs. On Debian or Ubuntu:

```sh
apt install clang lld curl                                            # to build
apt install xorg-dev libwayland-dev libxkbcommon-dev libxcb-randr0-dev libfreetype-dev libharfbuzz-dev libfontconfig-dev libdbus-1-dev   # for the editor too
apt install mesa-vulkan-drivers                                       # to run, unless you have a vendor's driver
```

The editor also needs Clang 19 or newer, and the headers of wgpu-native where Blood's `ui` looks for them: `mkdir -p /usr/local/include/webgpu && install -m 644 "$(sh tools/native_path.sh)"/include/webgpu/*.h /usr/local/include/webgpu/`. Ubuntu 24.04 has `clang-20` and `lld-20` beside its own Clang 18.

GLFW chooses Wayland or X11 when the program starts. Without a display, the demo's `--snapshot` still works; run the tests with `xvfb-run blood test`.

**Windows.** Cross-compiling with `blood build --target windows-x64` works up to linking, which needs the Windows SDK. The system libraries in `pulse/package.blood` were checked by linking against MinGW's import libraries, with the C runtime's start-up code stubbed out.

## The examples

The library is the package in `pulse/`, which has no program of its own. The examples are packages that use only `pulse` and `std`, as [a game elsewhere](#in-a-package-of-its-own) would. Run everything from the root of the repository:

```sh
blood check                     # the library and the examples
blood test                      # draws offscreen; a few tests briefly open a window, so it needs a display
```

Every pull request runs these on Linux and macOS, and also builds everything: see `.github/workflows/checks.yml`. `sh tools/build_all.sh /tmp/pulse-build` does the building on your own machine.

**The demo**, in `examples/demo`, is an animated scene. Space pauses, hold the left mouse button for a cursor, Escape quits.

```sh
blood build demo.main -o examples/demo/demo
examples/demo/demo
examples/demo/demo --frames 180                 # quits by itself
examples/demo/demo --snapshot out.png --time 1.5 --size 800x600     # or out.ppm
```

**Thirst**, in `examples/thirst`, is a game. A starved vampire wyrm hunts drops of blood in a crypt. Each drop travels down its body as a lump, and makes it longer when it reaches the tail. The walls let in daylight, which burns it, and it can bite itself. It gets faster as it feeds.

```sh
blood build thirst.main -o examples/thirst/thirst
examples/thirst/thirst
```

Arrow keys or WASD steer, Space or P pauses, Space starts again after the end, Escape quits. It also pauses when you go to another window. A gamepad steers with its stick or directional pad, and Start pauses. On a touch screen, swipe to steer; two fingers pause, and a tap goes on. `--seed N` puts the drops in the same places every time, `--frames N` quits by itself, and `--shots DIR` plays without a window and saves pictures: PPM files, or PNG with `--png`.

**Sprites**, in `examples/sprites`, shows what textures can do: sprites from a sheet, filters, tiles, blend modes, clips, and one that changes in every frame. Two of them are PNG files, in `examples/sprites/assets`, and two are made in code. Space pauses, Escape quits.

```sh
blood build sprites.main -o examples/sprites/sprites
examples/sprites/sprites
examples/sprites/sprites --snapshot out.png --time 1.5 --scale 2
blood build sprites.embedded.main -o examples/sprites/sprites-embedded   # the same with the files inside
```

`python3 -I tools/draw_sprites.py examples/sprites/assets` draws the files again, from the text in that script. After that, embed them again too: see [asset files](#asset-files).

**Garden**, in `examples/garden`, is a small game in the layout that [an editor](#changing-a-game-while-it-runs) expects: `game.blood`, and one file for each place where it runs. A bee flies with the arrow keys or WASD, a click plants a flower, and a flower in bloom gives nectar. A gamepad's stick moves the bee too, and its lowest button plants; on a touch screen a tap plants, and the bee flies to a finger. Both are [sprites](#sprites). There are [sounds](#sound) for planting, for nectar and for the wind. `python3 -I tools/draw_garden.py examples/garden/assets` draws the pictures and makes the wind.

```sh
blood build garden.main -o examples/garden/garden
examples/garden/garden
```

**Village**, in `examples/village`, is a place to walk around in, made of [a scene](#scenes-and-maps). Arrow keys, WASD, a gamepad or a thumb on a touch screen move the gardener, who looks for five apples; walls, fences, trees and water are in the way, and the pond is heard by those who come near. Everything that is there is in `assets/village.scene`: move an apple in it, or draw another path, and run it again. The apples shine now and then, and the ducks float in the water: [shaders](#shaders). `python3 -I tools/draw_village.py examples/village/assets` draws its pictures and makes the sound of the pond.

```sh
blood build village.main -o examples/village/village
examples/village/village
```

**Windfall**, in `examples/windfall`, is a whole game that grows out of the village. The wind took every apple, and they have to be home before dark. Arrow keys, WASD, a gamepad or a thumb move the gardener, whose basket holds five; an apple goes in when it is touched, and all of them come out at the crate beside the door. A full basket is slow, and geese come after it. P, Escape, Start or the button on a phone pauses. There are three places, each with a [scene](#scenes-and-maps) that says where its apples, its geese and its crate are, and up to three stars: for half of the apples, three quarters and all. Six stars open the last place, and the best day of each is kept. The title, the choice of a place, the pause, the settings, the end of a day and the numbers during one are [screens](#screens). The music is three [songs](#sound), and the third is for when it gets dark. The rules are in `src/day.blood`. `python3 -I tools/draw_windfall.py examples/windfall/assets` draws the geese, the basket, the crate, the sun and the stars; the small pictures of the places in `places.png` are pieces of the game's own. `python3 pulse/tools/share_game.py examples/windfall` makes [what players get](#sharing-a-game).

```sh
blood build windfall.main -o examples/windfall/windfall
examples/windfall/windfall
```

**In Bloom**, in `examples/bloom`, is a puzzle in thirty rooms, a Sokoban. Every potted plant wants to stand in the sun, and its flower opens there, but pots can only be pushed, and one at a time. Arrow keys, WASD, a gamepad or swipes walk, and so does a click on a place; Z takes back as many steps as you like, and R begins again. A flower wilts where its pot can never reach the sun any more. Three rooms ahead are open at any time, and one that is solved in the fewest pushes possible gets a golden flower. "Show me how" in the pause plays a solution. Each room is a [scene](#scenes-and-maps), `assets/level_01.scene` and so on, whose map has the pots and the gardener as tiles. After changing one, `python3 -I tools/solve_bloom.py examples/bloom` finds the fewest pushes again, and says if nobody can solve it. `python3 -I tools/draw_bloom.py examples/bloom/assets` draws the pictures.

```sh
blood build bloom.main -o examples/bloom/bloom
examples/bloom/bloom
```

**Mossback**, in `examples/mossback`, is a small colony sim. Five people live on the back of something large that walks to the sea. They eat, sleep, warm themselves and work as they see fit; you mark what is felled, choose what is built, and say who does what first. Everything can be done with the mouse or with fingers, and B, M, J, Space, 1 to 3 and WASD are quicker. What there is, from the berries to the blizzard, is in ten files that anybody can change: nine [tables](#tables), and `back.scene` with what grows where. The rules in `src/colony.blood` and `src/mind.blood` go in fixed steps from a seed and know nothing of pictures, and `src/steward.blood` plays by itself, for the tests and for the [tour](#time). `python3 -I tools/draw_mossback.py examples/mossback/assets` draws the pictures.

```sh
blood build mossback.main -o examples/mossback/mossback
examples/mossback/mossback --seed 3
```

**Tidelight**, in `examples/tidelight`, is a puzzle platformer in the dark. Something small carries a light up through a drowned lighthouse, to a lamp at the top that needs three lenses. X sets the light down and calls it back, and the place answers to that: some stones hold only what stands on them in the light and others only in the dark, crabs walk to it, and beside a moonstone it makes the tide rise. C blows a horn, which other things listen for. Arrow keys or WASD walk, Space jumps, Down drops through a ledge, and a gamepad or fingers do the same. There are fourteen rooms, twelve pearls that nobody has to find, and no numbers on the screen. The dark is a [`lights` block](#blending-and-clipping), with walls that throw shadows, and the gates, crabs and planks are [sprites and tiles that `slide` heeds](#scenes-and-maps). It goes on where one left. The rules are in `src/world.blood`, and a test looks for the keys that lead through every room. `python3 -I tools/draw_tidelight.py examples/tidelight/assets` draws its pictures and makes the sea and the wind.

```sh
blood build tidelight.main -o examples/tidelight/tidelight
examples/tidelight/tidelight
```

**Letters**, in `examples/letters`, is a page of [text](#text) in two fonts from files: in many languages, small and large, turning and zooming, and a menu that knows where the mouse is.

```sh
blood build letters.main -o examples/letters/letters
examples/letters/letters
examples/letters/letters --snapshot out.png --time 0.6 --scale 2
```

**In a browser**, all at once:

```sh
blood build demo.web --target wasm32-unknown-unknown --emit cdylib -o examples/demo/web/demo.wasm
blood build thirst.web --target wasm32-unknown-unknown --emit cdylib -o examples/thirst/web/thirst.wasm
blood build sprites.web --target wasm32-unknown-unknown --emit cdylib -o examples/sprites/web/sprites.wasm
blood build sprites.embedded.web --target wasm32-unknown-unknown --emit cdylib -o examples/sprites/web/sprites-embedded.wasm
blood build garden.web --target wasm32-unknown-unknown --emit cdylib -o examples/garden/web/garden.wasm
blood build village.web --target wasm32-unknown-unknown --emit cdylib -o examples/village/web/village.wasm
blood build windfall.web --target wasm32-unknown-unknown --emit cdylib -o examples/windfall/web/windfall.wasm
blood build bloom.web --target wasm32-unknown-unknown --emit cdylib -o examples/bloom/web/bloom.wasm
blood build mossback.web --target wasm32-unknown-unknown --emit cdylib -o examples/mossback/web/mossback.wasm
blood build tidelight.web --target wasm32-unknown-unknown --emit cdylib -o examples/tidelight/web/tidelight.wasm
blood build letters.web --target wasm32-unknown-unknown --emit cdylib -o examples/letters/web/letters.wasm
python3 -m http.server 8000 --bind 127.0.0.1
```

Then open <http://127.0.0.1:8000/examples/demo/web/>, or the same with `thirst`, `sprites`, `garden`, `village`, `windfall`, `bloom`, `mossback`, `tidelight` or `letters`. The page of `sprites` with `?embedded` after it runs the module that has the files inside. The whole repository is served because the pages share `pulse/web/host.js`.

## Writing a game

A game is a struct, a function that makes it, one that moves it on, and one that draws it. The library owns the loop:

```blood
namespace bat

@derive(Copy)
pub struct Bat {
    x: f32 = 400.0
    ball: pulse.Vec2 = pulse.Vec2 { x: 400.0, y: 100.0 }
    speed: pulse.Vec2 = pulse.Vec2 { x: 180.0, y: 240.0 }
}

fn Bat.paddle(b: Bat, height: f32) -> pulse.Rect { pulse.Rect.from_center(.{ x: b.x, y: height - 40.0 }, 120.0, 16.0) }

/// Moves the game on by `dt` seconds.
fn Bat.update(mut b: Bat, mut w: pulse.Window, dt: f32) {
    if w.keys.pressed(.Escape) { w.quit() }
    if w.keys.is_held(.Left) { b.x -= 400.0 * dt }
    if w.keys.is_held(.Right) { b.x += 400.0 * dt }
    if w.mouse.is_held(.Left) { b.x = w.mouse.position().x }

    b.ball = b.ball.add(b.speed.scale(dt))
    if b.ball.x < 0.0 { b.speed.x = 180.0 }
    if b.ball.x > w.width() { b.speed.x = -180.0 }
    if b.ball.y < 0.0 { b.speed.y = 240.0 }
    if b.paddle(w.height()).contains(b.ball) { b.speed.y = -240.0 }
    if b.ball.y > w.height() { b.ball = pulse.Vec2 { x: 400.0, y: 100.0 } }
}

impl pulse.Game for Bat {
    /// Draws it as it is.
    fn draw(b: Bat, mut c: pulse.Canvas) {
        c.clear(pulse.Color.hex(0x141a33))
        c.rect(b.paddle(c.height()), pulse.Color.hex(0xffc857))
        c.circle(b.ball, 8.0, pulse.Color.WHITE)
    }
}

pub fn main() fails { pulse.Error } {
    provide { std.Unsafe, pulse.Desktop } {
        let _ = pulse.run(.{ title: "Bat", width: 800.0, height: 600.0 }, { _ => Bat {} }, Bat.update)?
    }
}
```

`run` makes the game before it opens the window. The function for that gets the game's `pulse.Assets`: textures, and [files](#asset-files). This game needs none, so it is a closure that ignores them. `run` returns the game as its last update left it, also when the user closed the window. That is what the `let _` lets go of. `pulse/src/pulse/readme_tests.blood` keeps this example and those below compiling, and `examples/demo/src/demo.blood` is another.

**`update` changes the game, `draw` only reads it.** The loop calls `update` once and then `draw`, over and over. `draw` also runs on its own, whenever the picture is needed again: while the user drags an edge of the window, for instance. So anything `draw` needs, such as where the mouse is, `update` puts in the struct.

**`update` may use services and may fail.** `run` takes it as an argument, a function or a closure, so it can have `needs { std.sys.Clock }` or `fails { MyError }`; then the function that calls `run` needs or fails with the same. A failure closes the window. `draw` can do neither: a window callback has to find it by the game's type alone, so it is a trait function, and Blood allows those no `needs`.

**Errors.** `run` fails with a `pulse.Error`, which has a `kind`, `.Window`, `.Gpu`, `.Asset` or `.Image`, and a `message`. It also fails with whatever making the game does. Blood ends a program whose `main` lets one through, but prints only the name of its type. So a finished game catches it, and writes the message, which is what `"$e"` shows:

```blood
pub fn main() -> u8 {
    provide { std.sys.Host, std.Unsafe, pulse.Desktop } {
        try {
            let _ = pulse.run(.{ title: "Bat" }, { _ => Bat {} }, Bat.update)?
            0
        } catch { e => {
            std.sys.Stdio.eprintln("bat: $e")
            1
        } }
    }
}
```

With other errors to catch as well, the pattern is `pulse.Error { message, .. } =>`. The examples do that, and read their options with Blood's `cli`.

| `pulse.Window`, in `update` | |
|---|---|
| `keys.pressed`, `keys.released`, `keys.is_held` | `pulse.Key`: `.A`, `.Digit1`, `.Space`, `.Left`, `.LeftShift`, ... by place on a US keyboard |
| `keys.any_pressed`, `keys.any_held` | For an action with more than one key: `w.keys.any_pressed([.Up, .W])` |
| `keys.presses` | The keys pressed, first to last, when their order matters |
| `keys.text` | The text typed |
| `mouse.pressed`, `mouse.released`, `mouse.is_held` | `.Left`, `.Right`, `.Middle`, `.Back`, `.Forward` |
| `mouse.position`, `mouse.delta`, `mouse.scroll` | Points, and wheel steps |
| `pads`, `touches`, `controls` | [Gamepads, fingers, and which of them was used last](#gamepads-and-touch) |
| `width`, `height`, `scale`, `bounds` | Size in points, pixels per point, and all of it as a `Rect` |
| `textures.create`, `update`, `destroy`, `contains` | Pictures for `draw` to use, made or changed while the game runs: [textures](#textures) |
| `time`, `frame` | Seconds played, and updates before this one |
| `is_focused`, `lost_focus` | Whether the keyboard is the game's, and whether the user just went to another window |
| `quit`, `resize` | After this update. The close button also ends `run` |

"Pressed", "released", "presses", "delta", "scroll", "text" and "lost" mean since the last update. A key pressed and released between two updates is held for one update. Key repeats are not reported.

A game that should wait for its player pauses itself: see [time](#time).

| `pulse.Canvas`, in `draw` | |
|---|---|
| `clear(color)` | A picture starts out black. Also drops the transform, blend mode and clip, for the rest of its block |
| `rect(rect, color)`, `circle(center, radius, color)`, `line(p, q, thickness, color)` | |
| `triangle(p, q, r, color)`, `quad(p, q, r, s, color)` | |
| `gradient_rect(rect, top, bottom)`, `gradient_quad(p, q, r, s, start, end)` | |
| `image(texture, rect)` | [Textures](#textures), with options |
| `image_quad(texture, corners, source, tint)`, `image_triangle(...)` | The same for any four or three points |
| `sprite(sprite, at)` | [Sprites](#sprites): pictures with frames and animations, with options |
| `text(text, at, size, color)` | [Text](#text), with options |
| `transform(transform) { mut c => ... }` | Moves, turns and scales what the block draws: [transforms](#transforms) |
| `blend(mode) { mut c => ... }`, `clip(rect) { mut c => ... }` | How it combines with what is there, and where it is cut off: [blending and clipping](#blending-and-clipping) |
| `width`, `height`, `scale`, `bounds` | As in `Window`, whatever the transform |

Points are `pulse.Vec2`, areas `pulse.Rect` and colours `pulse.Color`. In a call, `.{ x: 10.0, y: 20.0 }` is enough.

| Helpers | |
|---|---|
| `Vec2` | `add`, `sub`, `scale`, `dot`, `length`, `distance`, `normalize_or_zero`, `lerp`, `from_angle`, `angle`, `rotated`, `perp`, `ZERO`. Named as in Blood's `math` package where that has them |
| `Rect` | `from_center`, `center`, `contains`, `intersects`, `translated`, `inset` (negative to grow), `corners` |
| `Color` | `hex`, `with_alpha`, `mix`, `BLACK`, `WHITE` |

Angles are in radians, from 0 to the right, and clockwise on screen. For numbers, there is `std.f32.lerp`. Colours can be constants: `const RUST: pulse.Color = pulse.Color.hex(0xb7410e)`. `mix` works on the sRGB values as they are, like gradients and blending, so mixing two colours gives what a gradient between them shows.

### Gamepads and touch

```blood
pub struct Diver { at: pulse.Vec2, air: f32 = 1.0, stick: pulse.TouchStick }

const BREATHE: pulse.Rect = pulse.Rect { x: 20.0, y: 20.0, w: 120.0, h: 60.0 }

fn Diver.update(mut d: Diver, mut w: pulse.Window, dt: f32) {
    // A thumb on the lower part of the screen, or a gamepad.
    d.stick.update(w.touches, .{ y: 100.0, h: w.height() - 100.0, ..w.bounds() })
    let way = if d.stick.is_held() { d.stick.direction() } else { w.pads.direction() }
    d.at = d.at.add(way.scale(200.0 * dt))
    if w.pads.pressed(.South) || w.touches.pressed_in(BREATHE) { d.air = 1.0 }
}

fn Diver.hint(w: pulse.Window) -> str {
    match w.controls() { .Keyboard => "arrows swim", .Pad => "the stick swims", .Touch => "a thumb swims" }
}
```

`draw` ends with `d.stick.draw(mut c)`, which draws the stick under the thumb.

| `w.pads`, for one player with any gamepad | |
|---|---|
| `direction()` | Where to go: the directional pad, or else the left stick. As long as it is pushed far, from 0 to 1 |
| `stick(.Left)`, `trigger(.Right)` | A stick, down and right positive, and exactly zero when it is let go. A trigger, from 0 to 1 |
| `pressed`, `released`, `is_held`, `any_pressed`, `any_held` | `pulse.PadButton`, by place: `.South` is A on an Xbox pad and a cross on a PlayStation one. Then `.East`, `.West`, `.North`, `.LeftShoulder`, `.LeftTrigger`, `.Select`, `.Start`, `.LeftStick`, `.Up`, ... |
| `player(1)` | The pad of the second player alone, with the same questions. There are up to four, and each keeps its number until it is unplugged |
| `count()`, `lost()` | How many there are, and whether one was just unplugged, for a game that then pauses |

| `w.touches`, in a browser | |
|---|---|
| `all()`, `get(id)` | Every `pulse.Touch`: `id`, `at`, `start`, `delta`, and whether it `began` or `ended` since the last update |
| `pressed_in(area)`, `held_in(area)` | Buttons on the screen |

The first finger is also the mouse, with the left button held, so a game that needs only the mouse can be played on a phone as it is. `w.mouse.is_touch()` tells the two apart. On a phone or tablet `w.controls()` is `.Touch` from the start.

A pad that its maker laid out in a way nobody has told GLFW or the browser about is not seen. A browser shows a pad only after one of its buttons was pressed. While the game has not got the keyboard, pads and fingers count as let go. In a test, `h.tap_pad(.South)` and `h.touch(at)` are like `h.tap`. To try touch without a phone, use the device mode in a browser's developer tools.

### Steps on a grid

In a puzzle or a maze a press is one step, and a key that stays down goes on after a moment. `pulse.Steps` says when, for the arrow keys and WASD, a gamepad and a finger that swipes:

```blood
pub struct Mole { x: i32, y: i32, steps: pulse.Steps = pulse.Steps.new(0.22, 0.14), digs: pulse.Repeat = pulse.Repeat.new(0.35, 0.1), depth: u32 = 0 }

fn Mole.update(mut m: Mole, mut w: pulse.Window, dt: f32) {
    for way in m.steps.update(w, dt) {
        let (x, y) = way.step()
        m.x += x
        m.y += y
    }
    if m.digs.update(w.keys.is_held(.Space) || w.pads.is_held(.South), dt) { m.depth += 1 }
}
```

A step is a `pulse.Way`: `.Left`, `.Right`, `.Up` or `.Down`, with `to_vec2()` and `opposite()`. `Steps.new` takes the seconds until a way goes on, and from each step to the next: make that as long as the game takes to show one. `pulse.Repeat` does the same for anything else that is held, such as undo. A finger that is lifted where it came down is no swipe, and `touch.is_tap()` is true.

### Finding a way

`TileMap.paths` makes a grid of a map in which the solid tiles are closed, and `find` the shortest way through it:

```blood
/// A goat that goes to the hay by itself.
pub struct Goat { paths: pulse.Paths, at: pulse.Vec2, way: Vec<pulse.Vec2> = [] }

fn Goat.go_to(mut g: Goat, hay: pulse.Vec2) -> bool {
    let .Some(way) = g.paths.find(g.at, hay) else { return false }
    g.way = move way
    true
}
```

The way is the middles of the places to walk through, and `.None` if there is none. `paths.close(at)` and `open(at)` are for what comes and goes, `set_cost(at, 3.0)` for a bog that is crossed only if the way around is long, and `beside: true` leads to a place next to one that is closed, such as a tree to fell. Ways go in all eight directions, but not around the corner of something closed. Who has many places to choose from asks once for all of them: `paths.reach(from)` has the `cost` of every place, and the `way` to it. `Paths.new` makes a grid without a map.

### Transforms

This game thinks in a room of 800 by 600, whatever the size of the window:

```blood
const ROOM: pulse.Rect = pulse.Rect { x: 0.0, y: 0.0, w: 800.0, h: 600.0 }

fn draw_room(mut c: pulse.Canvas, ship: pulse.Vec2, heading: f32, score: u32) {
    c.clear(pulse.Color.BLACK)
    c.transform(pulse.Transform.fit(ROOM, c.bounds())) { mut c =>
        c.rect(ROOM, pulse.Color.hex(0x141a33))
        // In here 0, 0 is the middle of the ship, and x points ahead.
        c.transform(pulse.Transform.from_translation(ship).rotated(heading)) { mut c =>
            c.triangle(.{ x: 20.0, y: 0.0 }, .{ x: -12.0, y: 12.0 }, .{ x: -12.0, y: -12.0 }, pulse.Color.WHITE)
        }
        c.text("$score", .{ x: 780.0, y: 20.0 }, 40.0, pulse.Color.hex(0xffc857), align: .Right)
    }
}

/// Where the mouse is in the room, for `update`.
fn aim(w: pulse.Window) -> Option<pulse.Vec2> {
    let back = pulse.Transform.fit(ROOM, w.bounds()).try_inverse()?
    .Some(back.transform_point(w.mouse.position()))
}
```

A `pulse.Transform` starts with `from_translation`, `fit` or `IDENTITY`, and goes on with `translated`, `rotated`, `scaled` and `stretched`, each inside the ones before it. Blocks in blocks do the same, and `outer.mul(inner)` does it to two values. `fit` shows all of a rect in the middle of another, as large as possible without distortion. To cut off what is drawn past its edges, put `c.clip(ROOM)` inside. When its block ends, a transform ends too.

To turn a shape about its own middle, put 0, 0 there: `c.transform(pulse.Transform.from_translation(at).rotated(angle)) { mut c => c.rect(pulse.Rect.from_center(pulse.Vec2.ZERO, 40.0, 10.0), RUST) }`.

Everything is scaled: the thickness of lines, the radius of circles, and text. `stretched(x, y)` treats the axes differently, and the picture with them, so circles become ellipses, and an upright line gets another thickness than a level one.

### Textures

The function that makes the game makes its textures too, and keeps their handles in the struct; `draw` draws them:

```blood
const CHECKER: [u8; 16] = [230, 213, 198, 255, 60, 40, 70, 255, 60, 40, 70, 255, 230, 213, 198, 255]

@derive(Copy)
pub struct Board { tiles: pulse.Texture }

fn Board.new(mut assets: pulse.Assets) -> Board fails { pulse.Error } {
    let checker = pulse.Pixels.from_rgba(2, 2, CHECKER.to_vec())?
    Board { tiles: assets.textures.create(checker, wrap: .Repeat) }
}

fn Board.update(mut _b: Board, mut _w: pulse.Window, _dt: f32) {}

impl pulse.Game for Board {
    fn draw(b: Board, mut c: pulse.Canvas) {
        // Eight tiles across and down: the source goes on past the edge of the texture, which repeats.
        c.image(b.tiles, .{ x: 40.0, y: 40.0, w: 320.0, h: 320.0 }, source: .Some(.{ x: 0.0, y: 0.0, w: 8.0, h: 8.0 }))
    }
}
```

It runs with `pulse.run(.{}, Board.new, Board.update)`. A picture in a PNG file is one call, `assets.texture("board.png", wrap: .Repeat)?`: see [asset files](#asset-files).

A `pulse.Texture` is a small value to copy and keep anywhere. In `update`, `w.textures` makes more of them, `w.textures.update(t, pixels, 8, 0)` replaces the part of one that starts at 8, 0, and `destroy` gives back its memory. A handle to a destroyed texture draws nothing, and never the one that came after it, so it is safe to keep. For a texture that is not always there, use an `Option<pulse.Texture>`. Textures end with `run`.

| `pulse.Pixels`: a picture that is not on the graphics device | |
|---|---|
| `new(width, height)`, `filled(width, height, color)` | Clear, or all of one colour |
| `from_rgba(width, height, bytes)`, `from_png(bytes)` | Fail with a `pulse.Error` if there are too few or too many bytes, or if they are not a PNG file |
| `width`, `height`, `at(x, y)`, `set(x, y, color)`, `crop(x, y, width, height)` | A colour is `[red, green, blue, alpha]`, a byte each. Outside the picture they trap, like an index into a `Vec` |
| `as_rgba`, `to_png`, `to_ppm` | All of it as bytes, or as a file |

They are sRGB with straight alpha, row after row from the top left. `Headless.picture` returns one too.

| Option of `image` | |
|---|---|
| `source` | The part to draw, as a `Rect` in the texture's pixels, for a sheet of sprites. Without it, all |
| `tint` | Multiplies every pixel. White sprites take any colour, and `Color.WHITE.with_alpha(0.5)` fades |
| `flip_x`, `flip_y` | Left for right, and upside down |

| Option of `create` | |
|---|---|
| `filter` | `.Nearest`, sharp squares for pixel art, or `.Linear`, smooth |
| `wrap` | Past the edges: `.Clamp` goes on with the last pixels, `.Repeat` and `.Mirror` tile |

These two belong to the handle, not to the pixels: `t.with_filter(.Linear)` is the same texture looked at in another way. In a sheet for `.Linear`, leave a clear pixel around each sprite, or its edges mix with its neighbour's. There are no mipmaps, so a texture drawn at less than half its size flickers when it moves.

### Asset files

A whole game with a picture in a file:

```blood
namespace pounce

/// The files in assets/ that the game needs.
pub const ASSETS: Vec<pulse.Asset> = [.{ name: "cat.png" }]

/// A cat that walks to where the mouse is.
@derive(Copy)
pub struct Pounce {
    cat: pulse.Texture
    at: pulse.Vec2 = pulse.Vec2 { x: 100.0, y: 300.0 }
    goes_left: bool = false
}

fn Pounce.new(mut assets: pulse.Assets) -> Pounce fails { pulse.Error } { Pounce { cat: assets.texture("cat.png")? } }

fn Pounce.update(mut p: Pounce, mut w: pulse.Window, dt: f32) {
    if w.keys.pressed(.Escape) { w.quit() }
    let way = w.mouse.position().sub(p.at)
    if way.length() > 4.0 {
        p.at = p.at.add(way.normalize_or_zero().scale(200.0 * dt))
        p.goes_left = way.x < 0.0
    }
}

impl pulse.Game for Pounce {
    fn draw(p: Pounce, mut c: pulse.Canvas) {
        c.clear(pulse.Color.hex(0x141a33))
        c.image(p.cat, pulse.Rect.from_center(p.at, 64.0, 64.0), flip_x: p.goes_left)
    }
}

pub fn main() -> u8 {
    provide { std.sys.Host, std.Unsafe, pulse.Desktop } {
        try {
            let assets = pulse.AssetBundle.open(ASSETS)?
            let _ = pulse.run(.{ title: "Pounce", assets }, Pounce.new, Pounce.update)?
            0
        } catch { e => {
            std.sys.Stdio.eprintln("pounce: $e")
            1
        } }
    }
}

test "the cat walks to the mouse" {
    provide { std.sys.Host } {
        let assets = pulse.AssetBundle.open_in("pounce/assets", ASSETS)?
        let h = pulse.Headless.new(Pounce.new, .{ assets })?
        h.send(.MouseMove { to: .{ x: 20.0, y: 300.0 } })
        let _ = h.run(60, Pounce.update)
        assert h.game.at.x < 30.0 && h.game.goes_left
    }
}
```

`ASSETS` lists the files that the game needs, by their paths in the folder of assets, with `/` on every system. What a `.scene`, `.sprite`, `.sound`, `.song`, `.screen`, `.look` or `.particles` file names comes with it, and need not be there. `AssetBundle.open` reads them all before there is a window, and `Pounce.new` makes something of each:

| `pulse.Assets`, in the function that makes the game | |
|---|---|
| `texture(name, options)` | A texture of a PNG file. The options are those of `create`. The same file again is the same texture |
| `sprite(name, options)` | A [sprite](#sprites), from a `.sprite` file and its picture |
| `screens(first)` | [Screens](#screens), from `.screen` files that lead on to each other |
| `scene(name, options)` | [A scene](#scenes-and-maps), from a `.scene` file and all that it names |
| `sound(name)` | A [sound](#sound), from a WAV, MP3 or FLAC file, or a `.sound` file |
| `particles(names)` | [Particles](#particles), from `.particles` files |
| `shader(name)` | [A shader](#shaders), from a `.wgsl` file, or one of Pulse's own |
| `pixels(name)` | Its pixels, to cut up, change or read as a map |
| `read(name)` | The bytes of any file |
| `textures.create`, `sounds.create`, ... | As in `Window` |

A file that is missing, damaged or not in the list is a `pulse.Error`, with the file's name in the message: `cat.png: the PNG file is damaged or cut short`. Every kind of PNG can be read, also interlaced or with 16 bits, of which the upper 8 are kept.

**Where the files are.** `AssetBundle.open` looks for a folder called `assets` beside the program, and if there is none, in the current folder. `open_in(folder, ASSETS)` takes another. In a Mac app that is `Contents/Resources`. To give the game away, see [sharing a game](#sharing-a-game).

**In the program itself.** A tool writes the files as Blood source, and then the program is all there is:

```sh
python3 -I pulse/tools/embed_assets.py pounce/assets pounce.embedded pounce/src/embedded_assets.blood
```

Only the list changes: `pulse.AssetBundle.open(pounce.embedded.ASSETS)`. A list may have both kinds, but what a file in the program names has to be in the list, as the tool has it. Run the tool again when a file changes; the tests of `examples/sprites` show how to check that. It takes files of up to 12 MB. They take a third more room in the program than on their own, most of which goes away when a web server compresses the module.

**Both.** `examples/sprites` has a program and a browser module for each way. Its `package.blood` has no `entry`, since only that one could be a `main` that opens a window.

### Tables

What there is in a game, and its numbers, can be in `.table` files instead of in the program. `fields` say what each row has, so that an editor knows what to offer, and `rows` have it:

```json
{
    "about": "What the smith sells.",
    "fields": [
        { "name": "sprite", "kind": "sprite" },
        { "name": "damage", "kind": "number", "high": 20, "step": 1, "note": "of one blow" },
        { "name": "cost", "kind": "amounts", "of": "metals.table" }
    ],
    "rows": [
        { "name": "dagger", "damage": 3, "cost": { "iron": 1 } },
        { "name": "halberd", "damage": 9, "cost": { "iron": 4, "gold": 1 } }
    ]
}
```

```blood
@derive(std.Json)
pub struct Weapon { name: str, sprite: str = "", damage: f32 = 0.0, cost: Map<str, u32> = Map.new() }

pub struct Smithy { weapons: Vec<Weapon> }

fn Smithy.new(mut assets: pulse.Assets) -> Smithy fails { pulse.Error } { Smithy { weapons: assets.table<Weapon>("weapons.table")? } }
```

Every row has a `name` of its own, and may leave out the rest. The kinds are `number`, `switch`, `text`, `sprite`, `sound`, `color`, `choice` with its `choices`, `one_of` for a row of another table, and `amounts` for how many of each. A name that the other table does not have is an error that says where it is, as is a field that `fields` do not know. The sprites, sounds and tables that rows name come with the table, so the list of assets needs only that. For a colour there is `pulse.Color.parse("#ff8000")`.

### Sprites

A picture that moves is an ordinary PNG file with its frames in rows, and a small file beside it that says what they are, `bee.sprite`:

```json
{
    "image": "bee.png",
    "width": 16,
    "height": 16,
    "hold": { "x": 8, "y": 15 },
    "animations": [
        { "name": "fly", "frames": [0, 1, 2, 1], "fps": 12 },
        { "name": "land", "frames": [2, 3], "loops": false }
    ]
}
```

```blood
namespace hive

/// The files in assets/ that the game needs.
pub const ASSETS: Vec<pulse.Asset> = [.{ name: "bee.sprite" }]

pub struct Hive { bee: pulse.Sprite, time: f64 = 0.0, landed: Option<f64> = .None }

fn Hive.new(mut assets: pulse.Assets) -> Hive fails { pulse.Error } { Hive { bee: assets.sprite("bee.sprite")? } }

fn Hive.update(mut h: Hive, mut w: pulse.Window, _dt: f32) {
    h.time = w.time()
    if w.keys.pressed(.Space) { h.landed = .Some(w.time()) }
}

impl pulse.Game for Hive {
    fn draw(h: Hive, mut c: pulse.Canvas) {
        let at = c.bounds().center()
        if h.landed is .Some(since) {
            c.sprite(h.bee, at, play: "land", time: h.time - since, scale: 4.0)
        } else { c.sprite(h.bee, at, play: "fly", time: h.time, scale: 4.0) }
    }
}
```

The picture comes with the `.sprite` file, so only that goes in the list. `play` is the name of an animation, and `time` the seconds since it began. The sprite itself keeps no time, so many bees can share one, and `draw` still changes nothing.

| In a `.sprite` file | |
|---|---|
| `image` | The PNG file, seen from the folder that this file is in |
| `width`, `height` | Of a frame, in pixels. Without them, all of the picture is one frame. Frames count from 0, row after row from the top left |
| `hold` | The point of a frame that `sprite` puts where it is told, and turns it round when it is flipped: between the feet of someone who walks, for instance. Without it, the middle |
| `animations` | Each has a `name`. `frames` are all of them, `fps` is 10 and `loops` is true unless it says otherwise. One that does not loop stays on its last frame. `solid`, `ledge`, `mix` and `edges` are for [maps](#scenes-and-maps) |

Other keys are skipped, so a tool may keep its own there. [The editor](#drawing-sprites) writes such files, and `pulse.SpriteFile` is for other tools that do. A mistake is a `pulse.Error` when the game is made: `bee.sprite: "fly" shows frame 7, but the last one in bee.png is 3`.

| Option of `sprite` | |
|---|---|
| `play`, `time` | Without `play`, the first animation in the file |
| `scale` | Points for each pixel: 1.0 |
| `tint`, `flip_x`, `flip_y` | As for `image` |

`assets.sprite` takes the options of `create` too. A `pulse.Sprite` has `width` and `height`, `bounds`, which takes the arguments of `sprite` and returns the area that it fills, `has(name)`, and `duration(name)`, to know when an animation is over. If `play` names none that there is, `sprite` draws a pink box. To turn a sprite, draw it at `Vec2.ZERO` in a [transform](#transforms). For one without a `.sprite` file, there is `image` with a `source`.

A game with a `.sprite` file takes about 120 KB more in a browser, or 50 KB compressed, for reading JSON. Others do not pay for it.

### Scenes and maps

What is placed where can be in a file as well, `farm.scene`: maps made of tiles, sprites, and [sounds](#sounds-in-a-scene). What comes later in it is drawn on top.

```json
{
    "things": [
        {
            "kind": "map", "name": "ground", "tiles": "ground.sprite", "scale": 3, "base": "grass",
            "key": { "#": "wall", "=": "path" },
            "rows": [
                "########",
                "#..==..#",
                "#..==..#",
                "########"
            ]
        },
        { "kind": "sprite", "name": "hen", "sprite": "hen.sprite", "at": { "x": 100, "y": 90 }, "scale": 3 }
    ]
}
```

```blood
namespace farm

/// The files in assets/ that the game needs.
pub const ASSETS: Vec<pulse.Asset> = [.{ name: "farm.scene" }]

pub struct Farm { farm: pulse.Scene, time: f64 = 0.0 }

fn Farm.new(mut assets: pulse.Assets) -> Farm fails { pulse.Error } {
    let farm = assets.scene("farm.scene")?
    farm.need(["ground", "hen"])?
    Farm { farm: move farm }
}

fn Farm.update(mut f: Farm, mut w: pulse.Window, dt: f32) {
    f.time = w.time()
    let .Some(hen) = f.farm.get("hen") else { return }
    let way = pulse.Vec2 { x: if w.keys.any_held([.Right]) { 90.0 } else { 0.0 }, y: 0.0 }
    // As far as nothing solid is in the way.
    let step = f.farm.slide(hen.bounds(), way.scale(dt))
    f.farm.edit("hen") { mut hen => hen.at = hen.at.add(step) }
}

impl pulse.Game for Farm {
    fn draw(f: Farm, mut c: pulse.Canvas) { c.scene(f.farm, time: f.time) }
}
```

The `.scene` file brings along the `.sprite` and `.sound` files that it names, and those their pictures and recordings, so it is all that goes in the list. A game uses scenes where they help, and code for the rest: `c.scene` draws like everything else, in a [`camera`](#a-camera) block, for instance.

| A map in a `.scene` file | |
|---|---|
| `tiles` | A `.sprite` file. Each of its animations is a tile |
| `key`, `rows` | A letter for each tile, and which tile a letter is. A dot or a space is none, unless the key has it |
| `base` | The tile that is there where there is none, and shows through the clear pixels of the others |
| `name`, `at`, `scale` | `at` is the top left corner: 0, 0. `scale` is points for each pixel: 1 |

| A sprite in a `.scene` file | |
|---|---|
| `sprite` | A `.sprite` file |
| `name`, `at`, `scale` | `at` is where the point goes that it is held at |
| `turn` | Degrees, clockwise |
| `play`, `tint`, `flip_x`, `flip_y` | As for `sprite`, and `tint` is like `"#ff8000"` |
| `hidden`, `tags` | Not drawn. Words of your own |
| `solid`, `ledge` | Keeps out whatever moves with `slide`, as a tile does: a door, a crate. Or only holds what comes down on it: a raft |
| `shader` | [A shader](#shaders) and its settings: `{ "use": "outline", "width": 2, "color": "#ffd34d" }`. A `.wgsl` file comes with the scene |
| `does` | [What it does by itself](#behaviours): `[{ "use": "walker", "speed": 120 }]` |

Beside `things` a `.scene` file may have `shaders`, [for the whole picture](#shaders), in the order in which it goes through them. They come after the last thing of the scene, and with `below` after the part above. `g.farm.edit_shader("dusk") { mut s => s.set("amount", 0.5) }` changes one, by what its `use` says:

```json
"shaders": [{ "use": "dusk", "amount": 0.5 }, { "use": "vignette" }]
```

| A sound in a `.scene` file | |
|---|---|
| `sound` | A `.sound` file or a recording. It goes round and round |
| `near`, `far` | Up to `near` points away it is as loud as it gets, 40, and from `far` on it is silent, 320 |
| `name`, `at`, `volume` | `volume` multiplies that of the sound: 1 |
| `off`, `tags` | Silent until the game changes that. Words of your own |

Five settings of an animation in a `.sprite` file are for tiles. `"solid": true` keeps out whatever moves with `slide`. `"ledge": true` holds only what comes down on it, like a plank that one jumps up to from below; `g.farm.slide(box, by, through: true)` falls through. `"mix": true` gives every place one of the frames for good, instead of playing them, so that grass does not look stamped.

`edges` makes a tile round where it ends, like the shore of a lake. It has four more frames for each of `frames`, which [the editor](#drawing-sprites) draws for you. The first has an edge all around, the second at the left and right, the third at the top and bottom, and the fourth only in the corners:

```json
{ "name": "water", "frames": [8, 9], "edges": [18, 19, 20, 21, 22, 23, 24, 25] }
```

A map takes each quarter of a tile from the frame that goes with the tiles beside it, so these are enough for every shape, also after `set`. What is clear in them shows the `base`. Beyond the edge of the map a tile goes on. To `tile`, `is_solid` and `slide` a place is a whole square as before.

`shader` is [a shader](#shaders) with its settings, for every place that has the tile, on all maps:

```json
{ "name": "water", "frames": [8, 9], "shader": { "use": "water", "speed": 0.5 } }
```

A pattern that is made of `thing.place`, as that of `water` is, runs on from tile to tile. No tile draws beyond its place, so `// room` does nothing here. All tiles of a kind in view are one draw call. A `.wgsl` file is looked for beside the `.sprite` file, and comes with it. `m.shade("water", .Some(g.ice))` in `edit_map` gives those of one map another shader, and `.None` takes it away.

| `pulse.Scene` | |
|---|---|
| `need(names)` | Fails if something with one of these names is missing. In the function that makes the game, it finds a name that is not the same in the file and in the code |
| `get(name)`, `sprites()` | A sprite as it is placed, or all of them, to look for a tag: `s.has_tag("apple")` |
| `edit(name) { mut s => ... }` | Moves or changes a sprite, if there is one of this name |
| `s.start()` | Of a placed sprite: where the file has it, however far the game has moved it |
| `add(sprite)`, `remove(name)` | Another `pulse.PlacedSprite` on top, or one less |
| `slide(box, by)` | How far a box gets if it wants to move `by`: until it touches something solid in one of the maps, or a sprite that is `solid`. It slides along walls, and nothing is too fast for it |
| `sees(from, to)`, `seen_from(at, radius, into)` | Whether nothing solid is between two points, and what is in sight around one, for [light](#blending-and-clipping) |
| `map(name)`, `edit_map(name) { mut m => ... }` | A `pulse.TileMap` |
| `sound(name)`, `sounds()`, `edit_sound(name) { mut s => ... }`, `add_sound(sound)` | The same for each `pulse.PlacedSound` |

A map has `tile(at)`, the name of the tile at a point, `is_solid(at)`, `area(at)`, `bounds`, `columns`, `rows`, `slide`, `sees` and `seen_from`, and `set(at, tile)` changes one. `find(tile)` is the middle of every place that has a tile: a game can take keys, crates and the place where one begins from a map that way, and put floor there instead. Only the tiles in view are drawn, all in one draw call, so a large map costs no more than a small one.

`c.scene(g.farm, below: "hen")` draws only what is below the hen, and `above: "hen"` what is above it: with both, a game can draw something of its own in between.

Nothing of this changes the file, and what a game changes in its scene is not saved with the game: [`examples/village`](#the-examples) keeps the position of its gardener in its state, and puts it into the scene. A mistake in the file is a `pulse.Error` when the game is made: `farm.scene: "ground": row 2 has a "x", which is not in the key`.

#### Behaviours

What the player moves needs no code of its own. In the `.scene` file, or in [the editor](#arranging-a-scene), a sprite says what it does by itself:

```json
{ "kind": "sprite", "name": "hen", "sprite": "hen.sprite", "at": { "x": 96, "y": 84 }, "does": [{ "use": "walker", "speed": 120 }] }
```

The game has these lines once, for everything that moves in this way:

```blood
/// The game is saved, and so is how far the hen has walked.
@derive(Eq, Show, std.Json)
struct Walked { pub actors: pulse.Actors = pulse.Actors {} }

struct Yard { yard: pulse.Scene, state: Walked }

fn Yard.update(mut y: Yard, mut w: pulse.Window, dt: f32) { y.state.actors.update(mut y.yard, w, dt) }

fn Yard.load(mut y: Yard, text: str) fails { std.json.Bad } {
    y.state = std.json.decode<Walked>(text)?
    y.state.actors.arrange(mut y.yard)
}
```

A setting that is left out is as in this table. The ways to play are all on, and `"keys": false`, `"gamepad": false` or `"pointer": false` turns one off.

| | `walker`: all ways, seen from above | `platformer`: runs, jumps and falls, seen from the side |
|---|---|---|
| `speed` | 150 points a second | 180 |
| `start` | 0.08 seconds until it is that fast, or stands | The same |
| `jump`, `gravity` | | 110 points high, and lower if the player lets go. 1600 |
| `leeway` | | 0.1 seconds in which a jump may be too early, or too late at the end of a ledge |
| `width`, `height` | What walls stop, as a part of the picture, at its bottom: 0.5 and 0.3 | 0.5 and 0.9 |
| `keys` | Arrows and WASD | Arrows, A and D. Space, up or W jumps. Down falls through a ledge |
| `gamepad` | The left stick or the cross, slowly if it is pushed a little | The same, and the lowest button jumps |
| `pointer` | Goes to the mouse or the finger that is held down | The same, and jumps if that is higher up |

They stop at what is `solid`, as with `slide`. A game with [a camera](#a-camera) passes `view: camera.transform(w.bounds(), w.scale())` to `update`, so that the pointer is where it seems to be.

If the sprite has animations called `walk side`, `walk up`, `walk down` and the same with `stand`, or only `walk` and `stand`, the right one is played. A platformer may have `jump` and `fall`. To the side they look to the right.

| `pulse.Actors` | |
|---|---|
| `get(name)` | How far it `went`, its `speed`, `faces`, `moves`, `on_ground` |
| `edit(name) { mut it => ... }` | Changes that. `it.pace = 0.5` makes it half as fast, in mud for instance |
| `send_back(name)` | To where the file has it |

**A behaviour of your own** has a name that Pulse does not know, and nothing happens by itself then. The code looks for it: `if s.behaviour("shy") is .Some(shy) { ... shy.get("near", 40.0) ... }` for each `s` of `g.yard.sprites()`. Its settings are numbers, `true` or `false`, and the editor shows those that the file has.

#### A camera

A `Camera` says which part of a scene is in the picture, and how large. It is only numbers, which a game makes whenever it needs them:

```blood
fn Farm.camera(f: Farm) -> pulse.Camera {
    let at = if f.farm.get("hen") is .Some(hen) { hen.at } else { pulse.Vec2.ZERO }
    let edges: Option<pulse.Rect> = if f.farm.map("ground") is .Some(m) { .Some(m.bounds()) } else { .None }
    pulse.Camera { at, sight: .Some(.{ x: 480.0, y: 300.0 }), within: edges, pixel: 3.0 }
}
```

In `draw` that is `c.camera(f.camera()) { mut c => c.scene(f.farm, time: f.time) }`, and everything in the block is in points of the scene.

| A `Camera` | |
|---|---|
| `at` | The point of the scene that is in the middle |
| `sight` | How much of the scene is in sight, in any window. Without it a point of the scene is one of the window |
| `within` | It does not look beyond this area, and goes closer where it would have to. What is smaller than the window is in its middle |
| `pixel` | The `scale` of the map, so that each pixel of its pictures is a whole number of those of the display, and stays sharp. 0 if there are none |
| `nearer` | Whole pixels seldom go with `sight` exactly. With this the camera is nearer then, and shows a little less, and otherwise a little more |
| `cut` | Draws nothing around `sight`: for one room among others |

`c.camera(camera, area: .Some(part))` fills only a part of the canvas. `camera.transform(w.bounds(), w.scale())` is the same as a `Transform`, whose `try_inverse` says which point of the scene was clicked. Village and Windfall follow somebody with it, and In Bloom and Tidelight show a room.

#### Sounds in a scene

A brook that is heard by those who come near it is in the file as well:

```json
{ "kind": "sound", "name": "brook", "sound": "brook.sound", "at": { "x": 200, "y": 60 }, "near": 40, "far": 300 }
```

One line in `update` plays all that the scene has, as it is heard from a point in it, such as where the player is:

```blood
fn walk(mut m: Meadow, mut w: pulse.Window) { w.sounds.scene(m.meadow, m.at) }
```

It is louder the nearer that point is, and comes from its side. Call it in every update: what it is no longer called for fades out, so a game that goes to another scene or opens a menu need not stop anything. A third argument is the volume of all of them. Only sounds that are near enough to be heard take one of the 64 places. `m.meadow.edit_sound("brook") { mut s => s.off = true }` turns one off, and changes its place, its `pitch` or how far it is heard. When the game is [made again](#changing-a-game-while-it-runs) they go on from where they were.

### Screens

A title, a menu, a pause, settings, and the numbers that are there while one plays: each is a small file, `title.screen`, and its buttons say what they lead to. A game draws them last, and needs no code for the keys, the gamepad, the mouse or the fingers that work them.

```json
{
    "scene": "farm.scene", "view": { "x": 200, "y": 120 },
    "things": [
        { "kind": "text", "text": "Moths", "hold": "top", "at": { "x": 0, "y": 60 }, "size": 80, "outline": true },
        { "kind": "button", "name": "play", "text": "Play", "w": 220, "h": 48, "first": true, "open": "play", "say": "begin" },
        { "kind": "button", "name": "settings", "text": "Settings", "at": { "x": 0, "y": 64 }, "w": 220, "h": 48, "open": "settings" }
    ]
}
```

`"open": "play"` is for `play.screen` beside it, which comes with this one. So the list of assets needs only the first screen, and those that nothing but the game itself opens:

```blood
pub const ASSETS: Vec<pulse.Asset> = [.{ name: "title.screen" }, .{ name: "dawn.screen" }]

pub struct Night { screens: pulse.Screens, left: f32 = 60.0 }

fn Night.new(mut assets: pulse.Assets) -> Night fails { pulse.Error } { Night { screens: assets.screens("title.screen")? } }

fn Night.update(mut n: Night, mut w: pulse.Window, dt: f32) {
    n.screens.update(mut w)
    if n.screens.said("begin") { n.left = 60.0 }
    if n.screens.is_playing() { n.left -= dt }
    n.screens.set_text("left", "${std.f32.ceil(n.left).to_u64()}")
    if n.left <= 0.0 { n.screens.go("dawn") }
}

impl pulse.Game for Night { fn draw(n: Night, mut c: pulse.Canvas) { c.screens(n.screens) } }
```

| A `.screen` file | |
|---|---|
| `scene`, `view`, `zoom` | A [scene](#scenes-and-maps) behind it, and the point of that in the middle of the window |
| `shade` | A colour over all that is below: `"#00000080"` darkens it |
| `on_top` | It opens over the screen that is there. Escape and the right button of a gamepad go back to that. Without it, it takes the place of all others |
| `plays` | Here the game itself goes on: `is_playing`. The arrow keys are the game's |
| `goes_on` | Of one that is `on_top`: the game below does not wait |
| `slides` | It slides in |
| `keys` | Keys that do something: `[{ "keys": ["escape", "p"], "pads": ["start"], "left": true, "open": "pause" }]`. `left` is for a player who goes to another window |
| `area`, `grow` | What has to fit in the window, 640 by 480, and how much larger it gets at most, 2 |
| `look` | How everything looks: [below](#the-look-of-screens). All screens have that of the first that names one |

Everything on it has a `kind`, and may have a `name`. `hold` says what it holds on to, so that it stays in place in every window: `top_left`, `top`, `top_right`, `left`, `middle`, `right`, `bottom_left`, `bottom` or `bottom_right`; `at` is how far from there it is. `only` is for one that is not everywhere: `touch`, `keyboard`, `pad`, `desktop` or `web`.

| `kind` | |
|---|---|
| `text` | `text`, `size`, `color`, `align`, and `outline` for one that is read over a picture. With a `w` its lines are no longer than that |
| `button` | `text`, `w`, `h`. It may `open` a screen, go `back`, `quit` and `say` a word to the game. A `sprite` with its `play` and `scale` is before the text, or alone in the middle. `first` is chosen at the beginning, and `off` cannot be |
| `slider` | `setting`, `w`, `h`, `value` at the beginning, `low`, `high`, and `step` for the arrow keys. A `sprite` may be its knob |
| `switch` | `setting`, `w`, `h`, `value` |
| `picture` | `sprite`, `play`, `scale` |
| `panel` | Paper to put others on: `w`, `h` |
| `list` | Rows that the game gives it, as many as there are: `w`, `h`, and `row` for how high each is. It scrolls with the wheel, a finger or the arrow keys |
| `bar` | How full something is: `value`, `low`, `high`, `w`, `h`, `color`, `color_to`, and a `sprite` that moves along it |

A list is empty until the game fills it, and it says which row was chosen:

```blood
fn trade(mut shop: pulse.Screens, wares: [(str, u32)]) -> Option<str> {
    shop.set_rows("wares", [pulse.ListRow { name: w.0.clone(), text: w.0.clone(), value: "${w.1} gold" } for w in wares])
    shop.picked("wares")
}
```

A row can also have a `note` below its text, a `sprite` before it, and be `off`. Give the rows again whenever they change, or in every update: the list stays where it was scrolled to.

#### The look of screens

Four looks come with Pulse: `"look": "parchment"`, which is there without a word, `"plain"`, `"night sky"` and `"terminal"`. A `.look` file begins with one of them and says what is different:

```json
{
    "like": "night sky",
    "font": "Fredoka.ttf",
    "chosen": "#50a846",
    "press_sound": "press.sound",
    "pictures": [{ "of": "button", "sprite": "button.sprite", "corner": 5, "scale": 3 }]
}
```

| A `.look` file | |
|---|---|
| `like` | Whatever is left out is as in this one |
| `font` | A `.ttf` file. Pulse's looks have the font of dots |
| `ink`, `light`, `outline` | Letters on paper and buttons, and those with an outline, and that |
| `paper`, `button`, `chosen`, and each with `_shade` | Areas, and their lower edge. `chosen_ink` is for the letters on what is chosen, `ring` goes around it, and `full` is for sliders and bars |
| `edge`, `line`, `lip`, `round` | The colour of the edge, its width, the height of the shade below, and how round corners are |
| `choose_sound`, `press_sound` | `.sound` files: when another thing is chosen, and when one is pressed |
| `pictures` | Sprites instead of areas, `of` a `button`, `panel`, `slider`, `bar`, `switch` or `knob`. `corner` pixels at their edges keep their shape at any size |

What a thing is just now is an animation of its sprite, if there is one of that name: `chosen`, `pressed` and `off` of a button, `full` of a slider or a bar, and `on` of a switch. `c.frame(sprite, area, corner: 5, scale: 3.0)` draws such a picture anywhere else.

The settings `music`, `effects`, `ambience` and `full screen` do what they say. Any other is the game's: `n.screens.is_on("easy")`, or `setting("speed")` for a number. **All of them are [kept](#keeping-things-until-next-time) until next time.**

| `pulse.Screens` | |
|---|---|
| `update(mut w)` | First in every update |
| `said(word)` | Whether a button or a key has said it, in this update |
| `is_playing()`, `is_open(name)`, `top()` | Where the player is |
| `covers(at)` | Whether a button or the like is at a point of the window, so that a click there is not for the game |
| `go(name)`, `back()` | The same as a button does |
| `set_text(name, text)`, `set_value(name, value)`, `edit(name) { mut t => ... }` | Changes what has this name, on every screen |
| `need(names)` | Fails if something with one of these names is missing: for when the game is made |
| `press(name)` | Presses a button in the next update, for a test |
| `state()`, `restore(state)` | Which screens are open, for a [game that is saved](#changing-a-game-while-it-runs) |

A game with a scene behind its title need not draw anything else then: `has_scene()`. One that wants menus of its own leaves all this out and draws them.

### Keeping things until next time

`w.kept` remembers texts and numbers after the game has ended, and has them when it starts again:

```blood
fn finish(mut w: pulse.Window, apples: f64) {
    if apples > (w.kept.number("best") ?? 0.0) { w.kept.set_number("best", apples) }
}
```

`get` and `set` are for texts, `remove` forgets one, and `assets.kept` is the same while the game is made. On a desktop it takes a name for the folder, `pulse.run(.{ keeps: "moths", ... })`, which is `~/Library/Application Support/moths` on a Mac and `~/.local/share/moths` on Linux; without a name nothing is kept. A browser keeps it for the page. In a test `Headless.Config` has `kept`, and `h.kept()` is what has become of it. In the editor a game remembers only while it runs.

`w.set_full_screen(true)` fills the whole screen, and `is_full_screen` says whether that is so. A browser allows it only just after a press, and an iPhone not at all.

`w.show_pointer(false)` hides the mouse's pointer while it is over the game, for one that draws its own at `w.mouse.position()`. In the editor it stays.

### Blending and clipping

```blood
fn draw_lamp(mut c: pulse.Canvas, room: pulse.Rect, glow: pulse.Texture, lamp: pulse.Vec2) {
    c.clip(room) { mut c =>
        c.blend(.Additive) { mut c => c.image(glow, pulse.Rect.from_center(lamp, 200.0, 200.0), tint: pulse.Color.hex(0xffa53c)) }
    }
}
```

| `BlendMode` | |
|---|---|
| `.Alpha` | Covers what is there, as far as it is opaque. The default |
| `.Additive` | Adds light, for glows and sparks. Black adds nothing |
| `.Multiply` | Darkens, for shadows. White changes nothing |

Both work on everything a canvas draws, and end with their block. In blocks in blocks, the inner blend mode counts, and a clip leaves only what the outer one does too. A clip is an upright area on whole pixels: the transform around it moves it, and if that turns, it is the smallest upright area around the turned one.

**Light in the dark.** A `lights` block makes all that is there already as dark as its colour, but for the light that is drawn in it:

```blood
const NIGHT: pulse.Color = pulse.Color.hex(0x0a1030)
const AMBER: pulse.Color = pulse.Color.hex(0xffb35c)

pub struct Mine { mine: pulse.Scene, miner: pulse.Vec2 }

impl pulse.Game for Mine {
    fn draw(m: Mine, mut c: pulse.Canvas) {
        c.scene(m.mine)
        c.lights(NIGHT) { mut c => c.glow(m.miner, 140.0, AMBER, m.mine.seen_from(m.miner, 140.0, 8.0)) }
        c.text("coal 3", .{ x: 16.0, y: 16.0 }, 20.0, pulse.Color.WHITE)
    }
}
```

`glow` is round light that fades to nothing at its radius. With `seen_from` walls throw shadows: it looks around from a point until something solid is in the way, and the last number is how many points deep the light still goes into the wall. Without it the light goes through walls. Everything else drawn in the block is light as well, and adds up, such as a pale quad for a ray of the sun. `m.mine.sees(owl, mouse)` tells `update` whether nothing solid is between two points. What comes after the block is as bright as ever.

**What is fast.** What follows on each other with the same texture, filter, wrap, blend mode, clip and shader is one draw call, whatever its transforms and colours. All shapes and text share one texture. So a game with its sprites in one sheet needs few draw calls, and one that goes back and forth between textures many. `pulse.debug.draw_calls(h.draw())` counts them in a test.

### Particles

Sparks, petals, dust and smoke are particles: many small things that fly for a moment. How they look and move is in a `.particles` file, which [the editor](#particles-in-the-editor) changes while one looks at them:

```json
{
    "count": 12,
    "life": { "from": 0.4, "to": 1.1 },
    "speed": { "from": 20, "to": 60 },
    "gravity": 90,
    "colors": ["#8fe6ee", "#ffffff"],
    "fade": 1
}
```

```blood
namespace cave

pub const ASSETS: Vec<pulse.Asset> = [.{ name: "splash.particles" }]

pub struct Cave { air: pulse.Particles }

fn Cave.new(mut assets: pulse.Assets) -> Cave fails { pulse.Error } { Cave { air: assets.particles(["splash.particles"])? } }

fn Cave.update(mut g: Cave, mut w: pulse.Window, dt: f32) {
    if w.mouse.pressed(.Left) { g.air.burst("splash", w.mouse.position()) }
    g.air.update(dt)
}

impl pulse.Game for Cave {
    fn draw(g: Cave, mut c: pulse.Canvas) { c.particles(g.air) }
}
```

One `Particles` has all kinds of a game. `burst(name, at)` lets as many go at once as the file says, and `pour(name, area, dt)`, in every update, one after another. `color: .Some(2)` gives a whole burst one of the colours, and `after: 0.2` lets it wait. `clear` takes all away. Particles are drawn in points of the scene, so `c.particles` goes in the block of its camera, and they are no part of what a game saves.

| A `.particles` file | |
|---|---|
| `count`, `rate` | How many are in a burst, and how many come in a second while they pour |
| `life` | For how many seconds each is there, `from` one number `to` another |
| `speed`, `direction`, `spread` | How they begin: in points per second, and in degrees, where 0 is right and 90 down. A `spread` of 360 is all around |
| `push` | `x` and `y`, added to how all of them begin |
| `gravity` | How much faster they fall with each second. Smoke has less than 0 |
| `drag` | How much the air holds them |
| `sway`, `sway_speed` | How many points they swing to each side, and how often in a second |
| `sprite`, `play` | A `.sprite` file and one of its animations. Without it they are squares |
| `size`, `end_size` | Points for each pixel of the sprite, or the side of a square, and what becomes of that |
| `colors` | Each has one of them, as a tint if there is a sprite |
| `fade` | For which part of its life it fades away, up to 1 |
| `glows` | They add light, as in `.Additive` |

### Shaders

A shader is a small program for the graphics device that says what colour each pixel of a sprite or an image becomes. It is a file among the game's assets, `frost.wgsl`:

```wgsl
// Turns it to ice.
// for: sprite
struct Settings {
    color: vec4f,  // colour = #bfe8ff
    amount: f32,   // 0 to 1 = 0.6
}

fn shade(at: vec2f, s: Settings) -> vec4f {
    let here = pixel(at);
    let grey = dot(here.rgb, vec3f(0.3, 0.59, 0.11));
    let glint = step(0.93, random(floor(at) + floor(thing.time * 3.0)));
    return vec4f(mix(here.rgb, s.color.rgb * (0.4 + grey) + glint, s.amount), here.a);
}
```

`shade` returns the colour of one pixel. `at` is where that is in the picture, counted in the picture's own pixels, and all colours have straight alpha. The comments count: the first line says what it does, `for:` what it suits, and the one behind each setting how far it goes and where it starts. A setting is a number, `f32`, or a colour, `vec4f`.

| In a shader | |
|---|---|
| `pixel(at)` | The colour of the picture at a place. Clear outside of it |
| `thing.size`, `thing.place`, `thing.time` | The size of the picture in its pixels, where this pixel is on the canvas in points, and the time that the game gives it |
| `random(p)`, `noise(p)` | From 0 to 1 and always the same for a place: a grain, and smooth hills about as wide as 1 |
| `// room: 2` | Lets it draw so many pixels around the picture as well, for an outline or something that bends |

A game loads it beside its textures, and draws with it in a block:

```blood
pub struct Pond { duck: pulse.Texture, frost: pulse.Shader, outline: pulse.Shader, cold: f32, time: f64 }

fn Pond.new(mut assets: pulse.Assets) -> Pond fails { pulse.Error } {
    Pond { duck: assets.texture("duck.png")?, frost: assets.shader("frost.wgsl")?, outline: assets.shader("outline")?, cold: 0.0, time: 0.0 }
}

impl pulse.Game for Pond {
    fn draw(p: Pond, mut c: pulse.Canvas) {
        c.shade(p.frost.with("amount", p.cold), time: p.time) { mut c => c.image(p.duck, .{ x: 40.0, y: 40.0, w: 72.0, h: 60.0 }) }
        c.shade(p.outline) { mut c => c.image(p.duck, .{ x: 160.0, y: 40.0, w: 72.0, h: 60.0 }) }
    }
}
```

Pulse has a few of its own, whose names have no ending:

| | | Settings |
|---|---|---|
| `outline` | A line around it | `color`, `width` |
| `flash` | All of it in one colour, for a hit | `color`, `amount` |
| `sway` | Bends in the wind | `reach`, `speed` |
| `dissolve` | Crumbles away, with a glowing edge | `glow`, `amount` |
| `shine` | A band of light runs over it now and then | `color`, `every`, `width` |
| `ghost` | Pale, striped and drifting | `color`, `clear` |
| `wobble` | As if seen through water or hot air | `reach`, `size`, `speed` |
| `water` | Light moves over what is blue, on a whole lake of tiles without a seam | `light`, `amount`, `speed`, `grain` |
| `dusk` | Evening, for the whole picture | `dark`, `light`, `amount` |
| `vignette` | Darker towards the corners, for the whole picture | `color`, `amount` |
| `crt` | An old television, for the whole picture | `bend`, `lines`, `split` |
| `iris` | Closes to a circle, for the whole picture, to go from one place to another | `color`, `closed`, `x`, `y` |

`with(name, value)` and `with_color` return a copy with other settings, and `set` and `set_color` change one that the game keeps. A setting that the shader does not have is a pink box. In [a scene](#scenes-and-maps) a sprite has its shader in the file, and `g.farm.edit("duck") { mut duck => duck.set("amount", 0.8) }` changes it.

Shapes, text and maps in the block are drawn as always. A tile of a map has its shader in the `.sprite` file: see [Scenes and maps](#scenes-and-maps). Sprites with the same picture, shader and settings are one draw call, also if their `time` differs.

**The whole picture** goes through a shader with `shade_picture`. It takes all that is drawn so far, and what is drawn after it stays as it is:

```blood
c.scene(g.village, time: g.time)
c.shade_picture(g.dusk, time: g.time)
c.text("apples 3", .{ x: 16.0, y: 16.0 }, 20.0, pulse.Color.WHITE)
```

Several, one after another, go on top of each other. `pixel`, `thing.size` and `thing.place` are in points then, and beyond its edge the picture goes on with what is at the edge. A shader is for this if its comments say `// for: picture`. [A scene](#scenes-and-maps) can have them in its file. Each costs the graphics device as much as covering the window once more.

A mistake in a shader is a `pulse.Error` with its line, in the same words for you and for whoever wrote it for you: ``frost.wgsl, line 12: no definition in scope for identifier: `gray` ``. What the comments say is checked when the game is made, and the rest before the first picture, since only the graphics device can. Textures cannot be read other than with `pixel`, because browsers refuse much of what a desktop would take. A shader that is right on one system can still be too slow on a small one, above all with loops: only a look at it on a phone tells.

### Text

```blood
c.text("GAME OVER\nPress Space", c.bounds().center(), 40.0, pulse.Color.WHITE, align: .Center, vertical: .Middle)
```

The size is a font size as in CSS, in points: capitals are 0.7 of it high. Text goes right and down from its point, unless the options say otherwise:

| Option | |
|---|---|
| `align` | `.Left`, `.Center`, `.Right`: where the point is on each line |
| `vertical` | `.Top` of the capitals, `.Middle` between there and the last baseline, first `.Baseline`, or `.Bottom` of letters like g in the last line |
| `letter_spacing` | Added between letters, as a fraction of the size: 0.0 |
| `line_height` | From one baseline to the next, as a fraction of the size: 1.2 |
| `font` | `.Some(g.font)`, one of the game's [fonts from files](#text). `.None` is the built-in one |

`pulse.text_bounds` takes the same arguments without the colour and returns the area as a `Rect`. It needs no canvas, so `update` can use it too, for instance to see whether the mouse is on a word. To use the same options often, keep a `pulse.TextOptions` and pass that.

Without a `font`, text is in the built-in one, which is made of dots, ten to the size. It has the printable ASCII characters. Its letters are sharp when a dot is a whole number of pixels, so when the size is a multiple of 10 pixels. Such text also moves to the nearest whole pixel, unless it is turned.

Other fonts come from TrueType files, `.ttf`, among the game's [assets](#asset-files):

```blood
namespace inn

pub const ASSETS: Vec<pulse.Asset> = [.{ name: "Lora.ttf" }]

pub struct Inn { book: pulse.Font }

fn Inn.new(mut assets: pulse.Assets) -> Inn fails { pulse.Error } { Inn { book: assets.font("Lora.ttf")? } }

fn Inn.update(mut _i: Inn, mut _w: pulse.Window, _dt: f32) {}

impl pulse.Game for Inn {
    fn draw(i: Inn, mut c: pulse.Canvas) {
        c.text("Zażółć gęślą jaźń", c.bounds().center(), 32.0, pulse.Color.WHITE, font: .Some(i.book), align: .Center)
    }
}
```

They are smooth at any size, turned or zoomed too, and pairs of letters like AV stand as close together as the font wants. A letter that the font does not have is the font's own box; `Font.has` tells before.

| Option of `Assets.font` | |
|---|---|
| `characters` | Characters to load besides those of the European languages with Latin letters, such as `"ΑΒΓαβγ"`. A font that has them is needed too |
| `detail` | How many pixels the size of the font is in its texture: 96. Letters more than twice as large as that on the screen get slightly rounded corners, so a font for a very large title may want 200. More takes longer to load, and more memory |

At 96, a font takes about a tenth of a second to load and 5 to 10 MB on the graphics device. [Google Fonts](https://fonts.google.com) has many that may come with a game. A font with PostScript outlines, `.otf`, cannot be read, nor one packed for web pages. There are no ligatures, and no scripts whose letters join or change places, like Arabic or Devanagari.

`pulse.wrap_text(text, 300.0, 18.0)` breaks a text into lines of at most 300 points, between its words.

### Sound

```blood
namespace frog

/// The files in assets/ that the game needs.
pub const ASSETS: Vec<pulse.Asset> = [.{ name: "hop.sound" }, .{ name: "pond.sound" }]

pub struct Frog { hop: pulse.Sound, pond: pulse.Sound, x: f32 = 100.0 }

fn Frog.new(mut assets: pulse.Assets) -> Frog fails { pulse.Error } {
    Frog { hop: assets.sound("hop.sound")?, pond: assets.sound("pond.sound")? }
}

fn Frog.update(mut f: Frog, mut w: pulse.Window, _dt: f32) {
    w.sounds.music(f.pond)
    if w.keys.pressed(.Space) {
        f.x += 60.0
        w.sounds.play(f.hop, pan: 2.0 * f.x / w.width() - 1.0)
    }
    if w.keys.pressed(.M) { w.sounds.set_volume(.Music, 1.0 - w.sounds.volume(.Music)) }
}

impl pulse.Game for Frog { fn draw(f: Frog, mut c: pulse.Canvas) { c.circle(.{ x: f.x, y: 300.0 }, 20.0, pulse.Color.WHITE) } }
```

A sound is a WAV, MP3 or FLAC file, or a `.sound` file. That is a small one which says how a recording beside it is to be played, `pond.sound`:

```json
{ "file": "pond.mp3", "group": "music", "volume": 0.6, "loops": true, "loop_from": 4.3, "loop_to": 20.2 }
```

or how to make an effect without any recording, `hop.sound`:

```json
{ "effect": { "tone": "sine", "note": 55, "slide": 12, "hold": 0.03, "fall": 0.15 }, "vary": 1 }
```

| `Window.sounds` | |
|---|---|
| `play(sound, volume, pitch, pan, loops, fade, at)` | Plays it, also if it is playing already. All but the sound may be left out. `pitch` is in semitones and `pan` goes from -1, left, to 1, right. `at` begins at so many seconds of the recording |
| `scene(scene, from, volume)` | [What is placed in a scene](#sounds-in-a-scene), as it is heard from a point. In every update, too |
| `music(sound, fade)` | Plays this over and over instead of any other music, and fades from one to the other. If it is on already it just goes on, so call it in every update |
| `stop(sound, fade)`, `stop_all(fade)` | Fades out, as long as the file says or for `.Some(seconds)` |
| `start(sound, ...)` | `play` that returns a `pulse.Playing`, for `change(playing, options)`, `stop_one(playing)` and `is_one_playing(playing)`: an engine that speeds up, for instance |
| `is_playing(sound)`, `duration(sound)` | |
| `set_volume(group, volume, fade)`, `volume(group)` | Of all `.Effects`, `.Music` or `.Ambience`, for a page with settings |
| `create(samples, rate, volume, vary, group, loops)`, `destroy(sound)` | A sound of numbers from -1 to 1 that the game works out itself |

| In a `.sound` file | |
|---|---|
| `file` or `effect` | The recording, seen from the folder that this file is in, or how to make one. A recording comes along, and need not be in the game's list |
| `volume` | 1 is as it was recorded |
| `vary` | How many semitones it is higher or lower each time, at most, so that one that is heard often does not tire |
| `group` | `"effects"`, `"music"` or `"ambience"` |
| `from`, `to` | The part that is played, in seconds |
| `loops`, `loop_from`, `loop_to` | Whether it goes round, and between which times. It begins at `from` all the same |
| `fade_in`, `fade_out` | Seconds, when it is played and when it is stopped |

| In its `effect` | |
|---|---|
| `tone`, `width` | `"square"`, `"saw"`, `"sine"`, `"triangle"`, `"noise"` or `"metal"`. How much of a square wave is up: 0.5 |
| `rise`, `hold`, `fall`, `punch` | Seconds to get loud, to stay so and to fade, and how much louder it is at first, from 0 to 1 |
| `note`, `slide` | The pitch at the start, as on a piano with 60 for the C in the middle, and by how much it has moved at the end |
| `jump`, `jump_at` | By how much the pitch jumps, and after how many seconds, as in a coin |
| `wobble`, `wobble_speed` | How far the pitch goes up and down, and how often in a second |
| `low_cut`, `high_cut` | Takes away what is below and above so many Hz |

Other keys are skipped. `pulse.SoundFile` and `pulse.Effect` are for tools that write such files, and `Effect.samples` is the sound itself. A mistake is a `pulse.Error` when the game is made: `hop.sound: there is no tone "bell", only square, saw, sine, triangle, noise, metal`.

**A song** is a `.song` file, written with the notes of its instruments. The editor writes it too, but it is easy to read. `meadow.song`:

```json
{
    "tempo": 84,
    "instruments": [
        { "name": "bell", "effect": { "tone": "sine", "fall": 1.1 } },
        { "name": "frog", "sound": "hop.sound", "volume": 0.5 }
    ],
    "tracks": [{ "instrument": "bell" }, { "instrument": "frog" }],
    "patterns": [
        { "name": "A", "steps": 16, "tracks": ["D5 . . . | B4 . G4/70 . | . . A4 . | B4", ". . . . | frog . . . | . . . . | frog"] },
        { "name": "B", "steps": 16, "tracks": ["C5 . . . | E5 . G5/80 . | . . E5 . | -"] }
    ],
    "order": ["A", "A", "B", "A"]
}
```

`assets.song("meadow.song")?` makes a `Sound` of it when the game is made, for `w.sounds.music(g.meadow)` in every update. The sounds that its instruments name come with it, and need not be in the game's list.

| In a `.song` file | |
|---|---|
| `tempo`, `beat` | Beats in a minute, 120, and steps in a beat, 4 |
| `volume`, `group`, `loops`, `fade_in`, `fade_out` | As in a `.sound` file, but it is music, goes round, and fades out in a second, if they are left out |
| `instruments` | Each has a `name`, and an `effect` or a `sound`: a `.sound` or `.wav` file, seen from the folder of the song. `note` is the note that the sound has as it is, 60. With `sustain` a note goes on until the next one in its track, and a `drum` has its own pitch whichever note is written |
| `tracks` | Each plays one note at a time, on its `instrument`. It may have a `volume` and be `muted` |
| `patterns` | A `name`, how many `steps`, and a line of steps for every track. What is missing is silent |
| `order` | The patterns to play, one after the other |

| A step | |
|---|---|
| `.` | Nothing new |
| `D5`, `F#4` | A note. `C4` is the C in the middle |
| `frog` | An instrument as it is, such as a drum |
| `D5:frog`, `D5/70` | A note on another instrument, and at 70% of the volume |
| `-` | Stops the note before |
| `\|` | Nothing, only for the eye |

`pulse.SongFile` is for tools that write songs. In a browser a game with `assets.song` takes about 75 KB more than one with only `assets.sound`, or 30 KB compressed.

A `Sound` is only a number, to copy and keep anywhere. Sounds come from `update`, never from `draw`. At most 64 play at once, and then one more takes the place of the oldest. Many together do not crackle: what is too loud is bent, not cut off. Without a sound device a game is silent, and nothing fails.

**A test** hears nothing, but knows what was played, and `w.sounds` tells the same as in a window:

```blood
test "the frog hops" {
    let h = pulse.Headless.new(Frog.new, .{ assets })?
    h.tap(.Space)
    let _ = h.run(3, Frog.update)
    assert h.played() == ["pond.sound", "hop.sound"]
}
```

A program that shows the pictures of a `Headless` game can play its sounds with a `pulse.Speaker`: `speaker.play(mut h)` after every update.

**In a browser** a page may make no sound before the player has pressed a key or a button in it. Music waits for that, and an effect from before is not heard. A game that uses `assets.sound` takes about 170 KB more there, or 80 KB compressed, most of it for reading JSON, which a game with a `.sprite` file has already. A game with a scene has all that is needed for sounds in it, about 45 KB compressed, whether there are any or not.

### Time

`dt` is the time since the last update: 0 in the first, and at most `pulse.MAX_DT`, a tenth of a second. `Window.time` is the sum of all `dt`s. While a window is hidden or minimized there are no updates, and when it is seen again the game goes on where it was. A game that runs slower than ten updates a second slows down. For fixed steps, add up `dt` in the struct.

`Window.time` goes on when the game pauses. A `pulse.Clock` in the struct is a time that can stop:

```blood
fn Lamp.update(mut l: Lamp, mut w: pulse.Window, _dt: f32) {
    l.clock.tick(w.time())
    if w.keys.pressed(.Space) { l.clock.toggle() }
    if w.lost_focus() { l.clock.pause() }
}
```

It starts as `pulse.Clock.new()`. `time` is its time in seconds, and there are `resume` and `is_paused`.

**Numbers.** Points and all that is measured in them are `f32`: positions, sizes, the window's too, and speeds. So is `dt`, which they are multiplied with. Times from a start on are `f64`, or they would get coarse in a long run: `Window.time`, `Clock.time`, `Headless.Config.start` and the `dt` that is added up to them there. Pixels of textures and pictures are counted, in `u32`.

**`max_frames`** in `pulse.Config` ends a run by itself, for a script or a test that nobody watches: `pulse.run(.{ max_frames: .Some(120) }, ...)`. Frames in which the window is hidden count too, about ten a second, so such a run always ends.

**While an edge is dragged**, macOS and Windows do not return to the loop, so `pulse` draws from GLFW's size and refresh callbacks. The picture follows the size, but the game stands still until the button is let go, and then loses all but a tenth of a second. Input is kept for the next update. On Linux the loop keeps running.

**In tests**, `pulse.Headless` runs a game without a window or GPU, with a fixed `dt`:

```blood
test "holding Right moves the bat" {
    let h = pulse.Headless.new({ _ => Bat {} }, .{ width: 800.0, height: 600.0 })
    h.send(.Key { key: .Right, down: true })
    assert h.run(60, Bat.update) == 60
    assert h.game.x > 790.0
}

test "Escape quits" {
    let h = pulse.Headless.new({ _ => Bat {} }, .{})
    h.tap(.Escape)
    assert h.run(5, Bat.update) == 1
}

test "a picture" {
    provide { std.Unsafe, pulse.Offscreen } {
        let h = pulse.Headless.new({ _ => Bat {} }, .{ width: 800.0, height: 600.0 })
        let picture = h.picture()?
        assert picture.width() == 800
    }
}
```

`h.tap(key)` presses a key and lets go of it, for the next update, and `h.send` queues any `pulse.Event`. `h.step(Bat.update)` is a single update, `h.game` is open to look at and change, and `h.draw()` draws without a GPU. `h.picture()?.to_png()?` is a file to look at. `Headless.Config` has `assets` too. Tests run in the folder of the workspace, so there it is `AssetBundle.open_in("bat/assets", ASSETS)?`, or one made with `AssetBundle.new()` and `insert(name, bytes)`. `pulse.debug.vertices` tells whether two such pictures are the same, and `pulse.debug.web_canvas` gets one from the game's export [for a browser](#for-a-browser).

**Many pictures**, for a video or a preview in another program, are made by a `pulse.Painter`. `h.picture()` opens the graphics device each time, and a painter keeps it, with the textures, until its `release`. Its pictures are the same to the byte:

```blood
/// `n` pictures of the game, `dt` seconds apart.
fn film(mut h: pulse.Headless<Bat>, n: u64, dt: f64) -> Vec<pulse.Pixels> needs { std.Unsafe, pulse.Offscreen } fails { pulse.Error } {
    let painter = pulse.Painter.new()?
    defer pulse.Painter.release(move painter)
    let out: Vec<pulse.Pixels> = []
    for i in 0..n {
        let _ = h.step_by(if i == 0 { 0.0 } else { dt }, Bat.update)
        out.push(painter.picture(h)?)
    }
    out
}
```

`step_by` is `step` with a `dt` of its own, for a program with a real clock. It is passed on as it is, so it should be 0 in the first update and never more than `pulse.MAX_DT`, as in a window. One painter can take turns between games, and sizes may change. It uploads a texture when its pixels have changed, then all of it.

**A tour** is a program that plays a game by its keys and takes pictures on the way, made with `pulse.debug.Tour`. `examples/village/src/tour.blood` is a short one, and `examples/tidelight/src/tour.blood` plays a game from its beginning to its end. `python3 tools/bench.py BEFORE AFTER OUT` runs the tours in two versions of this repository and compares pictures, speed and download size. The checks do that for every pull request, and write the result in a comment, with a page to play that version on.

### In a package of its own

`tools/new_game.sh` makes all of this and more, for [the editor](#a-project). By hand, a game is a package, in one workspace with `pulse`. That comes as a Git submodule of the game's repository, at the tag of [a version](CHANGELOG.md):

```sh
git submodule add https://github.com/moomerman/pulse.git engine
git -C engine checkout v0.1.0
```

```
workspace.blood
engine/               this repository, at that version
bat/
  package.blood
  src/bat.blood       the game and its `main`
  src/web.blood       for a browser
  web/index.html
```

```blood
// workspace.blood
Workspace { members: ["engine/pulse", "bat"] }   // for the editor also "engine/wire" and "engine/player"

// bat/package.blood
Package {
    name: "bat"
    entry: "bat.main"
    ffi: Ffi { symbols: ["web_*"] }   // `Ffi {}` without a browser build
    deps: [Dep { name: "pulse", source: .Path { path: "../engine/pulse" }, allow_ffi: true }]
}
```

`allow_ffi` and `ffi` are there because `pulse.run` needs `std.Unsafe`, which only the `main` that is the package's `entry` may provide. Libraries to link come from the manifest of `pulse`. Then, next to `workspace.blood`:

```sh
blood pkg lock                      # once: for the package that `pulse` needs
blood check && blood test
blood build bat.main -o bat/bat
```

Commit `engine` and `package.lock`. Whoever clones the game adds `--recurse-submodules`, or runs `git submodule update --init` afterwards. For another version, `git -C engine fetch --tags`, check out its tag, run `blood pkg lock`, and commit both again; [CHANGELOG.md](CHANGELOG.md) says what to change in the game.

**Why not as one of Blood's own packages,** with `source: .Git { ... }`? Blood can fetch one, but lets no fetched package read raw memory: "needs `std.Unsafe`, which an external dependency may never hold". `pulse` needs that for wgpu-native's structs and for the callbacks of a window. It may do so as a member of the game's workspace, which a submodule is. That was tried with Blood 0.0.30. Should a later version allow it, there is more in the way: a fetched package may only have namespaces that begin with its own name, so `wgpu` and `glfw` would have to be in `pulse`, and the game would have to list each C callback and export of `pulse` in `allow_callbacks`, some thirty.

### For a browser

A game adds one export, in a namespace of its own, and a page:

```blood
// bat/src/web.blood
namespace bat.web

@export("web_game")
pub fn game(mut call: pulse.web.Call) -> bool {
    provide { pulse.web.Browser } { pulse.web.handle(mut call, [], { _assets, _seed => bat.Bat {} }, bat.Bat.update) }
}
```

The empty list is that of its [files](#asset-files). With files, making the game can fail, and `refuse` has the page say why:

```blood
namespace pounce.web

@export("web_game")
pub fn game(mut call: pulse.web.Call) -> bool {
    provide { pulse.web.Browser } {
        pulse.web.handle(mut call, pounce.ASSETS, { mut assets, _seed => pounce.Pounce.new(mut assets)? }, pounce.Pounce.update) catch { e => call.refuse("$e") }
    }
}
```

The page fetches the files that the list names, all at once, before the game is made. The module asks for them, so the page needs no list of its own, only the folder if that is not `assets` beside it: `play('pounce.wasm', { assets: '../assets' })`. Files that are [embedded](#asset-files) are not fetched. If one is missing, the page says `../assets/cat.png: HTTP 404. The game needs this file.`

```html
<!-- bat/web/index.html -->
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bat</title>
<link rel="icon" href="data:,">
<script type="module">
  import { play } from '../../pulse/web/host.js'
  play('bat.wasm')
</script>
```

```sh
blood build bat.web --target wasm32-unknown-unknown --emit cdylib -o bat/web/bat.wasm
python3 -m http.server 8000 --bind 127.0.0.1   # then open http://127.0.0.1:8000/bat/web/
```

The build needs `wasm-ld` (`brew install lld`, or `apt install lld`), but not GLFW, wgpu-native or Emscripten. To publish the game, see [below](#sharing-a-game).

`play` fills the page with the game, and shows a message when it quits or cannot run. It takes options for a page that has more on it: `play('bat.wasm', { assets, canvas, title, onQuit, onError })`, described in `pulse/web/host.js`.

### Sharing a game

```sh
python3 pulse/tools/share_game.py bat            # all that this machine can make; or `bat web`, or `bat mac`
```

In a project of `tools/new_game.sh` that is `python3 engine/pulse/tools/share_game.py .`. It builds the game with `--release` and puts into `bat/share/`:

| | |
|---|---|
| `web/` | The page, the module, `host.js` and the assets, for any host of static files. All addresses are relative, so it can be in a folder of a site |
| `bat-web.zip` | The same, with `index.html` at the top, as itch.io wants it |
| `Bat.app` | On a Mac only: the game as an app, with its assets inside |
| `bat-mac.zip` | The same, to send to somebody |

`python3 pulse/tools/share_game.py bat try` plays what is in `web/` in the browser, until Ctrl+C.

The page is the game's own `web/index.html`, with its `import` and folder of assets changed, and whatever else is in `web/` goes along. Its `<title>` is the game's name, also of the app, unless there is a `--title`. A square `icon.png` beside `package.blood`, best of 1024 by 1024 pixels, is the icon of both. The app needs a `main`, `bat.main`, and `--id com.example.bat` gives it an identifier of your own.

A browser needs WebGPU, and the site HTTPS. The app is for the kind of Mac that it was made on, Apple silicon or Intel, with macOS 11 or later.

**Apple's check.** macOS opens an app that was downloaded only if Apple has checked it. Otherwise the player has to open it once, and then allow it in System Settings, Privacy & Security, Open Anyway. The check needs a paid Apple developer account, with a "Developer ID Application" certificate in the keychain and a login that `xcrun notarytool store-credentials` has saved:

```sh
python3 pulse/tools/share_game.py bat mac --sign "Developer ID Application: Your Name (TEAMID)" --notarize PROFILE
```

### The games online

Windfall, Tidelight, In Bloom and Mossback are at <https://moomerman.github.io/pulse/>, to play in any browser with WebGPU, which on an iPhone is iOS 26 or later. The workflow `.github/workflows/site.yml` builds them and puts them there after every change of `main`. To add a game, link to it in `site/index.html` by the name of its folder in `examples/`. `sh tools/make_site.sh DIR` makes the same site on your machine.

### Random numbers

A game that uses them keeps a `std.rand.Rng`, and has a function that makes a new game from a seed. Then the same seed and input give the same game, in a test too. `main` gets the seed from the system, and a browser's page passes one to the function that makes the game in `pulse.web.handle`:

```blood
pub fn Cave.new(seed: u64) -> Cave { Cave { rng: std.rand.seeded(seed) } }

// in `main`, which then also provides `std.sys.Host` and handles `std.os.Errno`
let seed = std.rand.below(std.u64.MAX)?
let _ = pulse.run(.{ title: "Cave" }, { _ => Cave.new(seed) }, Cave.update)?

// in the export
pulse.web.handle(mut call, [], { _, seed => cave.Cave.new(seed) }, cave.Cave.update)
```

## In a browser

Add `?seed=7` to a page's address for the same random numbers every time, as with `--seed 7` in Thirst, and `?t=1.5` to freeze the time at 1.5 seconds.

wgpu-native does not run in a browser, so `pulse/web/host.js` takes the place of `run.blood` and `renderer.blood` in `pulse/src/pulse/internal`. It passes the page's keyboard, mouse, wheel, touch and focus events to the module, tells it before every update how the gamepads are, updates the game once per animation frame, and has it drawn then and whenever the size changes. The module gives it the shader, vertex layout, blend modes, and for each picture [a frame](#a-frame), and it makes the WebGPU calls. In the same way it plays with Web Audio [what is to be heard](#what-is-heard). The module imports nothing: `host.js` calls its `web_*` exports, which copy each picture into buffers that `host.js` allocated. So `pulse/package.blood` needs no wasm-only linker flags, which would break the native link.

A module has fifteen of those exports. An export cannot be generic, so what depends on the game's type goes through `web_game`, which the game writes; its argument says whether to load, open, update, draw or close. `load` comes first: then `web_asset_name` tells the page which files to fetch, `web_asset` takes each, and `open` makes the game with them. If that fails, `web_message` says why. The others are the same for every game and stay in `pulse/src/web/web.blood`. A build exports only the namespace that it is given, but also what that calls as C functions, and `handle` calls each of them through the `extern service` that `Browser` is. If one were missing, the build would fail to link.

An export cannot declare `needs { std.sys.Random }`, but it can `provide` a layer in its body, next to `pulse.web.Browser`, for an `update` that has such `needs`. Only layers written in Blood will do: `std.sys.Random.Live` calls the system's `getentropy`, which a page does not have, so the module does not link. That is why the page passes a seed.

If you change `Op`, `Call`, `Setup` or `FrameInfo` in `pulse/src/web/web.blood`, `Draw`, `TextureCommand` or the numbers in `Blend` in `pulse/src/pulse/internal/frame.blood`, or `SoundCommand` in `audio.blood` beside it, change the numbers in `host.js` too. Tests pin them on the Blood side.

## The editor

`editor/` shows a game in a window, builds it again whenever its source is saved, and goes on where the game was. It has been tried on macOS, and on Linux without a display.

```sh
blood build editor.main --release -o editor/editor
editor/editor examples/garden
```

The editor builds the player and the game itself, into `.editor/` in the project. `--size 960x540` is the game's size in points; without it that is 800x600.

| Button | Key | |
|---|---|---|
| Pause, Play | F6 | |
| Step | F7 | One update, and then a pause |
| Arrange | F8 | Stops the game, and what is in its [scene](#arranging-a-scene) can be moved |
| Reload | F5 | Builds again if the source has changed, and reads the assets again. The state stays |
| Restart | Shift+F5 | A new game |
| Share | | Makes [what players get](#sharing-a-game) |

A gamepad plays the game too while its picture has the keyboard. If that ever stops the game from running, start the editor with `PULSE_NO_GAMEPADS=1`. All other keys go to the game while its picture has the keyboard, which it has at the start and after a click on it; those with Cmd do not. The game hears that every key and button is up when something else gets the keyboard, also another program's window. Keys are told apart by what they print on a US keyboard. On a Mac laptop the F keys may need fn.

The line at the bottom has the last build and what became of the state, and how fast the game is. The panel on the right has the [speed](#speed) and, in its other tab, what the game prints. On the left are the project's [sprites](#drawing-sprites) and [sounds](#sounds-in-the-editor), and each that is open has a tab beside the game's.

**The game stays in sight.** What you open has the middle, and the game goes on at the top right, above the settings, where it shows each change. A click on it plays it there. "Larger" gives it more room, and "Back to the middle", like its tab, all of it. A narrow window has no room for the list, and a very narrow one none for the panel. If a build fails, the compiler's whole message is below the game, which goes on with the build before. If the game traps or hangs, the message with its file and line is there, and the game goes on from its last snapshot.

**Without anybody watching**, a window needs `--frames N`: the editor refuses to open one without it when it was not started from a terminal. `--offscreen` opens no window at all, `--screenshot PATH` saves what it shows at the end (on Linux only with `--offscreen`), and `--do` carries out actions (`--do help` lists them):

```sh
editor/editor examples/garden --offscreen --do "until running; down d; wait 30; up d; screenshot /tmp/a.png; print"
editor/editor examples/garden --offscreen --do "until running; wait 60; speed"
editor/editor examples/garden --offscreen --do "open bee.sprite; wait 3; colour d12f2e; click 4 9; wait 2; print"
```

The last one changes `bee.png`.

### The list on the left

Everything that a game has is in one list, which stays the same whatever is open. **"In the game"** is what a player meets: its code, the scenes and the screens. **"Made of"** is what those share: sprites, tables, particles, shaders and sounds.

- Below the scene that the game shows is all that is in it, the highest at the top, also while the game runs. A click on a thing stops the game to [arrange](#arranging-a-scene) it, and a click on the scene itself has the settings of the whole. In the same way the screen in front has its texts and buttons below it.
- The row that is red is what the panel on the right is about.
- The plus makes another one. A new scene is empty, and its panel has the lines with which the game shows it.
- A file opens in a tab with thin letters, which the next one takes over, so looking around leaves no tabs behind. A second click on it keeps the tab, and so does any change.
- **The name at the top of the panel on the right can be changed.** Enter takes it, and everything that names the file is changed with it: the scenes, screens and tables, and the code. Beside it is what sort of thing it is: an "Asset" is shared by all that use it, and what is "In this scene" is there once.
- A click on a heading closes that part. Of a long one only the first eight are there at first, and the last row has the others.

### Reading the code

The files of `src` are under "Code" in the list, and a click opens one. Beside it is **what each part does, in words**: the first sentence of what is written above it with `///`, or its name. A click there brings the part into sight, and a click in the code says which part that is. Those that every game has alike, such as `hot.blood`, and the tests are behind the last row.

- "Uses" has the files that the part names, such as a sound or a screen. A click opens them.
- **"Ask Claude about this part"** begins a [request](#asking-claude) with its name.
- The editor shows the code and does not change it. Whatever Claude or another program writes is there at once.

### Sharing from the editor

"Share" runs [`share_game.py`](#sharing-a-game) for the project, while the game goes on, and the panel on the right lists what is in `share/` then: a folder and a zip for the web, and on a Mac an app and its zip. "Try it in the browser" plays the web page from this machine, until the editor ends, and "Show in Finder" opens the folder. If the game does not build, the panel says why. Signing for Apple needs the command. A project from before this was there needs a new copy of `pulse` in `engine/`.

```sh
editor/editor examples/garden --offscreen --do "until running; share; until shared; print"
```

### Speed

Under the game is a graph with a bar for each of its last frames, a few seconds of them. The line across it is 16.7 ms, what a frame has at 60 a second. A bar with a red top came late. A dashed line is where a new build begins, so you see at once whether what you have just saved made the game slower.

| Colour | |
|---|---|
| Update, draw | Your game's own functions |
| Graphics | From the end of `draw` until the graphics device is done |
| Editor | Getting the picture into the editor's window. A game that runs alone does not pay this |
| Waiting | The rest of the time until the next picture |

The panel has the usual time of each, a median, beside that of the build before; one that ran for less than half a second is skipped. What has become more than a fifth slower is yellow, what is as much faster green. The graph is also in the corner at the bottom, small, while you draw a sprite. A pause and the loading of a build count as nothing.

**One frame.** Click a bar and the game pauses and shows that very frame, from before a new build too. Drag along the graph, or press Left and Right, with Shift for ten at a time. The panel then has what this frame took beside what is usual for its build, so you see what made it slow. Play goes on from the newest frame, not from the one you look at. The player keeps the last 600 frames, or as many as go into 256 MB, as what was drawn and not as pixels. When the game has died or been restarted, those from before are gone, but not their times.

**Calls.** This tab stops the game and shows the frame as its draw calls, each in the colour of its kind and with its number. The list has them in order, and why each could not be part of the one before: another picture, blend mode, filter or clip. Click one in the list or in the picture, and go on with Up and Down. "Draw only up to" shows the picture as it was after that one. Below is how many there would be less if all pictures were in one file.

**Layers.** This tab shows how often each pixel is painted, from dark blue for only the background to white for the most, and what paints how much. Where many see-through things lie on top of each other, the graphics card does the most work.

Both are of the newest frame, or of the one that you have clicked in the graph. Left and Right go to the next, Step makes a new one, and Play leaves them.

**Parts.** To see where the time goes inside `update` and `draw`, give a piece of them a name:

```blood
fn Hive.update(mut h: Hive, mut w: pulse.Window, dt: f32) {
    w.part("bees") { mut w => for b in mut h.bees { b.fly(mut w, dt) } }
}

impl pulse.Game for Hive {
    fn draw(h: Hive, mut c: pulse.Canvas) {
        c.part("bees") { mut c => for b in h.bees { c.circle(b.at, 3.0, pulse.Color.WHITE) } }
    }
}
```

The panel lists each under Update or Draw, beside its time in the build before. Runs under one name in one frame add up, and a part in a part is listed under it. The block returns what it likes, and so does `part`. One that runs in fewer than half of the frames says so, `(1 in 10)`, and its time is that of the frames in which it ran. Only the first 64 names count, so do not number them. In a window of its own and in a browser the block just runs, so the names can stay in a finished game.

**Allocations** are the blocks of memory that `update` and `draw` ask for in a frame. A `Vec` that is made anew in each frame is one or more, and one that is kept and cleared is none.

A program of your own gets the same from a `pulse.Painter`, `cost` and `parts`, for a `pulse.Headless` made with `parts: true`. After `keep`, `past_picture` makes its last pictures again.

### Drawing sprites

A click in the list opens a sprite, and the plus makes a new one, `NAME.sprite` with a clear `NAME.png`. The game goes on meanwhile, at the top right. **Every stroke is saved at once**, and is in the game about a tenth of a second later. Undo goes back 200 steps, fewer in a very large picture, and is gone when the tab is closed. If another program changes the files, the editor takes that in, as one more step to undo.

| Tool | Key | |
|---|---|---|
| Pencil, Eraser | B, E | The right button erases, also with Fill and Line |
| Fill | G | What has one colour and hangs together |
| Pick a colour | I | Alt does it with every tool |
| Line | L | |
| Select | M | Drag inside to move it. Delete clears it, Esc lets go. ⌘C, ⌘X, ⌘V and ⌘A, also from one sprite to another |
| Held at | H | The point `hold`, on a pixel's middle or edge |
| Mirror, grid, frame before | | |
| Undo, redo | ⌘Z, ⇧⌘Z | Ctrl on Linux |

The arrows move the selection or the whole frame by a pixel, and by eight with Shift. Comma and full stop go from frame to frame, and Space stops the preview.

Below the canvas are the frames of an animation, or all that the picture has. In an animation, the bin takes a frame only out of the animation, and the round arrow shows it once more, without a copy. In "All frames" the bin takes it out of the picture, and the animations are numbered anew. On the right are the colours, the animation's name and speed, the size of a frame, and the lines of code that show the sprite in a game: a new one has to be in `ASSETS`, like every asset.

An animation can be a tile of a [map](#scenes-and-maps). "Solid" keeps things out, "Ledge" only holds what comes from above, and "Mix" gives every place one of its frames. "Round edges" draws the frames with its shore, adds them to the picture, and takes them away again. They follow when you draw on the tile. "Touch up" goes to the first of them: one that you have drawn on yourself stays as you left it.

A picture without a `.sprite` file can be drawn on too, and becomes a sprite when you give the size of its frames. A frame can have 256 pixels on a side. Adding, removing or resizing frames puts them all in one row; the editor refuses that if a second `.sprite` file uses the same picture. It writes `.sprite` files with one animation on each line, and leaves keys that it does not know as they are.

### A sprite from a picture

The plus above the list also takes a picture or a photo: PNG, JPEG, GIF, WebP, BMP, TGA or TIFF, from anywhere, and never changed. "Choose a file…" opens the system's own window (on Linux with `zenity` or `kdialog`), or paste a path. HEIC photos have to be exported as JPEG first. For a picture that is among the assets already, open it and press "Make a small sprite from it…".

The picture and the sprite are side by side, and the sprite follows every change on the right:

| | |
|---|---|
| Take the background away | What looks like the colour at the edges, from the edges inwards. A click on the picture takes another colour. Reach is how different it may look: more takes shadows too. "Also in the holes" does not stop at what is in front |
| Pixels on the longer side | "As is" keeps the size, for a picture that is pixel art already, up to 256 |
| Trim, outline | An outline is within that size |
| Colours | At most so many of the picture's own, or those that your sprites have |
| Sheet of frames | Cut into columns and rows, which become an animation, `play`. Empty ones at the end are left out |

Below, it stands beside your other sprites, as large as they are. "Add to the project" writes the `.sprite` file and its picture, and opens it to be [drawn on](#drawing-sprites). Until then nothing is written.

```sh
editor/editor examples/garden --offscreen --do "import ~/ladybird.jpg; pixels 24; colours 8; wait 2; print; screenshot /tmp/a.png; add; wait 2; print"
```

### Sounds in the editor

The plus beside "Sounds" makes an effect, or takes in a recording: WAV, MP3 or FLAC from anywhere, up to ten minutes, which is copied into the assets. On macOS it takes M4A, AAC and AIFF too, and makes a WAV file of them. A click in the list opens a sound. The editor plays it by itself, also while the game is paused, and **every change is saved** as soon as the slider stands still, in a [`.sound` file](#sound) that the game hears a moment later. The recording is never changed.

| Key | |
|---|---|
| Space | Plays from the start, or from where the recording was clicked last, and stops |
| Esc | Stops, and the next time it plays from the start |
| ⌘Z, ⇧⌘Z | Undo and redo, 200 steps |

**A recording** has two white marks for what is played of it, and two yellow ones for what goes round once the round arrow is on. Drag them, or type their times, such as `4.3` or `1:04.3`. A click anywhere else plays from there.

| | |
|---|---|
| Trim silence | Moves the white marks to where something is heard |
| Even out the level | Sets the volume so that it is about as loud as other sounds |
| Find a loop | Looks for two places that sound alike, so that nobody hears where it goes round |

**An effect** begins with one of the buttons above it, which make another one each time, and then has sliders for its shape, pitch and tone. "Play after every change" lets you hear each. On the right are eight others that are like it: point at one to hear it, and click to keep it. "Change" is how far they may be from it.

```sh
editor/editor examples/garden --offscreen --do "effect hit; start hit; turn fall 0.3; wait 20; print; screenshot /tmp/a.png"
editor/editor examples/garden --offscreen --do "open wind.sound; mark from 0.5; find-loop; wait 20; print"
```

### Writing songs

"Write a song" under the plus beside "Sounds" begins one with a lead, a bass and two drums. It is a [`.song` file](#sound), saved after every change, and `meadow.song` in Garden is one to try. The screen is a tracker: time goes down, and every track plays one note at a time.

A song is made of patterns. "Plays" has them in the order in which they are played: "New" adds an empty one after the one in front, "Copy" one like it that can be changed, and "Repeat" the same one again. A change to a pattern is heard wherever it is played.

| | |
|---|---|
| Z to M, with S D G H J as the black keys | Notes from the octave that is chosen, by the instrument that is chosen on the right. Q to P go on an octave higher |
| Enter, `-` | The instrument at its own pitch, and the end of the note before |
| Comma, full stop | An octave lower and higher |
| Delete, Backspace | Makes a step silent. Backspace goes one up |
| Arrows, Page Up and Down, Home, End | To another step or track, with Shift selecting |
| Cmd or Ctrl with C, X, V, A, Z | Copies, cuts, pastes, selects the whole pattern, and undoes |
| Alt and ↑ ↓ | Louder and softer. The bar beside a note can be dragged, too |
| Cmd or Ctrl and ↑ ↓ | A semitone higher and lower, with Shift an octave |
| Alt and ← → | The pattern before and the next one |
| Space, Shift+Space | Plays from the pattern in front, or from the cursor, and stops. "Pattern" instead of "Song" plays only that one, over and over |

The game is silent while a song is in front, and goes on. What is changed while it plays is heard at once, and the song goes on where it is. "Add" beside "Instruments" has nine to begin with, and every `.sound` and WAV file beside the song can be one. "One pitch, a drum" is for those that are not to be higher or lower, and "Held until the next" for those that go on, such as a flute. Any instrument can play on any track: the notes have its colour.

```sh
editor/editor examples/garden --offscreen --do "open meadow.song; at 0 2; tap z; pattern copy; listen; wait 60; print"
```

### Particles in the editor

The plus beside "Particles" in the list makes a `.particles` file, and a click on one opens it. They fly in the picture all the time while sliders change them, as a burst, as they pour from a point, or from above, and a click lets them go from there. The file is saved as soon as a slider rests. "In the game" has the lines to copy. `splash.particles` in Tidelight and `opening.particles` in In Bloom are there to try.

```sh
editor/editor examples/tidelight --offscreen --do "open splash.particles; particles set gravity -60; wait 30; print; screenshot /tmp/a.png"
```

### Tables in the editor

The [tables](#tables) of a project are in the list on the left, and the plus there makes one. In the middle it is shown with a heading for each field and a row for each thing. If not all columns fit, the names stay where they are, and the arrows above, the left and right keys or two fingers go through the others. **A click on a cell changes it where it stands**: one writes a name, a number, a text or a colour, a switch turns, and a sprite, a sound or a choice opens a list. Beside the table is all that the chosen row has: a slider and a number, a choice, a colour, one of the sprites from a list with their pictures, or how many of each row of another table. An empty number is left to the game. The buttons above add a row, copy it and take it away, and Up and Down move it. A row that another table names can be neither renamed nor taken away before that lets go of it, and nothing is taken that the game would refuse.

"Columns" are the fields, for all rows. The plus there adds one, with its type from a list, and the cross takes it out of every row. The game needs it in its struct before it can do anything with it: "In the game" has the lines for that. A running game goes on with the changed numbers as soon as you let go of a slider, but what it keeps in its own state stays as it was.

```sh
editor/editor examples/mossback --offscreen --do "open plans.table; table row 2; table set warms 6; table amount cost stone 3; wait 40; print"
```

### Arranging a scene

If a game draws a [scene](#scenes-and-maps), Arrange (F8) stops it and lets you move what is in it. A click chooses a thing, where the game shows it now, and a drag moves it, by whole points or freely with Alt. **The file is saved while you drag, and the paused game follows.** Play goes on from there.

Click any other scene in the list to arrange that one, such as the tenth level while the game is at the first. If the game does not show it now, the editor shows it by itself, and all of it. "Whole scene" below the picture does that with a scene that the game does show, for a game that has only a room of it on the screen, or has it in the dark; "What the player sees" goes back.

- Dragging the ground looks at another part of the scene, also where the game's own camera would not go. The wheel goes closer or farther away, on a trackpad with ⌘; two fingers move. The percentage goes back to what the game shows.
- The arrow keys move the chosen thing by a point, and with ⇧ by 8. ⌘D makes another, Delete removes it, ] and [ put it above or below the next, Esc lets go, and ⌘Z undoes.
- Below the game are three tabs, always the same. **Place** has the project's sprites and sounds, and a click puts one in the middle of what you see. **Paint** has the tiles of the ground, and "Done" or Esc ends it. **Shaders** says what it is for, such as "Shaders on frog": the chosen sprite, the tile on the brush, or the whole picture if nothing is chosen.
- The panel on the right has the settings of the chosen thing: its name, where it starts, scale, turn, animation, tint, tags. If the game has moved it since, "Now at" says where it is, and "Start it here" makes that its beginning. Enter takes what is typed, and so does going on to something else. Below are the lines of Blood that go with it.
- The list on the left has all things below the name of the scene, the highest at the top.

**A sound has a mark**, a small loudspeaker, since there is nothing else to see of it. Around the chosen one are two circles: inside the small one it is as loud as it gets, and outside the large one it is silent. Drag the mark, or a circle. "Listen" in the panel plays it as it is heard where the pointer is, while the game stands still.

**A sprite gets a shader** with a click on one of the pictures under "Shaders" below the game, and another click takes it off. They move, and show how this sprite looks with each: those of the project first, and then those that come with Pulse. The panel on the right has the settings of the one that it has, a slider for each number, and "None" takes it off. What a slider does is one step to undo.

- A tile gets one in the same way, such as `water`: choose the map, click the tile, and then "Shaders". All places that have this tile are drawn with it, on every map, since it is in the `.sprite` file. ⌘Z here undoes that too.
- With nothing chosen (Esc), the shaders are those of the whole picture, such as `dusk` and `crt`. A click adds one on top of those that are there, and the panel on the right has all of them: a click there chooses the one to set, and the arrows move it before or after the next. They are in the `.scene` file.
- "Make it mine" copies one of Pulse's into the project, as `my_shine.wgsl`, and "new" makes a small one to begin with. The sprite or tile has it at once. Whoever writes in the file then, in another program, sees every version in the pictures and in the game as soon as it is saved, also while the game runs.
- A version with a mistake is told below the game, with its line. The pictures and the game go on with the last one that was right.
- The time stands still in the paused game, so there a shader that moves does not. The pictures do.

**A sprite gets a behaviour** under "Behaviour" in the panel: "Walker" or "Platformer" makes it one that [the player moves](#behaviours), with a slider for each number and a tick for each way to play. What is changed while the game runs is there at once. At the end of the panel are the lines that the game needs for it, once.

**A map is painted.** Choose it, or "Paint" below the game, and its tiles are there: the animations of its sprite. A click on one takes it on the brush.

- The brush (B), the eraser (E), fill (G), a rectangle (R) and picking a tile from the map (I) are beside the tiles. The right button erases and Alt picks, whatever the tool. Esc puts the brush down, so that a drag moves the view again; with a brush the middle button does that, and a drag that begins outside the map.
- "Shaders" beside "Paint" has those for the tile on the brush, and the panel on the right its settings: see below.
- The panel on the right has how many tiles the map is across and down, adds a row or column at each edge, and says which tile shows where there is none (`base`).
- With nothing chosen, the panel makes a new map from a sprite. It is as large as the game's picture, empty, and above the other maps.
- In the file a tile is a letter, and a new tile gets one that is free, of its own name if possible.

A project without a scene gets an empty one from the panel, with the lines that show it.

What the game's code moves is elsewhere than in the file. The panel says how far, and a drag changes the file by as much as you move it. Whether the game takes that over is up to its code: `examples/village` keeps how far its gardener has gone, and not where that is, so the gardener can be moved while the game goes on.

```sh
editor/editor examples/village --offscreen --do "until running; arrange; until paused; wait 20; choose duck 1; set x 800; wait 30; print"
editor/editor examples/village --offscreen --do "until running; arrange; until paused; wait 20; choose duck 1; shader outline; shade width 2; wait 30; screenshot /tmp/a.png"
editor/editor examples/village --offscreen --do "until running; arrange; until paused; wait 20; choose duck 1; behave walker; behaves speed 200; wait 30; print"
editor/editor examples/village --offscreen --do "until running; arrange; until paused; wait 20; choose ground; tile water; shaders on; shade amount 1; wait 30; screenshot /tmp/a.png"
editor/editor examples/village --offscreen --do "until running; arrange; until paused; wait 20; choose ground; tile water; click 420 400; wait 20; print"
```

### Asking Claude

**"Ask Claude" (⌘K) opens a column of its own at the right, and closes it again.** Type, or dictate with the Mac's own dictation, what should happen: "make this walk across the screen with the keys or a gamepad". The editor starts [Claude Code](https://claude.com/claude-code) in the project's folder, and tells it which scene you look at and what is chosen, so "this" and "it" are enough. What it changes is in the game as soon as it is saved. While it works, the column says so, for how long, and what it has done so far; the button says it too while the column is closed, and when it is done.

- Claude Code has to be installed, and signed in: run `claude` once in a terminal. The editor runs that program as it is and never sees your account. What you ask counts as any other use of Claude Code; if `ANTHROPIC_API_KEY` is set where the editor was started, it is paid for with that key instead.
- **The scene that it works on is locked**, and can be looked at but not changed. Any other scene can be arranged meanwhile, and the sprites and sounds drawn.
- While files are half changed the game may not build. The game goes on with the build before, and the line at the bottom says that it waits for Claude; only what is still wrong at the end is shown as a mistake.
- One request is done at a time, since all scenes share the game's code. Others wait for their turn.
- "Stop" ends one. "Undo" puts the files back as they were before the last one. What you changed in other files meanwhile stays, and so does a file that somebody has changed after it was done; the editor says which.
- Each scene has a conversation of its own, which goes on after the editor was closed: "a bit faster" is understood. "New conversation" forgets it.
- It may change files in the project, and run `blood`, this editor without a window and the game's own snapshot. It is not asked about anything else, and so cannot do that. What `blood` builds and runs is your game, which can do whatever a program can.
- It knows [`AGENTS.md`](#a-project), where a game can say what should hold for every request.

```sh
editor/editor examples/village --offscreen --do "until running; arrange; until paused; wait 20; choose duck 1; ask make this duck twice as large; until answered; print; undo-answer; wait 5"
```

### Laying out a screen

The title, the pause and all other [screens](#screens) of a game are in the list on the left, and the plus makes another one. A click opens one in a tab, as it is in the game. It is there at once, without playing up to it, and also while the game does not build.

- **Drag** a thing to move it, or one of its corners to make it larger. It keeps to the edges and middles of what is beside it, and Alt lets it go anywhere. The arrow keys move it by a point, with Shift by eight. A panel can be dragged once it is chosen, so that one does not take the paper for what is on it.
- **"Phone" and "On its side"** above the picture show it as it is on one, with what is only there for fingers.
- **"Holds on"** is the edge, the corner or the middle that a thing stays with in every window. Another one does not move it in the window that is shown.
- **A button** says on the right which screen it opens, or that it goes back, quits or tells your code a word. A slider or a switch says which setting it changes.
- With nothing chosen, the panel has what belongs to the whole screen: what is behind it, whether it opens on top, and how much of it has to fit in a window. Its keys can be removed there; new ones are written in the file.
- Every change is in the file at once, and the running game follows. ⌘Z takes it back, ⌘D makes another, Delete removes, and `[` and `]` change what is above what.

A screen that opens on top is shown over the first one that leads to it. Texts that the game sets are as the file has them.

#### Their theme

"Theme", below the screens in the list, is how all of them look. Without a file for it, a click makes `game.look`, like the one that the screens have so far. It opens in a tab with everything that can be on a screen, a button in each of its states among it. **Click a thing to change all of its kind.**

- "Like" is the look of Pulse's own that it begins with. A field that is empty is as in that.
- **"Draw one, from how it looks now"** makes a sprite for the buttons, the paper or whatever is chosen, with an animation for each state, and "Edit pixels" opens it. The number for the corner says how many pixels at its edges keep their shape.
- What is heard when a player chooses and presses is chosen from the sounds of the project.
- One of Pulse's looks as it is needs no file. The first screen has a choice for that, "Theme", when nothing on it is chosen.

#### How they lead to each other

"Map of screens", below them in the list, has a small picture of each and an arrow for each way from one to another. It is made from the buttons and keys of the screens, and from `screens.go("dawn")` in the game's code, whose arrows are broken lines. So there is nothing to keep up.

- A click on a screen says what leads to it and where it leads, and has what belongs to the whole of it: whether it opens on top, slides in, or the game is played there.
- **"Try from here"** begins the game with this screen open, and with those that are below it. The same button is above a screen that is laid out.
- A name in red has something wrong: nothing leads there, a player cannot leave it, or cannot with a finger.

### A project

A project is the folder of a game's package. The editor needs to be told nothing else, because:

- its `package.blood` has the game's `name`, NAME;
- `src/hot.blood` has the namespace `NAME.hot`, with the export `hot_game` ([below](#changing-a-game-while-it-runs));
- `assets/`, if there is one, holds its files;
- it is in a workspace, the nearest folder upwards with a `workspace.blood`, which may be the project's own. `pulse`, `wire` and `player` are members of it too.

`examples/garden` is one. This makes a new one, anywhere:

```sh
sh tools/new_game.sh ~/games/bat
editor/editor ~/games/bat
```

It copies `templates/game`, a small game with state, a picture, tests, a `main`, a page for browsers, and an `AGENTS.md` for an agent that writes the game. The project is a workspace and a Git repository of its own, with this one in `engine/`, [as a submodule](#in-a-package-of-its-own), at the commit that is checked out here. So make a game from a tag if others are to have it: the editor and the game's `pulse` should be of the same version, since they talk to each other. To try a change of `pulse` with such a game, commit it here, and then `git -C ~/games/bat/engine pull PATH/TO/THIS BRANCH`.

## Changing a game while it runs

This is the half of [the editor](#the-editor) that has no window: `supervisor/` builds a game whenever its source is saved, and plays it in a process of its own, the player. The game goes on with the new code where it was. After a change to `pulse` itself, build the player again too. If it traps or hangs, another player goes on from the last snapshot of its state, at most about a second old. It works on macOS and Linux, and Windows is not supported.

```sh
blood build player.main --release --export-rt -o player/player
blood build watch.main --release -o watch/watch
watch/watch --name garden --folder examples/garden --output /tmp/garden --player player/player --seconds 60
```

`watch` prints what an editor would draw. Change a colour in `examples/garden/src/game.blood` meanwhile, or draw on `examples/garden/assets/bee.png`.

**Assets** need no build. A picture or a sound that is saved is in the running game about a tenth of a second later, and nothing else about the game changes. Music goes on with the new sound from where it was. If the picture has another size, or another kind of file has changed, a `.sprite` for instance, the game is made again with the state that it has. A file that cannot be read is told like a mistake in the source, and the game goes on as it was. What a game made of a picture's `pixels` itself stays until the next `reload`.

**A game** needs a file for it, `hot.blood`, and two functions that turn its state into text and back:

```blood
pub fn Garden.save(g: Garden) -> str { std.json.encode(g.state) }
pub fn Garden.load(mut g: Garden, text: str) fails { std.json.Bad } { g.state = std.json.decode<State>(text)? }
```

```blood
namespace garden.hot

@export("hot_game")
pub fn game(mut call: pulse.hot.Call) -> bool {
    provide { std.sys.Host, std.Unsafe, pulse.Offscreen } {
        pulse.hot.handle(mut call, garden.ASSETS, garden.Garden.new, garden.Garden.update, garden.Garden.save, garden.Garden.load) catch {
            pulse.Error { message, .. } => call.refuse(message)
            std.json.Bad { expected, .. } => call.refuse("the saved state has no $expected where it should")
        }
    }
}
```

Keep what is saved in a struct of its own, `State`, apart from textures, sounds and whatever else `new` loads: `load` gets a game that `new` has just made, with all of that in it. `@derive(std.Json)` writes and reads `State`; `Vec2`, `Rect`, `Color` and `Clock` have it too. Give every field a default, so that a state from before it was there still loads. `package.blood` needs `hot_game` among its `symbols`.

**What becomes of the state.** If a build has not changed what the fields of the game are, its state stays where it is. If it has, or another player takes over, the state goes through `save` and `load`. `Window.time` and `Window.frame` go along, and so do music and all else that goes round; keys that are held do not. If `load` fails, a new game begins, and `Session.loaded` says why.

**An editor** calls `supervisor.Session.turn` once in every turn of its loop. It never waits for the game or the compiler, and returns true if there is a new picture:

| `supervisor.Session` | |
|---|---|
| `open(config)`, `turn`, `close` | |
| `send(event)`, `play`, `pause`, `step`, `reload`, `restart` | `reload` makes the game again from its state and assets. `restart` begins a new game |
| `status` | `.Waiting` for a build that works, `.Starting`, `.Running`, `.Paused`, `.Quit`, or `.GaveUp` after three failures in a row that each came within three seconds of a start |
| `build` | `.Building`, `.Ready`, or `.Failed` with what the compiler said, or the game if it refused the build |
| `picture`, `pixels` | The last picture, which stays when the game dies |
| `failure`, `failures`, `loaded`, `log`, `snapshot`, `pid` | The last trap or hang, what became of the state, what the game printed |

The player makes one update for each picture, as a window does, and starts on the next when `turn` has taken the last. So the game runs as fast as the editor's loop.

`blood test` also goes through all of this with a copy of Garden in a temporary folder, which takes half a minute. `blood test --skip-tag build` leaves that out.

## A frame

`Canvas` is the only front end. It records a picture as data, and `renderer.blood` and `host.js` carry it out, in the same steps and without deciding anything:

| | |
|---|---|
| Texture commands | Create, write or destroy the texture in a slot, or put a shader there. Queued by `Window.textures`, and carried out once, before the next picture |
| Vertices | 32 bytes: position in points after all transforms, place on the texture, colour with straight alpha. Two for each corner of a picture with a shader |
| Indices | Three for each triangle |
| Draws | A range of the indices, and their texture slot, sampler, blend mode, clip in pixels, shader and its settings |
| Settings | 256 bytes for each shader with settings of its own |
| Uniform, clear colour | From points to clip space, and the background |

`begin` in `canvas.blood` starts a new draw when the state differs from the last draw's. Slot 0 is a white pixel, which shapes and the built-in font are drawn with, so they are no special case. Each blend mode is a pipeline, and a second one for the letters of fonts from files, each sampler a bind group with the uniform (group 0), and each texture a bind group (group 1).

A shader of the game's is a pipeline for each blend mode, made when it is loaded. `shade.blood` has what goes around the author's text: the vertex shader, `pixel` and the rest. It comes after that text, so that the lines in a message are those of the file. The settings are in a buffer that is written once, and each draw says with an offset (group 2) which part of it is its own.

WebGPU carries out all of a frame's buffer and texture writes before its first draw. So nothing is written twice for one frame, and what differs between draws has to be in the `Draw`. Texture changes come from `update` only, which has ended by then.

The texture of a font does not have its letters, but says of each pixel how far it is from the nearest edge of a letter: `distance.blood` works that out while the game is made. From that `fs_text`, the second fragment function, draws the edge again at whatever size it is.

### What is heard

`Sounds` in `sound.blood` is the only one that decides anything. It knows what is playing from the game's own time, and writes `SoundCommand`s: put a sound in a slot, begin a voice, change it, fade it, set the volume of a group. `pulse/native/audio.c` carries them out on a desktop, and `Speaker` in `host.js` in a browser, both in the same way. The first mixes on a thread of the sound device, so a slow frame does not interrupt it. A file is decoded in the background, and a voice begins as soon as it is there.

So a test without a device can compare what is heard: `AudioDevice.render` in `pulse.internal` mixes into memory, and `sound_tests.blood` measures the result.

## Code

| Path | Contents |
|---|---|
| `pulse/src/pulse/game.blood`, `clock.blood` | `Game`, `Window` and `Error`: what a game sees besides the canvas. `Clock` |
| `pulse/src/pulse/canvas.blood`, `geometry.blood`, `transform.blood` | `Canvas`: collects shapes as triangles, on the CPU. `Vec2`, `Rect`, `Color`. `Transform` |
| `pulse/src/pulse/text.blood`, `font.blood` | `Canvas.text` and `text_bounds`, and the dots of the built-in font |
| `pulse/src/pulse/typeface.blood` | `Font` and `Assets.font`: the letters of a file on one texture, and where they go in a line |
| `pulse/src/pulse/input.blood`, `key.blood` | `Keys`, `Mouse` and `Event`: what is held and what changed |
| `pulse/src/pulse/pads.blood`, `touches.blood` | `Pads`, and `Touches` with `TouchStick`. `internal/pad_reader.blood` compares how the gamepads are with how they were |
| `pulse/src/pulse/run.blood` | `Config`, `run` and the layers it needs |
| `pulse/src/pulse/headless.blood` | `Headless`: games without a window |
| `pulse/src/pulse/painter.blood` | `Painter`: many pictures of them, with one graphics device |
| `pulse/src/pulse/debug.blood` | `pulse.debug`: `run` with counters, a canvas's vertices, and the canvas of a game's export, for tests |
| `pulse/src/pulse/tour.blood` | `pulse.debug.Tour`: a program that plays a game, for pictures and times |
| `pulse/src/pulse/texture.blood`, `image.blood` | `Texture` and `Textures`, which hands out slots and queues commands. `Canvas.image` |
| `pulse/src/pulse/shader.blood` | `Shader`: what the comments of a `.wgsl` file say, and `Canvas.shade` |
| `pulse/src/pulse/sprite.blood` | `Sprite`: `.sprite` files, and `Canvas.sprite` |
| `pulse/src/pulse/screen_file.blood`, `look.blood`, `screens.blood`, `screens_draw.blood` | The `.screen` and `.look` files, what is open and what the player does there, and how it looks |
| `pulse/src/pulse/kept.blood`, `internal/keeper.blood` | What a game remembers, and the file for it |
| `pulse/src/pulse/light.blood` | `Canvas.lights` and `glow`, and what walls hide from a light |
| `pulse/src/pulse/scene.blood`, `map.blood` | `Scene`: `.scene` files, and `Canvas.scene`. `TileMap`: tiles, and what is solid |
| `pulse/src/pulse/sound.blood`, `song.blood`, `effect.blood`, `speaker.blood` | `Sounds` and `.sound` files. `.song` files, and how one becomes samples. `Effect`: sounds made of a few numbers. `Speaker`: a `Headless` game aloud |
| `pulse/native/audio.c` | The mixer, on miniaudio. Blood compiles it with each build, if it has changed |
| `pulse/src/pulse/pixels.blood` | `Pixels`, and PNG and PPM files. The only file that names the `image` package |
| `pulse/src/pulse/assets.blood` | `Asset`, `AssetBundle`, and the `Assets` that a game is made with |
| `pulse/tools/embed_assets.py` | A folder of files as Blood source |
| `pulse/tools/gen_png_tests.py`, `pulse/src/pulse/internal/png_tests_assets.blood` | PNG files of every kind for the tests, and how they were made |
| `pulse/tools/gen_sound_tests.py`, `… sound_tests_assets.blood` | The same for recordings |
| `pulse/tools/gen_font_tests.py`, `… font_tests_assets.blood` | And for fonts |
| `pulse/src/pulse/internal/` | `pulse.internal`: what `pulse`, `pulse.web` and `pulse.debug` share, and [no game uses](#what-is-public) |
| `… frame.blood` | [A frame](#a-frame) as data: vertices, draws, texture commands, blend modes and the WGSL shader, shared by both renderers |
| `… shade.blood`, `shaders.blood` | What a shader is besides its file, and what the device says against it in one line. Pulse's own shaders |
| `… step.blood`, `run.blood` | One update and one picture, for every host. The loop of a window, and GLFW's callbacks |
| `… audio.blood`, `recording.blood` | [What is heard](#what-is-heard) as data, and who carries it out. What the header of a recording says |
| `… truetype.blood`, `distance.blood` | What is in a `.ttf` file: outlines, widths and pairs. An outline as a picture of distances |
| `… renderer.blood` | `Renderer`: draws a canvas into a window's surface or an offscreen texture |
| `… key_codes.blood` | What GLFW and browsers call the keys and buttons |
| `… access.blood` | How the namespaces beside `pulse` write its private fields. The other halves are `pulse/src/pulse/access.blood` and `pulse/src/web/access.blood` |
| `pulse/src/web/` | `pulse.web`: a `pulse` game as a WebAssembly module |
| `pulse/web/host.js` | The page's half of that: feeds the module input and draws its frames with WebGPU, and plays its sounds |
| `examples/demo/` | The demo: command line, the game, its scene, its export and page |
| `examples/thirst/` | Thirst, the same way |
| `examples/sprites/` | The page of textures. Files in `assets/`, and in the program in `src/embedded_assets.blood`; what is made in code is in `src/art.blood` |
| `examples/garden/` | A small game with every file that a game can have. The tests of `supervisor` change a copy of it |
| `examples/letters/` | The page of fonts, which are in `assets/` with their licences |
| `examples/village/` | A scene with maps, and a game that finds in it what it needs |
| `examples/windfall/` | A whole game: the rules of a day apart from pictures and keys, so that a test can play it |
| `examples/mossback/` | A game whose things are all in tables: the rules apart from pictures and keys, and a player for the tests |
| `examples/tidelight/` | A game in the dark: its rules go in fixed steps, and a test finds its way through them |
| `pulse/src/hot/` | `pulse.hot`: a `pulse` game as a library that is loaded again after each build. `hot.blood` is the game's side, `instance.blood` the player's |
| `wire/` | The messages between an editor and a player, and the shared memory for pictures |
| `player/` | The program that runs a game for an editor |
| `supervisor/` | `Session`: an editor's side, without a window. `builder.blood` watches and builds, `link.blood` talks to a player, `session.blood` puts them together |
| `watch/` | `supervisor` as a program that prints, without a window |
| `editor/` | The editor. `desk.blood` is the window, `view.blood` what is in it, `input.blood` turns its events into the game's, `status.blood` words what a session does, `script.blood` is `--do`. For sprites, `doc.blood` is one that is open and what can be done to it, `paint.blood` changes pixels, `library.blood` has the files, `studio.blood` says what clicks and keys do, `sprite_view.blood` is the screen, `pictures.blood` and `icons.blood` make what it shows, and `workshop.blood` connects them. For sounds these are `sound_doc.blood`, `sound_files.blood`, `sound_studio.blood`, `sound_view.blood`, `sound_paint.blood` and `sound_workshop.blood`, and `sound_bench.blood` plays them. For shaders they are `shader_studio.blood`, `shader_view.blood` and `shader_workshop.blood`. For songs they are `song_doc.blood`, `song_files.blood`, `song_studio.blood`, `song_view.blood` and `song_workshop.blood` |
| `templates/game/`, `tools/new_game.sh` | [A new project](#a-project), and what makes one |
| `pulse/src/glfw/glfw.blood` | GLFW bindings and `Window`, the same on every system |
| `pulse/src/glfw/native.blood` | What differs between systems: `Window.native` gives the handles to draw on, the frame loop's autorelease pool, and whether a resize blocks the loop |
| `pulse/src/wgpu/gpu.blood`, `surface.blood` | Typed helpers over the raw API |
| `pulse/src/wgpu/mem.blood`, `callbacks.blood` | C memory for descriptors to point to, and C callbacks |
| `pulse/src/wgpu/sys.blood`, `layout_tests.blood` | Generated; do not edit |

### What is public

What is marked `pub` in `pulse`, `pulse.web`, `pulse.hot` and `pulse.debug`: `blood map --sig 'pulse.*' | grep pub` lists it. The rest is `priv` where one namespace is enough for it, and Blood then lets no other package name it. What several namespaces share has to be open to all in Blood today, so it is in `pulse.internal`, without a `pub`, and may change at any time. `glfw` and `wgpu` are bindings for this library's own use. In `pulse.web`, a game uses `Call`, `Browser`, `handle` and `Call.refuse`, and in `pulse.hot` the same without `Browser`; the rest of that is for a player.

**Coordinates** are points, with the origin at the top left and y down. The canvas is the window's logical size and is stretched to the framebuffer, so shapes keep their size on a high-density screen and are drawn at its full resolution. GLFW itself counts pixels on Windows and X11; `glfw.WindowPtr.size` and `resize` convert, and so does the mouse position. A snapshot has one pixel per point.

**Colours** are sRGB values with straight alpha, blended as they are, like CSS. A picture itself has its alpha multiplied in: textures are multiplied when they are created, so that smooth filtering brings in no colour from clear pixels, shapes in the shader, after a gradient has been worked out, and the background in `clear`. The surface therefore uses `BGRA8Unorm`, not `BGRA8UnormSrgb`, which would encode them twice.

## Platform-specific code

Mark an `extern service` with `@target(os: "macos")` (or `linux`, `windows`) and call it only inside the matching branch of `match std.os.target()`. The compiler drops the other branches, so the other systems never see its symbols. Libraries go in the `macos`, `linux` or `windows` part of `ffi` in `pulse/package.blood`. To add a kind of window: a `NativeWindow` case in `pulse/src/glfw/native.blood`, a `surface_from_*` in `pulse/src/wgpu/surface.blood`, and a line in `surface_for` in `pulse/src/pulse/internal/run.blood`.

## Regenerate the bindings

To bind another function or struct, add its name to the lists at the top of `pulse/tools/gen_sys.py`, then:

```sh
headers=$(sh tools/native_path.sh)/include/webgpu
python3 -I pulse/tools/gen_sys.py "$headers" pulse/src/wgpu/sys.blood
python3 -I pulse/tools/gen_layout_tests.py pulse/tools/gen_sys.py "$headers" "$(mktemp -d)" pulse/src/wgpu/layout_tests.blood
```

The second needs `clang`, and also checks that every size and offset is the same on macOS, Linux and Windows. A new version of wgpu-native, GLFW or miniaudio needs its number and checksums changed in `tools/make_native.sh`, and takes two pull requests: that script says how.

## Releasing a version

In one pull request, change `version` in `pulse/package.blood` and say in `CHANGELOG.md` what is new and what a game has to change. Once it is merged, the workflow "Release" makes the tag and the release.

## Limitations

- One window per process, and one after another does not work reliably either: on macOS, GLFW can hang when it starts a second time.
- Drawing while a window edge is dragged has been checked on macOS with resizes made by the program, including an animated one that blocks GLFW as a drag does. It has not been checked by hand, nor at all on Windows.
- Fonts only from `.ttf` files, without ligatures, and without scripts whose letters join or change places. The built-in font has printable ASCII only.
- Of image files, only PNG can be read. Colour profiles in them are ignored. No mipmaps or drawing into a texture. A clip is always upright.
- All files are read before the game starts, and stay in memory until it has been made. None can be loaded later, nor again when it changes, except [in an editor](#changing-a-game-while-it-runs).
- The numeric keypad and key repeats are not covered. Gamepads do not rumble. Touch is for browsers: in a window a touch screen is a mouse. Gamepads were tried only in tests and with a simulated one in Chromium, and touch with simulated fingers there. In a browser, how far one wheel step scrolls is a guess.
- A lost surface is configured again, not created again.
- In a browser the scene needs WebGPU, on `localhost` or over HTTPS, and has no fallback. After a lost device or any other error it stops and says so; reload to start again.
- The browser build has only been run in headless Chrome on macOS.
- `blood lint` advises against `Copy` for eight large structs of the generated `sys.blood`.

## Licence

MIT: see [LICENSE](LICENSE). A game for a desktop also has wgpu-native, GLFW and miniaudio in it, whose licences ask to be passed on with it. They are in [`pulse/native/LICENCES.txt`](pulse/native/LICENCES.txt), which `python3 tools/native_licences.py` writes.
