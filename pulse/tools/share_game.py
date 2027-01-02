#!/usr/bin/env python3
"""Makes what you give away of a game: a folder for any web host and, on a Mac, an app.

usage: python3 pulse/tools/share_game.py GAME [web] [mac] [try] [--title TITLE] [--id ID] [--sign IDENTITY [--notarize PROFILE]]

GAME is the folder of the game's package. Without `web` or `mac` it makes all that this machine can. `try` plays what is in
share/web in the browser, until Ctrl+C, and alone it makes nothing. In GAME/share/:

    web/              index.html and all that it needs, for any host of static files, in a folder of any name
    NAME-web.zip      the same, for a site that takes a zip, such as itch.io
    TITLE.app         the game as a Mac app, for the kind of Mac that it is made on
    NAME-mac.zip      the same, to send to somebody

The game needs src/web.blood and web/index.html for the web, and a `NAME.main` for the Mac. A square icon.png in GAME, best
of 1024 by 1024 pixels, becomes the icon of both. All of assets/ goes along, but no hidden files.

--title      the game's name for its players. Otherwise the <title> of web/index.html
--id         what macOS knows the app by, such as com.example.bat. Otherwise pulse.NAME
--sign       a "Developer ID Application: ..." certificate in the keychain. Without one, macOS makes whoever downloads the app
             allow it in System Settings first
--notarize   has Apple check the signed app, so that it opens like any other. PROFILE is a name that
             `xcrun notarytool store-credentials PROFILE` has saved a login under
"""
import argparse
import functools
import html
import http.server
import os
import platform
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
import zipfile
from pathlib import Path

# The oldest macOS that the app opens on: that of the first Macs with Apple silicon.
OLDEST_MACOS = '11.0'


def fail(message):
    sys.exit(f'share_game.py: {message}')


def run(*command, **options):
    """Runs a command, and ends if it fails. It says itself what went wrong."""
    try:
        result = subprocess.run([str(part) for part in command], **options)
    except FileNotFoundError:
        fail(f'{command[0]} is not installed')
    if result.returncode != 0:
        fail(f'this failed: {" ".join(str(part) for part in command)}')


class Game:
    """What the game's package says about it."""

    def __init__(self, folder):
        self.folder = folder
        manifest = folder / 'package.blood'
        if not manifest.is_file():
            fail(f'{folder} is not the folder of a game: it has no package.blood')
        text = re.sub(r'^\s*//.*$', '', manifest.read_text(encoding='utf-8'), flags=re.M)
        name = re.search(r'\bname:\s*"([^"]+)"', text)
        pulse = re.search(r'name:\s*"pulse"\s*,\s*source:\s*\.Path\s*\{\s*path:\s*"([^"]+)"', text)
        if not name or not pulse:
            fail(f'{manifest} needs a name, and pulse among its deps')
        self.name = name[1]
        version = re.search(r'\bversion:\s*"([^"]+)"', text)
        self.version = version[1] if version else '0.1.0'
        # Its own copy: another one's host.js may not fit the module.
        self.pulse = (folder / pulse[1]).resolve()
        self.workspace = next((up for up in (folder, *folder.parents) if (up / 'workspace.blood').is_file()), None)
        if not self.workspace:
            fail(f'{folder} is in no workspace: there is no workspace.blood')
        self.assets = folder / 'assets'
        self.icon = folder / 'icon.png'
        if not self.icon.is_file():
            self.icon = None
        else:
            head = self.icon.read_bytes()[:24]
            if len(head) < 24 or head[:8] != b'\x89PNG\r\n\x1a\n':
                fail(f'{self.icon} is not a PNG file')
            width, height = struct.unpack('>II', head[16:])
            if width != height:
                fail(f'{self.icon} has to be square, not {width} by {height}')

    def build(self, namespace, out, *options, **env):
        run('blood', 'build', f'{self.name}.{namespace}', '--release', *options, '-o', out,
            cwd=self.workspace, env={**os.environ, **env})


def copy_files(source, target):
    """Copies a folder without its hidden files. Only what is in the files: signing an app refuses the rest that macOS keeps."""
    for path in sorted(source.rglob('*')):
        inside = path.relative_to(source)
        if path.is_file() and not any(part.startswith('.') for part in inside.parts):
            (target / inside).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target / inside)


