#!/usr/bin/env python3
"""Draws the pictures of examples/tidelight, and makes the noise of its sea and wind. What their frames are is in the .sprite files beside them, and where everything is in lighthouse.scene.

usage: python3 -I tools/draw_tidelight.py examples/tidelight/assets
"""
import math
import random
import struct
import sys
import wave
import zlib
from pathlib import Path

CLEAR = (0, 0, 0, 0)
COLORS = {
    '.': CLEAR, 'k': (18, 16, 34, 255), 'w': (240, 236, 222, 255), 'W': (255, 255, 255, 255), 's': (190, 184, 196, 255), 'S': (128, 122, 150, 255),
    'e': (28, 24, 52, 255), 'p': (236, 150, 150, 255), 'o': (255, 176, 84, 255), 'O': (255, 226, 150, 255), 'r': (206, 92, 62, 255), 'R': (128, 48, 52, 255),
    'b': (146, 104, 74, 255), 'B': (92, 62, 54, 255), 'n': (58, 40, 44, 255), 'g': (104, 220, 190, 255), 'G': (46, 132, 130, 255), 'D': (24, 70, 84, 255),
    'c': (168, 214, 236, 255), 'C': (92, 142, 190, 255), 'v': (150, 120, 220, 255), 'V': (86, 62, 150, 255), 'x': (44, 34, 84, 255),
    'm': (196, 190, 170, 255), 'M': (140, 132, 124, 255), 'i': (92, 88, 96, 255), 'I': (58, 56, 72, 255), 'y': (232, 206, 110, 255), 'Y': (168, 126, 62, 255),
}


class Picture:
    def __init__(self, width, height):
        self.width, self.height = width, height
        self.rows = [[CLEAR] * width for _ in range(height)]

    def put(self, x, y, color):
        if 0 <= x < self.width and 0 <= y < self.height:
            self.rows[y][x] = COLORS[color] if isinstance(color, str) else color

    def get(self, x, y):
        return self.rows[y][x] if 0 <= x < self.width and 0 <= y < self.height else CLEAR

    def paste(self, other, at_x, at_y):
        for y in range(other.height):
            for x in range(other.width):
                if other.rows[y][x][3]:
                    self.put(at_x + x, at_y + y, other.rows[y][x])


def drawn(text, width=None, height=None, at=(0, 0)):
    """A picture of letters, each of them one of COLORS."""
    lines = text.strip('\n').split('\n')
    p = Picture(width or max(map(len, lines)), height or len(lines))
    for y, line in enumerate(lines):
        for x, letter in enumerate(line):
            if letter != '.':
                p.put(x + at[0], y + at[1], letter)
    return p


def sheet(frames):
    w, h = frames[0].width, frames[0].height
    p = Picture(w * len(frames), h)
    for i, f in enumerate(frames):
        assert (f.width, f.height) == (w, h), i
        p.paste(f, i * w, 0)
    return p


def write_png(path, p):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    raw = b''.join(b'\0' + b''.join(bytes(c) for c in row) for row in p.rows)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', p.width, p.height, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)


# The tiles, 8 by 8. A wall has for each of its frames four more with its edges: all around, left and right, top and bottom, and only the corners.
DEEP, STONE, RIM, MOSS, MOSS_LIGHT = (30, 32, 58, 255), (52, 58, 92, 255), (104, 116, 150, 255), (70, 142, 126, 255), (134, 206, 158, 255)
BRICK, MORTAR, BRICK_RIM = (74, 62, 84, 255), (46, 40, 64, 255), (164, 138, 134, 255)


def edge_of(x, y, kind):
    """How far a pixel is from the nearest edge that the tile has, and whether that is the one above."""
    left, right, up, down = x, 7 - x, y, 7 - y
    if kind == 'all':
        ways = [(up, True), (left, False), (right, False), (down, False)]
    elif kind == 'sides':
        ways = [(left, False), (right, False)]
    elif kind == 'flat':
        ways = [(up, True), (down, False)]
    elif kind == 'corners':
        ways = [(max(a, b), False) for a in (left, right) for b in (up, down)]
    else:
        return 9, False
    return min(ways, key=lambda w: w[0])


