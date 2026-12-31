# wgpu

A basic animated 2D scene drawn with [wgpu-native](https://github.com/gfx-rs/wgpu-native) in a GLFW window, written in Blood. The same scene also runs [in a browser](#in-a-browser), as WebAssembly on the browser's own WebGPU.

## Setup

```sh
sh tools/fetch_native.sh .   # puts wgpu-native v29.0.1.1 and GLFW 3.5.1 in vendor/ (not committed)
```

Both are linked statically, so the program needs only libraries that come with the system. The script picks the builds for the machine it runs on, or for a target given as its second argument.

| System | Also needed | Status |
|---|---|---|
| macOS arm64 | Xcode command line tools | Built, tested and run |
| macOS x86_64 | the same | Cross-built from arm64, not run |
| Linux arm64, X11 and Wayland | see below | Built, tested and run in a Debian 13 container, on a software GPU |
| Linux x86_64 | see below | Cross-built from macOS. Snapshot and X11 window run in an emulated Debian 13 container; Wayland and `blood test` not run |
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
blood test                      # draws offscreen; one GLFW test briefly opens a window, so it needs a display
blood run                       # Escape or the close button quits
blood run -- --frames 180       # quits by itself
blood run -- --snapshot out.ppm --time 1.5 --size 800x600
sips -s format png out.ppm --out out.png   # macOS; elsewhere, ImageMagick: convert out.ppm out.png
blood build -o wgpu
```

## In a browser

```sh
blood build web.open --target wasm32-unknown-unknown --emit cdylib -o web/scene.wasm
python3 -m http.server 8000 --bind 127.0.0.1 --directory web
```

Then open <http://127.0.0.1:8000/>. Add `?t=1.5` to freeze the scene at 1.5 seconds. The build needs `wasm-ld` (`brew install lld`, or `apt install lld`), but not GLFW, wgpu-native or Emscripten. `web/` is then a static site: `index.html`, `host.js` and `scene.wasm`.

wgpu-native does not run in a browser, so `web/host.js` takes the place of `renderer.blood`. The module gives it the shader, vertex layout, triangles, uniform contents and clear colour, and it makes the WebGPU calls. The module imports nothing: `host.js` calls its `web_*` exports, which copy each frame into buffers that `host.js` allocated. So `package.blood` needs no wasm-only linker flags, which would break the native link.

If you change `Setup` or `Frame` in `src/web/web.blood`, change the offsets in `host.js` too. The blend state is also written twice, in `wgpu.alpha_blend` and in `host.js`.

## Code

| Path | Contents |
|---|---|
| `src/app/main.blood` | Command line, window and frame loop, snapshots |
| `src/scene/` | The demo scene, a function of time and size |
| `src/draw2d/canvas.blood` | `Canvas`: collects rects, circles, lines and so on as triangles, on the CPU |
| `src/draw2d/shader.blood` | The WGSL shader, vertex layout and sample count, shared by both renderers |
| `src/draw2d/renderer.blood` | `Renderer`: draws a canvas into a window's surface or an offscreen texture |
| `src/web/` | The exports of the WebAssembly module |
| `web/` | The page, and `host.js`, which draws the module's frames with WebGPU |
| `src/glfw/glfw.blood` | GLFW bindings and `Window`, the same on every system |
| `src/glfw/native.blood` | What differs between systems: `Window.native` gives the handles to draw on, and the frame loop's autorelease pool |
| `src/wgpu/gpu.blood`, `surface.blood` | Typed helpers over the raw API |
| `src/wgpu/mem.blood`, `callbacks.blood` | C memory for descriptors to point to, and C callbacks |
| `src/wgpu/sys.blood`, `layout_tests.blood` | Generated; do not edit |

Drawing looks like this:

```blood
c.begin(width, height, draw2d.Color.hex(0x141a33))
c.circle(draw2d.Vec2 { x: 100.0, y: 80.0 }, 40.0, draw2d.Color.hex(0xff4d6d).with_alpha(0.6))
r.render(g, c, target)?
```

**Coordinates** are points, with the origin at the top left and y down. The canvas is the window's logical size and is stretched to the framebuffer, so shapes keep their size on a high-density screen and are drawn at its full resolution. GLFW itself counts pixels on Windows and X11; `Window.size` and `Window.resize` convert. A snapshot has one pixel per point.

**Colours** are sRGB values with straight alpha, written unchanged and blended as they are, like CSS. The surface therefore uses `BGRA8Unorm`, not `BGRA8UnormSrgb`, which would encode them twice.

## Platform-specific code

Mark an `extern service` with `@target(os: "macos")` (or `linux`, `windows`) and call it only inside the matching branch of `match std.os.target()`. The compiler drops the other branches, so the other systems never see its symbols. Libraries go in the `macos`, `linux` or `windows` part of `ffi` in `package.blood`. To add a kind of window: a `NativeWindow` case in `src/glfw/native.blood`, a `surface_from_*` in `src/wgpu/surface.blood`, and a line in `surface_for` in `src/app/main.blood`.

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
- The picture is likely to stretch while a window edge is being dragged, because GLFW does not return to the frame loop until the drag ends.
- A lost surface is configured again, not created again.
- In a browser the scene needs WebGPU, on `localhost` or over HTTPS, and has no fallback. After a lost device or any other error it stops and says so; reload to start again.
- The browser build has only been run in headless Chrome on macOS.
- `blood lint` reports warnings and advice about the generated `sys.blood`.
