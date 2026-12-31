#!/usr/bin/env python3
"""Writes small PNG files of every kind, and the pixels that each must decode to, for src/pulse/pixels_tests.blood.

usage: python3 -I pulse/tools/gen_png_tests.py FOLDER
       python3 -I pulse/tools/embed_assets.py FOLDER pulse.internal.png_tests pulse/src/pulse/internal/png_tests_assets.blood

They are embedded because tests run in the folder of the workspace, which is not this one for whoever uses `pulse`.

expected.txt has a line for each: its name, width and height, and the CRC-32 of its rows of red, green, blue and alpha from
the top left, a byte each, straight alpha. They are worked out from the samples before those are packed, so nothing here
decodes a PNG. The files in bad/ must be refused.
"""
import random
import struct
import sys
import zlib
from pathlib import Path

WIDTH, HEIGHT = 13, 11
GREY, RGB, PALETTE, GREY_ALPHA, RGBA = 0, 2, 3, 4, 6
CHANNELS = {GREY: 1, RGB: 3, PALETTE: 1, GREY_ALPHA: 2, RGBA: 4}
ADAM7 = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
SIGNATURE = b'\x89PNG\r\n\x1a\n'


def chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))


def packed(samples, depth):
    """A row of samples, the first in the highest bits."""
    if depth == 16:
        return b''.join(struct.pack('>H', s) for s in samples)
    bits = ''.join(format(s, f'0{depth}b') for s in samples)
    bits += '0' * (-len(bits) % 8)
    return bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8))


def paeth(a, b, c):
    p = a + b - c
    return min((abs(p - a), 0, a), (abs(p - b), 1, b), (abs(p - c), 2, c))[2]


