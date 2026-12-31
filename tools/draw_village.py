#!/usr/bin/env python3
"""Draws the pictures of examples/village. What their frames are is in the .sprite files beside them, and the map in village.scene.

The round edges of the water and the paths are not from here: the editor has drawn them. After this, take away and put back "Round edges"
of both in ground.sprite.

usage: python3 -I tools/draw_village.py examples/village/assets
"""
import random
import struct
import sys
import zlib
from pathlib import Path

COLORS = {
    '.': (0, 0, 0, 0), 'k': (34, 24, 32, 255), 'G': (70, 150, 60, 255), 'D': (44, 104, 48, 255), 'd': (23, 58, 34, 255),
    'l': (134, 201, 91, 255), 'L': (210, 238, 140, 255), 'y': (255, 205, 60, 255), 'Y': (255, 226, 110, 255), 'o': (245, 155, 54, 255),
    'b': (194, 98, 42, 255), 'B': (122, 59, 34, 255), 'n': (74, 35, 24, 255), 'p': (238, 96, 150, 255), 'P': (255, 170, 200, 255),
    'r': (209, 47, 46, 255), 'R': (107, 28, 40, 255), 's': (77, 127, 214, 255), 'S': (43, 63, 134, 255), 'c': (147, 186, 237, 255),
    'w': (255, 255, 255, 255), 'W': (232, 244, 255, 255), 'a': (185, 173, 182, 255), 'e': (125, 107, 120, 255), 'E': (74, 59, 72, 255),
    'm': (233, 193, 122, 255), 'M': (201, 154, 82, 255), 'f': (255, 208, 165, 255), 'F': (222, 160, 118, 255),
}

# 16 by 16 each. A tree is two tiles: the crown is in a map of its own, above whoever walks behind it.
TREE = """
....DDDDDDD.....
..DDGGGGGGGDD...
.DGGllGGGGGGGD..
.DGlLlGGGGGDGD..
DGGllGGGlGGGGGD.
DGGGGGGlLlGGGGD.
DGDGGGGGlGGGDGD.
DGGGGGGGGGGGGGD.
DDGGGGDGGGGGGDD.
.DDGGGGGGGGGDDd.
.dDDDGGGGGDDDDd.
..ddDDDDDDDDdd..
....dddBBdddd...
......nBBn......
......nBBn......
.....dnnnnd.....
""".strip().split('\n')
CROWN = ['.' * 16] * 7 + TREE[0:9]
TRUNK = TREE[4:8] + TREE[4:16]
FENCE = """
................
................
..WW........WW..
..Wa........Wa..
WWWWWWWWWWWWWWWW
aaWaaaaaaaaaWaaa
..Wa........Wa..
..Wa........Wa..
..Wa........Wa..
WWWWWWWWWWWWWWWW
aaWaaaaaaaaaWaaa
..Wa........Wa..
..Wa........Wa..
..Wa........Wa..
..ddd.......ddd.
................
""".strip().split('\n')
DOOR = """
wwwwwwwwwwwwwwww
wwwnnnnnnnnnnwww
aaanBBBBBBBBnaaa
wwwnBbbbbbbBnwww
wwwnBbBBBBbBnwww
wwwnBbBssBbBnwww
wwwnBbBssBbBnwww
aaanBbBBBBbBnaaa
wwwnBbbbbbbBnwww
wwwnBBBBBByBnwww
wwwnBbbbbbbBnwww
wwwnBbBBBBbBnwww
aaanBbBBBBbBnaaa
wwwnBbbbbbbBnwww
wwwnBBBBBBBBnwww
eeennnnnnnnnneee
""".strip().split('\n')
WINDOW = """
wwwwwwwwwwwwwwww
wwwwwwwwwwwwwwww
aannnnnnnnnnnnaa
wwnWWssnnssssnww
wwnWsssnnsssSnww
wwnssssnnssSSnww
wwnsssSnnsSSSnww
aannnnnnnnnnnnaa
wwnssssnnssssnww
wwnsssSnnsssSnww
wwnnnnnnnnnnnnww
wwwbbbbbbbbbbwww
aaaaaaaaaaaaaaaa
wwwwwwwwwwwwwwww
wwwwwwwwwwwwwwww
eeeeeeeeeeeeeeee
""".strip().split('\n')

