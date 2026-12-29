"""Bloom: a soft glow that bright characters cast onto neighbouring cells.

Pure functions only — no curses, no I/O (see tests/test_bloom.py). Screen
applies the result as background fills on cells that have no character of
their own, so glyphs stay crisp and only the empty space around the
brightest ones (the rain heads) lights up.

Only meaningful in true color: the 256-color fallback can't render the
faint, smooth tints bloom is made of, so App skips it there.
"""

# (dy, dx, weight): terminal cells are about twice as tall as wide, so the
# kernel reaches further sideways than vertically to look round.
KERNEL = (
    (0, -1, 0.30), (0, 1, 0.30),
    (0, -2, 0.10), (0, 2, 0.10),
    (-1, 0, 0.20), (1, 0, 0.20),
    (-1, -1, 0.10), (-1, 1, 0.10), (1, -1, 0.10), (1, 1, 0.10),
)

# Only light brighter than this (0-255 luma) emits glow, so the dim trail
# stays dark and just the heads and their white-hot neighbours bloom.
THRESHOLD = 120


def luma(rgb) -> float:
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def compute_glow(sources, height: int, width: int, strength: float = 0.5):
    """Glow tints for the cells around bright sources.

    ``sources`` is an iterable of ``(y, x, rgb)`` for every drawn character.
    Returns ``{(y, x): rgb}``; overlapping glows add up (clamped to 255) and
    anything off-screen is dropped. Cells holding a source are included too —
    the caller decides which of them it may paint.
    """
    glow = {}
    for y, x, rgb in sources:
        emit = (luma(rgb) - THRESHOLD) / (255.0 - THRESHOLD)
        if emit <= 0:
            continue
        scale = emit * strength
        for dy, dx, weight in KERNEL:
            ny, nx = y + dy, x + dx
            if 0 <= ny < height and 0 <= nx < width:
                r, g, b = glow.get((ny, nx), (0, 0, 0))
                k = scale * weight
                glow[(ny, nx)] = (
                    min(255, r + int(round(rgb[0] * k))),
                    min(255, g + int(round(rgb[1] * k))),
                    min(255, b + int(round(rgb[2] * k))),
                )
    return glow


def add_rgb(a, b):
    """Channel-wise sum of two colors, clamped to 255."""
    return (min(255, a[0] + b[0]), min(255, a[1] + b[1]), min(255, a[2] + b[2]))
