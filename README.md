# wgpu

The start of a 2D game library in Blood, `pulse`, with a demo. It draws with [wgpu-native](https://github.com/gfx-rs/wgpu-native) in a GLFW window. The same game also runs [in a browser](#in-a-browser), as WebAssembly on the browser's own WebGPU.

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

GLFW chooses Wayland or X11 when the program starts. Without a display, `--snapshot` still works; run the tests with `xvfb-run blood test`.

**Windows.** Cross-compiling with `blood build --target windows-x64` works up to linking, which needs the Windows SDK. The system libraries in `package.blood` were checked by linking against MinGW's import libraries, with the C runtime's start-up code stubbed out.

## Use

```sh
blood check
blood test                      # draws offscreen; a few tests briefly open a window, so it needs a display
blood run                       # Space pauses, hold the left mouse button for a cursor, Escape quits
blood run -- --frames 180       # quits by itself
blood run -- --snapshot out.ppm --time 1.5 --size 800x600
sips -s format png out.ppm --out out.png   # macOS; elsewhere, ImageMagick: convert out.ppm out.png
blood build -o pulse
```

## Writing a game

A game is a struct with a `frame` function. The library owns the loop:

```blood
namespace app

pub struct Pong { x: f32 = 100.0 }

impl pulse.Game for Pong {
    fn frame(mut g: Pong, mut f: pulse.Frame, dt: f32) {
        if f.key_is_held(.Right) { g.x += 300.0 * dt }
        if f.key_went_down(.Escape) { f.quit() }
        f.clear(draw2d.Color.hex(0x141a33))
        f.rect(g.x, f.height() - 40.0, 120.0, 16.0, draw2d.Color.hex(0xffc857))
    }
}

pub fn main() fails { wgpu.GpuError, glfw.GlfwError } {
    provide { std.Unsafe, pulse.Desktop } {
        let done = pulse.run(pulse.Config { title: "Pong", width: 800, height: 600 }, Pong {})?
        // `done.game` is the game as its last frame left it; `done.stats` counts frames.
    }
}
```

Set up the struct before `run`, and clean up after it, so there are no `init` and `shutdown` hooks. `frame` is a trait function, not an argument of `run`, because a window callback has to find it by the game's type alone. It has no `needs`, so it cannot read files or call the GPU. `src/app/demo.blood` is a complete example.

| `pulse.Frame` | |
|---|---|
| `clear`, `rect`, `gradient_rect`, `rotated_rect`, `circle`, `line`, `triangle`, `quad` | Draw. `f.canvas` is the `draw2d.Canvas` behind them |
| `width`, `height`, `pixel_scale` | Size in points, and pixels per point |
| `time`, `dt`, `count` | Seconds since the window opened, seconds since the last frame, and frames before this one |
| `key_went_down`, `key_went_up`, `key_is_held` | `pulse.Key`: `.A`, `.Digit1`, `.Space`, `.Left`, `.LeftShift`, ... by place on a US keyboard |
| `mouse_button_went_down`, `mouse_button_went_up`, `mouse_button_is_held` | `.Left`, `.Right`, `.Middle`, `.Back`, `.Forward` |
| `mouse_position`, `mouse_delta`, `scroll_delta`, `text` | Points, wheel steps, and the text typed |
| `quit`, `resize` | After this frame. The close button also ends `run` |

"Went down" and "delta" mean since the last frame. A key pressed and released between two frames is held for one frame. Key repeats are not reported.

**While hidden**, a window gets no frames, so the next `dt` is long. A game that must not jump should limit it.

**While an edge is dragged**, macOS and Windows do not return to the loop, so `pulse` draws from GLFW's size and refresh callbacks. Each change of size gives one frame: if the mouse stops with the button still down, so does the picture, until it moves again. On Linux the loop keeps running.

**In tests**, `pulse.Headless` runs a game without a window or GPU, with a fixed `dt`:

```blood
let h = pulse.Headless.new(Pong {}, pulse.HeadlessConfig { width: 800, height: 600 })
h.inject(.Key { key: .Right, down: true })
assert h.run(60) == 60
assert h.game.x > 390.0
let picture = h.picture()?   // the last frame; this does need a GPU
```

## In a browser

```sh
blood build web.open --target wasm32-unknown-unknown --emit cdylib -o web/scene.wasm
python3 -m http.server 8000 --bind 127.0.0.1 --directory web
```

Then open <http://127.0.0.1:8000/>. Add `?t=1.5` to freeze the time at 1.5 seconds. The build needs `wasm-ld` (`brew install lld`, or `apt install lld`), but not GLFW, wgpu-native or Emscripten. `web/` is then a static site: `index.html`, `host.js` and `scene.wasm`.

wgpu-native does not run in a browser, so `web/host.js` takes the place of `window.blood` and `renderer.blood`. It passes the page's keyboard, mouse and wheel events to the module, and calls it once per animation frame. The module gives it the shader, vertex layout, triangles, uniform contents and clear colour, and it makes the WebGPU calls. The module imports nothing: `host.js` calls its `web_*` exports, which copy each frame into buffers that `host.js` allocated. So `package.blood` needs no wasm-only linker flags, which would break the native link.

An export cannot be generic, so a game has to add three of its own: see `src/app/web.blood`.

If you change `Setup` or `FrameInfo` in `src/web/web.blood`, change the offsets in `host.js` too. The blend state is also written twice, in `wgpu.alpha_blend` and in `host.js`.

## Code

| Path | Contents |
|---|---|
| `src/app/` | The demo: command line, the game itself, and its browser exports |
| `src/scene/` | The demo's scene, a function of time and size |
| `src/pulse/frame.blood` | `Game` and `Frame`, what a game sees |
| `src/pulse/window.blood` | `run`: the loop, and GLFW's callbacks |
| `src/pulse/headless.blood` | `Headless`: games without a window |
| `src/pulse/input.blood`, `key.blood` | Events, and what is held and what changed |
| `src/draw2d/canvas.blood` | `Canvas`: collects rects, circles, lines and so on as triangles, on the CPU |
| `src/draw2d/shader.blood` | The WGSL shader, vertex layout and sample count, shared by both renderers |
| `src/draw2d/renderer.blood` | `Renderer`: draws a canvas into a window's surface or an offscreen texture |
| `src/web/` | `pulse` games as a WebAssembly module: its exports |
| `web/` | The page, and `host.js`, which feeds the module input and draws its frames with WebGPU |
| `src/glfw/glfw.blood` | GLFW bindings and `Window`, the same on every system |
| `src/glfw/native.blood` | What differs between systems: `Window.native` gives the handles to draw on, the frame loop's autorelease pool, and whether a resize blocks the loop |
| `src/wgpu/gpu.blood`, `surface.blood` | Typed helpers over the raw API |
| `src/wgpu/mem.blood`, `callbacks.blood` | C memory for descriptors to point to, and C callbacks |
| `src/wgpu/sys.blood`, `layout_tests.blood` | Generated; do not edit |

**Coordinates** are points, with the origin at the top left and y down. The canvas is the window's logical size and is stretched to the framebuffer, so shapes keep their size on a high-density screen and are drawn at its full resolution. GLFW itself counts pixels on Windows and X11; `Window.size` and `WindowPtr.resize` convert, and so does the mouse position. A snapshot has one pixel per point.

**Colours** are sRGB values with straight alpha, written unchanged and blended as they are, like CSS. The surface therefore uses `BGRA8Unorm`, not `BGRA8UnormSrgb`, which would encode them twice.

## Platform-specific code

Mark an `extern service` with `@target(os: "macos")` (or `linux`, `windows`) and call it only inside the matching branch of `match std.os.target()`. The compiler drops the other branches, so the other systems never see its symbols. Libraries go in the `macos`, `linux` or `windows` part of `ffi` in `package.blood`. To add a kind of window: a `NativeWindow` case in `src/glfw/native.blood`, a `surface_from_*` in `src/wgpu/surface.blood`, and a line in `surface_for` in `src/pulse/window.blood`.

## Regenerate the bindings

To bind another function or struct, add its name to the lists at the top of `tools/gen_sys.py`, then:

```sh
python3 -I tools/gen_sys.py vendor/include/webgpu src/wgpu/sys.blood
python3 -I tools/gen_layout_tests.py tools/gen_sys.py "$PWD/vendor/include/webgpu" "$(mktemp -d)" src/wgpu/layout_tests.blood
```

The second needs `clang`, and also checks that every size and offset is the same on macOS, Linux and Windows. A new version of wgpu-native or GLFW needs its URL and checksums changed in `tools/fetch_native.sh`.

## Limitations

- `vendor/<os>/lib` holds one architecture at a time: fetch again to switch.
- One window per process.
- Drawing while a window edge is dragged has been checked on macOS with resizes made by the program, including an animated one that blocks GLFW as a drag does. It has not been checked by hand, nor at all on Windows.
- The numeric keypad, gamepads, touch and key repeats are not covered. In a browser, how far one wheel step scrolls is a guess.
- A lost surface is configured again, not created again.
- In a browser the scene needs WebGPU, on `localhost` or over HTTPS, and has no fallback. After a lost device or any other error it stops and says so; reload to start again.
- The browser build has only been run in headless Chrome on macOS.
- `blood lint` reports the generated `sys.blood`, and those functions of `pulse` that the demo does not use.
