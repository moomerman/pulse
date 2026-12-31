#!/usr/bin/env python3
"""Draws the geese, the basket and the crate of examples/windfall. What their frames are is in the .sprite files beside them.

The gardener, the ground, the apple, the duck and the sound of the pond are copies of those of examples/village: see draw_village.py.

usage: python3 -I tools/draw_windfall.py examples/windfall/assets
"""
import struct
import sys
import zlib
from pathlib import Path

COLORS = {
    '.': (0, 0, 0, 0), 'k': (34, 24, 32, 255), 'w': (255, 255, 255, 255), 'a': (207, 214, 224, 255), 'o': (245, 155, 54, 255),
    'b': (194, 98, 42, 255), 'B': (122, 59, 34, 255), 'm': (233, 193, 122, 255), 'M': (201, 154, 82, 255),
    'r': (209, 47, 46, 255), 'R': (107, 28, 40, 255), 'P': (255, 170, 200, 255), 'l': (134, 201, 91, 255),
    'y': (245, 155, 54, 255), 'Y': (255, 226, 110, 255), 's': (206, 170, 120, 255), 't': (184, 144, 94, 255),
}

# 16 by 16, looking to the left. The feet are drawn apart.
CALM = """
................
..kkk...........
.kwwwk..........
okwkwk..........
ookwwk..........
..kwwk..........
...kwwk....kk...
...kwwwkkkkwwk..
..kwwwwwwwwwwwk.
..kwwwwaaaawwk..
..kwwwaaaaawwk..
...kwwwwwwwwk...
....kkkkkkkk....
""".strip().split('\n')
# The neck low and the wings up: it runs, or honks.
ANGRY = """
................
................
......kk...kk...
.....kwwk.kwwk..
......kwwkwwk...
..kkk.kwwwwwk.k.
.kwwwkkkwwwkkkwk
okwkwwwwwwwwwwwk
ookwwwwwwaaawwk.
o.kkkkwwaaaawwk.
....kwwwwwwwwk..
.....kwwwwwwk...
......kkkkkk....
""".strip().split('\n')
FEET = ["""
.....o...o......
.....o...o......
....oo..oo......
""", """
.....o....o.....
....oo....o.....
.........oo.....
""", """
......o..o......
......o.oo......
.....oo.........
"""]

# 13 by 11, with room for the apples in it.
BASKET = """
.............
.............
...kkkkkkk...
..k.......k..
.k.........k.
kkkkkkkkkkkkk
kmMmMmMmMmMmk
kmMmMmMmMmMmk
.kmMmMmMmMmk.
.kBBBBBBBBBk.
..kkkkkkkkk..
""".strip().split('\n')
# The middle of each apple that shows above the rim.
IN_BASKET = [(4, 4), (8, 4), (6, 3), (3, 3), (9, 3)]

# 20 by 16, open at the top.
CRATE = """
....................
....................
....................
....................
.kkkkkkkkkkkkkkkkkk.
kBBBBBBBBBBBBBBBBBBk
kBBBBBBBBBBBBBBBBBBk
kkkkkkkkkkkkkkkkkkkk
kmmmmmmmmmmmmmmmmmmk
kMMMMMMMMMMMMMMMMMMk
kkkkkkkkkkkkkkkkkkkk
kmmmmmmmmmmmmmmmmmmk
kMMMMMMMMMMMMMMMMMMk
kkkkkkkkkkkkkkkkkkkk
kbbbbbbbbbbbbbbbbbbk
.kkkkkkkkkkkkkkkkkk.
""".strip().split('\n')
IN_CRATE = [(4, 5), (9, 5), (14, 5), (7, 3), (12, 3)]


# 11 by 11: what goes along the bar while a day passes.
SUN = '''
....kkk....
..kkyyykk..
.kyyYYYyyk.
.kyYYYYYyk.
kyYYYYYYYyk
kyYYYYYYYyk
kyYYYYYYYyk
.kyYYYYYyk.
.kyyYYYyyk.
..kkyyykk..
....kkk....
'''.strip().split('\n')

# 15 by 14.
STAR = '''
.......k.......
......kYk......
......kYk......
.....kYYyk.....
.....kYYyk.....
kkkkkYYYyykkkkk
kYYYYYYYYYYyyyk
.kYYYYYYYYyyyk.
..kYYYYYYyyyk..
...kYYYYyyyk...
..kYYYYYYyyyk..
..kYYYykyyyyk..
.kYYyk...kyyyk.
.kkkk.....kkkk.
'''.strip().split('\n')
NO_STAR = [row.replace('Y', 's').replace('y', 't') for row in STAR]


def with_apples(picture, places):
    """Small apples, behind what is in the row below the rim."""
    t = [list(row) for row in picture]
    for x, y in places:
        for i, j, letter in [(0, -1, 'l'), (-1, 0, 'P'), (0, 0, 'r'), (1, 0, 'r'), (-1, 1, 'r'), (0, 1, 'r'), (1, 1, 'R')]:
            if y + j >= 0:
                t[y + j][x + i] = letter
    return t


def feet(n):
    return FEET[n].strip().split('\n')


GEESE = [CALM + feet(0), CALM + feet(1), CALM + feet(2), ANGRY + feet(1), ANGRY + feet(2), ANGRY + feet(0)]


def write_png(path, frames, columns):
    w, h = len(frames[0][0]), len(frames[0])
    for f in frames:
        assert len(f) == h and all(len(row) == w for row in f), path
    lines = []
    for first in range(0, len(frames), columns):
        row = frames[first:first + columns]
        row += [['.' * w] * h] * (columns - len(row))
        for y in range(h):
            lines.append(b'\0' + b''.join(bytes(COLORS[c]) for f in row for c in f[y]))
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w * columns, len(lines), 8, 6, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(b''.join(lines), 9)) + chunk(b'IEND', b''))


def main():
    folder = Path(sys.argv[1])
    write_png(folder / 'goose.png', GEESE, 3)
    write_png(folder / 'basket.png', [with_apples(BASKET, IN_BASKET[:n]) for n in range(6)], 6)
    write_png(folder / 'sun.png', [SUN], 1)
    write_png(folder / 'star.png', [NO_STAR, STAR], 2)
    write_png(folder / 'crate.png', [with_apples(CRATE, IN_CRATE[:n]) for n in (0, 1, 3, 5)], 4)


main()
