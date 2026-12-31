#!/usr/bin/env python3
"""Writes two small fonts for pulse/src/pulse/typeface_tests.blood, which knows their numbers.

usage: python3 -I pulse/tools/gen_font_tests.py FOLDER          (needs `pip install fonttools`)
       python3 -I pulse/tools/embed_assets.py FOLDER pulse.internal.font_tests pulse/src/pulse/internal/font_tests_assets.blood

They are embedded because tests run in the folder of the workspace, which is not this one for whoever uses `pulse`.

Both have 1000 units, and the same letters. `new.ttf` has its pairs in GPOS, one by one and by classes, and a letter beyond
U+FFFF; `old.ttf` has them in a `kern` table, and does not say how high its capitals are.
"""
import sys
from pathlib import Path

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import newTable
from fontTools.ttLib.tables._k_e_r_n import KernTable_format_0

FEATURES = """
@ROUND = [O];
feature kern {
    pos A V -100;
    enum pos A @ROUND -30;
    pos [H Hacute] @ROUND 50;
} kern;
"""


def box(pen, x0, y0, x1, y1):
    """Clockwise, which is filled."""
    pen.moveTo((x0, y0))
    pen.lineTo((x0, y1))
    pen.lineTo((x1, y1))
    pen.lineTo((x1, y0))
    pen.closePath()


def ring(pen, r, clockwise):
    """Around 400, 350. Without any point on the curve: four that it bends towards."""
    points = [(400 - r, 350 - r), (400 - r, 350 + r), (400 + r, 350 + r), (400 + r, 350 - r)]
    pen.qCurveTo(*(points if clockwise else points[::-1]), None)
    pen.closePath()


def glyphs():
    def draw(*boxes):
        pen = TTGlyphPen(None)
        for b in boxes:
            box(pen, *b)
        return pen.glyph()

    made = {
        '.notdef': draw((100, 0, 400, 700)),
        'space': draw(),
        'H': draw((100, 0, 500, 700)),
        'A': draw((50, 0, 550, 700)),
        'V': draw((50, 0, 550, 700)),
        'g': draw((100, -200, 400, 500)),
        # Two strokes that overlap.
        'plus': draw((100, 300, 700, 400), (350, 50, 450, 650)),
        'acute': draw((0, 0, 200, 100)),
    }
    pen = TTGlyphPen(None)
    ring(pen, 300, True)
    ring(pen, 150, False)
    made['O'] = pen.glyph()
    pen = TTGlyphPen(made)
    pen.addComponent('H', (1, 0, 0, 1, 0, 0))
    # Half as large, and above.
    pen.addComponent('acute', (0.5, 0, 0, 0.5, 250, 800))
    made['Hacute'] = pen.glyph()
    return made


def build(path, old):
    made = glyphs()
    b = FontBuilder(1000, isTTF=True)
    b.setupGlyphOrder(list(made))
    cmap = {0x20: 'space', 0x2B: 'plus', 0x41: 'A', 0x48: 'H', 0x4F: 'O', 0x56: 'V', 0x67: 'g', 0x124: 'Hacute'}
    if not old:
        cmap[0x1F600] = 'O'
    b.setupCharacterMap(cmap)
    b.setupGlyf(made)
    widths = {'.notdef': 500, 'space': 250, 'plus': 800, 'O': 800, 'g': 500, 'acute': 0}
    b.setupHorizontalMetrics({name: (widths.get(name, 600), 0) for name in made})
    b.setupHorizontalHeader(ascent=900, descent=-300)
    b.setupNameTable({'familyName': 'Pulse Test', 'styleName': 'Regular'})
    if old:
        b.setupOS2(version=1)
        table = newTable('kern')
        table.version = 0
        pairs = KernTable_format_0()
        pairs.version, pairs.coverage, pairs.tupleIndex = 0, 1, None
        pairs.kernTable = {('A', 'V'): -80, ('H', 'O'): 20}
        table.kernTables = [pairs]
        b.font['kern'] = table
    else:
        b.setupOS2(version=4, sCapHeight=700)
        addOpenTypeFeaturesFromString(b.font, FEATURES)
    b.setupPost()
    b.font['head'].created = b.font['head'].modified = 3_600_000_000
    b.font.recalcTimestamp = False
    b.save(path)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    build(folder / 'new.ttf', False)
    build(folder / 'old.ttf', True)


if __name__ == '__main__':
    main()
