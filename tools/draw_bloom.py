#!/usr/bin/env python3
"""Draws the three places of examples/bloom, its pots, its icons and its petals. What their frames are is in the .sprite files beside them.

The gardener is a copy of that of examples/windfall.

usage: python3 -I tools/draw_bloom.py examples/bloom/assets
"""
import random
import struct
import sys
import zlib
from pathlib import Path

CLEAR = (0, 0, 0, 0)


def rgb(text, alpha=255):
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4)) + (alpha,)


def mixed(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def frame(w=16, h=16, fill=CLEAR):
    return [[fill] * w for _ in range(h)]


def rows(text, colors):
    """A picture from letters."""
    return [[colors[c] for c in row] for row in text.strip('\n').split('\n')]


def write_png(path, frames, columns):
    w, h = len(frames[0][0]), len(frames[0])
    lines = []
    for first in range(0, len(frames), columns):
        row = frames[first:first + columns]
        row += [frame(w, h)] * (columns - len(row))
        for y in range(h):
            lines.append(b'\0' + b''.join(bytes(c) for f in row for c in f[y]))
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w * columns, len(lines), 8, 6, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(b''.join(lines), 9)) + chunk(b'IEND', b''))


# What is different from place to place: two colours of the floor and its joints, the light on it, and the top, edge, face and joints of a wall.
PLACES = {
    'shed': dict(floor='c98a5a', other='c08050', joint='a86a42', glow='ffd66e', top='7c4a34', rim='c98a58', face='9c5a3c', line='6b3526', dark='40221e', wall='brick', ground='4c9a3c', blade='3e8434'),
    'glasshouse': dict(floor='cfd8c4', other='c2cdb8', joint='a3b3a0', glow='ffec9a', top='3f7f78', rim='f2fbf0', face='8fd0cc', line='e4f4ec', dark='24504e', wall='glass', ground='5aa64a', blade='4b9240'),
    'night_garden': dict(floor='56608c', other='4f5883', joint='414a74', glow='c4e4ff', top='2b3f4e', rim='5f8f78', face='2f5a50', line='3f7260', dark='161d33', wall='hedge', ground='26405a', blade='1e344c'),
}


