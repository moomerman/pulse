#!/usr/bin/env python3
"""Plays all games in two versions of this repository, and says what is different: how they look, how fast they are, and how much there is to download.

usage: python3 tools/bench.py BEFORE AFTER OUT [GAME...]       makes OUT/report.md, its pictures in OUT/pictures, and OUT/play.html
       python3 tools/bench.py play OUT.html                    makes only the page to play the games on, of this folder

BEFORE and AFTER are checkouts, such as one of `git worktree add BEFORE HEAD~1`, one of them perhaps from before Blood fetched the native libraries. A game is a folder in
examples/ with a src/tour.blood, which plays it: see pulse/src/pulse/tour.blood. One that only AFTER has is new. If BEFORE is for another version of Blood, the
folder with that `blood` is in BLOOD_BEFORE.

It ends with an error if a game of AFTER does not build, or cannot be played to the end. That something is different is no error.
Needs Pillow. The job "Games" in .github/workflows/checks.yml runs it, and tools/bench_comment.py shows the report on the pull request.
"""
import base64
import concurrent.futures
import filecmp
import gzip
import html
import json
import mimetypes
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

# How often each version is played for its times, in turns. Of each frame the fastest counts, since all else is what the machine did beside it.
ROUNDS = 5
# So much has to change before it is called slower or faster: in parts of the time before, and in milliseconds.
NOTICEABLE, NOTICEABLE_MS = 0.15, 0.005
# Pictures with a before and after that are in sight at once. The others are folded away.
IN_SIGHT = 6
MOST_SHOWN = 60


