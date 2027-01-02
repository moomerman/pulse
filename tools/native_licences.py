#!/usr/bin/env python3
"""Writes pulse/native/LICENCES.txt: what the licences of the native libraries ask whoever passes them on to pass on too.

usage: python3 tools/native_licences.py

wgpu-native has more than a hundred Rust packages in it, and its own releases do not say whose. This asks `cargo` for those of all
systems that Pulse has libraries for, and takes the licences that are in them. Needs `cargo`, `curl`, `tar` and the network. Run it
again after changing a version in tools/make_native.sh, where this finds them.
"""
import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'pulse/native/LICENCES.txt'
SYSTEMS = ('aarch64-apple-darwin', 'x86_64-apple-darwin', 'x86_64-unknown-linux-gnu', 'aarch64-unknown-linux-gnu', 'x86_64-pc-windows-msvc')
NAMES = re.compile(r'(licen[cs]e|copying|notice|copyright|unlicense)', re.I)
RAW = 'https://raw.githubusercontent.com'


def output(*command, **options):
    return subprocess.run([str(part) for part in command], check=True, stdout=subprocess.PIPE, **options).stdout


def text_at(address):
    return output('curl', '-fsSL', '--retry', '3', address).decode('utf-8').strip()


def version_of(name):
    return re.search(rf'^{name}_VERSION=(\S+)$', (ROOT / 'tools/make_native.sh').read_text(encoding='utf-8'), re.M)[1]


def packages_of(wgpu):
    """All that can be in a build of wgpu-native, by name and version, without what only builds or tests it."""
    found = {}
    for system in SYSTEMS:
        meta = json.loads(output('cargo', 'metadata', '--format-version', '1', '--locked', '--filter-platform', system, cwd=wgpu))
        by_id = {package['id']: package for package in meta['packages']}
        nodes = {node['id']: node for node in meta['resolve']['nodes']}
        todo, seen = [meta['resolve']['root']], set()
        while todo:
            at = todo.pop()
            if at in seen:
                continue
            seen.add(at)
            todo += [dep['pkg'] for dep in nodes[at]['deps'] if any(kind['kind'] is None for kind in dep['dep_kinds'])]
        for at in seen - {meta['resolve']['root']}:
            found[by_id[at]['name'], by_id[at]['version']] = by_id[at]
    return [found[key] for key in sorted(found)]


def licences_of(package):
    folder = Path(package['manifest_path']).parent
    return [path.read_text(encoding='utf-8', errors='replace').strip() for path in sorted(folder.iterdir())
            if path.is_file() and NAMES.search(path.name) and path.suffix not in ('.rs', '.toml', '.html')]


def main():
    wgpu, glfw, miniaudio = version_of('WGPU'), version_of('GLFW'), version_of('MINIAUDIO')
    parts = []  # (names, text)
    bare = []
    with tempfile.TemporaryDirectory() as temp:
        archive = Path(temp) / 'wgpu.tar.gz'
        output('curl', '-fsSL', '--retry', '3', '-o', archive, f'https://codeload.github.com/gfx-rs/wgpu-native/tar.gz/refs/tags/v{wgpu}')
        source = Path(temp) / 'wgpu'
        source.mkdir()
        output('tar', '-xzf', archive, '-C', source, '--strip-components=1')
        rust = re.search(r'channel\s*=\s*"([^"]+)"', (source / 'rust-toolchain.toml').read_text(encoding='utf-8'))[1]
        by_text = {}
        for licence in ('LICENSE.MIT', 'LICENSE.APACHE'):
            by_text.setdefault((source / licence).read_text(encoding='utf-8').strip(), []).append(f'wgpu-native {wgpu}')
        for package in packages_of(source):
            name = f'{package["name"]} {package["version"]}'
            texts = licences_of(package)
            if not texts:
                bare.append(f'{name}: {package["license"]}, by {re.sub(r" <[^>]*>", "", ", ".join(package["authors"])) or "its authors"}, {package["repository"]}')
            for text in texts:
                by_text.setdefault(text, []).append(name)
        for name in ('LICENSE-MIT', 'LICENSE-APACHE'):
            tag = rust if rust.count('.') == 2 else f'{rust}.0' if rust[0].isdigit() else 'main'
            by_text.setdefault(text_at(f'{RAW}/rust-lang/rust/{tag}/{name}'), []).append("Rust's standard library")
        parts = [(names, text) for text, names in by_text.items()]
    parts.append(([f'GLFW {glfw}'], text_at(f'{RAW}/glfw/glfw/{glfw}/LICENSE.md')))
    parts.append(([f'miniaudio {miniaudio}'], text_at(f'{RAW}/mackron/miniaudio/{miniaudio}/LICENSE')))

    out = [f'A game made with Pulse, built for a desktop, has these in it: wgpu-native {wgpu}, GLFW {glfw} and miniaudio {miniaudio}. In a browser it has\n'
           'none of them. What follows are their licences and those of what is in them, to pass on with such a game.\n'
           'Written by tools/native_licences.py.']
    if bare:
        out.append('These came without the text of their licence. The texts are below, in those of others, but for CC0, which asks for nothing.\n\n' + '\n'.join(bare))
    for names, text in parts:
        out.append('=' * 100 + '\n' + ', '.join(names) + '\n' + '=' * 100 + '\n\n' + '\n'.join(line.rstrip() for line in text.splitlines()))
    OUT.write_text('\n\n'.join(out) + '\n', encoding='utf-8')
    print(f'{OUT.relative_to(ROOT)}: {len(parts)} texts, {OUT.stat().st_size / 1e3:.0f} KB, {len(bare)} packages without one')
    for line in bare:
        print(f'  {line}')


if __name__ == '__main__':
    main()