# The gardener from the front, the side and the back, down to the hips, and then standing and in two steps.
FRONT = """
................
.....yyyyyy.....
....yyyyyyyy....
...oooooooooo...
..yyyyyyyyyyyy..
....BffffffB....
....fkffffkf....
....fkffffkf....
.....ffFFff.....
....rrsrrsrr....
...frrsrrsrrf...
...f.ssssss.f...
""".strip().split('\n')
SIDE = """
................
.....yyyyyy.....
....yyyyyyyy....
....oooooooo....
...yyyyyyyyyyy..
....BBffffff....
....BBfffkff....
.....BfffkfF....
......fffff.....
.....rrsrrr.....
.....rfsrrr.....
.....sfssss.....
""".strip().split('\n')
BACK = """
................
.....yyyyyy.....
....yyyyyyyy....
...oooooooooo...
..yyyyyyyyyyyy..
....BBBBBBBB....
....BBBBBBBB....
....fBBBBBBf....
.....BBBBBB.....
....rrsrrsrr....
...frrrssrrrf...
...f.ssssss.f...
""".strip().split('\n')
LEGS = ["""
.....ssssss.....
.....ss..ss.....
.....SS..SS.....
.....nn..nn.....
""", """
.....ssssss.....
.....ss..SS.....
.....SS..nn.....
.....nn.........
""", """
.....ssssss.....
.....SS..ss.....
.....nn..SS.....
.........nn.....
"""]
SIDE_LEGS = ["""
.....ssssss.....
......sss.......
......SSS.......
......nnnn......
""", """
.....ssssss.....
....sss.sss.....
....SS...SSn....
...nn.....n.....
""", """
.....ssssss.....
......sss.......
.....SSSS.......
.....nnnnn......
"""]

APPLE = """
.....n..
....nlG.
.rrrnrr.
rrPrrrrr
rPrrrrrR
rrrrrrrR
.rrrrrR.
..RR.R..
""".strip().split('\n')

DUCKS = ["""
............
............
...yyy......
..yykyy.....
.ooyyyy...y.
...yyyyyyyy.
...yyYYYyyy.
...yyyYYyy..
..cyyyyyycc.
............
""", """
............
............
............
...yyy......
..yykyy...y.
.ooyyyyyyyy.
...yyYYYyyy.
...yyyYYyy..
.ccyyyyyyyc.
............
"""]


def solid(letter):
    return [[letter] * 16 for _ in range(16)]


def grass(seed, blades):
    t, r = solid('G'), random.Random(seed)
    for _ in range(blades):
        x, y = r.randrange(1, 14), r.randrange(2, 15)
        t[y][x] = t[y - 1][x + 1] = 'l'
    for _ in range(2 if blades else 0):
        t[r.randrange(16)][r.randrange(16)] = 'D'
    return t


def flowers():
    t = grass(41, 3)
    for x, y, petal, middle in [(3, 4, 'p', 'Y'), (11, 3, 'w', 'y'), (7, 10, 'P', 'o'), (13, 12, 'p', 'Y'), (2, 13, 'w', 'y')]:
        t[min(y + 2, 15)][x] = 'D'
        for i, j in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            t[y + j][x + i] = petal
        t[y][x] = middle
    return t


def path(seed):
    t, r = solid('m'), random.Random(seed)
    for letter in 'MMMMMMMYY':
        t[r.randrange(16)][r.randrange(16)] = letter
    return t


def water(n):
    t = solid('s')
    waves = [[(2, 3, 4), (10, 6, 3), (5, 11, 4), (12, 13, 3)], [(3, 4, 4), (9, 7, 3), (6, 12, 4), (11, 14, 3)]][n]
    for x, y, length in waves:
        for i in range(length):
            t[y][(x + i) % 16] = 'c'
    t[8][4 + n] = t[2][13 - n] = 'W'
    return t


def wall():
    return [['a' if y in (2, 7, 12) else 'e' if y == 15 else 'w'] * 16 for y in range(16)]


def roof():
    t = solid('r')
    for y in range(3, 16, 4):
        t[y] = ['R'] * 16
        shift = y // 4 % 2 * 4
        for x in range(shift, 16, 8):
            for j in range(4):
                t[y - j][x] = 'R'
            t[y - 2][(x + 3) % 16] = 'o'
    return t


def stone():
    t = solid('e')
    for y in range(0, 16, 5):
        t[y] = ['E'] * 16
        for x in range(y // 5 % 2 * 4 + 3, 20, 8):
            for j in range(1, 5):
                if y + j < 16:
                    t[y + j][x % 16] = 'E'
            if y + 1 < 16:
                for i in (2, 3, 4):
                    t[y + 1][(x + i) % 16] = 'a'
    return t


TILES = [grass(40, 0), grass(41, 3), grass(42, 5), grass(43, 1), flowers(), path(3), path(4), path(5), water(0), water(1),
         TRUNK, CROWN, FENCE, wall(), WINDOW, DOOR, roof(), stone()]
GARDENER = [body + legs.strip().split('\n') for body, steps in ((FRONT, LEGS), (SIDE, SIDE_LEGS), (BACK, LEGS)) for legs in steps]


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
    write_png(folder / 'ground.png', TILES, 6)
    write_png(folder / 'gardener.png', GARDENER, 3)
    write_png(folder / 'apple.png', [APPLE], 1)
    write_png(folder / 'duck.png', [d.strip().split('\n') for d in DUCKS], 2)


main()
