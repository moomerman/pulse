# wgpu

The start of a 2D game library in Blood, `pulse`, with three examples: a [demo](#the-examples), a game, Thirst, and a page of [textures](#textures). It draws with [wgpu-native](https://github.com/gfx-rs/wgpu-native) in a GLFW window. The same game also runs [in a browser](#in-a-browser), as WebAssembly on the browser's own WebGPU.

## Setup

```sh
sh tools/fetch_native.sh .   # puts wgpu-native v29.0.1.1 and GLFW 3.5.1 in vendor/ (not committed)
```

Both are linked statically, so the program needs only libraries that come with the system. The script picks the builds for the machine it runs on, or for a target given as its second argument.

| System | Also needed | Status |
|---|---|---|
| macOS arm64 | Xcode command line tools | Built, tested and run |
| macOS x86_64 | the same | Cross-built from arm64, not run |
| Linux arm64, X11 and Wayland | see below | Before `pulse`: built, tested and run in a Debian 13 container, on a software GPU. Since: compiled, not linked or run |
| Linux x86_64 | see below | Before `pulse`: snapshot and X11 window run in an emulated Debian 13 container. Since: compiled, not linked or run |
| Windows x86_64 | Visual Studio build tools, Git Bash for the script | **Never linked with the real Windows SDK, never run** |

**Linux.** The script builds GLFW from source, with both X11 and Wayland support. On Debian or Ubuntu:

```sh
apt install clang lld curl unzip cmake make pkg-config xorg-dev libwayland-dev libxkbcommon-dev   # to build
apt install mesa-vulkan-drivers                                                                  # to run, unless you have a vendor's driver
```

GLFW chooses Wayland or X11 when the program starts. Without a display, the demo's `--snapshot` still works; run the tests with `xvfb-run blood test`.

**Windows.** Cross-compiling with `blood build --target windows-x64` works up to linking, which needs the Windows SDK. The system libraries in `package.blood` were checked by linking against MinGW's import libraries, with the C runtime's start-up code stubbed out.

## The examples

The library is the package at the root, which has no program of its own. The examples are packages that use only `pulse` and `std`, as [a game elsewhere](#in-a-package-of-its-own) would. Run everything from the root of the repository:

```sh
blood check                     # the library and the examples
blood test                      # draws offscreen; a few tests briefly open a window, so it needs a display
```

**The demo**, in `examples/demo`, is an animated scene. Space pauses, hold the left mouse button for a cursor, Escape quits.

```sh
blood build demo.main -o examples/demo/demo
examples/demo/demo
examples/demo/demo --frames 180                 # quits by itself
examples/demo/demo --snapshot out.ppm --time 1.5 --size 800x600
sips -s format png out.ppm --out out.png        # macOS; elsewhere, ImageMagick: convert out.ppm out.png
```

**Thirst**, in `examples/thirst`, is a game. A starved vampire wyrm hunts drops of blood in a crypt. Each drop travels down its body as a lump, and makes it longer when it reaches the tail. The walls let in daylight, which burns it, and it can bite itself. It gets faster as it feeds.

```sh
blood build thirst.main -o examples/thirst/thirst
examples/thirst/thirst
```

Arrow keys or WASD steer, Space or P pauses, Space starts again after the end, Escape quits. It also pauses when you go to another window. `--seed N` puts the drops in the same places every time, `--frames N` quits by itself, and `--shots DIR` plays without a window and saves pictures.

**Sprites**, in `examples/sprites`, shows what textures can do: sprites from a sheet, filters, tiles, blend modes, clips, and one that changes in every frame. They are all made in code. Space pauses, Escape quits.

```sh
blood build sprites.main -o examples/sprites/sprites
examples/sprites/sprites
examples/sprites/sprites --snapshot out.ppm --time 1.5 --scale 2
```

**In a browser**, all at once:

```sh
blood build demo.web --target wasm32-unknown-unknown --emit cdylib -o examples/demo/web/demo.wasm
blood build thirst.web --target wasm32-unknown-unknown --emit cdylib -o examples/thirst/web/thirst.wasm
blood build sprites.web --target wasm32-unknown-unknown --emit cdylib -o examples/sprites/web/sprites.wasm
python3 -m http.server 8000 --bind 127.0.0.1
```

Then open <http://127.0.0.1:8000/examples/demo/web/>, or the same with `thirst` or `sprites`. The whole repository is served because the pages share `web/host.js`.

## Writing a game

A game is a struct, a function that moves it on, and a function that draws it. The library owns the loop:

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
        let _ = pulse.run(.{ title: "Bat", width: 800, height: 600 }, Bat {}, Bat.update)?
    }
}
```

Set up the struct before `run`, and clean up after it: `run` returns the game as its last update left it. `src/pulse/readme_tests.blood` keeps this example and those below compiling, and `examples/demo/src/demo.blood` is another.

**`update` changes the game, `draw` only reads it.** The loop calls `update` once and then `draw`, over and over. `draw` also runs on its own, whenever the picture is needed again: while the user drags an edge of the window, for instance. So anything `draw` needs, such as where the mouse is, `update` puts in the struct.

**`update` may use services and may fail.** `run` takes it as an argument, a function or a closure, so it can have `needs { std.sys.Clock }` or `fails { MyError }`; then the function that calls `run` needs or fails with the same. A failure closes the window. `draw` can do neither: a window callback has to find it by the game's type alone, so it is a trait function, and Blood allows those no `needs`.

| `pulse.Window`, in `update` | |
|---|---|
| `keys.pressed`, `keys.released`, `keys.is_held` | `pulse.Key`: `.A`, `.Digit1`, `.Space`, `.Left`, `.LeftShift`, ... by place on a US keyboard |
| `keys.any_pressed`, `keys.any_held` | For an action with more than one key: `w.keys.any_pressed([.Up, .W])` |
| `keys.presses` | The keys pressed, first to last, when their order matters |
| `keys.text` | The text typed |
| `mouse.pressed`, `mouse.released`, `mouse.is_held` | `.Left`, `.Right`, `.Middle`, `.Back`, `.Forward` |
| `mouse.position`, `mouse.delta`, `mouse.scroll` | Points, and wheel steps |
| `width`, `height`, `scale`, `bounds` | Size in points, pixels per point, and all of it as a `Rect` |
| `textures.create`, `update`, `destroy`, `contains` | Pictures for `draw` to use: [textures](#textures) |
| `time`, `frame` | Seconds played, and updates before this one |
| `is_focused`, `lost_focus` | Whether the keyboard is the game's, and whether the user just went to another window |
| `quit`, `resize` | After this update. The close button also ends `run` |

"Pressed", "released", "presses", "delta", "scroll", "text" and "lost" mean since the last update. A key pressed and released between two updates is held for one update. Key repeats are not reported.

A game that should wait for its player pauses itself: `if w.lost_focus() { g.paused = true }`.

| `pulse.Canvas`, in `draw` | |
|---|---|
| `clear(color)` | A picture starts out black. Also drops the transform, blend mode and clip, for the rest of its block |
| `rect(rect, color)`, `rotated_rect(rect, radians, color)` | About its centre, clockwise |
| `circle(center, radius, color)`, `line(p, q, thickness, color)` | |
| `triangle(p, q, r, color)`, `quad(p, q, r, s, color)` | |
| `gradient_rect(rect, top, bottom)`, `gradient_quad(p, q, r, s, start, end)` | |
| `image(texture, rect)` | [Textures](#textures), with options |
| `image_quad(texture, corners, source, tint)`, `image_triangle(...)` | The same for any four or three points |
| `text(text, at, size, color)` | [Text](#text), with options |
| `with_transform(transform) { mut c => ... }` | Moves, turns and scales what the block draws: [transforms](#transforms) |
| `with_blend(mode) { mut c => ... }`, `with_clip(rect) { mut c => ... }` | How it combines with what is there, and where it is cut off: [blending and clipping](#blending-and-clipping) |
| `width`, `height`, `scale`, `bounds` | As in `Window`, whatever the transform |

Points are `pulse.Vec2`, areas `pulse.Rect` and colours `pulse.Color`. In a call, `.{ x: 10.0, y: 20.0 }` is enough.

| Helpers | |
|---|---|
| `Vec2` | `add`, `sub`, `scale`, `dot`, `length`, `distance`, `normalize_or_zero`, `lerp`, `from_angle`, `angle`, `rotated`, `perp`, `ZERO`. Named as in Blood's `math` package where that has them |
| `Rect` | `from_center`, `center`, `contains`, `intersects`, `translated`, `inset` (negative to grow), `corners` |
| `Color` | `hex`, `with_alpha`, `mix`, `BLACK`, `WHITE` |

Angles are in radians, from 0 to the right, and clockwise on screen. For numbers, there is `std.f32.lerp`. Colours can be constants: `const RUST: pulse.Color = pulse.Color.hex(0xb7410e)`. `mix` works on the sRGB values as they are, like gradients and blending, so mixing two colours gives what a gradient between them shows.

### Transforms

This game thinks in a room of 800 by 600, whatever the size of the window:

```blood
const ROOM: pulse.Rect = pulse.Rect { x: 0.0, y: 0.0, w: 800.0, h: 600.0 }

