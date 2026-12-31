This is a Blood package (`package.blood` + `.blood` files).
Run `blood guide` for syntax/laws, `blood guide std` for typed stdlib signatures, and `blood guide list` for all topics.
Run `blood check` and `blood test` after edits (both auto-sync disk).
`blood check` does not link: also run `blood build -o wgpu` after touching bindings or `package.blood`.
Never run the windowed app without `--frames N`; to look at the scene use `blood run -- --snapshot out.ppm --time T`.
`src/wgpu/sys.blood` and `src/wgpu/layout_tests.blood` are generated (see README.md).