def shared_page(page, game, title):
    """The game's page, with everything that it needs beside it."""
    page, hosts = re.subn(r'''(['"])[^'"\n]*/web/host\.js\1''', "'./host.js'", page)
    if hosts == 0:
        fail('web/index.html does not import play from pulse/web/host.js')
    page = re.sub(r'''(['"])\.\./assets/?\1''', "'assets'", page)
    # What the page says to those who read the project.
    page = re.sub(r"^\s*// pulse's own, so serve the whole .*\n", '', page, flags=re.M)
    if not re.search(rf'''['"](\./)?{re.escape(game.name)}\.wasm['"]''', page):
        fail(f'web/index.html does not play {game.name}.wasm')
    if outside := re.search(r'''['"](\.\./[^'"\n]*)['"]''', page):
        fail(f'web/index.html needs {outside[1]}, which is outside web/ and assets/: put it in web/')
    if title:
        page = re.sub(r'<title>.*?</title>', lambda _: f'<title>{html.escape(title, quote=False)}</title>', page, flags=re.S)
    if game.icon:
        page = page.replace('<link rel="icon" href="data:,">', '<link rel="icon" href="icon.png">')
    return page


def make_web(game, title, share, temp):
    made = temp / 'web'
    made.mkdir()
    page = shared_page((game.folder / 'web/index.html').read_text(encoding='utf-8'), game, title)
    game.build('web', made / f'{game.name}.wasm', '--target', 'wasm32-unknown-unknown', '--emit', 'cdylib')
    for path in sorted((game.folder / 'web').iterdir()):
        if path.name.startswith('.') or path.suffix == '.wasm' or path.name == 'index.html':
            continue
        if path.is_dir():
            copy_files(path, made / path.name)
        else:
            shutil.copyfile(path, made / path.name)
    (made / 'index.html').write_text(page, encoding='utf-8')
    shutil.copyfile(game.pulse / 'web/host.js', made / 'host.js')
    if game.assets.is_dir():
        copy_files(game.assets, made / 'assets')
    if game.icon:
        shutil.copyfile(game.icon, made / 'icon.png')
    # The linker makes it a program, which a web host has no use for.
    (made / f'{game.name}.wasm').chmod(0o644)

    # Hidden files stay: the folder may be the checkout of a site.
    web = share / 'web'
    web.mkdir(exist_ok=True)
    for old in web.iterdir():
        if not old.name.startswith('.'):
            shutil.rmtree(old) if old.is_dir() and not old.is_symlink() else old.unlink()
    shutil.copytree(made, web, dirs_exist_ok=True)
    archive = share / f'{game.name}-web.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as out:
        for path in sorted(made.rglob('*')):
            if path.is_file():
                out.write(path, path.relative_to(made).as_posix())
    return [web, archive]


def make_icon(source, target, temp):
    """An .icns file, of a PNG file."""
    icons = temp / 'icon.iconset'
    icons.mkdir()
    for side in (16, 32, 128, 256, 512):
        for scale, suffix in ((1, ''), (2, '@2x')):
            run('sips', '-s', 'format', 'png', '-z', side * scale, side * scale, source,
                '--out', icons / f'icon_{side}x{side}{suffix}.png', stdout=subprocess.DEVNULL)
    run('iconutil', '-c', 'icns', icons, '-o', target)


def make_mac(game, title, share, temp, identifier, identity, profile):
    app = temp / f'{title}.app'
    contents = app / 'Contents'
    resources = contents / 'Resources'
    (contents / 'MacOS').mkdir(parents=True)
    resources.mkdir()
    game.build('main', contents / 'MacOS' / game.name, MACOSX_DEPLOYMENT_TARGET=OLDEST_MACOS)
    # Where `AssetBundle.open` looks in an app.
    if game.assets.is_dir():
        copy_files(game.assets, resources / 'assets')
    # They ask to be passed on with whatever has the libraries in it.
    licences = [path.read_text(encoding='utf-8') for path in (game.pulse.parent / 'LICENSE', game.pulse / 'native/LICENCES.txt') if path.is_file()]
    (resources / 'LICENCES.txt').write_text('This game is made with Pulse.\n\n' + '\n'.join(licences), encoding='utf-8')
    info = {
        'CFBundleInfoDictionaryVersion': '6.0',
        'CFBundlePackageType': 'APPL',
        'CFBundleName': title,
        'CFBundleDisplayName': title,
        'CFBundleExecutable': game.name,
        'CFBundleIdentifier': identifier,
        'CFBundleShortVersionString': game.version,
        'CFBundleVersion': game.version,
        'LSApplicationCategoryType': 'public.app-category.games',
        'LSMinimumSystemVersion': OLDEST_MACOS,
        'NSHighResolutionCapable': True,
        'NSPrincipalClass': 'NSApplication',
    }
    if game.icon:
        make_icon(game.icon, resources / 'icon.icns', temp)
        info['CFBundleIconFile'] = 'icon'
    with open(contents / 'Info.plist', 'wb') as out:
        plistlib.dump(info, out)

    # "-" is nobody's signature. Apple silicon runs nothing without one.
    named = ['--options', 'runtime', '--timestamp'] if identity else []
    run('codesign', '--force', *named, '--sign', identity or '-', app)
    run('codesign', '--verify', '--strict', app)
    archive = share / f'{game.name}-mac.zip'
    archive.unlink(missing_ok=True)
    if profile:
        run('ditto', '-c', '-k', '--keepParent', app, temp / 'check.zip')
        run('xcrun', 'notarytool', 'submit', temp / 'check.zip', '--keychain-profile', profile, '--wait')
        run('xcrun', 'stapler', 'staple', app)
    run('ditto', '-c', '-k', '--keepParent', app, archive)
    target = share / app.name
    if target.exists():
        shutil.rmtree(target)
    run('ditto', app, target)
    return [target, archive]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def end_headers(self):
        # The next try shows what was made since.
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()


