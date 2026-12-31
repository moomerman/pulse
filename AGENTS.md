This is a Blood package (`package.blood` + `.blood` files).
Run `blood guide` for syntax/laws, `blood guide std` for typed stdlib signatures, and `blood guide list` for all topics.
Run `blood check` and `blood test` after edits (both auto-sync disk).
The root package is the library `pulse`, without an `entry`. `examples/demo`, `examples/thirst` and `examples/sprites` are packages of their own and may name only `pulse` and `std`. `blood check` and `blood test` at the root cover all of them.
`blood check` does not link: also run `blood build demo.main -o examples/demo/demo` and `blood build thirst.main -o examples/thirst/thirst` after touching bindings or a `package.blood`.
Never run a windowed program without `--frames N`; to look at a picture use `examples/demo/demo --snapshot out.ppm --time T`, and the same with `examples/sprites/sprites` for textures, blending and clips.
`src/wgpu/sys.blood` and `src/wgpu/layout_tests.blood` are generated (see README.md).
Platform code: `@target(os: ...)` on the `extern service`, called only inside `match std.os.target()`; `blood check` misses mistakes there for other systems, so also run `blood build demo.main --target windows-x64 --emit ir -o DIR` and the same for `linux-x64`. That needs a program, so it cannot build the library alone.
`vendor/<os>/lib` must hold only static libraries: beside a `.dylib` or `.so` of the same name the linker picks that. After changing links, check `otool -L examples/demo/demo` lists only `/System` and `/usr/lib`.
After touching `src/pulse` or `src/web`, also build the examples for a browser (see README.md) and open one: a mistake in the `Browser` service shows only there. `web/host.js` knows `Op`, `Call`, `Setup` and `FrameInfo` of `src/web/web.blood`, `Draw` and `Blend` of `src/pulse/frame.blood` and `TextureCommand` of `src/pulse/texture.blood` by number and offset. Never add a `common` link with linker flags: it would apply to the wasm build too.
`src/pulse/run.blood` starts by explaining how a GLFW callback draws; keep the `Host` and the game in their boxes while GLFW may call back (`poll_events`, `wait_events_timeout`, `WindowPtr.resize`).
`examples/demo/demo --frames 180 --resize-test` must report pictures from callbacks on macOS. It does not replace dragging an edge by hand; never send synthetic input to the desktop.
A `wasm` build exports the namespace it is given and whatever C functions that calls. So a game exports only `web_game`, and `pulse.web.handle` calls the library's own exports through the `Browser` service, which gets them into the module. A new export of `src/web/web.blood` also goes in `Browser` and `link_exports`. It takes and returns no `bool`, or the call may trap in a browser, depending on how the compiler splits up the code. A struct in a buffer that it fills has numbers and no enums or `bool`s: Blood checks the old contents first, and garbage traps, in a browser only.
On Linux without a display, run the tests with `xvfb-run`.
Only the loop calls a game's `update`; `draw` may be called at any time after it, and must stay free of side effects.
In `src/pulse`, `pub` is the API for games, `priv` the default for the rest, and unmarked is for `src/web` and `pulse.debug`. What only tests need goes in `pulse.debug`; a setting that a finished game may want goes in `pulse.Config`.
`src/pulse/readme_tests.blood` has the examples in README.md: change both together.
Tests that open a window must not need it to be visible, since other tests' windows can cover it, nor open a second one: GLFW can hang on macOS when it starts twice.
`examples/thirst/thirst --shots DIR` saves its pictures without a window, with `keys.txt`: the update before which each key was pressed.
Everything a `Canvas` draws goes through `vertex` in `src/pulse/canvas.blood`, which applies the transform on the CPU, and `face`, after a `begin` that chooses the draw and may say to draw nothing. Outside `with_transform` it must not touch a coordinate: the demo's snapshot is compared byte for byte.
`src/pulse/renderer.blood` and `web/host.js` carry out the same frame (`src/pulse/frame.blood`) in the same steps: change both together, and decide things in `Canvas`. Never write a buffer or texture twice for one frame: WebGPU does all writes before the first draw.
Native and web pictures are the same to the pixel; `?t=1.5` in a page's address is `--time 1.5`. Keep the `fma` in the vertex shader: without it the two round differently, which shows at the edges of texture pixels.
The rows of `src/pulse/font.blood` are pictures: each group of five binary digits is a row of dots. After changing one, look at it in a picture.
A function parameter may have a default (`options: TextOptions = .{}`), and a call may leave it out or fill it with labels.