def floor(p, seed):
    r = random.Random(seed)
    f = frame(fill=rgb(p['floor']))
    joint, other, light = rgb(p['joint']), rgb(p['other']), mixed(rgb(p['floor']), (255, 255, 255, 255), 0.14)
    for y in range(16):
        for x in range(16):
            # Four slabs to a tile, every other one a little darker.
            if (x // 8 + y // 8) % 2:
                f[y][x] = other
            if x % 8 == 7 or y % 8 == 7:
                f[y][x] = joint
            elif (x % 8 == 0 or y % 8 == 0) and p['wall'] != 'hedge':
                f[y][x] = light
    for _ in range(seed % 4 * 2):
        x, y = r.choice([0, 8]) + r.randint(1, 5), r.choice([0, 8]) + r.randint(1, 5)
        f[y][x] = mixed(f[y][x], joint, 0.6)
    return f


def edged(draw):
    """A tile with no edge, and then those with an edge all around, left and right, above and below, and only in the corners."""
    return [draw(None), draw('all'), draw('sides'), draw('ends'), draw('corners')]


def sun(p):
    glow = rgb(p['glow'])

    def draw(kind):
        f = floor(p, 1)
        for y in range(16):
            for x in range(16):
                a, b = min(x, 15 - x), min(y, 15 - y)
                away = {None: 9, 'all': min(a, b), 'sides': a, 'ends': b, 'corners': max(a, b)}[kind]
                # A pool of light with a soft, stepped edge.
                if kind == 'all' and a + b < 3:
                    away = 0
                t = 0.18 if away == 0 else 0.5 if away == 1 else 0.68
                # The leaves above let it through in spots.
                if away > 1 and (x * 5 + y * 3) % 11 == 0:
                    t = 0.9
                f[y][x] = mixed(f[y][x], glow, t)
        return f
    return edged(draw)


def wall(p):
    top, rim, face, line, dark = (rgb(p[k]) for k in ('top', 'rim', 'face', 'line', 'dark'))
    lighter = mixed(top, rim, 0.22)

    def draw(kind):
        f = frame(fill=top)
        r = random.Random(7)
        for y in range(16):
            for x in range(16):
                if p['wall'] == 'hedge':
                    if r.random() < 0.3:
                        f[y][x] = lighter if r.random() < 0.6 else mixed(top, dark, 0.4)
                elif p['wall'] == 'glass':
                    if (x + y) % 16 in (3, 4):
                        f[y][x] = lighter
                elif (x + 3 * (y // 4)) % 8 == 0 and y % 4 != 3 or y % 4 == 3:
                    f[y][x] = mixed(top, dark, 0.25)
        below, above = kind in ('all', 'ends'), kind in ('all', 'ends')
        sides = kind in ('all', 'sides')
        if below:
            for y in range(8, 16):
                for x in range(16):
                    if p['wall'] == 'brick':
                        joint = y in (11, 15) or (x + (4 if y > 11 else 0)) % 8 == 7
                        f[y][x] = line if joint else mixed(face, rim, 0.25) if y in (9, 12) else face
                    elif p['wall'] == 'glass':
                        f[y][x] = line if x % 8 in (0, 7) or y in (9, 14) else mixed(face, line, 0.55) if (x + y) % 8 in (1, 2) else face
                    else:
                        f[y][x] = line if (x * 7 + y * 5) % 9 < 3 else face
                f[8] = [rim] * 16
                f[15] = [dark] * 16
        if above:
            f[0] = [dark] * 16
            f[1] = [rim] * 16
        if sides:
            for y in range(16):
                f[y][0] = f[y][15] = dark
                if y < 8 or not below:
                    f[y][1] = f[y][14] = rim
        if kind == 'corners':
            # Above, the outline of a wall turns here. Below, the faces beside it end at this one.
            for x in (0, 15):
                f[0][x] = dark
                for y in range(8, 16):
                    f[y][x] = dark
            for x in (1, 14):
                f[1][x] = rim
                f[0][x] = dark
                f[1][0 if x == 1 else 15] = dark
                for y in range(8, 16):
                    f[y][x] = rim
        return f
    return edged(draw)


def grass(p, seed):
    r = random.Random(seed)
    f = frame(fill=rgb(p['ground']))
    for _ in range(5):
        x, y = r.randint(0, 13), r.randint(1, 15)
        for i, j in ((0, 0), (1, -1), (2, 0)):
            f[y + j][x + i] = rgb(p['blade'])
    return f


def ground(p):
    """What is outside, without a seam. 96 by 96."""
    r = random.Random(3)
    f = frame(96, 96, rgb(p['ground']))
    blade, light = rgb(p['blade']), mixed(rgb(p['ground']), rgb(p['glow']), 0.25)
    for _ in range(170):
        x, y = r.randrange(96), r.randrange(96)
        for i, j in ((0, 0), (1, -1), (2, 0)):
            f[(y + j) % 96][(x + i) % 96] = blade if r.random() < 0.8 else light
    for x, y in ((9, 14), (61, 7), (37, 41), (84, 50), (16, 73), (66, 82)):
        for i, j in ((1, 0), (0, 1), (2, 1), (1, 2)):
            f[(y + j) % 96][(x + i) % 96] = mixed(rgb(p['glow']), (255, 255, 255, 255), 0.5)
        f[(y + 1) % 96][(x + 1) % 96] = rgb('f0a040')
    return f


POT = """
................
................
................
................
................
................
................
................
................
................
................
................
................
..kkkkkkkkkkkk..
.kPpppppppppptk.
.kPpppppppppptk.
..kkkkkkkkkkkk..
..kPpppppppttk..
..kPpppppppttk..
...kPpppppttk...
...kPpppppttk...
....kPppptttk...
....kkkkkkkkk...
................
"""
STEM = """
................
................
................
................
................
................
................
................
................
.......g........
..Gg...g..gG....
..GGg..g.gGG....
...GGg.ggGG.....
"""
BUD = """
................
................
................
................
................
................
......kk........
.....kabk.......
.....kabk.......
.....kgGk.......
.......g........
..Gg...g..gG....
...GGggg.gG.....
"""
WILTED = """
................
................
................
................
................
................
................
.....kkk........
....kw.wk.......
...kk...w.......
...kWk..w..wW...
..kWWk..w.wWW...
...kk.WWwWW.....
"""
FLOWERS = [
    # A tulip, a daisy, a sunflower, bluebells and a rose.
    """
................
................
....kk.kk.kk....
....kakabkak....
....kaaabbak....
....kaaabbbk....
....kaaabbbk....
.....kaabbk.....
......kkkk......
.......g........
.Gg....g...gG...
.GGg...g..gGG...
..GGGg.ggGGG....
""", """
.......kk.......
....kk.kak.kk...
...kaakkakkaak..
....kaakaakaak..
.....kkccckkk...
...kaaaccCaaaak.
....kkkcCCkkk...
.....kaakaak....
....kaakkakaak..
....kkk.kak.kk..
.Gg.....kk.gG...
.GGg...g..gGG...
..GGGg.ggGGG....
""", """
.....kk.kk.k....
....kaakaakak...
...kakbbbbbkak..
..kaabccccCbaak.
...kabccCcCbak..
..kaabcCcCCbaak.
...kabccCCCbak..
..kaakbbbbbkaak.
...kk.kaakakkk..
.......gkk......
.Gg....g...gG...
.GGg...g..gGG...
..GGGg.ggGGG....
""", """
......kkk.......
.....kaabk......
....kkaabk.kk...
...kabkkkkkabk..
...kabkaabkabk..
..kaabkaabkaabk.
..kCCkkaabkkCCk.
...kk.kCCk..kk..
....g..kk..g....
.....g.g..g.....
.Gg...gg.g.gG...
.GGg...g..gGG...
..GGGg.ggGGG....
""", """
................
.....kkkkkk.....
....kaaaabbk....
...kaabbbaabk...
...kabaaababk...
...kabakbabbk...
...kaabbbabbk...
....kaaaabbk....
.....kkkkkk.....
.......g........
.Gg....g...gG...
.GGg...g..gGG...
..GGGg.ggGGG....
"""]
HUES = [('e8433f', 'b02a3c', 'ffd34d', 'c98a2a'), ('ffffff', 'd4dcec', 'ffc832', 'd98e1e'), ('ffc62e', 'd98a1e', '8a4f2c', '5a3020'),
        ('7c8cf0', '4f58c0', 'ffe08a', 'e0b050'), ('ff9ac0', 'd85c92', 'ffe0ea', 'd85c92')]
# The same at night: they shine.
NIGHT = [('d8a8ff', '9a68e0', 'ffe6a0', 'd0a860'), ('f4fbff', 'a8c8f0', 'ffe890', 'd8b060'), ('ffe890', 'd8a850', '9a6ad0', '6a44a8'),
         ('8ef0e8', '48b0c0', 'f4fbff', 'a8d8f0'), ('ffb8e8', 'c070c8', 'fff0ff', 'c070c8')]
POTS = [('d97a46', 'ee9c66', 'a85230'), ('5b8fc4', '86b6e0', '3c659a'), ('e0c48a', 'f4e0b0', 'b0905a'), ('c45a6a', 'e08894', '8e3a4e'), ('6fae8a', '98d0ae', '478062')]


def pots():
    """Five frames for each kind of flower, by day and then by night: a bud, half open, in bloom, swaying, and wilted."""
    all_of_them = []
    for night, hues in ((False, HUES), (True, NIGHT)):
        for i, (a, b, c, d) in enumerate(hues):
            p, light, shade = POTS[i]
            colors = {'.': CLEAR, 'k': rgb('2a1a2c'), 'p': rgb(p), 'P': rgb(light), 't': rgb(shade), 'g': rgb('3f8f3c'), 'G': rgb('6cc04e'),
                      'a': rgb(a), 'b': rgb(b), 'c': rgb(c), 'C': rgb(d), 'w': rgb('8a7a4a'), 'W': rgb('a8965c')}
            if night:
                colors.update(g=rgb('3a8a7a'), G=rgb('62c0a0'), p=mixed(rgb(p), rgb('3a3a78'), 0.35), P=mixed(rgb(light), rgb('5a5aa0'), 0.35), t=mixed(rgb(shade), rgb('202050'), 0.35))

            def plant(text, aside=0, lower=0):
                f = rows(POT, colors)
                top = rows(text, colors)
                for y, row in enumerate(top):
                    shift = aside if y < 7 else 0
                    for x, color in enumerate(row):
                        if color[3] and 0 <= x + shift < 16 and y + lower < 14:
                            f[y + lower + 1][x + shift] = color
                return f
            # Half open, it is the flower without its outer leaves, lower on its stem.
            half = [row for row in FLOWERS[i].strip('\n').split('\n')]
            half = '\n'.join(''.join(ch if y > 8 or 4 <= x <= 11 and 2 <= y else '.' for x, ch in enumerate(row)) for y, row in enumerate(half))
            all_of_them += [plant(BUD), plant(half, lower=0), plant(FLOWERS[i]), plant(FLOWERS[i], aside=1), plant(WILTED)]
    return all_of_them


ICONS = {
    'bud': """
...kk....
..kabk...
..kabk...
..kggk...
...g.....
.gg.g....
..ggg.g..
...ggg...
...g.....
""", 'bloom': """
..kk.kk..
.kaakaak.
.kaaaaak.
kkkaccakk
kaaccccak
kaaaccaak
.kaaaaak.
.kabkbak.
..kk.kk..
""", 'best': """
..kk.kk..
.kcckcck.
.kcccock.
kkkcwwckk
kccwwwwck
kcocwwcok
.kcocock.
.kcokock.
..kk.kk..
""", 'shut': """
..kkkkk..
.kssssSk.
.ksk.ksk.
.ksk.ksk.
kkkkkkkkk
kcccccook
kccckccok
kccckccok
kkkkkkkkk
""", 'undo': """
...kk....
..kwk....
.kwwkkk..
kwwwwwwk.
.kwwkkwwk
..kwk.kwk
...kk.kwk
..kkkkwwk
..kwwwwk.
""", 'again': """
..kkkkk..
.kwwwwwkk
kwwkkkwwk
kwk..kwwk
kwk.kwwwk
kwk..kkk.
kwwkkkwk.
.kwwwwwk.
..kkkkk..
""", 'pause': """
.kkk.kkk.
.kwk.kwk.
.kwk.kwk.
.kwk.kwk.
.kwk.kwk.
.kwk.kwk.
.kwk.kwk.
.kwk.kwk.
.kkk.kkk.
"""}


def icons():
    colors = {'.': CLEAR, 'k': rgb('43202a'), 'a': rgb('ff8fb4'), 'b': rgb('d85c92'), 'c': rgb('ffd34d'), 'o': rgb('e8962e'), 'w': rgb('fff6e0'),
              'g': rgb('4f9a44'), 's': rgb('cfd4dc'), 'S': rgb('9aa2b2')}
    return [rows(ICONS[n], colors) for n in ('bud', 'bloom', 'best', 'shut', 'undo', 'again', 'pause')]


def petals():
    """White, for the game to colour: lying flat, and turned."""
    white = {'.': CLEAR, 'w': (255, 255, 255, 255), 's': (214, 214, 226, 255)}
    return [rows(t, white) for t in ('.ww.\nwwws\nwwss\n.ss.', '..w.\n.ws.\n.ws.\n.s..', '....\nwwww\n.sss\n....')]


def main():
    folder = Path(sys.argv[1])
    for name, p in PLACES.items():
        glow = sun(p)
        potted = pots()[0 if name != 'night_garden' else 25]
        people = []
        # Only the editor shows these two: the game takes them off the map.
        for under in (floor(p, 0), glow[0]):
            f = [row[:] for row in under]
            for y in range(16):
                for x in range(16):
                    if potted[y + 7][x][3]:
                        f[y][x] = potted[y + 7][x]
            people.append(f)
        for under in (floor(p, 0), glow[0]):
            f = [row[:] for row in under]
            for y in range(3, 14):
                for x in range(4, 12):
                    f[y][x] = rgb('ffce4a') if y < 6 else rgb('f4c49a') if y < 9 else rgb('3a62c8')
            people.append(f)
        write_png(folder / f'{name}.png', [floor(p, 0), floor(p, 1), floor(p, 2), floor(p, 3)] + glow + wall(p) + people + [grass(p, 5), grass(p, 6)], 9)
        write_png(folder / f'{name}_outside.png', [ground(p)], 1)
    write_png(folder / 'pots.png', pots(), 5)
    write_png(folder / 'icons.png', icons(), 7)
    write_png(folder / 'petal.png', petals(), 3)


main()