def play_web(game):
    """Serves share/web to this machine alone, for as long as whoever started this is there."""
    web = game.folder / 'share/web'
    if not (web / 'index.html').is_file():
        fail(f'there is nothing in {web} yet')
    parent = os.getppid()
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(web)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f'http://127.0.0.1:{server.server_port}/'
    print(f'{game.name} is at {address} until Ctrl+C', flush=True)
    webbrowser.open(address)
    try:
        while os.getppid() == parent:
            time.sleep(1)
    except KeyboardInterrupt:
        pass


def size_of(path):
    files = [path] if path.is_file() else [file for file in path.rglob('*') if file.is_file()]
    return f'{sum(file.stat().st_size for file in files) / 1e6:.1f} MB'


def main():
    parser = argparse.ArgumentParser(usage=__doc__.split('usage: ')[1].split('\n')[0], add_help=False)
    parser.add_argument('game', nargs='?')
    parser.add_argument('kinds', nargs='*')
    for option in ('--title', '--id', '--sign', '--notarize'):
        parser.add_argument(option)
    parser.add_argument('-h', '--help', action='store_true')
    args = parser.parse_args()
    if args.help or not args.game:
        print(__doc__)
        return
    for kind in args.kinds:
        if kind not in ('web', 'mac', 'try'):
            fail(f'it knows web, mac and try, not {kind}')
    game = Game(Path(args.game).resolve())
    if args.kinds == ['try']:
        play_web(game)
        return
    on_mac = platform.system() == 'Darwin'
    kinds = [kind for kind in args.kinds if kind != 'try'] or (['web', 'mac'] if on_mac else ['web'])

    # Everything that can be said before the first build is.
    page = game.folder / 'web/index.html'
    if 'web' in kinds and not (page.is_file() and (game.folder / 'src/web.blood').is_file()):
        fail(f'{game.name} is not made for browsers yet: it needs src/web.blood and web/index.html, as templates/game has')
    if 'mac' in kinds and not on_mac:
        fail('a Mac app can only be made on a Mac')
    if args.notarize and not args.sign:
        fail('--notarize needs --sign: Apple checks only what is signed with a Developer ID')
    identifier = args.id or f'pulse.{game.name.replace("_", "-")}'
    if not re.fullmatch(r'[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+', identifier):
        fail(f'--id takes letters, digits, - and dots, such as com.example.bat, not "{identifier}"')
    title = args.title
    if not title and page.is_file() and (found := re.search(r'<title>(.*?)</title>', page.read_text(encoding='utf-8'), re.S)):
        title = html.unescape(found[1]).strip()
    title = title or game.name
    # It is a file's name too.
    if re.search(r'[/:\x00-\x1f]', title) or title.startswith('.'):
        fail(f'"{title}" cannot be the name of an app: choose another --title')

    share = game.folder / 'share'
    share.mkdir(exist_ok=True)
    made = []
    with tempfile.TemporaryDirectory() as temp:
        if 'web' in kinds:
            made += make_web(game, args.title, share, Path(temp))
        if 'mac' in kinds:
            made += make_mac(game, title, share, Path(temp), identifier, args.sign, args.notarize)
    print()
    for path in made:
        print(f'{size_of(path):>9}  {path}')
    if 'web' in kinds:
        print(f'\nTo try it in a browser: python3 "{sys.argv[0]}" "{args.game}" try')
    if 'mac' in kinds and not args.notarize:
        print('\nApple has not checked the app. Whoever downloads it has to open it once, and then allow it in System Settings, '
              'Privacy & Security, Open Anyway.')
    if not args.kinds and not on_mac:
        print('\nThe Mac app is left out: it can only be made on a Mac.')
    if 'try' in args.kinds:
        play_web(game)


if __name__ == '__main__':
    main()
