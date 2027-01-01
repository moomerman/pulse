#!/usr/bin/env python3
"""Draws all pictures of examples/mossback, the .sprite files that go with them, and the scene with the back of the creature. The icon goes beside the folder.

With --keep-scene back.scene stays as it is, for who has changed it in the editor.

usage: python3 -I tools/draw_mossback.py examples/mossback/assets [--keep-scene]
"""
import json
import math
import random
import struct
import sys
import zlib
from pathlib import Path

DARK = (38, 28, 38)
# The pictures of each sprite so far, for the icon.
FRAMES = {}


def rgb(text):
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))


def ramp(*colors):
    return [rgb(c) for c in colors]


# From dark to light.
HIDE = ramp('3c4650', '4f5c62', '667672', '839384', 'a3b097')
LEAF = ramp('1f4a3a', '2c6445', '3f8350', '64a558', '94c566')
STONE = ramp('4a4c5e', '64677a', '848898', 'a7abb5', 'cdd0d2')
BARK = ramp('432c2a', '5f3f32', '82573c', 'a8764a', 'cc9c62')
WOOD = ramp('5a3a30', '7d5238', 'a06f45', 'c49358', 'e2ba7c')
CLOTH = ramp('7a6a58', 'a08c70', 'c6b08c', 'e4d3ac', 'f7eccb')
FLUFF = ramp('a3937f', 'c4b49b', 'dfd2b8', 'f2e9d4', 'fffaea')