def rock(seed, kind):
    r, p = random.Random(seed), Picture(8, 8)
    for y in range(8):
        for x in range(8):
            grain = r.random()
            away, above = edge_of(x, y, kind)
            c = mix(DEEP, STONE, 0.1 + 0.25 * (grain > 0.8))
            if away < 9:
                c = mix(STONE, DEEP, min(away / 4, 1) * (0.7 + 0.5 * grain)) if away else mix(RIM, STONE, grain * 0.7)
                if above and away == 0:
                    c = mix(MOSS_LIGHT, MOSS, grain)
                elif above and away == 1 and grain < 0.6:
                    c = MOSS
                elif above and away == 2 and grain < 0.2:
                    c = mix(MOSS, STONE, 0.4)
            p.put(x, y, c)
    if kind == 'all':
        for x, y in [(0, 0), (7, 0), (0, 7), (7, 7)]:
            p.put(x, y, CLEAR)
    return p


def brick(seed, kind):
    r, p = random.Random(seed + 99), Picture(8, 8)
    shade = [r.random() for _ in range(6)]
    for y in range(8):
        for x in range(8):
            row = y // 4
            inside = y % 4 != 3 and (x + 4 * row) % 8 != 7
            c = mix(MORTAR, BRICK, 0.4 + 0.5 * shade[row * 2 + ((x + 4 * row) % 16) // 8]) if inside else MORTAR
            away, above = edge_of(x, y, kind)
            if away == 9:
                c = mix(c, DEEP, 0.45)
            elif away == 0:
                c = mix(BRICK_RIM, BRICK, 0.5 * r.random() + (0 if above else 0.35))
            elif away == 1:
                c = mix(c, BRICK, 0.5)
            p.put(x, y, c)
    return p


def back(seed, masonry):
    """What is behind: dark, and quieter than what one can stand on."""
    r, p = random.Random(seed + 500), Picture(8, 8)
    for y in range(8):
        for x in range(8):
            if masonry:
                row = y // 4
                inside = y % 4 != 3 and (x + 4 * row) % 8 != 7
                c = (40, 38, 62, 255) if inside else (30, 29, 50, 255)
                if inside and r.random() < 0.12:
                    c = (47, 44, 70, 255)
            else:
                hill = math.sin((x + seed * 3) * 0.9) + math.sin((y - seed * 5) * 0.8)
                c = (28, 36, 58, 255) if hill > 0.9 else (23, 29, 49, 255)
                if r.random() < 0.05:
                    c = (36, 46, 68, 255)
            p.put(x, y, c)
    return p


LEDGE = ["""
BbbbbbbB
bBBnBBBb
n.nn.n.n
..n.....
""", """
bbbbBbbb
BnBBBBnB
.n.nn.n.
.....n..
"""]
# Glowing when light is on it, and otherwise a hint of itself.
GLOW_OFF = """
.D.DD.D.
D.D..D.D
..D..D..
"""
GLOW_ON = ["""
gWgggWgg
GgGGgGgG
.GD.G.DG
..D...D.
""", """
ggWgggWg
gGgGGgGG
D.GD.G.D
...D....
"""]
DARK = ["""
VvvvvvvV
vVVxVVVx
vVxVVxVx
vxVVVVVx
vVVVxVVx
vVxVVVxx
vVVVVxVx
Vxxxxxxx
""", """
VvvvvvvV
vVxVVVVx
vVVVxVVx
vVVxVVxx
vxVVVVVx
vVVVVxVx
vVxVVVVx
Vxxxxxxx
"""]
DARK_GONE = """
V..x..V.
........
x......x
...x....
........
V......x
....x...
.x....V.
"""
URCHIN = ["""
........
..k..k..
k..vk..k
.kVvVVk.
..VvVV..
kVVVVVVk
.VxVVxV.
.xxxxxx.
""", """
........
.k..k...
...vk..k
k.VvVVk.
.kVvVV..
.VVVVVVk
kVxVVxV.
.xxxxxx.
"""]
GROWTH = {
    'tuft': ["""
........
........
........
........
.g....G.
.G.g..G.
G.GG.GD.
GDGGDGGD
""", """
........
........
........
........
........
...g....
.G.G.g.G
GGDGGDGD
"""],
    'vine': ["""
.G...D..
.G...G..
.gG..G..
..G..g..
..G...G.
.gG...G.
.G....G.
.G...g..
""", """
..G..G..
..G..G..
..gG.g..
...G.G..
...G.G..
..G..gG.
..G...G.
..g...G.
"""],
    'vine end': ["""
.G...D..
.g...G..
..G..g..
..G.....
..g.....
........
........
........
""", """
..G..G..
..g..G..
.....G..
.....g..
........
........
........
........
"""],
    'shroom': ["""
........
........
..ccc...
.cWcccC.
.CCcCCC.
...s....
...s.c..
...S.S..
"""],
    'kelp': ["""
..G.....
..gG....
...G..G.
..G..gG.
..gG.G..
...G.G..
..G..gG.
..G...G.
""", """
...G..G.
..Gg..G.
..G..Gg.
..gG.G..
...G.G..
..Gg..G.
..G..gG.
..G..G..
"""],
    'chain': ["""
...i....
...i....
..i.i...
...i....
...i....
...i....
..i.i...
...i....
"""],
}


def tiles():
    """Each list begins where the one before ends: assets/cave.sprite counts on that."""
    frames, names = [], {}

    def add(name, pictures):
        names[name] = list(range(len(frames), len(frames) + len(pictures)))
        frames.extend(pictures)
    kinds = ['all', 'sides', 'flat', 'corners']
    for name, draw in [('rock', rock), ('brick', brick)]:
        add(name, [draw(i, 'none') for i in range(4)])
        add(name + ' edges', [draw(i, k) for i in range(4) for k in kinds])
    add('ledge', [drawn(t, 8, 8) for t in LEDGE])
    add('glow', [drawn(GLOW_OFF, 8, 8)])
    add('glow lit', [drawn(t, 8, 8) for t in GLOW_ON])
    add('dark', [drawn(t, 8, 8) for t in DARK])
    add('dark gone', [drawn(DARK_GONE, 8, 8)])
    add('urchin', [drawn(t, 8, 8) for t in URCHIN])
    add('back', [back(i, False) for i in range(4)])
    add('back brick', [back(i, True) for i in range(4)])
    for name, texts in GROWTH.items():
        add(name, [drawn(t, 8, 8) for t in texts])
    # The game itself draws water, so that it is see-through and moves.
    add('pool', [Picture(8, 8)])
    across = 16
    p = Picture(8 * across, 8 * math.ceil(len(frames) / across))
    for i, f in enumerate(frames):
        p.paste(f, i % across * 8, i // across * 8)
    return p, names


# The creature, 16 by 13. It looks to the right.
HEAD = """
................
....kk...kk.....
...kwwk.kwwk....
...kwpk.kpwk....
...kwwkkkwwk....
...kwwwwwwwwk...
...kwwwwewwek...
...kwwwwewwek...
"""
BODIES = {
    'stand': ["....kwwwwwwwk...", ".kk.kwsssswk....", "kwwkkwsssswk....", ".kkkwwkkkwwk....", "...kkk..kkk....."],
    'run 1': ["....kwwwwwwwk...", "kk..kwsssswk....", "wwkkkwsssswwk...", ".kkkwwkkkkkwk...", "...kk.....kk...."],
    'run 2': ["....kwwwwwwwk...", ".kk.kwsssswk....", "kwwkkwssswwk....", ".kk..kwwwkk.....", "......kkk......."],
    'run 3': ["....kwwwwwwwk...", "kk..kwsssswk....", "wwkkkwwssswk....", ".kkkwwkkwwk.....", "...kk...kk......"],
    'jump': ["....kwwwwwwwk...", "....kwsssswwk...", "..kkwwssswkk....", ".kwwkkwwwk......", "..kk..kkk......."],
    'fall': [".kk.kwwwwwwwk...", "kwwkkwsssswwk...", ".kkwwwsssswkk...", "...kkwwkkwwk....", ".....kk..kk....."],
}
BLINK = HEAD.replace('e', 'S', 2).replace('e', 'w')
HORN_UP = HEAD


def creature():
    def one(body, head=HEAD, lift=0):
        p = Picture(16, 14)
        p.paste(drawn(head + '\n'.join(BODIES[body]), 16, 13), 0, 1 - lift)
        return p
    low = Picture(16, 14)
    low.paste(drawn(HEAD + '\n'.join(BODIES['stand'][:1]), 16, 10), 0, 2)
    low.paste(drawn('\n'.join(BODIES['stand'][2:])), 0, 11)
    blow = one('stand')
    for x, y, c in [(12, 9, 'y'), (13, 9, 'y'), (14, 8, 'O'), (15, 7, 'O'), (14, 9, 'y'), (15, 8, 'y'), (15, 6, 'O'), (13, 10, 'Y'), (14, 10, 'Y'), (15, 9, 'Y')]:
        blow.put(x, y, c)
    return sheet([one('stand'), low, one('stand', BLINK), one('run 1', lift=1), one('run 2'), one('run 3', lift=1), one('run 2'), one('jump', lift=1), one('fall', lift=1), blow])


FIRE = ["""
................
................
.......O........
......OO........
.....oOWo.......
.....oWWOo......
.....oOWOo......
......oOo.......
""", """
................
........O.......
.......O........
......oOO.......
......OWOo......
.....oOWWo......
.....oWWOo......
......oOo.......
""", """
................
................
......O.........
.......OO.......
.....oOWo.......
....oOWWO.......
.....oWOOo......
......ooo.......
"""]
NO_FIRE = '\n'.join(['.' * 16] * 8)
BOWL = """
....YyyyyyyY....
.....YYYYYY.....
......iMi.......
.......i........
.......M........
.......i........
......iMi.......
.....iiMMii.....
"""


def brazier():
    return sheet([drawn(f.strip('\n') + BOWL) for f in [NO_FIRE] + FIRE])


CRAB = """
................
......kkkkk.....
....kkMmMmMkk...
...kMmMMmMMmMk..
..kMmMmMmMmMmMk.
..kmMMmMMmMMmMk.
.kkkkkkkkkkkkkkk
.kOkrrkrrkrrkOk.
"""
CRAB_LEGS = ["..k.rk..rk..rk..\n....k...k...k...", "..k..rk.rk.rk...\n.....k...k.k....", "..k.rk...rk..rk.\n....k....k....k."]
CRAB_HIDES = """
................
................
................
......kkkkk.....
....kkMmMmMkk...
...kMmMMmMMmMk..
..kMmMmMmMmMmMk.
..kmMMmMMmMMmMk.
.kMmMmMmMmMmMmMk
.kkkkkkkkkkkkkkk
"""


def gloam(open_eyes, phase):
    p = Picture(20, 20)
    for y in range(20):
        for x in range(20):
            dx, dy = (x - 9.5) / 8, (y - 9) / 8
            away = math.hypot(dx, dy * (0.9 if dy < 0 else 0.75)) + 0.12 * math.sin(math.atan2(dy, dx) * 5 + phase)
            if away < 0.62:
                p.put(x, y, (14, 8, 30, 255))
            elif away < 0.85:
                p.put(x, y, (34, 18, 66, 210))
            elif away < 1.0 and (x + y) % 2 == 0:
                p.put(x, y, (70, 40, 120, 130))
    for x in (6, 12):
        for i in range(2):
            p.put(x + i, 9, (255, 120, 120, 255) if open_eyes else (90, 60, 120, 255))
            if open_eyes:
                p.put(x + i, 8, (255, 210, 190, 255))
    return p


def column(width, height, on):
    """A moonstone: a ring of stone with something round in it."""
    p = Picture(width, height)
    cx, cy = 9.5, 9.5
    for y in range(height):
        for x in range(width):
            away = math.hypot(x - cx, y - cy)
            if away < 5.2:
                cut = math.hypot(x - cx - 3.2, y - cy + 1.2) > 4.6
                p.put(x, y, ((214, 240, 255, 255) if cut else (116, 170, 220, 255)) if on else ((92, 110, 146, 255) if cut else (48, 58, 92, 255)))
            elif away < 8.6:
                p.put(x, y, 'M' if away < 6.3 else ('i' if (x * 3 + y * 5) % 7 else 'I'))
            elif away < 9.4:
                p.put(x, y, 'k')
            elif y > 17 and abs(x - cx) < 3 + (y - 17) * 0.9:
                p.put(x, y, 'i' if (x + y * 2) % 5 else 'I')
    return p


def gate(opened, width, height, across):
    """Bars, so that light goes through."""
    p = Picture(width, height)
    for y in range(height):
        for x in range(width):
            along, off = (x, y) if across else (y, x)
            if off in (2, 5) or along % 8 in (0, 1):
                p.put(x, y, 'i' if off == 2 or along % 8 == 0 else 'I')
            if opened and 2 <= along < (width if across else height) - 2:
                p.put(x, y, CLEAR)
    return p


def ear_gate(opened, width, height, across):
    """A shell that listens: a spiral on stone."""
    p = Picture(width, height)
    cx, cy = (width - 1) / 2, (height - 1) / 2
    for y in range(height):
        for x in range(width):
            along = x if across else y
            size = width if across else height
            if opened and 2 <= along < size - 2:
                continue
            edge = x in (0, width - 1) or y in (0, height - 1)
            turn = math.hypot(x - cx, y - cy) + math.atan2(y - cy, x - cx) * 0.55
            p.put(x, y, 'k' if edge else ('p' if turn % 3.4 < 1.1 else 'm' if (x + y) % 3 else 'M'))
    return p


LENS = ["""
................
......ccc.......
....ccWWWcc.....
...cWWccccCc....
..cWWccccccCc...
..cWcccOOcccC...
..cWccOWWOccC...
..cWccOWWOccC...
..ccccCOOcccC...
..cCccccccccC...
...cCccccccC....
....CCcccCC.....
......CCC.......
................
""", """
.......W........
......ccc.......
....ccWWWcc.....
...cWWccccCc....
..cWWccccccCc...
..cWccOOOOccC...
..cWcOWWWWOcC.W.
W.cWcOWWWWOcC...
..ccccOOOOccC...
..cCccccccccC...
...cCccccccC....
....CCcccCC.....
......CCC.......
.......W........
"""]
PEARL = ["""
........
..sww...
.swWWw..
.sswww..
.Sssws..
..SSs...
........
""", """
....W...
..sww...
.swWWw..
WsswwwW.
.Sssws..
..SSs...
....W...
"""]
HORN = """
............
.OOy........
OOyyy.......
OyYyyyy.....
.yYYyyyyy...
..yyYYyyyyy.
...yyyYYyyyy
....yyyyYYyy
......yyyyy.
............
"""
MOTE = ["""
.......
...O...
..OWO..
.OWWWO.
..OWO..
...O...
.......
""", """
...o...
.......
..OWO..
o.WWW.o
..OWO..
.......
...o...
"""]


def great_lamp(lit):
    """48 by 64: what all of it is about."""
    p = Picture(48, 64)
    for y in range(64):
        for x in range(48):
            dx = x - 23.5
            away = math.hypot(dx / 15, (y - 27) / 19)
            if away < 1:
                ring = int(away * 7)
                if lit:
                    c = (255, 250, 220, 255) if ring < 3 else ((255, 226, 150, 255) if ring % 2 else (255, 196, 104, 255))
                else:
                    c = (76, 104, 140, 255) if ring % 2 else (52, 72, 110, 255)
                if (dx + (y - 27) * 0.7) % 17 < 1.4:
                    c = mix(c, (255, 255, 255, 255), 0.35)
                p.put(x, y, c)
            elif away < 1.1:
                p.put(x, y, 'Y')
            if y < 7 and abs(dx) < 4 + y * 1.6 or 7 <= y < 9 and abs(dx) < 17:
                p.put(x, y, 'y' if (y in (6, 7) or abs(dx) < 1) else 'Y')
            if 46 <= y < 49 and abs(dx) < 17 or 49 <= y and abs(dx) < 11 - (y < 60) * 3 - (y < 56) * 2:
                p.put(x, y, 'y' if y in (46, 60) or (49 <= y and int(dx) == -3) else 'Y')
            if 9 <= y < 46 and abs(abs(dx) - 16) < 1:
                p.put(x, y, 'Y')
    return p


def wreck():
    """Half a ship in the sand, 72 by 40."""
    p = Picture(72, 40)
    for y in range(40):
        for x in range(72):
            keel = 39 - ((x - 30) / 30) ** 2 * 14 if x < 62 else -1
            top = 18 + x * 0.06 + (3 if (x // 5) % 3 == 0 else 0) + (x > 44) * (x - 44) * 0.9
            if top < y < keel:
                plank = (y - int(x * 0.06)) % 5
                c = 'n' if plank == 0 else 'B' if (x * 7 + (y // 5) * 31) % 19 < 15 else 'b'
                if (x * 5 + y // 5 * 13) % 29 == 0:
                    c = 'n'
                p.put(x, y, c)
    for y in range(0, 24):
        for x in range(20 + y // 6, 23 + y // 6):
            p.put(x, y, 'b' if x == 20 + y // 6 else 'B')
    for i in range(26):
        p.put(10 + i, 6 + i // 7, 'B')
    return p


def ribs():
    """What is left of a whale, 96 by 32."""
    p = Picture(96, 32)
    for x in range(8, 88):
        y = 6 + ((x - 48) / 40) ** 2 * 8
        for i in range(3 if x % 5 else 4):
            p.put(x, int(y) + i, 'm' if i == 0 else 'M')
    for k in range(7):
        x0 = 20 + k * 9
        for i in range(24):
            t = i / 23
            x = x0 + math.sin(t * 2.6) * 6 - t * 3
            y = 8 + ((x0 - 48) / 40) ** 2 * 8 + t * (20 - abs(k - 3) * 1.5)
            p.put(int(x), int(y), 'm')
            p.put(int(x) + 1, int(y), 'M')
    for y in range(12):
        for x in range(18):
            if math.hypot((x - 9) / 9, (y - 6) / 6) < 1 and not (4 < x < 9 and 4 < y < 8):
                p.put(74 + x, 16 + y, 'm' if y < 5 else 'M')
    return p


def window():
    """Night behind glass, 32 by 40: the sea, the moon and stars."""
    p = Picture(32, 40)
    r = random.Random(4)
    for y in range(40):
        for x in range(32):
            if y < 12 and math.hypot(x - 15.5, y - 12) > 15.5:
                continue
            edge = x < 2 or x > 29 or y > 37 or y < 12 and math.hypot(x - 15.5, y - 12) > 13.5
            bar = x in (15, 16) or y in (18, 19)
            sky = mix((22, 30, 74, 255), (70, 84, 140, 255), y / 30) if y < 28 else ((34, 58, 104, 255) if (x * 3 + y * 5) % 7 else (96, 130, 176, 255))
            if y < 26 and r.random() < 0.03:
                sky = (230, 236, 255, 255)
            p.put(x, y, 'I' if edge else 'k' if bar else sky)
    return p


RATE = 11025


def air(seed, seconds, low, high, swell):
    """Noise between two pitches that gets louder and softer `swell` times, and goes round without a seam."""
    luck = random.Random(seed)
    count = RATE * seconds
    raw = [luck.uniform(-1, 1) for _ in range(count)]

    def smooth(values, pitch):
        part, level, out = 1 - math.exp(-2 * math.pi * pitch / RATE), 0, []
        # Twice, so that the start already knows the end.
        for turn in range(2):
            out = []
            for v in values:
                level += (v - level) * part
                out.append(level)
        return out

    top = smooth(smooth(raw, high), high)
    base = smooth(top, low)
    out = []
    for i in range(count):
        turn = 2 * math.pi * i / count
        out.append((top[i] - base[i]) * (0.6 + 0.4 * math.sin(turn * swell) * math.sin(turn + 1)))
    loudest = max(abs(v) for v in out)
    return [v / loudest * 0.8 for v in out]


def write_wav(path, samples):
    with wave.open(str(path), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(b''.join(struct.pack('<h', round(v * 32767)) for v in samples))


def icon():
    """The creature and its light, large, for the icon of a program that is shared."""
    small = Picture(32, 32)
    for y in range(32):
        for x in range(32):
            light = max(0.0, 1 - math.hypot(x - 22, y - 11) / 20) ** 2
            small.put(x, y, tuple(round(a + (b - a) * light) for a, b in zip((10, 14, 30), (255, 176, 94))) + (255,))
    for x in range(32):
        small.put(x, 26, 'g')
        for y in range(27, 32):
            small.put(x, y, 'x')
    body = creature()
    for y in range(14):
        for x in range(16):
            if body.rows[y][x][3]:
                small.put(x + 4, y + 12, body.rows[y][x])
    small.paste(drawn(MOTE[0]), 19, 8)
    large = Picture(512, 512)
    large.rows = [[small.rows[y // 16][x // 16] for x in range(512)] for y in range(512)]
    return large


def main():
    out = Path(sys.argv[1])
    cave, names = tiles()
    pictures = {
        'cave': cave, 'creature': creature(), 'brazier': brazier(),
        'crab': sheet([drawn(CRAB + legs) for legs in CRAB_LEGS] + [drawn(CRAB_HIDES)]),
        'gloam': sheet([gloam(True, 0), gloam(True, 2), gloam(False, 1)]),
        'moonstone': sheet([column(20, 24, False), column(20, 24, True)]),
        'plate': sheet([drawn('................\n..MMMMMMMMMMMM..\n.MmmmmmmmmmmmmM.\n.iiiiiiiiiiiiii.'), drawn('................\n................\n................\n.MmmmmmmmmmmmmM.')]),
        'gate': sheet([gate(False, 8, 24, False), gate(True, 8, 24, False)]),
        'hatch': sheet([gate(False, 32, 8, True), gate(True, 32, 8, True)]),
        'ear': sheet([ear_gate(False, 8, 24, False), ear_gate(True, 8, 24, False)]),
        'ear_hatch': sheet([ear_gate(False, 24, 8, True), ear_gate(True, 24, 8, True)]),
        'lens': sheet([drawn(t) for t in LENS]), 'pearl': sheet([drawn(t) for t in PEARL]), 'horn': drawn(HORN), 'mote': sheet([drawn(t) for t in MOTE]),
        'great_lamp': sheet([great_lamp(False), great_lamp(True)]), 'wreck': wreck(), 'ribs': ribs(), 'window': window(),
    }
    for name, p in pictures.items():
        write_png(out / f'{name}.png', p)
    write_wav(out / 'sea.wav', air(5, 6, 90, 420, 2))
    write_wav(out / 'wind.wav', air(8, 6, 260, 620, 3))
    write_png(out.parent / 'icon.png', icon())
    for name, numbers in names.items():
        print(f'{name}: {numbers}')


if __name__ == '__main__':
    main()
