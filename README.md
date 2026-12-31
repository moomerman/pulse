# wgpu

A basic animated 2D scene drawn with [wgpu-native](https://github.com/gfx-rs/wgpu-native) in a GLFW window, written in Blood.

## Setup

Needs macOS on Apple silicon.

```sh
brew install glfw
sh tools/fetch_wgpu.sh .   # downloads wgpu-native v29.0.1.1 into vendor/ (not committed)
```

## Use

```sh
blood check
blood test                      # draws offscreen; one GLFW test briefly opens a window
blood run                       # Escape or the close button quits
blood run -- --frames 180       # quits by itself
blood run -- --snapshot out.ppm --time 1.5 --size 800x600
sips -s format png out.ppm --out out.png
blood build -o wgpu
```

`blood build` and `blood run` print an `ld` warning that Homebrew's GLFW was built for a newer macOS. It is harmless on the machine it was installed on.

## Code

| Path | Contents |
|---|---|
| `src/app/main.blood` | Command line, window and frame loop, snapshots |
| `src/scene/` | The demo scene, a function of time and size |
| `src/draw2d/canvas.blood` | `Canvas`: collects rects, circles, lines and so on as triangles, on the CPU |
| `src/draw2d/renderer.blood` | `Renderer`: draws a canvas into a window's surface or an offscreen texture |
| `src/glfw/` | GLFW bindings, and the Cocoa calls that attach a Metal layer |
| `src/wgpu/gpu.blood`, `surface.blood` | Typed helpers over the raw API |
| `src/wgpu/mem.blood`, `callbacks.blood` | C memory for descriptors to point to, and C callbacks |
| `src/wgpu/sys.blood`, `layout_tests.blood` | Generated; do not edit |

Drawing looks like this:

```blood
c.begin(width, height, draw2d.Color.hex(0x141a33))
c.circle(draw2d.Vec2 { x: 100.0, y: 80.0 }, 40.0, draw2d.Color.hex(0xff4d6d).with_alpha(0.6))
r.render(g, c, target)?
```

**Coordinates** are points, with the origin at the top left and y down. The canvas is the window's logical size and is stretched to the framebuffer, so shapes keep their size on a Retina screen and are drawn at its full resolution. A snapshot has one pixel per point.

**Colours** are sRGB values with straight alpha, written unchanged and blended as they are, like CSS. The surface therefore uses `BGRA8Unorm`, not `BGRA8UnormSrgb`, which would encode them twice.

## Regenerate the bindings

To bind another function or struct, add its name to the lists at the top of `tools/gen_sys.py`, then:

```sh
python3 -I tools/gen_sys.py vendor/include/webgpu src/wgpu/sys.blood
python3 -I tools/gen_layout_tests.py tools/gen_sys.py "$PWD/vendor/include/webgpu" "$(mktemp -d)" src/wgpu/layout_tests.blood
```

The second needs `clang`. A new wgpu-native version also needs its URL and checksum changed in `tools/fetch_wgpu.sh`.

## Limitations

- macOS arm64 only: the surface comes from a `CAMetalLayer`, and the fetch script gets that build.
- One window per process.
- The picture is likely to stretch while a window edge is being dragged, because GLFW does not return to the frame loop until the drag ends.
- A lost surface is configured again, not created again.
- `blood lint` reports warnings and advice about the generated `sys.blood`.