class Picture:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.p = [(0, 0, 0, 0)] * (w * h)

    def get(self, x, y):
        return self.p[y * self.w + x] if 0 <= x < self.w and 0 <= y < self.h else (0, 0, 0, 0)

    def set(self, x, y, c):
        x, y = int(x), int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            self.p[y * self.w + x] = c if len(c) == 4 else (*c, 255)

    def rect(self, x, y, w, h, c):
        for j in range(h):
            for i in range(w):
                self.set(x + i, y + j, c)

    def line(self, x0, y0, x1, y1, c, wide=1):
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(int(n) + 1):
            x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
            self.rect(round(x), round(y), wide, wide, c)

    def poly(self, points, c):
        for y in range(self.h):
            xs = []
            for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
                if (y0 <= y + .5) != (y1 <= y + .5):
                    xs.append(x0 + (y + .5 - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for a, b in zip(xs[::2], xs[1::2]):
                for x in range(round(a), round(b)):
                    self.set(x, y, c)

    def paste(self, other, x, y):
        for j in range(other.h):
            for i in range(other.w):
                c = other.get(i, j)
                if c[3]:
                    self.set(x + i, y + j, c)

    def blobs(self, shapes, tones, rough=0.0, seed=1, light=(-.45, -.7, .55), grain=.12):
        """Round things, each x, y, and how far it goes across and down, lit from the top left."""
        rng = random.Random(seed)
        wob = [(rng.uniform(0, 6.28), rng.randint(3, 9)) for _ in range(3)]

        def high(x, y):
            best = 0
            for cx, cy, rx, ry in shapes:
                dx, dy = (x + .5 - cx) / rx, (y + .5 - cy) / ry
                d = math.hypot(dx, dy)
                if rough:
                    a = math.atan2(dy, dx)
                    d /= 1 + rough * sum(math.sin(a * k + f) for f, k in wob) / 3
                if d < 1:
                    best = max(best, math.sqrt(1 - d * d) * min(rx, ry) + (cy * .02))
            return best
        for y in range(self.h):
            for x in range(self.w):
                z = high(x, y)
                if z <= 0:
                    continue
                nx, ny = high(x - 1, y) - high(x + 1, y), high(x, y - 1) - high(x, y + 1)
                n = math.sqrt(nx * nx + ny * ny + 4)
                lit = (nx * light[0] + ny * light[1] + 2 * light[2]) / n
                t = (lit * .5 + .42 + rng.uniform(-grain, grain)) * len(tones)
                self.set(x, y, tones[max(0, min(len(tones) - 1, int(t)))])

    def outlined(self, c=DARK):
        out = Picture(self.w, self.h)
        out.p = list(self.p)
        for y in range(self.h):
            for x in range(self.w):
                if self.get(x, y)[3] == 0 and any(self.get(x + i, y + j)[3] > 200 for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    out.set(x, y, c)
        return out

    def save(self, path):
        rows = b''.join(b'\0' + bytes(v for c in self.p[y * self.w:(y + 1) * self.w] for v in c) for y in range(self.h))

        def chunk(kind, data):
            return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
        path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', self.w, self.h, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b''))


def sheet(out, name, frames, animations, hold=None, columns=None):
    """The frames side by side, and a .sprite file for them."""
    columns = columns or len(frames)
    w, h = frames[0].w, frames[0].h
    all = Picture(w * columns, h * ((len(frames) + columns - 1) // columns))
    for i, f in enumerate(frames):
        all.paste(f, i % columns * w, i // columns * h)
    all.save(out / f'{name}.png')
    FRAMES[name] = frames
    lines = [f'    "image": "{name}.png",', f'    "width": {w},', f'    "height": {h},']
    if hold:
        lines.append(f'    "hold": {{ "x": {hold[0]}, "y": {hold[1]} }},')
    lines.append('    "animations": [\n' + ',\n'.join('        ' + text(a) for a in animations) + '\n    ]')
    (out / f'{name}.sprite').write_text('{\n' + '\n'.join(lines) + '\n}\n')


def text(o):
    if isinstance(o, dict):
        return '{ ' + ', '.join(f'{json.dumps(k)}: {text(v)}' for k, v in o.items()) + ' }'
    return json.dumps(o)


def play(name, *frames, **more):
    return {'name': name, 'frames': list(frames), **more}


# The back: places of 16 pixels.

ACROSS, DOWN = 40, 24
CX, CY, RX, RY = 20, 12, 17.6, 9.9


def far(x, y, grow=0.0):
    """Below 1 within the back, whose corners are fuller than those of an ellipse."""
    return (abs((x - CX) / (RX + grow)) ** 2.5 + abs((y - CY) / (RY + grow)) ** 2.5) ** (1 / 2.5)


def draw_body(out):
    # 40 pixels beyond the map on all sides.
    m = 40
    p = Picture(ACROSS * 16 + 2 * m, DOWN * 16 + 2 * m)
    rng = random.Random(3)
    plates = 54
    for y in range(p.h):
        for x in range(p.w):
            gx, gy = (x - m + .5) / 16, (y - m + .5) / 16
            a = math.atan2((gy - CY) / RY, (gx - CX) / RX)
            # Plates all around the edge, like those of a tortoise.
            part = (a / (2 * math.pi) * plates) % 1
            bump = .32 * math.sin(part * math.pi) ** .5
            edge = far(gx, gy, 1.55 + bump)
            if edge > 1:
                continue
            inner = far(gx, gy, .45)
            lit = -(math.cos(a) * .35 + math.sin(a) * .75)
            if inner > 1:
                t = 2.1 + lit * 1.5 + (.9 if .2 < part < .45 else 0) - (1.6 if part < .07 or part > .93 else 0) + rng.uniform(-.35, .35)
                # It curves down at its edge.
                t -= max(0, (edge - .965) * 45)
                c = HIDE[max(0, min(4, int(t)))]
            else:
                c = ramp('3b4a34', '46583a')[(x // 2 + y // 2) % 2 and rng.random() < .8]
            p.set(x, y, c)
    sheet(out, 'body', [p.outlined()], [play('still')], hold=(m, m))

    # A leg, pointing down and out. It turns about its upper end.
    leg = Picture(64, 72)
    leg.blobs([(32, 22, 21, 22), (32, 42, 19, 22), (34, 54, 22, 15)], HIDE, rough=.03, seed=5)
    for i in range(4):
        leg.blobs([(18 + i * 10, 65 - abs(i - 1.5) * 1.5, 4.5, 5)], ramp('8d8468', 'b5a984', 'd9cda4', 'f0e7c4'), seed=i)
    sheet(out, 'leg', [leg.outlined()], [play('still')], hold=(32, 18))

    tail = Picture(80, 40)
    tail.blobs([(72 - i * 6, 19 + i * .5, 16 - i * 1.25, 14 - i * 1.1) for i in range(11)], HIDE, seed=8)
    sheet(out, 'tail', [tail.outlined()], [play('still')], hold=(76, 20))

    heads = []
    for mood in ('open', 'shut', 'glad', 'sad'):
        h = Picture(132, 104)
        h.blobs([(8, 56, 30, 27), (28, 54, 30, 28), (62, 50, 40, 36), (92, 60, 34, 25)], HIDE, rough=.02, seed=11)
        # Moss on its head, and a tuft.
        h.blobs([(44, 21, 20, 9), (62, 17, 18, 9), (30, 29, 12, 7)], LEAF, rough=.12, seed=12)
        h.line(60, 9, 57, 1, LEAF[3], 2)
        h.line(63, 9, 66, 2, LEAF[4], 2)
        # A nostril, and the mouth.
        h.rect(116, 53, 3, 2, DARK)
        mouth = {'glad': [(124, 66), (112, 72), (96, 73), (84, 68), (80, 63)], 'sad': [(124, 72), (110, 70), (96, 71), (84, 76)]}.get(mood, [(124, 68), (110, 71), (94, 71), (84, 69)])
        for a, b in zip(mouth, mouth[1:]):
            h.line(*a, *b, HIDE[0], 2)
        # The eye.
        x, y = 78, 40
        if mood in ('open', 'sad'):
            h.blobs([(x + 5, y + 4, 9, 9)], [HIDE[1], HIDE[2]], seed=2)
            h.blobs([(x + 5, y + 4, 7.5, 7.5)], ramp('e9d68c', 'f6ecb8', 'fffbe0'), seed=2)
            h.rect(x + 5, y + 1, 5, 8, DARK)
            h.rect(x + 6, y + 2, 2, 2, (255, 255, 255))
            if mood == 'sad':
                for i in range(18):
                    h.rect(x - 4 + i, y - 6, 1, 4 + i // 3, HIDE[2])
                h.line(x - 4, y - 2, x + 14, y + 4, DARK, 2)
        elif mood == 'shut':
            h.blobs([(x + 5, y + 4, 9, 9)], [HIDE[2], HIDE[3]], seed=2)
            h.line(x - 3, y + 7, x + 5, y + 9, DARK, 2)
            h.line(x + 5, y + 9, x + 13, y + 6, DARK, 2)
        else:
            h.line(x - 3, y + 7, x + 5, y, DARK, 2)
            h.line(x + 5, y, x + 13, y + 6, DARK, 2)
            h.blobs([(x - 4, y + 19, 6, 3.5)], ramp('c08a80', 'd59c8c'), seed=2)
        heads.append(h.outlined())
    sheet(out, 'head', heads, [play('open', 0), play('shut', 1), play('glad', 2), play('sad', 3)], hold=(10, 54))


def draw_ground(out):
    """Moss with four round edges for each, a path of bare shell, and a pool."""
    rng = random.Random(21)
    moss = ramp('4e7a3e', '5b8a44', '6b9a4c', '7dab55')

    def grass(seed):
        r = random.Random(seed)
        t = Picture(16, 16)
        for y in range(16):
            for x in range(16):
                t.set(x, y, moss[1])
        for _ in range(26):
            x, y = r.randrange(16), r.randrange(16)
            t.set(x, y, moss[r.choice((0, 2, 2))])
        for _ in range(3):
            x, y = r.randrange(1, 15), r.randrange(2, 15)
            t.set(x, y, moss[3]), t.set(x, y - 1, moss[2])
        return t
    frames = [grass(i) for i in range(4)]
    for i, c in enumerate(((244, 236, 200), (240, 150, 160))):
        for _ in range(2):
            x, y = rng.randrange(2, 14), rng.randrange(2, 14)
            frames[2 + i].set(x, y, c)
    pool = []
    for k in range(2):
        t = Picture(16, 16)
        for y in range(16):
            for x in range(16):
                t.set(x, y, rgb('4b93b8') if (x * 3 + y * 7 + k * 5) % 19 else rgb('8cc8dc'))
        pool.append(t)
    shell = []
    for k in range(2):
        t = Picture(16, 16)
        for y in range(16):
            for x in range(16):
                t.set(x, y, rgb('8a927a') if rng.random() < .8 else rgb('7b846f'))
        for _ in range(3):
            x, y = rng.randrange(13), rng.randrange(13)
            t.rect(x, y, 3, 2, rgb('a2a98e'))
            t.rect(x, y + 2, 3, 1, rgb('646c5c'))
        shell.append(t)

    def edged(tile, rim):
        """All around, left and right, top and bottom, and the corners."""
        made = []
        for kind in range(4):
            e = Picture(16, 16)
            for y in range(16):
                for x in range(16):
                    dx, dy = min(x, 15 - x), min(y, 15 - y)
                    wob = [0, 1, 1, 0, 1, 0, 0, 1][(y if kind == 1 else x) % 8]
                    if kind == 0:
                        d = 7 - math.hypot(7.5 - dx, 7.5 - dy) if dx < 7 and dy < 7 else min(dx, dy)
                    elif kind == 1:
                        d = dx - wob
                    elif kind == 2:
                        d = dy - wob
                    else:
                        d = math.hypot(dx, dy) - 3.5
                    if d < 0:
                        continue
                    e.set(x, y, rim if d < 1.4 else tile.get(x, y))
            made.append(e)
        return made
    all = frames + pool + shell
    edges = {}
    for name, tiles, rim in (('moss', frames, rgb('3d6436')), ('pool', pool, rgb('3c5c48')), ('shell', shell, rgb('5f7a44'))):
        edges[name] = []
        for t in tiles:
            edges[name] += range(len(all), len(all) + 4)
            all += edged(t, rim)
    sheet(out, 'ground', all, [
        play('moss', 0, 1, 0, 1, 2, 0, 1, 3, mix=True, edges=sum((edges['moss'][4 * i:4 * i + 4] for i in (0, 1, 0, 1, 2, 0, 1, 3)), [])),
        play('pool', 4, 5, fps=1.5, solid=True, edges=edges['pool']),
        play('shell', 6, 7, mix=True, edges=edges['shell']),
    ], columns=8)


def draw_growths(out):
    trees = []
    for seed in (1,):
        t = Picture(28, 36)
        t.rect(12, 24, 4, 10, BARK[2]), t.rect(12, 24, 1, 10, BARK[3]), t.rect(15, 24, 1, 10, BARK[1])
        t.rect(10, 32, 8, 2, BARK[1])
        t.blobs([(14, 20, 11, 8), (9, 15, 7, 7), (19, 14, 7, 7), (14, 9, 8, 7)], LEAF, rough=.08, seed=seed)
        trees.append(t.outlined())
    stump = Picture(28, 36)
    stump.rect(10, 29, 8, 5, BARK[2]), stump.rect(10, 29, 1, 5, BARK[3]), stump.rect(9, 32, 10, 2, BARK[1]), stump.rect(10, 27, 8, 3, BARK[4]), stump.rect(12, 28, 4, 1, BARK[2])
    sprout = Picture(28, 36)
    sprout.paste(stump, 0, 0)
    sprout.blobs([(14, 23, 6, 5), (11, 20, 4, 4), (17, 19, 4, 4)], LEAF, seed=3)
    sheet(out, 'tree', [trees[0], stump.outlined(), sprout.outlined()], [play('ripe', 0), play('bare', 1), play('half', 2)], hold=(14, 30))

    r = Picture(24, 24)
    r.blobs([(12, 15, 10, 7), (9, 11, 6, 6), (16, 13, 6, 6)], STONE, rough=.1, seed=4, grain=.06)
    r.line(10, 9, 12, 13, STONE[1]), r.line(12, 13, 11, 17, STONE[1])
    sheet(out, 'rock', [r.outlined()], [play('ripe', 0)], hold=(12, 17))

    bushes = []
    for k in range(3):
        b = Picture(20, 18)
        b.blobs([(10, 11, 8, 6), (6, 9, 5, 5), (14, 9, 5, 5)], ramp('2a5a3c', '3a7446', '57934f', '7db25c'), seed=5)
        if k != 1:
            for x, y in ((5, 8), (10, 6), (14, 9), (8, 12), (13, 13), (4, 12)):
                b.rect(x, y, 2, 2, rgb('d8434e') if k == 0 else rgb('b9c46a'))
                if k == 0:
                    b.set(x, y, rgb('ff9a90'))
        bushes.append(b.outlined())
    sheet(out, 'bush', bushes, [play('ripe', 0), play('bare', 1), play('half', 2)], hold=(10, 13))

    shut = []
    for k in range(2):
        b = Picture(18, 18)
        b.blobs([(9, 11, 7.5, 6)], ramp('5c4a66', '7e6886', 'a58ca8', 'ccb4c8'), rough=.05, seed=6)
        b.blobs([(9, 7, 4 - k * .7, 2.6)], ramp('3a2440', '4b2d4e'), seed=7)
        for i in range(-2, 3):
            b.line(9 + i * 3, 9, 9 + i * 3.4, 15, rgb('6d5876'))
        if k:
            b.line(8, 6, 6, 2, rgb('f0a8b8')), b.line(10, 6, 12, 2, rgb('f0a8b8'))
        shut.append(b.outlined())
    sheet(out, 'barnacle', shut, [play('ripe', 0, 0, 0, 1, 1, fps=2)], hold=(9, 12))

    # On the map of growths, where only the editor shows them.
    tiles = []
    for p, x, y in ((trees[0], 6, 8), (r.outlined(), 4, 5), (bushes[0], 2, 1), (shut[0], 1, 1)):
        t = Picture(16, 16)
        for j in range(16):
            for i in range(16):
                t.set(i, j, p.get(i + x, j + y))
        tiles.append(t)
    camp = Picture(16, 16)
    camp.line(3, 3, 12, 12, rgb('e8433c'), 2), camp.line(12, 3, 3, 12, rgb('e8433c'), 2)
    sheet(out, 'growths', tiles + [camp.outlined()], [play('tree', 0), play('rock', 1), play('bush', 2), play('barnacle', 3), play('camp', 4)])


PEOPLE = {
    'down': """
.....kkkkkk.....
....kCCCCCCk....
...kCCCCCCCCk...
...kCCssssCCk...
...kCsessesCk...
...kCssssssCk...
....kDssssDk....
...kkCDDDDCkk...
..kCCDCCCCDCCk..
..kCCDCCCCDCCk..
..kssDCCCCDssk..
...kkDCCCCDkk...
....kDDDDDDk....""",
    'up': """
.....kkkkkk.....
....kCCCCCCk....
...kCCCCCCCCk...
...kCCCCCCCCk...
...kCCCCCCCCk...
...kDCCCCCCDk...
....kDCCCCDk....
...kkCDDDDCkk...
..kCCDCCCCDCCk..
..kCCDCCCCDCCk..
..kssDCCCCDssk..
...kkDCCCCDkk...
....kDDDDDDk....""",
    'side': """
.....kkkkkk.....
....kCCCCCCk....
...kCCCCCCCCk...
...kCCCCsssCk...
...kCCCsssesk...
...kDCCssssk....
....kDDsssk.....
....kCCDDCk.....
....kCCCCCCk....
....kCCDDCCk....
....kCCssCCk....
....kDCCCCDk....
....kDDDDDDk....""",
}
LEGS = [["....kbbkkbbk....", "....kbbkkbbk....", ".....kk..kk....."], ["....kbbkkbbk....", "....kbbk.kk.....", ".....kk........."], ["....kbbkkbbk....", ".....kk.kbbk....", ".........kk....."]]


def draw_people(out):
    """The clothes are white, to take anybody's colour, and apart from the rest."""
    base = {'k': DARK, 's': (240, 196, 156), 'e': (44, 30, 40), 'b': (94, 62, 50)}
    cloth = {'C': (255, 255, 255), 'D': (196, 190, 206)}
    frames = {'person': [], 'cloth': []}
    for way in ('down', 'up', 'side'):
        for legs in LEGS:
            rows = PEOPLE[way].strip('\n').split('\n') + legs
            for name, colors in (('person', base), ('cloth', cloth)):
                f = Picture(16, 16)
                for y, row in enumerate(rows):
                    for x, c in enumerate(row):
                        if c in colors:
                            f.set(x, y, colors[c])
                frames[name].append(f)
    plays = []
    for i, way in enumerate(('down', 'up', 'side')):
        plays += [play(f'stand {way}', i * 3), play(f'walk {way}', i * 3 + 1, i * 3, i * 3 + 2, i * 3, fps=8)]
    for name in frames:
        sheet(out, name, frames[name], plays, hold=(8, 15), columns=3)


def draw_items(out):
    def item(name, draw):
        p = Picture(14, 14)
        draw(p)
        sheet(out, name, [p.outlined()], [play('still')])

    def wood(p):
        for y in (3, 7):
            p.rect(2, y, 10, 3, WOOD[2]), p.rect(2, y, 10, 1, WOOD[3]), p.rect(2, y, 2, 3, WOOD[4]), p.set(3, y + 1, WOOD[1])
    item('wood', wood)
    item('stone', lambda p: p.blobs([(7, 8, 5.5, 4.5), (5, 6, 3.5, 3.5)], STONE, seed=2, grain=.03))

    def berries(p):
        for x, y in ((4, 8), (9, 9), (7, 5)):
            p.blobs([(x, y, 2.8, 2.8)], ramp('8e2238', 'c9323f', 'e85a58', 'ffa097'), seed=1, grain=0)
        p.line(7, 2, 10, 1, LEAF[3]), p.set(9, 2, LEAF[4])
    item('berries', berries)

    def stew(p):
        p.poly([(1, 6), (13, 6), (11, 12), (3, 12)], WOOD[2])
        p.rect(2, 7, 10, 1, WOOD[1])
        p.rect(2, 5, 10, 2, rgb('d98a3c')), p.set(4, 5, rgb('f4c468')), p.set(8, 5, rgb('c9323f'))
        p.set(5, 2, (240, 240, 240)), p.set(6, 1, (240, 240, 240)), p.set(8, 3, (240, 240, 240)), p.set(9, 2, (240, 240, 240))
    item('stew', stew)
    item('fluff', lambda p: p.blobs([(5, 8, 3.8, 3.6), (9, 8, 3.8, 3.6), (7, 5, 3.8, 3.4)], FLUFF, rough=.1, seed=2))

    def coat(p):
        p.poly([(4, 2), (10, 2), (13, 6), (11, 8), (10, 7), (10, 12), (4, 12), (4, 7), (3, 8), (1, 6)], FLUFF[2])
        p.rect(4, 11, 6, 1, FLUFF[4]), p.rect(5, 2, 4, 2, FLUFF[4]), p.line(7, 4, 7, 11, FLUFF[0])
    item('coat', coat)


def draw_huts(out):
    # The hold of a large one is the middle of its four places, so that code need not know how high it is.
    t = Picture(36, 40)
    t.poly([(18, 6), (3, 36), (33, 36)], CLOTH[2]), t.poly([(18, 6), (18, 36), (33, 36)], CLOTH[1])
    for i in range(3):
        t.line(18, 8, 8 + i * 5 - 2, 35, CLOTH[3] if i < 2 else CLOTH[1])
    t.poly([(18, 15), (12, 36), (24, 36)], rgb('4a3540')), t.poly([(18, 15), (12, 36), (15, 36)], CLOTH[4])
    t.line(18, 6, 15, 1, WOOD[2], 2), t.line(17, 6, 21, 1, WOOD[3], 2)
    t.rect(4, 30, 7, 3, rgb('c65b4e')), t.rect(26, 30, 5, 3, rgb('a04540'))
    sheet(out, 'tent', [t.outlined()], [play('still')], hold=(18, 23))

    fires = []
    for k in range(4):
        f = Picture(20, 26)
        for i in range(7):
            a = i / 7 * 6.28
            f.blobs([(10 + 7 * math.cos(a), 20 + 3.4 * math.sin(a), 2.4, 2)], STONE, seed=i, grain=.03)
        f.line(5, 20, 14, 17, WOOD[1], 2), f.line(14, 20, 6, 17, WOOD[2], 2)
        if k:
            lean = (0, -1, 1, 0)[k]
            for c, w, h in ((rgb('e8502c'), 5, 15), (rgb('f6983a'), 3.6, 11 + k % 2), (rgb('ffe07a'), 2, 6)):
                f.poly([(10 - w, 18), (10 - w * .7, 12), (10 + lean * 1.5, 19 - h), (10 + w * .8, 12), (10 + w, 18), (10, 21)], c)
        fires.append(f.outlined())
    sheet(out, 'fire', fires, [play('out', 0), play('lit', 1, 2, 3, fps=7)], hold=(10, 17))

    pots = []
    for k in range(2):
        p = Picture(20, 24)
        p.line(3, 20, 10, 3, WOOD[2], 2), p.line(16, 20, 10, 3, WOOD[1], 2)
        p.blobs([(10, 15, 6, 5)], ramp('2c2c3a', '43465a', '5f657a', '8a92a4'), seed=3, grain=.03)
        p.rect(5, 10, 10, 2, ramp('5f657a')[0])
        if k:
            p.rect(6, 10, 8, 1, rgb('d98a3c'))
        pots.append(p.outlined())
    sheet(out, 'pot', pots, [play('still', 0), play('busy', 1)], hold=(10, 16))

    gardens = []
    for k in range(3):
        g = Picture(34, 34)
        g.rect(1, 2, 32, 30, rgb('6b4a38'))
        for y in range(5, 32, 7):
            g.rect(3, y, 28, 3, rgb('573a30')), g.rect(3, y + 3, 28, 1, rgb('82604a'))
            for x in range(6, 31, 6):
                if k == 0:
                    g.rect(x, y - 1, 1, 3, LEAF[3]), g.set(x - 1, y - 1, LEAF[4])
                else:
                    g.blobs([(x + .5, y - .5, 3, 3)], LEAF[1:], seed=x + y)
                    if k == 2:
                        g.rect(x - 1, y - 1, 2, 2, rgb('e85a58')), g.set(x + 2, y, rgb('d8434e'))
        for x in (1, 31):
            g.rect(x, 1, 2, 31, WOOD[2])
        g.rect(1, 1, 32, 2, WOOD[3]), g.rect(1, 30, 32, 2, WOOD[1])
        gardens.append(g.outlined())
    sheet(out, 'garden', gardens, [play('bare', 0), play('half', 1), play('ripe', 2)], hold=(17, 17))

    l = Picture(22, 26)
    l.rect(3, 3, 2, 20, WOOD[2]), l.rect(17, 3, 2, 20, WOOD[1]), l.rect(2, 3, 18, 3, WOOD[3]), l.rect(3, 18, 16, 2, WOOD[2])
    for x in range(6, 17, 2):
        l.rect(x, 6, 1, 12, FLUFF[3])
    l.rect(5, 12, 12, 6, rgb('c86a56')), l.rect(5, 14, 12, 1, FLUFF[4])
    sheet(out, 'loom', [l.outlined()], [play('still')], hold=(11, 17))

    chimes = []
    for k in range(3):
        c = Picture(20, 30)
        c.rect(9, 3, 2, 24, WOOD[2]), c.rect(3, 4, 14, 2, WOOD[3]), c.rect(7, 26, 6, 2, WOOD[1])
        for i, (x, n) in enumerate(((3, 8), (6, 11), (13, 11), (16, 8))):
            d = (0, 1, -1)[(k + i) % 3]
            c.line(x, 6, x + d, 8, CLOTH[2]), c.rect(x + d, 8, 2, n - 2, rgb('7cc4c4') if i % 2 else rgb('e0b454'))
        chimes.append(c.outlined())
    sheet(out, 'chimes', chimes, [play('still', 0, 1, 0, 2, fps=3)], hold=(10, 21))

    s = Picture(36, 38)
    s.rect(4, 12, 2, 23, WOOD[1]), s.rect(30, 12, 2, 23, WOOD[1])
    for i, (x, y) in enumerate(((7, 24), (18, 24), (12, 15))):
        s.rect(x, y, 10, 10, WOOD[2 + i % 2]), s.rect(x, y, 10, 2, WOOD[4]), s.rect(x, y + 8, 10, 2, WOOD[1]), s.line(x + 1, y + 7, x + 8, y + 2, WOOD[1])
    s.blobs([(26, 20, 4, 5)], CLOTH, seed=2)
    for i in range(6):
        s.poly([(2 + i * 5.4, 13), (4 + i * 4.6, 4), (4 + (i + 1) * 4.6, 4), (2 + (i + 1) * 5.4, 13)], rgb('4f8a9c') if i % 2 else CLOTH[4])
    sheet(out, 'store', [s.outlined()], [play('still')], hold=(18, 21))

    site = Picture(16, 16)
    site.rect(1, 1, 14, 14, (*rgb('e8dcb4'), 70))
    for x, y in ((0, 0), (13, 0), (0, 13), (13, 13)):
        site.rect(x, y, 3, 3, WOOD[3])
    site.line(3, 5, 12, 5, WOOD[2]), site.line(3, 10, 12, 10, WOOD[1])
    mark = Picture(16, 16)
    mark.line(3, 7, 7, 11, rgb('ffe27a'), 2), mark.line(7, 11, 13, 3, rgb('ffe27a'), 2)
    sheet(out, 'marks', [site, mark.outlined()], [play('site', 0), play('marked', 1)])


def draw_lands(out):
    """What the creature walks over, far below: 256 by 256 pixels that go on without a seam."""
    n = 256

    def noise(seed, cell):
        r = random.Random(seed)
        k = n // cell
        v = [[r.random() for _ in range(k)] for _ in range(k)]

        def at(x, y):
            fx, fy = x / cell, y / cell
            ix, iy = int(fx), int(fy)
            a, b = fx - ix, fy - iy
            a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
            top = v[iy % k][ix % k] * (1 - a) + v[iy % k][(ix + 1) % k] * a
            low = v[(iy + 1) % k][ix % k] * (1 - a) + v[(iy + 1) % k][(ix + 1) % k] * a
            return top * (1 - b) + low * b
        return at
    lands = {
        'meadow': (ramp('5d9150', '68a058', '76ae60', '86ba6a'), 'bloom', 26), 'forest': (ramp('33604a', '3b6d50', '447a57', '4e875e'), 'trees', 60),
        'marsh': (ramp('4a6a58', '55775c', '65865f', '789466'), 'pools', 16), 'dunes': (ramp('cfa263', 'dcb271', 'e8c182', 'f1cf95'), 'waves', 10),
        'frost': (ramp('b4c9dc', 'c6d8e6', 'd8e5ee', 'eaf2f6'), 'firs', 18), 'sea': (ramp('2f7296', '387fa3', '438db0', '53a0be'), 'foam', 40),
    }
    for index, (name, (tones, what, count)) in enumerate(lands.items()):
        rng = random.Random(name)
        p = Picture(n, n)
        big, small = noise(index * 7 + 1, 64), noise(index * 7 + 2, 16)
        for y in range(n):
            for x in range(n):
                t = big(x, y) * .7 + small(x, y) * .3
                if what == 'waves':
                    t = .5 + .5 * math.sin((y * 6 * 2 * math.pi / n) + 5 * big(x, y)) * .8
                p.p[y * n + x] = (*tones[max(0, min(3, int((t - .18) * 6 + rng.uniform(-.12, .12))))], 255)

        def put(stamp, x, y):
            for dx in (0, -n):
                for dy in (0, -n):
                    p.paste(stamp, x + dx, y + dy)
        for i in range(count):
            x, y = rng.randrange(n), rng.randrange(n)
            s = Picture(30, 30)
            if what == 'bloom':
                if i % 3:
                    c = rng.choice([rgb('f4ecc0'), rgb('e8a8b8'), rgb('b8a4dc')])
                    for _ in range(7):
                        s.rect(rng.randrange(20), rng.randrange(14), 2, 2, c)
                else:
                    s.blobs([(12, 14, 9, 8), (18, 12, 7, 7)], ramp('35684a', '437c50', '559158'), rough=.1, seed=i)
            elif what == 'trees':
                s.blobs([(14, 15, 11, 11)], ramp('24493c', '2e5a44', '3a6b4a', '4b7e50'), rough=.12, seed=i)
            elif what == 'pools':
                s = Picture(64, 40)
                s.blobs([(28, 20, rng.randint(14, 26), rng.randint(8, 15))], ramp('3b6670', '41707a'), rough=.15, seed=i)
                for _ in range(8):
                    a, b = rng.randrange(8, 50), rng.randrange(6, 30)
                    s.line(a, b, a, b + 5, rgb('93a266'))
            elif what == 'waves':
                if i % 2:
                    s.blobs([(12, 12, rng.randint(4, 8), rng.randint(3, 6))], ramp('9a7450', 'b58c60', 'cba675'), rough=.1, seed=i)
                else:
                    s.rect(8, 6, 4, 14, rgb('5f8a5c')), s.rect(4, 9, 3, 2, rgb('5f8a5c')), s.rect(4, 6, 2, 4, rgb('5f8a5c')), s.rect(13, 11, 4, 2, rgb('5f8a5c')), s.rect(15, 7, 2, 5, rgb('5f8a5c'))
            elif what == 'firs':
                for k in range(3):
                    s.poly([(14, 2 + k * 6), (5 - k + 2, 14 + k * 5), (23 + k - 2, 14 + k * 5)], rgb('4f7480') if k % 2 else rgb('5d8490'))
                s.poly([(14, 2), (10, 8), (18, 8)], rgb('f4f9fb'))
            else:
                w = rng.randint(6, 18)
                s.rect(4, 6, w, 1, rgb('a8d8e4')), s.rect(6, 7, max(w - 5, 2), 1, rgb('7cbcd0'))
            put(s, x, y)
        sheet(out, name, [p], [play('still')])


def draw_rest(out):
    """Small pictures for the screens."""
    h = Picture(18, 14)
    h.blobs([(8, 7, 6, 5)], HIDE, seed=2)
    h.blobs([(15, 6, 3, 2.6)], HIDE[2:], seed=2)
    h.blobs([(8, 5, 5, 3)], LEAF[1:], seed=2)
    h.rect(4, 11, 2, 2, HIDE[1]), h.rect(10, 11, 2, 2, HIDE[1])
    sheet(out, 'mossback', [h.outlined()], [play('still')])
    stars = []
    for c in (('ffd84a', 'fff0a0', 'd69a2c'), ('57506a', '6a6280', '453f56')):
        s = Picture(26, 26)
        pts = [(13 + (11 if i % 2 == 0 else 4.8) * math.sin(i * math.pi / 5), 13.5 - (11 if i % 2 == 0 else 4.8) * math.cos(i * math.pi / 5)) for i in range(10)]
        s.poly(pts, rgb(c[0]))
        for y in range(14, 26):
            for x in range(26):
                if s.get(x, y)[3] and y > 15 + abs(x - 13) * .2:
                    s.set(x, y, rgb(c[2]))
        s.rect(11, 7, 2, 4, rgb(c[1]))
        stars.append(s.outlined())
    sheet(out, 'star', stars, [play('won', 0), play('missed', 1)])


def write_scene(out):
    rng = random.Random(12)
    ground = [['#' if far(x + .5, y + .5) < 1 else '.' for x in range(ACROSS)] for y in range(DOWN)]
    grows = [['.'] * ACROSS for _ in range(DOWN)]
    for cx, cy, r in ((10.5, 8, 2.2), (29.5, 16.5, 2.6)):
        for y in range(DOWN):
            for x in range(ACROSS):
                if math.hypot((x + .5 - cx) / 1.25, y + .5 - cy) < r:
                    ground[y][x] = '~'
    # Bare shell shows along the middle.
    for x in range(8, 33):
        if x % 5 and math.hypot(x - 20, 0) > 3:
            for y in ((11, 12) if x % 3 else (12,)):
                if ground[y][x] == '#':
                    ground[y][x] = '='

    def free(x, y):
        return ground[y][x] == '#' and grows[y][x] == '.' and math.hypot((x - 20) / 1.5, y - 12) > 3.6 and all(ground[y + j][x + i] != '.' for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)))

    def group(letter, n, cx, cy, r):
        tries = 0
        while n and tries < 999:
            tries += 1
            x, y = int(rng.gauss(cx, r)), int(rng.gauss(cy, r * .7))
            if 0 < x < ACROSS - 1 and 0 < y < DOWN - 1 and free(x, y):
                grows[y][x] = letter
                n -= 1
    group('T', 11, 8, 15, 3), group('T', 9, 30, 7, 3), group('T', 5, 19, 4, 3), group('T', 5, 21, 20, 3)
    group('O', 5, 14, 5, 2), group('O', 5, 25, 19, 2), group('O', 3, 34, 12, 1.5)
    group('b', 5, 13, 17, 3), group('b', 5, 27, 11, 2.5), group('b', 4, 12, 8, 3), group('b', 3, 24, 5, 2)
    group('o', 2, 5, 11, 2), group('o', 1, 34, 15, 1.5)
    grows[11][19] = 'x'

    def rows(m):
        return ',\n'.join('                ' + json.dumps(''.join(r)) for r in m)
    (out / 'back.scene').write_text('''{
    "things": [
        {
            "kind": "map", "name": "ground", "tiles": "ground.sprite", "scale": 2,
            "key": { "#": "moss", "~": "pool", "=": "shell" },
            "rows": [
''' + rows(ground) + '''
            ]
        },
        {
            "kind": "map", "name": "growths", "tiles": "growths.sprite", "scale": 2,
            "key": { "T": "tree", "O": "rock", "b": "bush", "o": "barnacle", "x": "camp" },
            "rows": [
''' + rows(grows) + '''
            ]
        }
    ]
}
''')


def icon(out):
    """The head, the edge of the shell and a tent on it, large, for the icon of a program that is shared."""
    small = Picture(128, 128)
    small.paste(FRAMES['meadow'][0], 0, 0)
    small.paste(FRAMES['body'][0], -652, -170)
    small.paste(FRAMES['head'][0], 0, 24)
    small.paste(FRAMES['tree'][0], -4, 2)
    large = Picture(1024, 1024)
    large.p = [small.p[y // 8 * 128 + x // 8] for y in range(1024) for x in range(1024)]
    large.save(out.parent / 'icon.png')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 1:
        sys.exit(__doc__)
    out = Path(args[0])
    for draw in (draw_body, draw_ground, draw_growths, draw_people, draw_items, draw_huts, draw_lands, draw_rest):
        draw(out)
    icon(out)
    if '--keep-scene' not in sys.argv:
        write_scene(out)


main()
