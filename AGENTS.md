This is a Blood package (`package.blood` + `.blood` files).
Run `blood guide` for syntax/laws, `blood guide std` for typed stdlib signatures, and `blood guide list` for all topics.
Run `blood check` and `blood test` after edits (both auto-sync disk).
`blood check` does not link: also run `blood build -o pulse` after touching bindings or `package.blood`.
Never run the windowed app without `--frames N`; to look at the scene use `blood run -- --snapshot out.ppm --time T`.
`src/wgpu/sys.blood` and `src/wgpu/layout_tests.blood` are generated (see README.md).
Platform code: `@target(os: ...)` on the `extern service`, called only inside `match std.os.target()`; `blood check` misses mistakes there for other systems, so also run `blood build --target windows-x64 --emit ir -o DIR` and the same for `linux-x64`.
`vendor/<os>/lib` must hold only static libraries: beside a `.dylib` or `.so` of the same name the linker picks that. After changing links, check `otool -L wgpu` lists only `/System` and `/usr/lib`.
After touching `src/scene`, `src/draw2d`, `src/pulse`, `src/app` or `src/web`, also build the browser version (see README.md). `web/host.js` reads `Setup` and `FrameInfo` from `src/web/web.blood` by offset. Never add a `common` link with linker flags: it would apply to the wasm build too.
`src/pulse/window.blood` starts by explaining how a GLFW callback draws a frame; keep all that a frame needs in its boxes while GLFW may call back (`poll_events`, `wait_events_timeout`, `WindowPtr.resize`).
`blood run -- --frames 180 --resize-test` must report frames from callbacks on macOS. It does not replace dragging an edge by hand; never send synthetic input to the desktop.
A `wasm` build exports only the namespace it is given, so every `web_*` export is in `namespace web`, including the app's in `src/app/web.blood`.
On Linux without a display, run the tests with `xvfb-run`.
