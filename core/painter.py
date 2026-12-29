"""ANSI for frames made of a dot layer: writes only the cells that changed.

A full-screen braille frame is tens of thousands of cells; building it cell by
cell in Python takes longer than a frame lasts. Here a frame is three numpy
arrays compared with the previous one, and strings come from lookup tables.
"""

import numpy as np

from . import color as color_engine
from .dots import unpack

_LAST = 0x1FBFF     # past the block characters core.dots draws with
# Terminals that know synchronized output show the frame whole; others ignore it.
_BEGIN, _END = '\x1b[?2026h', '\x1b[0m\x1b[?2026l'


class Painter:
    def __init__(self, height: int, width: int, truecolor: bool):
        self.width, self.truecolor = width, truecolor
        self._chars = np.array([chr(i) if not 0xD800 <= i < 0xE000 else ' ' for i in range(_LAST + 1)], object)
        self._moves = np.array(
            ['\x1b[{0};{1}H'.format(y + 1, x + 1) for y in range(height) for x in range(width)], object)
        self._seen = {}, {}
        self._last = None

    def _sequences(self, colors, which: int):
        """The escape for each packed color; ``which`` 0 is ink, 1 background."""
        cache, make = self._seen[which], (color_engine.ansi_fg, color_engine.ansi_bg)[which]
        values, back = np.unique(colors, return_inverse=True)
        if len(cache) > 20000:
            cache.clear()
        for value in values.tolist():
            if value not in cache:
                cache[value] = make(unpack(value), self.truecolor)
        return np.array([cache[v] for v in values.tolist()], object)[back.ravel()]

    def frame(self, layer, cells) -> str:
        codes, inks, backs = layer.codes.copy(), layer.inks.copy(), layer.backs.copy()
        for y, row in enumerate(cells):
            for x, cell in enumerate(row):
                if cell is not None:
                    char, (r, g, b), _bold, reverse = cell
                    codes[y, x] = min(ord(char), _LAST)
                    inks[y, x] = int(r) << 16 | int(g) << 8 | int(b)
                    if reverse:
                        inks[y, x], backs[y, x] = backs[y, x], inks[y, x]
        codes, inks, backs = codes.ravel(), inks.ravel(), backs.ravel()
        inks[codes == 32] = 0       # nothing to see: not worth repainting for

        changed = np.ones(codes.size, bool)
        if self._last is not None:
            c, i, b = self._last
            changed = (codes != c) | (inks != i) | (backs != b)
        self._last = codes, inks, backs
        changed[-1] = False         # the bottom-right corner would scroll the terminal
        at = np.flatnonzero(changed)
        if not at.size:
            return ''

        out = np.full((at.size, 4), '', object)
        first = np.ones(at.size, bool)
        first[1:] = (np.diff(at) != 1) | (at[1:] % self.width == 0)
        out[first, 0] = self._moves[at[first]]
        for column, colors in ((1, inks[at]), (2, backs[at])):
            turn = np.ones(at.size, bool)
            turn[1:] = np.diff(colors) != 0
            out[turn, column] = self._sequences(colors[turn], column - 1)
        out[:, 3] = self._chars[codes[at]]
        return _BEGIN + ''.join(out.ravel().tolist()) + _END