def run(*command, cwd=None, path=''):
    """What went wrong, or ''. Programs in `path` come before others."""
    env = {**os.environ, 'PATH': f'{path}:{os.environ["PATH"]}'} if path else None
    done = subprocess.run([str(part) for part in command], cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
    return '' if done.returncode == 0 else done.stdout.strip()[-3000:] or f'it ended with {done.returncode}'


def title_of(folder):
    page = folder / 'web/index.html'
    found = re.search(r'<title>(.*?)</title>', page.read_text(encoding='utf-8'), re.S) if page.is_file() else None
    title = html.unescape(found[1]).removeprefix('pulse ') if found else folder.name
    return title[:1].upper() + title[1:]


class Version:
    """One game, as it is in one of the two folders."""

    def __init__(self, root, name, temp, side):
        self.root, self.name = root, name
        self.folder = root / 'examples' / name
        self.exists = (self.folder / 'src/tour.blood').is_file()
        self.program = temp / side / name
        self.pictures = temp / side / f'{name}-pictures'
        self.times = temp / side / f'{name}-times'
        self.pictures.mkdir(parents=True)
        self.web = self.folder / 'share/web'
        self.why = ''
        self.path = os.environ.get('BLOOD_BEFORE', '') if side == 'before' else ''
        self.frames = None

    def build_tour(self):
        self.failed('The tour did not build', run('blood', 'build', f'{self.name}.tour.main', '--release', '-o', self.program, cwd=self.root, path=self.path))

    def build_web(self):
        self.failed('It did not build for a browser', run(sys.executable, 'pulse/tools/share_game.py', f'examples/{self.name}', 'web', cwd=self.root, path=self.path))

    def play(self):
        self.failed('It could not be played to the end', run(self.program, self.pictures, cwd=self.root))

    def failed(self, what, why):
        if why and not self.why:
            self.why = f'{what}:\n{why}'

    def measure(self):
        """Plays it once more. Of each frame it keeps the fastest."""
        if why := run(self.program, '--times', self.times, cwd=self.root):
            return self.failed('It could not be played to the end', why)
        frames = [[int(n) for n in line.split()] for line in self.times.read_text().splitlines()]
        if self.frames and len(self.frames) == len(frames):
            frames = [[min(a[0], b[0]), min(a[1], b[1]), *a[2:]] for a, b in zip(frames, self.frames)]
        self.frames = frames

    def numbers(self):
        """The columns of the table."""
        took = sorted((update + draw) / 1e6 for update, draw, *_ in self.frames)
        return {
            'ms': statistics.fmean(took), 'slow_ms': took[int(len(took) * 0.99)], 'calls': max(f[2] for f in self.frames),
            'allocs': statistics.fmean(f[4] for f in self.frames), 'bytes': download_size(self.web),
        }

    def shots(self):
        """By name, in order."""
        return {p.stem.split(' ', 1)[1]: p for p in sorted(self.pictures.glob('*.png'), key=lambda p: int(p.stem.split(' ')[0]))}

    def is_same_build(self, other):
        """Nothing that the game is made of has changed, so nobody has to measure it."""
        return filecmp.cmp(self.program, other.program, False) and all_files(self.web) == all_files(other.web)


def all_files(folder):
    return {str(p.relative_to(folder)): p.read_bytes() for p in sorted(folder.rglob('*')) if p.is_file()}


def download_size(folder):
    """What a browser loads, packed as web hosts do it."""
    return sum(min(len(data), len(gzip.compress(data, 6))) for data in all_files(folder).values())


def compare(before, after, out, slug):
    """Of two pictures: how many pixels differ, in parts of all. Writes them with one that shows where, if any do."""
    from PIL import Image, ImageChops
    a, b = Image.open(before).convert('RGB'), Image.open(after).convert('RGB')
    if a.size != b.size:
        part = 1.0
        shown = b
    else:
        differs = ImageChops.difference(a, b)
        red, green, blue = differs.split()
        mask = ImageChops.lighter(ImageChops.lighter(red, green), blue).point(lambda x: 255 if x else 0)
        count = mask.histogram()[255]
        if count == 0:
            return None
        part = count / (a.width * a.height)
        # Dark and grey, with what has changed in pink.
        shown = b.convert('L').point(lambda x: x // 3).convert('RGB')
        shown.paste((255, 60, 170), mask=mask)
    a.save(out / f'{slug}-before.png', optimize=True)
    b.save(out / f'{slug}-after.png', optimize=True)
    shown.save(out / f'{slug}-where.png', optimize=True)
    return part


def sheet(shots, path):
    """Many pictures small in one."""
    from PIL import Image
    width, height, gap, columns = 320, 200, 6, 4
    rows = -(-len(shots) // columns)
    page = Image.new('RGB', (columns * (width + gap) - gap, rows * (height + gap) - gap), (20, 23, 31))
    for i, shot in enumerate(shots):
        small = Image.open(shot).convert('RGB')
        small.thumbnail((width, height), Image.LANCZOS)
        x, y = i % columns * (width + gap), i // columns * (height + gap)
        page.paste(small, (x + (width - small.width) // 2, y + (height - small.height) // 2))
    page.convert('P', palette=Image.ADAPTIVE, colors=256).save(path, optimize=True)


def slug_of(*words):
    return re.sub(r'[^a-z0-9]+', '-', ' '.join(words).lower()).strip('-')


def change(before, after, form, notable=lambda a, b: a != b):
    """A cell of the table."""
    if before is None or form(before) == form(after):
        return form(after)
    if not notable(before, after):
        return form(after)
    percent = (after / before - 1) * 100 if before else 100
    return f'{form(before)} → **{form(after)}** ({percent:+.0f}%)' if abs(percent) >= 1 else f'{form(before)} → **{form(after)}**'


def of(n, what):
    return f'{n} {what}' if n == 1 else f'{n} {what}s'


def listed(words):
    return words[0] if len(words) == 1 else f'{", ".join(words[:-1])} and {words[-1]}'


def report(games, out):
    """games: (title, before or None, after, whether both are the same build). Returns the text, in which a picture is ](pictures/...)."""
    pictures = out / 'pictures'
    rows, changed, notes, sheets, slower, faster, broken = [], [], [], [], [], [], []
    total = 0
    is_slower = lambda a, b: abs(b - a) > NOTICEABLE_MS and abs(b / a - 1) > NOTICEABLE
    for title, before, after, same in games:
        if after.why:
            broken.append(title)
            notes.append(f'**{title} is broken.** {after.why.splitlines()[0]}\n\n```\n' + '\n'.join(after.why.splitlines()[1:]).replace('```', "'''") + '\n```')
            rows.append([title, 'broken', '', '', '', '', ''])
            continue
        if before and before.why:
            notes.append(f'{title} could not be played before this change, so there is nothing to compare it with.')
            before = None
        new = after.shots()
        old = before.shots() if before else {}
        total += len(new)
        differ = 0
        for name, shot in new.items():
            if name in old:
                part = None if same else compare(old[name], shot, pictures, slug_of(title, name))
                if part is not None:
                    differ += 1
                    changed.append((part, title, name))
        added = [name for name in new if name not in old]
        gone = [name for name in old if name not in new]
        if added:
            path = f'{slug_of(title)}-new.png'
            sheet([new[name] for name in added], pictures / path)
            sheets.append((title, f'All {len(added)} pictures of {title}' if not old else f'{of(len(added), "new picture")} of {title}', path))
        if gone:
            notes.append(f'{title} has no such pictures any more: {", ".join(gone)}.')
        a, b = before.numbers() if before else {}, after.numbers()
        if before and is_slower(a['ms'], b['ms']):
            (slower if b['ms'] > a['ms'] else faster).append(title)
        rows.append([
            title, f'{differ} of {len(new)} changed' if differ else 'new' if not before else f'all {len(new)} the same' if not added else f'{len(added)} new',
            change(a.get('ms'), b['ms'], lambda x: f'{x:.3f} ms', is_slower), change(a.get('slow_ms'), b['slow_ms'], lambda x: f'{x:.3f} ms', is_slower),
            change(a.get('calls'), b['calls'], str), change(a.get('allocs'), b['allocs'], lambda x: f'{x:.0f}'), change(a.get('bytes'), b['bytes'], lambda x: f'{x / 1024:,.0f} KB'),
        ])

    news = []
    if broken:
        news.append(f'{listed(broken)} can no longer be played to the end.')
    if changed:
        news.append(f'{len(changed)} of {of(total, "picture")} changed, in {listed(list(dict.fromkeys(t for _, t, _ in sorted(changed, key=lambda c: -c[0]))))}.')
    elif any(before for _, before, _, _ in games) and not broken:
        news.append('Every picture is the same as before.')
    if fresh := [t for t, before, _, _ in games if not before]:
        news.append(f'{listed(fresh)} {"is" if len(fresh) == 1 else "are"} new here.')
    if slower:
        news.append(f'{listed(slower)} became slower.')
    if faster:
        news.append(f'{listed(faster)} became faster.')

    text = ['### The games with this change', ' '.join(news), '@PLAY@']
    text.append('\n'.join(['| | Pictures | A frame takes | Slowest frames | Draw calls | Memory requests | Download |', '|---|---|---|---|---|---|---|'] + ['| ' + ' | '.join(row) + ' |' for row in rows]))
    text += notes

    changed.sort(key=lambda c: -c[0])
    def shown(some):
        lines = ['| Before | After | Where it changed |', '|---|---|---|']
        for part, title, name in some:
            slug = slug_of(title, name)
            lines.append(f'| **{title}**, {name} | | {"less than 0.1" if part < 0.001 else f"{part * 100:.1f}"}% of the picture |')
            lines.append('| ' + ' | '.join(f'![{title}, {name}, {which}](pictures/{slug}-{which}.png)' for which in ('before', 'after', 'where')) + ' |')
        return '\n'.join(lines)
    if changed:
        text.append(shown(changed[:IN_SIGHT]))
    if more := changed[IN_SIGHT:MOST_SHOWN]:
        text.append(f'<details><summary>{of(len(more), "more picture")} that changed</summary>\n\n{shown(more)}\n\n</details>')
    if len(changed) > MOST_SHOWN:
        text.append(f'And {of(len(changed) - MOST_SHOWN, "picture")} that changed less than these.')
        for _, title, name in changed[MOST_SHOWN:]:
            for which in ('before', 'after', 'where'):
                (pictures / f'{slug_of(title, name)}-{which}.png').unlink()
    for title, summary, path in sheets:
        text.append(f'<details><summary>{summary}</summary>\n\n![{title}](pictures/{path})\n\n</details>')
    text.append('<sub>"A frame takes" is the time in the game\'s own code, not in the graphics card, on the machine of these checks. "Slowest frames" is what 99 of 100 stay under. '
                'Draw calls are the most in any frame, and memory requests are for a usual one. None of this stops a merge, but a game that cannot be played to the end does.</sub>')
    return '\n\n'.join(part for part in text if part) + '\n'


# The page is one file, since that is what GitHub shows without unpacking it. A game asks for its files with fetch, and gets them from the page.
PLAY_PAGE = r'''<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Games to try</title>
<link rel="icon" href="data:,">
<style>
  :root { color-scheme: dark; font: 17px/1.5 system-ui, sans-serif; background: #14171f; color: #e9e6dc }
  body { max-width: 40rem; margin: 0 auto; padding: 2rem 1.25rem }
  a { display: flex; gap: 1rem; align-items: center; margin: .9rem 0; padding: 1rem; border-radius: 1rem; background: #20242f; color: inherit; text-decoration: none; font-size: 1.25rem; font-weight: 600 }
  a:hover, a:focus-visible { background: #2b3040 }
  img { width: 4rem; height: 4rem; border-radius: .8rem }
</style>
<h1>Games to try</h1>
<p>As they are with this change. The browser's Back button leads here again. After ten minutes it may lead to an error: then open the link on the pull request once more.</p>
<script type="application/json" id="games">@GAMES@</script>
<script>
  const games = JSON.parse(document.getElementById('games').textContent)
  const bytesOf = (text) => Uint8Array.from(atob(text), (c) => c.charCodeAt(0))
  const urlOf = (file) => `data:${file.type};base64,${file.data}`
  const wanted = () => games[decodeURIComponent(location.hash.slice(1))]
  function start(game) {
    const ask = window.fetch.bind(window)
    window.fetch = async (url, ...rest) => {
      const name = String(url).replace(/^\.\//, '')
      const file = Object.hasOwn(game.files, name) ? game.files[name] : null
      if (file) return new Response(bytesOf(file.data), { headers: { 'Content-Type': file.type } })
      return /^[a-z]+:/i.test(name) ? ask(url, ...rest) : new Response('', { status: 404 })
    }
    const host = URL.createObjectURL(new Blob([bytesOf(game.files['host.js'].data)], { type: 'text/javascript' }))
    let page = new TextDecoder().decode(bytesOf(game.files['index.html'].data)).replaceAll('./host.js', host)
    if (game.files['icon.png']) page = page.replaceAll('href="icon.png"', `href="${urlOf(game.files['icon.png'])}"`)
    // `open` takes all listeners away.
    document.open()
    document.write(page)
    document.close()
    addEventListener('hashchange', () => location.reload())
  }
  for (const [name, { title, files }] of Object.entries(games)) {
    const link = document.body.appendChild(document.createElement('a'))
    link.href = `#${name}`
    if (files['icon.png']) link.appendChild(new Image()).src = urlOf(files['icon.png'])
    link.append(title)
  }
  // A game begins without loading the page again, since GitHub's address of it is good for ten minutes only.
  addEventListener('hashchange', () => wanted() && start(wanted()))
  // While this page is still being read, `write` would only add to it.
  addEventListener('load', () => wanted() && start(wanted()))
</script>
'''


def play_page(versions, path):
    games = {}
    for title, v in versions:
        games[v.name] = {'title': title, 'files': {
            name: {'type': 'application/wasm' if name.endswith('.wasm') else mimetypes.guess_type(name)[0] or 'application/octet-stream', 'data': base64.b64encode(data).decode()}
            for name, data in all_files(v.web).items()}}
    path.write_text(PLAY_PAGE.replace('@GAMES@', json.dumps(games).replace('<', '\\u003c')), encoding='utf-8')


def games_in(root):
    return sorted(p.parent.parent.name for p in (root / 'examples').glob('*/src/tour.blood'))


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == 'play':
        root = Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as temp:
            versions = [Version(root, name, Path(temp), 'after') for name in games_in(root)]
            with concurrent.futures.ThreadPoolExecutor(4) as pool:
                list(pool.map(Version.build_web, versions))
            if broken := [v.why for v in versions if v.why]:
                sys.exit('\n'.join(broken))
            play_page([(title_of(v.folder), v) for v in versions], Path(args[1]))
        return
    if len(args) < 3:
        sys.exit(__doc__)
    before_root, after_root, out = (Path(a).resolve() for a in args[:3])
    shutil.rmtree(out / 'pictures', ignore_errors=True)
    (out / 'pictures').mkdir(parents=True)
    names = args[3:] or games_in(after_root)
    with tempfile.TemporaryDirectory() as temp:
        pairs = [(Version(before_root, name, Path(temp), 'before'), Version(after_root, name, Path(temp), 'after')) for name in names]
        versions = [v for pair in pairs for v in pair if v.exists]
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda job: job(), [v.build_tour for v in versions] + [v.build_web for v in versions]))
            list(pool.map(Version.play, [v for v in versions if not v.why]))
        games = []
        for before, after in pairs:
            before = before if before.exists else None
            both = [v for v in (before, after) if v and not v.why]
            same = len(both) == 2 and after.is_same_build(before)
            # One at a time, and nothing else beside it. Who goes first changes, for what the machine has warmed up.
            for turn in range(1 if same else ROUNDS):
                for v in ([after] if same else both if turn % 2 else both[::-1]):
                    v.measure()
            if same:
                before.frames = after.frames
            games.append((title_of(after.folder), before, after, same))
        (out / 'report.md').write_text(report(games, out), encoding='utf-8')
        play_page([(title, after) for title, _, after, _ in games if not after.why], out / 'play.html')
    print((out / 'report.md').read_text(encoding='utf-8'))
    if any(after.why for _, _, after, _ in games):
        sys.exit('a game is broken: see above')


if __name__ == '__main__':
    main()
