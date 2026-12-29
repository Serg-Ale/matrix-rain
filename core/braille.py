"""Braille canvas: 2x4 "dots" per terminal cell.

Each Unicode braille character (U+2800..U+28FF) is a 2-wide, 4-tall grid of
dots, so a canvas of ``height x width`` cells addresses ``width*2 x
height*4`` points — eight times the resolution of one glyph per cell.

A cell can only have one foreground color, so when dots of different colors
share a cell the brightest one wins (the rain's white-hot head always beats
its own dim trail). Pure functions/classes only — no curses, no I/O (see
tests/test_braille.py); Screen is what actually writes the characters.
"""

import itertools

BRAILLE_BASE = 0x2800
DOTS_WIDE = 2
DOTS_TALL = 4

# Bit set in the character's dot mask for each (dx, dy) position in a cell.
# Braille numbers its dots column-first (1-2-3 down the left, 4-5-6 down the
# right) with the two bottom dots, 7 and 8, added later — hence the odd order.
_DOT_BIT = {
    (0, 0): 0x01, (0, 1): 0x02, (0, 2): 0x04, (0, 3): 0x40,
    (1, 0): 0x08, (1, 1): 0x10, (1, 2): 0x20, (1, 3): 0x80,
}
# Same table as a flat lookup indexed by dy * 2 + dx.
_BIT = tuple(_DOT_BIT[(dx, dy)] for dy, dx in itertools.product(range(DOTS_TALL), range(DOTS_WIDE)))


def luma(rgb) -> float:
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


class BrailleCanvas:
    """A grid of braille cells addressed in dot coordinates."""

    def __init__(self, height: int, width: int):
        self.height = height
        self.width = width
        self._mask = {}     # (y, x) -> dot bitmask
        self._color = {}    # (y, x) -> (rgb, bold) of the brightest dot so far

    @property
    def dot_height(self) -> int:
        return self.height * DOTS_TALL

    @property
    def dot_width(self) -> int:
        return self.width * DOTS_WIDE

    def plot(self, px: int, py: int, rgb, bold: bool = False):
        """Set the dot at (px, py). Out-of-bounds is a no-op."""
        if not (0 <= px < self.dot_width and 0 <= py < self.dot_height):
            return
        cell = (py // DOTS_TALL, px // DOTS_WIDE)
        self._mask[cell] = self._mask.get(cell, 0) | _BIT[(py % DOTS_TALL) * DOTS_WIDE + px % DOTS_WIDE]
        current = self._color.get(cell)
        if current is None or luma(rgb) > luma(current[0]):
            self._color[cell] = (rgb, bold)

    def cells(self):
        """Yield ``(y, x, char, rgb, bold)`` for every cell with a dot."""
        for (y, x), mask in self._mask.items():
            rgb, bold = self._color[(y, x)]
            yield y, x, chr(BRAILLE_BASE + mask), rgb, bold
