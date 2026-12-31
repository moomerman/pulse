#!/usr/bin/env python3
"""Draws the pictures of examples/sprites from the text below.

usage: python3 -I tools/draw_sprites.py examples/sprites/assets
"""
import struct
import sys
import zlib
from pathlib import Path

COLORS = {
    '.': (0, 0, 0, 0),
    'K': (26, 12, 32, 255), 'D': (64, 36, 78, 255), 'P': (104, 66, 126, 255), 'L': (152, 110, 176, 255),
    'W': (244, 234, 216, 255), 'w': (196, 174, 150, 255), 'S': (255, 255, 255, 255), 's': (200, 200, 216, 255),
    'R': (222, 24, 52, 255), 'r': (142, 12, 40, 255), 'p': (255, 158, 168, 255),
    'Y': (255, 224, 130, 255), 'O': (255, 146, 62, 255), 'G': (176, 170, 190, 255), 'g': (112, 104, 130, 255),
}
SIDE = 16

# Halves of eight columns are mirrored.
BAT_UP = """
........
.K......
KPK.....
KPPK..K.
KPLPKKPK
KPLLPPPP
KDPLLPRP
.KDPPPPP
.KDKDPPP
..K.KDPW
.....KDP
......KD
.......K
"""
BAT_DOWN = """
........
........
........
......K.
.....KPK
...KKPPP
.KKPLPRP
KPLLLPPP
KPLPPDPP
KPPKDDPW
KPK.KKDP
KK....KD
K......K
"""
CAT_BODY = """
................
..........K..K..
.K........PKKP..
KPK......KPPPPK.
KPK......KPYPYK.
.KPK.....KPPPPp.
.KPKKKKKKPPPWWK.
..KPPPPPPPPPPK..
...KPLLLLPPPPK..
...KPPPPPPPPPK..
...KPPPPPPPPDK..
"""
CAT_WIDE = CAT_BODY + """...KPDKKKDPPDK..
..KPDK...KPKPDK.
.KPDK....KPDKPDK
.KKK.....KKK.KKK
"""
CAT_NARROW = CAT_BODY + """...KPDDKKDPDDK..
....KPDK.KPDPK..
....KPDK.KPDPK..
....KKKK.KKKKK..
"""
DROP = """
.......K
......KR
......KR
.....KRR
.....KRR
....KRRR
...KRpRR
...KpRRR
..KRpRRR
..KRRRRR
..KRRRRR
..KrRRRR
...KrRRR
....KrrR
.....KKK
"""
SKULL = """
........
....KKKK
...KWWWW
..KWWWWW
..KWWWWW
..KWWWWW
..KWKKKW
..KWKRKW
..KwKKKW
..KwWWWK
...KwwWW
....KWKW
....KWKW
....KwKw
.....KKK
"""
CANDLE = """
.......O
......OO
......OY
......OY
.......Y
.......K
.....KWW
....KWWW
....KWwW
....KWwW
....KWWW
....KwWW
.KKKKwWW
KGGGGGGG
.KgggggG
..KKKKKK
"""
# White, for tints to colour.
GHOST = """
........
.....SSS
....SSSS
...SSSSS
...SSSSS
...SKKSS
...SKKSS
...SSSSS
..SSSSSK
.SSSSSSK
.SSSSSSS
..SSSSSS
..sSSSSS
..sSSsSS
..ss.ssS
......ss
"""


def rows_of(text):
    rows = text.strip('\n').split('\n')
    if len(rows[0]) == SIDE // 2:
        # The shine of the drop is on one side only.
        rows = [row + row[::-1].replace('p', 'R') for row in rows]
    rows += ['.' * SIDE] * (SIDE - len(rows))
    assert len(rows) == SIDE and all(len(row) == SIDE for row in rows), text
    return rows


def sheet(sprites, columns):
    """The sprites with a clear pixel all round each, or a smooth filter would mix in the edge of the next one."""
    cell = SIDE + 2
    width, height = columns * cell, len(sprites) // columns * cell
    pixels = [[COLORS['.']] * width for _ in range(height)]
    for i, sprite in enumerate(sprites):
        for y, row in enumerate(rows_of(sprite)):
            for x, char in enumerate(row):
                pixels[i // columns * cell + 1 + y][i % columns * cell + 1 + x] = COLORS[char]
    return width, height, pixels


STONE = [(42, 28, 48), (74, 54, 84), (92, 68, 102), (112, 84, 120), (132, 102, 138), (190, 34, 58)]


def flagstones():
    """Two courses of stone, 32 by 32, that fit together on every side. Numbers of STONE."""
    out = []
    for y in range(32):
        row = []
        for x in range(32):
            course = y // 16
            along = (x + 8 * course) % 32
            u, v = along % 16 if course == 0 else along % 32, y % 16
            wide = 16 if course == 0 else 32
            if u == 0 or v == 0:
                color = 0
            elif u == 1 or v == 1:
                color = 4
            elif u == wide - 1 or v == 15:
                color = 1
            else:
                color = 3 if (along // wide + course) % 2 == 0 else 2
                if (x * 7 + y * 13 + x * y) % 23 == 0:
                    color = 1
            row.append(color)
        out.append(row)
    for x, y in [(4, 4), (5, 5), (5, 6), (6, 7), (7, 7), (8, 8), (8, 9), (9, 10), (22, 21), (21, 22), (21, 23), (20, 24)]:
        out[y][x] = 0
    # Something has been spilt.
    for x, y in [(20, 5), (21, 5), (19, 6), (20, 6), (21, 6), (22, 6), (20, 7), (21, 7), (22, 7), (24, 8), (18, 9)]:
        out[y][x] = 5
    return out


def png(width, height, depth, color_type, rows, extra=b''):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    header = struct.pack('>IIBBBBB', width, height, depth, color_type, 0, 0, 0)
    data = zlib.compress(b''.join(b'\0' + row for row in rows), 9)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + extra + chunk(b'IDAT', data) + chunk(b'IEND', b'')


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    width, height, pixels = sheet([BAT_UP, BAT_DOWN, CAT_WIDE, CAT_NARROW, DROP, SKULL, CANDLE, GHOST], 4)
    (folder / 'sheet.png').write_bytes(png(width, height, 8, 6, [bytes(sum(row, ())) for row in pixels]))
    # With a palette, and four bits for each pixel.
    palette = b''.join(map(bytes, STONE))
    chunk = struct.pack('>I', len(palette)) + b'PLTE' + palette + struct.pack('>I', zlib.crc32(b'PLTE' + palette))
    rows = [bytes(row[x] << 4 | row[x + 1] for x in range(0, 32, 2)) for row in flagstones()]
    (folder / 'flagstones.png').write_bytes(png(32, 32, 4, 3, rows, chunk))


main()
