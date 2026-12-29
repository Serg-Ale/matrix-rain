"""Numpy dot canvas: 2x4 braille dots per cell, one material per cell.

Drawing says *what* each cell is made of (gold, silver, cloud...); a mode
turns materials into colors afterwards, so light can change without redrawing
anything. Pure: no curses, no I/O (see tests/test_dots.py).
"""

import numpy as np

from .braille import _DOT_BIT, BRAILLE_BASE, DOTS_TALL, DOTS_WIDE

_BITS = np.array([[_DOT_BIT[(dx, dy)] for dx in range(DOTS_WIDE)] for dy in range(DOTS_TALL)], np.uint8)


# Block characters older than the octants, by the dots they fill (numbered 1-8,
# left to right and top to bottom). The octants proper skip these patterns.
_OLDER = {'': 0x20, '1': 0x1CEA8, '2': 0x1CEAB, '7': 0x1CEA3, '8': 0x1CEA0, '12': 0x1FB82, '78': 0x2582, '35': 0x1FBE6, '46': 0x1FBE7,
          '123456': 0x1FB85, '345678': 0x2586, '13': 0x2598, '24': 0x259D, '57': 0x2596, '68': 0x2597, '1234': 0x2580, '5678': 0x2584,
          '1357': 0x258C, '2468': 0x2590, '1368': 0x259A, '2457': 0x259E, '123457': 0x259B, '123468': 0x259C, '135678': 0x2599,
          '245678': 0x259F, '12345678': 0x2588}


def _octants():
    """Solid 2x4 block characters (Unicode 16), indexed by braille mask."""
    older = {sum(1 << (int(d) - 1) for d in dots): code for dots, code in _OLDER.items()}
    table, following = np.zeros(256, np.int32), 0x1CD00
    for pattern in range(256):
        if pattern in older:
            code = older[pattern]
        else:
            code, following = following, following + 1
        braille = sum(int(_BITS[i // 2, i % 2]) for i in range(8) if pattern >> i & 1)
        table[braille] = code
    return table


OCTANTS = _octants()


def bayer(order: int = 3) -> np.ndarray:
    """The 2^order square Bayer matrix, as thresholds inside (0, 1)."""
    m = np.zeros((1, 1))
    for _ in range(order):
        m = np.block([[4 * m, 4 * m + 2], [4 * m + 3, 4 * m + 1]])
    return ((m + 0.5) / m.size).astype(np.float32)


def tiled(pattern: np.ndarray, height: int, width: int) -> np.ndarray:
    h, w = pattern.shape
    return np.tile(pattern, (height // h + 1, width // w + 1))[:height, :width]


def pack(rgb: np.ndarray, step: int = 8) -> np.ndarray:
    """RGB (0-255, last axis) as one integer per color, rounded to ``step`` so
    neighbors share escape sequences and slow fades repaint little."""
    c = np.clip(np.rint(rgb / step) * step, 0, 255).astype(np.int32)
    return (c[..., 0] << 16) | (c[..., 1] << 8) | c[..., 2]


def unpack(value: int):
    return (value >> 16) & 255, (value >> 8) & 255, value & 255


class Layer:
    """A finished frame for Screen: code point, ink and background per cell."""

    def __init__(self, masks, inks, backs, solid=None):
        """Cells flagged in ``solid`` are drawn as blocks instead of braille:
        same dots, no gaps between them."""
        self.codes = np.where(masks > 0, masks.astype(np.int32) + BRAILLE_BASE, 32)
        if solid is not None:
            self.codes[solid] = OCTANTS[masks[solid]]
        self.inks = inks
        self.backs = backs


class DotCanvas:
    def __init__(self, height: int, width: int, margin: int = 0):
        """Nothing is drawn within ``margin`` dots of the sides, or as far
        from the top and bottom."""
        self.margin = margin
        self.height, self.width = height, width
        self.dots_h, self.dots_w = height * DOTS_TALL, width * DOTS_WIDE
        self.light = np.zeros((self.dots_h, self.dots_w), np.float32)
        self.owner = np.zeros((height, width), np.uint8)
        self.fine = tiled(bayer(), self.dots_h, self.dots_w)
        self._line = 0.30 + 0.40 * self.fine    # crisp enough for engraving, soft at edges

    def load(self, light, owner):
        """Start a frame from a prepared one."""
        self.light[:] = light
        self.owner[:] = owner

    def stamp(self, light, mask, x: int, y: int, material: int, top: int = 0, bottom: int = None):
        """Lay a sprite over the frame, hiding what is under its mask, only
        between dot rows ``top`` and ``bottom``."""
        h, w = light.shape
        m = self.margin
        y0, y1 = max(top, y, m), min(self.dots_h if bottom is None else bottom, y + h, self.dots_h - m)
        x0, x1 = max(m, x), min(self.dots_w - m, x + w)
        if y0 >= y1 or x0 >= x1:
            return
        ink = light[y0 - y:y1 - y, x0 - x:x1 - x]
        cover = mask[y0 - y:y1 - y, x0 - x:x1 - x]
        target = self.light[y0:y1, x0:x1]
        target *= 1 - cover
        np.maximum(target, ink, out=target)
        r0, r1, c0, c1 = y0 // 4, (y1 + 3) // 4, x0 // 2, (x1 + 1) // 2
        lit = np.zeros(((r1 - r0) * 4, (c1 - c0) * 2), bool)
        lit[y0 - r0 * 4:y1 - r0 * 4, x0 - c0 * 2:x1 - c0 * 2] = ink > 0.3
        lit = lit[:, 0::2] | lit[:, 1::2]
        lit = lit[0::4] | lit[1::4] | lit[2::4] | lit[3::4]
        self.owner[r0:r1, c0:c1][lit] = material

    def plot(self, x, y, material: int, value=1.0, top: int = 0, bottom: int = None):
        """Light single dots at arrays of positions."""
        x, y = np.rint(x).astype(np.int32), np.rint(y).astype(np.int32)
        m = self.margin
        ok = (x >= m) & (x < self.dots_w - m) & (y >= max(m, top)) & (y < min(self.dots_h - m, self.dots_h if bottom is None else bottom))
        x, y = x[ok], y[ok]
        self.light[y, x] = value[ok] if isinstance(value, np.ndarray) else value
        self.owner[y // 4, x // 2] = material

    def masks(self, haze=None) -> np.ndarray:
        """Braille bits per cell. ``haze`` (dots, 0..1) is stippled with the
        full dither range, only in cells nothing was drawn on."""
        on = self.light > self._line
        if haze is not None:
            free = np.repeat(np.repeat(self.owner == 0, 4, 0), 2, 1)
            on |= (haze > self.fine) & free
        out = np.zeros((self.height, self.width), np.uint8)
        for dy in range(DOTS_TALL):
            for dx in range(DOTS_WIDE):
                out |= on[dy::DOTS_TALL, dx::DOTS_WIDE] * _BITS[dy, dx]
        return out