def filtered(rows, step, kind):
    """`kind` is the filter of every row, or None to take turns."""
    out, above = b'', bytes(len(rows[0]))
    for y, row in enumerate(rows):
        f = y % 5 if kind is None else kind
        out += bytes([f])
        for i, x in enumerate(row):
            a = row[i - step] if i >= step else 0
            b, c = above[i], above[i - step] if i >= step else 0
            out += bytes([(x - (0, a, b, (a + b) // 2, paeth(a, b, c))[f]) & 255])
        above = row
    return out


def encode(pixels, color, depth, interlaced=False, extra=b'', kind=None, pieces=1):
    """`pixels` is rows of tuples of samples."""
    width, height, step = len(pixels[0]), len(pixels), max(CHANNELS[color] * depth // 8, 1)
    data = b''
    for x0, y0, dx, dy in ADAM7 if interlaced else [(0, 0, 1, 1)]:
        rows = [[s for pixel in row[x0::dx] for s in pixel] for row in pixels[y0::dy]]
        rows = [packed(row, depth) for row in rows if row]
        if rows:
            data += filtered(rows, step, kind)
    data = zlib.compress(data, 9)
    size = len(data) // pieces + 1
    parts = b''.join(chunk(b'IDAT', data[i:i + size]) for i in range(0, len(data), size))
    header = struct.pack('>IIBBBBB', width, height, depth, color, 0, 0, int(interlaced))
    return SIGNATURE + chunk(b'IHDR', header) + extra + parts + chunk(b'IEND', b'')


def rgba(pixel, color, depth, palette, alphas, key):
    """What a decoder must make of it. Of 16 bits, the upper 8 count, except to compare with the key."""
    if color == PALETTE:
        return bytes(palette[pixel[0]] + (alphas[pixel[0]] if pixel[0] < len(alphas) else 255,))
    eight = [s >> 8 if depth == 16 else s * 255 // ((1 << depth) - 1) for s in pixel]
    if color in (GREY, GREY_ALPHA):
        eight = [eight[0]] * 3 + eight[1:]
    if len(eight) == 3:
        eight.append(0 if pixel == key else 255)
    return bytes(eight)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    folder = Path(sys.argv[1])
    (folder / 'bad').mkdir(parents=True, exist_ok=True)
    for old in [*folder.glob('*.png'), *folder.glob('bad/*.png')]:
        old.unlink()
    r = random.Random(1897)
    expected = []

    def picture(color, depth, width=WIDTH, height=HEIGHT):
        """Something smooth with something random on it, so that every filter has something to do."""
        top = (1 << depth) - 1
        return [[tuple(r.randrange(top + 1) if r.random() < 0.3 else (x * (3 + c) + y * 5) * top // 160 % (top + 1)
                       for c in range(CHANNELS[color])) for x in range(width)] for y in range(height)]

    def save(name, pixels, color, depth, palette=(), alphas=(), key=None, **options):
        extra = b''
        if palette:
            extra += chunk(b'PLTE', b''.join(map(bytes, palette)))
        if alphas:
            extra += chunk(b'tRNS', bytes(alphas))
        if key:
            extra += chunk(b'tRNS', b''.join(struct.pack('>H', s) for s in key))
        (folder / f'{name}.png').write_bytes(encode(pixels, color, depth, extra=extra, **options))
        decoded = b''.join(rgba(p, color, depth, palette, alphas, key) for row in pixels for p in row)
        expected.append(f'{name} {len(pixels[0])} {len(pixels)} {zlib.crc32(decoded)}\n')

    kinds = [('grey', GREY, (1, 2, 4, 8, 16)), ('rgb', RGB, (8, 16)), ('palette', PALETTE, (1, 2, 4, 8)),
             ('grey_alpha', GREY_ALPHA, (8, 16)), ('rgba', RGBA, (8, 16))]
    for name, color, depths in kinds:
        for depth in depths:
            colors = [tuple(r.randrange(256) for _ in range(3)) for _ in range(1 << depth)] if color == PALETTE else ()
            pixels = picture(color, depth)
            save(f'{name}{depth}', pixels, color, depth, colors)
            save(f'{name}{depth}_interlaced', pixels, color, depth, colors, interlaced=True)
            # tRNS: alphas for the first colours of a palette, or one colour that is clear.
            if color == PALETTE:
                save(f'{name}{depth}_trns', pixels, color, depth, colors, alphas=[r.randrange(256) for _ in range((1 << depth) - 1)])
            elif color in (GREY, RGB):
                save(f'{name}{depth}_trns', pixels, color, depth, key=pixels[4][6])
    # Wide and high enough for a decoder that takes many bytes or rows at once.
    for name, color, depth in [('grey', GREY, 8), ('rgb', RGB, 8), ('grey_alpha', GREY_ALPHA, 8), ('rgba', RGBA, 8), ('rgba16_', RGBA, 16)]:
        for kind, filter_name in enumerate(['none', 'sub', 'up', 'average', 'paeth']):
            save(f'wide_{name}_{filter_name}', picture(color, depth, 71, 19), color, depth, kind=kind)
        save(f'wide_{name}_all', picture(color, depth, 71, 19), color, depth)
    # Differs from the clear colour in the lower byte only.
    save('rgb16_trns_near', [[(0x1234, 0x5678, 0x9abc), (0x1234, 0x5678, 0x9abd)]], RGB, 16, key=(0x1234, 0x5678, 0x9abc))
    save('one_pixel', [[(1, 2, 3, 4)]], RGBA, 8)
    # In most passes there is nothing.
    save('one_pixel_interlaced', [[(1, 2, 3, 4)]], RGBA, 8, interlaced=True)
    save('many_idat', picture(RGBA, 8), RGBA, 8, pieces=9)

    good = encode(picture(RGBA, 8), RGBA, 8)
    data = good.index(b'IDAT')

    def header(**changes):
        fields = {**dict(width=2, height=2, depth=8, color=6, compression=0, filter=0, interlace=0), **changes}
        body = zlib.compress(bytes(18))
        return SIGNATURE + chunk(b'IHDR', struct.pack('>IIBBBBB', *fields.values())) + chunk(b'IDAT', body) + chunk(b'IEND', b'')

    def with_data(raw):
        return SIGNATURE + chunk(b'IHDR', struct.pack('>IIBBBBB', 2, 2, 8, 6, 0, 0, 0)) + chunk(b'IDAT', raw) + chunk(b'IEND', b'')

    bad = {
        'crc_header': good[:29] + bytes([good[29] ^ 1]) + good[30:],
        'crc_data': good[:-13] + bytes([good[-13] ^ 1]) + good[-12:],
        'crc_end': good[:-1] + bytes([good[-1] ^ 1]),
        'no_end': good[:-12],
        'no_data': good[:data - 4] + good[-12:],
        'no_header': SIGNATURE + good[33:],
        'length_too_long': good[:data - 4] + b'\x7f\xff\xff\xff' + good[data:],
        'zero_width': header(width=0),
        'huge': header(width=0x7fffffff, height=0x7fffffff),
        'too_large': header(width=8000, height=8000),
        'depth_3': header(depth=3),
        'color_5': header(color=5),
        'rgb_depth_4': header(color=2, depth=4),
        'compression_1': header(compression=1),
        'filter_method_1': header(filter=1),
        'interlace_2': header(interlace=2),
        'filter_5': with_data(zlib.compress(b'\5' + bytes(8) + b'\0' + bytes(8))),
        'data_short': with_data(zlib.compress(bytes(17))),
        'zlib_checksum': with_data(zlib.compress(bytes(18))[:-1] + b'\x55'),
        'zlib_garbage': with_data(b'\x78\x9c\xff\xff\xff\xff'),
        'palette_missing': SIGNATURE + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 3, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(bytes(2))) + chunk(b'IEND', b''),
        'critical_unknown': good[:33] + chunk(b'ABCD', b'') + good[33:],
    }
    (folder / 'expected.txt').write_text(''.join(expected))
    for name, file in bad.items():
        (folder / 'bad' / f'{name}.png').write_bytes(file)
    print(f'{folder}: {len(list(folder.glob("*.png")))} pictures, {len(bad)} bad files')


main()