fn draw_room(mut c: pulse.Canvas, ship: pulse.Vec2, heading: f32, score: u32) {
    c.clear(pulse.Color.BLACK)
    c.with_transform(pulse.Transform.fit(ROOM, c.bounds())) { mut c =>
        c.rect(ROOM, pulse.Color.hex(0x141a33))
        // In here 0, 0 is the middle of the ship, and x points ahead.
        c.with_transform(pulse.Transform.from_translation(ship).rotated(heading)) { mut c =>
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

A `pulse.Transform` starts with `from_translation`, `fit` or `IDENTITY`, and goes on with `translated`, `rotated`, `scaled` and `stretched`, each inside the ones before it. Blocks in blocks do the same, and `outer.mul(inner)` does it to two values. `fit` shows all of a rect in the middle of another, as large as possible without distortion. To cut off what is drawn past its edges, put `c.with_clip(ROOM)` inside. When its block ends, a transform ends too.

Everything is scaled: the thickness of lines, the radius of circles, and text. `stretched(x, y)` treats the axes differently, and the picture with them, so circles become ellipses, and an upright line gets another thickness than a level one.

### Textures

`update` makes textures and keeps their handles in the game; `draw` draws them:

```blood
const CHECKER: [u8; 16] = [230, 213, 198, 255, 60, 40, 70, 255, 60, 40, 70, 255, 230, 213, 198, 255]

@derive(Copy)
pub struct Board { tiles: pulse.Texture = pulse.Texture.NONE }

fn Board.update(mut b: Board, mut w: pulse.Window, _dt: f32) {
    if w.frame() == 0 { b.tiles = w.textures.create(CHECKER, 2, 2, wrap: .Repeat) }
}

impl pulse.Game for Board {
    fn draw(b: Board, mut c: pulse.Canvas) {
        // Eight tiles across and down: the source goes on past the edge of the texture, which repeats.
        c.image(b.tiles, .{ x: 40.0, y: 40.0, w: 320.0, h: 320.0 }, source: .Some(.{ x: 0.0, y: 0.0, w: 8.0, h: 8.0 }))
    }
}
```

`create` takes RGBA pixels: four bytes each, with straight alpha, row after row from the top left. There is no loader for image files yet: whatever decodes one only has to give those bytes to `create`. A `pulse.Texture` is a small value to copy and keep anywhere. `w.textures.update(t, pixels, width, height, x: 8, y: 0)` replaces a part of its pixels, and `destroy` gives back its memory. A handle to a destroyed texture draws nothing, and never the one that came after it, so it is safe to keep. Textures end with `run`.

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

### Blending and clipping

```blood
fn draw_lamp(mut c: pulse.Canvas, room: pulse.Rect, glow: pulse.Texture, lamp: pulse.Vec2) {
    c.with_clip(room) { mut c =>
        c.with_blend(.Additive) { mut c => c.image(glow, pulse.Rect.from_center(lamp, 200.0, 200.0), tint: pulse.Color.hex(0xffa53c)) }
    }
}
```

| `BlendMode` | |
|---|---|
| `.Alpha` | Covers what is there, as far as it is opaque. The default |
| `.Additive` | Adds light, for glows and sparks. Black adds nothing |
| `.Multiply` | Darkens, for shadows. White changes nothing |

Both work on everything a canvas draws, and end with their block. In blocks in blocks, the inner blend mode counts, and a clip leaves only what the outer one does too. A clip is an upright area on whole pixels: the transform around it moves it, and if that turns, it is the smallest upright area around the turned one.

**What is fast.** What follows on each other with the same texture, filter, wrap, blend mode and clip is one draw call, whatever its transforms and colours. All shapes and text share one texture. So a game with its sprites in one sheet needs few draw calls, and one that goes back and forth between textures many. `pulse.debug.draw_calls(h.draw())` counts them in a test.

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

`pulse.text_bounds` takes the same arguments without the colour and returns the area as a `Rect`. It needs no canvas, so `update` can use it too, for instance to see whether the mouse is on a word. To use the same options often, keep a `pulse.TextOptions` and pass that.

The only font so far is built in, and made of dots, ten to the size. It has the printable ASCII characters, and draws a box for any other. Its letters are sharp when a dot is a whole number of pixels, so when the size is a multiple of 10 pixels. Such text also moves to the nearest whole pixel, unless it is turned.

**Time.** `dt` is the time since the last update: 0 in the first, and at most `pulse.MAX_DT`, a tenth of a second. `Window.time` is the sum of all `dt`s. While a window is hidden or minimized there are no updates, and when it is seen again the game goes on where it was. A game that runs slower than ten updates a second slows down. For fixed steps, add up `dt` in the struct.

**`max_frames`** in `pulse.Config` ends a run by itself, for a script or a test that nobody watches: `pulse.run(.{ max_frames: .Some(120) }, ...)`. Frames in which the window is hidden count too, about ten a second, so such a run always ends.

**While an edge is dragged**, macOS and Windows do not return to the loop, so `pulse` draws from GLFW's size and refresh callbacks. The picture follows the size, but the game stands still until the button is let go, and then loses all but a tenth of a second. Input is kept for the next update. On Linux the loop keeps running.

**In tests**, `pulse.Headless` runs a game without a window or GPU, with a fixed `dt`:

```blood
test "holding Right moves the bat" {
    let h = pulse.Headless.new(Bat {}, .{ width: 800, height: 600 })
    h.send(.Key { key: .Right, down: true })
    assert h.run(60, Bat.update) == 60
    assert h.game.x > 790.0
}

test "Escape quits" {
    let h = pulse.Headless.new(Bat {}, .{})
    h.tap(.Escape)
    assert h.run(5, Bat.update) == 1
}

test "a picture" {
    provide { std.Unsafe, pulse.Offscreen } {
        let h = pulse.Headless.new(Bat {}, .{ width: 800, height: 600 })
        let picture = h.picture()?
        assert picture.width == 800
    }
}
```

`h.tap(key)` presses a key and lets go of it, for the next update, and `h.send` queues any `pulse.Event`. `h.step(Bat.update)` is a single update, `h.game` is open to look at and change, and `h.draw()` draws without a GPU.

### In a package of its own

A game is a package, in one workspace with `pulse`:

```
workspace.blood
pulse/                this repository
bat/
  package.blood
  src/bat.blood       the game and its `main`
  src/web.blood       for a browser
  web/index.html
```

```blood
// workspace.blood
Workspace { members: ["pulse", "bat"] }

// bat/package.blood
Package {
    name: "bat"
    entry: "bat.main"
    ffi: Ffi { symbols: ["web_*"] }   // `Ffi {}` without a browser build
    deps: [Dep { name: "pulse", source: .Path { path: "../pulse" }, allow_ffi: true }]
}
```

`allow_ffi` and `ffi` are there because `pulse.run` needs `std.Unsafe`, which only the `main` that is the package's `entry` may provide. Libraries to link come from the manifest of `pulse`, whose `vendor/` has to be [fetched](#setup). Then, next to `workspace.blood`:

```sh
blood check && blood test
blood build bat.main -o bat/bat
```

### For a browser

A game adds one export, in a namespace of its own, and a page:

```blood
// bat/src/web.blood
namespace bat.web

@export("web_game")
pub fn game(mut call: pulse.web.Call) -> bool {
    provide { pulse.web.Browser } { pulse.web.handle(mut call, { _seed => bat.Bat {} }, bat.Bat.update) }
}
```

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

The build needs `wasm-ld` (`brew install lld`, or `apt install lld`), but not GLFW, wgpu-native or Emscripten. To publish the game, put `index.html`, `bat.wasm` and a copy of `host.js` in one folder of any static site, and change the `import`.

`play` fills the page with the game, and shows a message when it quits or cannot run. It takes options for a page that has more on it: `play('bat.wasm', { canvas, title, onQuit, onError })`, described in `web/host.js`.

### Random numbers

A game that uses them keeps a `std.rand.Rng`, and has a function that makes a new game from a seed. Then the same seed and input give the same game, in a test too. `main` gets the seed from the system, and a browser's page passes one to the second argument of `pulse.web.handle`:

```blood
pub fn Cave.new(seed: u64) -> Cave { Cave { rng: std.rand.seeded(seed) } }

// in `main`, which then also provides `std.sys.Host` and handles `std.os.Errno`
let _ = pulse.run(.{ title: "Cave" }, Cave.new(std.rand.below(std.u64.MAX)?), Cave.update)?

// in the export
pulse.web.handle(mut call, cave.Cave.new, cave.Cave.update)
```

## In a browser

Add `?seed=7` to a page's address for the same random numbers every time, as with `--seed 7` in Thirst, and `?t=1.5` to freeze the time at 1.5 seconds.

wgpu-native does not run in a browser, so `web/host.js` takes the place of `run.blood` and `renderer.blood`. It passes the page's keyboard, mouse, wheel and focus events to the module, updates the game once per animation frame, and has it drawn then and whenever the size changes. The module gives it the shader, vertex layout, blend modes, and for each picture [a frame](#a-frame), and it makes the WebGPU calls. The module imports nothing: `host.js` calls its `web_*` exports, which copy each picture into buffers that `host.js` allocated. So `package.blood` needs no wasm-only linker flags, which would break the native link.

A module has eleven of those exports. An export cannot be generic, so what depends on the game's type goes through `web_game`, which the game writes; its argument says whether to open, update, draw or close. The others are the same for every game and stay in `src/web/web.blood`. A build exports only the namespace that it is given, but also what that calls as C functions, and `handle` calls each of them through the `extern service` that `Browser` is. If one were missing, the build would fail to link.

An export cannot declare `needs { std.sys.Random }`, but it can `provide` a layer in its body, next to `pulse.web.Browser`, for an `update` that has such `needs`. Only layers written in Blood will do: `std.sys.Random.Live` calls the system's `getentropy`, which a page does not have, so the module does not link. That is why the page passes a seed.

If you change `Op`, `Call`, `Setup` or `FrameInfo` in `src/web/web.blood`, `Draw` or the numbers in `Blend` in `src/pulse/frame.blood`, or `TextureCommand` in `src/pulse/texture.blood`, change the numbers in `host.js` too. Tests pin them on the Blood side.

## A frame

`Canvas` is the only front end. It records a picture as data, and `renderer.blood` and `host.js` carry it out, in the same steps and without deciding anything:

| | |
|---|---|
| Texture commands | Create, write or destroy the texture in a slot. Queued by `Window.textures`, and carried out once, before the next picture |
| Vertices | 32 bytes: position in points after all transforms, place on the texture, colour with straight alpha |
| Indices | Three for each triangle |
| Draws | A range of the indices, and their texture slot, sampler, blend mode and clip in pixels |
| Uniform, clear colour | From points to clip space, and the background |

`begin` in `canvas.blood` starts a new draw when the state differs from the last draw's. Slot 0 is a white pixel, which shapes and text are drawn with, so there is one shader and no special case. Each blend mode is a pipeline, each sampler a bind group with the uniform (group 0), and each texture a bind group (group 1).

WebGPU carries out all of a frame's buffer and texture writes before its first draw. So nothing is written twice for one frame, and what differs between draws has to be in the `Draw`. Texture changes come from `update` only, which has ended by then.

## Code

| Path | Contents |
|---|---|
| `src/pulse/game.blood` | `Game`, `Window` and `Error`: what a game sees besides the canvas. Also the clock |
| `src/pulse/canvas.blood`, `geometry.blood`, `transform.blood` | `Canvas`: collects shapes as triangles, on the CPU. `Vec2`, `Rect`, `Color`. `Transform` |
| `src/pulse/text.blood`, `font.blood` | `Canvas.text` and `text_bounds`, and the dots of the built-in font |
| `src/pulse/input.blood`, `key.blood` | `Keys`, `Mouse` and `Event`: what is held and what changed |
| `src/pulse/run.blood` | `run`: the loop, and GLFW's callbacks |
| `src/pulse/headless.blood` | `Headless`: games without a window |
| `src/pulse/debug.blood` | `pulse.debug`: `run` with counters, and a canvas's vertices, for tests |
| `src/pulse/frame.blood` | [A frame](#a-frame) as data: vertices, draws, blend modes and the WGSL shader, shared by both renderers |
| `src/pulse/texture.blood`, `image.blood` | `Texture` and `Textures`, with the commands for the GPU. `Canvas.image` |
| `src/pulse/renderer.blood` | `Renderer`: draws a canvas into a window's surface or an offscreen texture |
| `src/web/` | `pulse.web`: a `pulse` game as a WebAssembly module |
| `web/host.js` | The page's half of that: feeds the module input and draws its frames with WebGPU |
| `examples/demo/` | The demo: command line, the game, its scene, its export and page |
| `examples/thirst/` | Thirst, the same way |
| `examples/sprites/` | The page of textures. Their pixels are in `src/art.blood` |
| `src/glfw/glfw.blood` | GLFW bindings and `Window`, the same on every system |
| `src/glfw/native.blood` | What differs between systems: `Window.native` gives the handles to draw on, the frame loop's autorelease pool, and whether a resize blocks the loop |
| `src/wgpu/gpu.blood`, `surface.blood` | Typed helpers over the raw API |
| `src/wgpu/mem.blood`, `callbacks.blood` | C memory for descriptors to point to, and C callbacks |
| `src/wgpu/sys.blood`, `layout_tests.blood` | Generated; do not edit |

**Public** is what is marked `pub`. In `src/pulse`, an item without `pub` or `priv` is there for `src/web` and `pulse.debug` only, although Blood does not stop others from using it yet.

**Coordinates** are points, with the origin at the top left and y down. The canvas is the window's logical size and is stretched to the framebuffer, so shapes keep their size on a high-density screen and are drawn at its full resolution. GLFW itself counts pixels on Windows and X11; `glfw.WindowPtr.size` and `resize` convert, and so does the mouse position. A snapshot has one pixel per point.

**Colours** are sRGB values with straight alpha, blended as they are, like CSS. A picture itself has its alpha multiplied in: textures are multiplied when they are created, so that smooth filtering brings in no colour from clear pixels, shapes in the shader, after a gradient has been worked out, and the background in `clear`. The surface therefore uses `BGRA8Unorm`, not `BGRA8UnormSrgb`, which would encode them twice.

## Platform-specific code

Mark an `extern service` with `@target(os: "macos")` (or `linux`, `windows`) and call it only inside the matching branch of `match std.os.target()`. The compiler drops the other branches, so the other systems never see its symbols. Libraries go in the `macos`, `linux` or `windows` part of `ffi` in `package.blood`. To add a kind of window: a `NativeWindow` case in `src/glfw/native.blood`, a `surface_from_*` in `src/wgpu/surface.blood`, and a line in `surface_for` in `src/pulse/run.blood`.

## Regenerate the bindings

To bind another function or struct, add its name to the lists at the top of `tools/gen_sys.py`, then:

```sh
python3 -I tools/gen_sys.py vendor/include/webgpu src/wgpu/sys.blood
python3 -I tools/gen_layout_tests.py tools/gen_sys.py "$PWD/vendor/include/webgpu" "$(mktemp -d)" src/wgpu/layout_tests.blood
```

The second needs `clang`, and also checks that every size and offset is the same on macOS, Linux and Windows. A new version of wgpu-native or GLFW needs its URL and checksums changed in `tools/fetch_native.sh`.

## Limitations

- `vendor/<os>/lib` holds one architecture at a time: fetch again to switch.
- One window per process, and one after another does not work reliably either: on macOS, GLFW can hang when it starts a second time.
- Drawing while a window edge is dragged has been checked on macOS with resizes made by the program, including an animated one that blocks GLFW as a drag does. It has not been checked by hand, nor at all on Windows.
- One built-in font, with printable ASCII only.
- Textures come from pixels in memory: no image files, mipmaps or drawing into a texture. A clip is always upright.
- The numeric keypad, gamepads, touch and key repeats are not covered. In a browser, how far one wheel step scrolls is a guess.
- A lost surface is configured again, not created again.
- In a browser the scene needs WebGPU, on `localhost` or over HTTPS, and has no fallback. After a lost device or any other error it stops and says so; reload to start again.
- The browser build has only been run in headless Chrome on macOS.
- `blood lint` advises against `Copy` for eight large structs of the generated `sys.blood`.
