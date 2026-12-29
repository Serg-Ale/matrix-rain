"""Braille mode — rain drawn with braille dots instead of whole glyphs.

Every terminal cell holds a 2x4 grid of dots (see core.braille), so streams
fall at four times the vertical resolution of Rain — smooth, sub-cell motion
— and their tails dissolve dot by dot instead of dimming a whole glyph.
Brightness still comes from the active theme, and a slower, dimmer far layer
sits behind the main streams for the same parallax depth Rain's ghost layer
has.
"""

import random
from dataclasses import dataclass

from core import color as color_engine
from core.braille import DOTS_TALL, DOTS_WIDE, BrailleCanvas
from core.palette import NUM_SHADES

from .base import Mode

_FAR_SHARE = 0.35           # fraction of streams that live in the far layer
_FAR_SPEED = 0.35           # far streams fall this much slower...
_FAR_DIM = 0.45             # ...and are this much dimmer
_FAR_TRAIL = 0.5            # ...with trails this much shorter
_HEAD_DOTS = 3              # dots at the head that never dissolve
_DISSOLVE = 0.85            # how much of the trail's dots have vanished by its tail


@dataclass
class Stream:
    px: int                 # dot column
    rank: float             # 0..1 — visible while rank < density/10
    far: bool
    seed: int
    head: float = 0.0       # head position in dots (negative = above screen)
    speed: float = 1.0      # relative speed factor
    trail: int = 20         # trail length in dots


def dot_visible(px: int, py: int, seed: int, keep: float) -> bool:
    """Deterministic per-dot coin flip, so a dot doesn't flicker frame to
    frame: the same (column, row, stream) always gives the same answer."""
    h = (px * 73856093) ^ (py * 19349663) ^ (seed * 83492791)
    return (h & 0xFFFF) / 65536.0 < keep


class BrailleMode(Mode):
    name = 'braille'

    def __init__(self):
        self.streams = []
        self._size = (0, 0)

    def reset(self, app):
        self._size = (app.height, app.width)
        dot_height = app.height * DOTS_TALL
        self.streams = []
        for px in range(app.width * DOTS_WIDE):
            far = random.random() < _FAR_SHARE
            stream = Stream(px=px, rank=random.random(), far=far, seed=random.randrange(1 << 20))
            self._respawn(stream, dot_height, initial=True)
            self.streams.append(stream)

    def _respawn(self, stream: Stream, dot_height: int, initial: bool = False):
        stream.speed = random.uniform(0.6, 2.2) * (_FAR_SPEED if stream.far else 1.0)
        trail = random.randint(max(12, dot_height // 4), max(24, dot_height * 3 // 5))
        stream.trail = int(trail * _FAR_TRAIL) if stream.far else trail
        span = dot_height if initial else 40
        stream.head = -random.randint(1, max(2, span))

    def _shade_color(self, app, cache, shade: int, x: int, far: bool):
        key = (shade, x, far)
        color = cache.get(key)
        if color is None:
            rgb, bold, reverse = app.get_color(shade, x)
            if rgb is not None and far:
                rgb, bold = color_engine.dim(rgb, _FAR_DIM), False
            color = cache[key] = (rgb, bold)
        return color

    def render(self, app):
        if self._size != (app.height, app.width):
            self.reset(app)

        canvas = BrailleCanvas(app.height, app.width)
        dot_height = canvas.dot_height
        density = app.density / 10.0
        cache = {}
        last_shade = NUM_SHADES - 1

        # Far layer first so the near streams' brighter dots win shared cells.
        for far in (True, False):
            for s in self.streams:
                if s.far != far or s.rank >= density:
                    continue
                s.head += s.speed * app.base_speed * DOTS_TALL
                if s.head - s.trail > dot_height + 8:
                    self._respawn(s, dot_height)
                    continue
                x = s.px // DOTS_WIDE
                head = int(s.head)
                for d in range(min(s.trail, head + 1)):
                    py = head - d
                    if py >= dot_height:
                        continue
                    t = d / s.trail
                    if d >= _HEAD_DOTS and not dot_visible(s.px, py, s.seed, 1.0 - _DISSOLVE * t):
                        continue
                    shade = 0 if d == 0 else min(last_shade, 1 + int(t * last_shade))
                    rgb, bold = self._shade_color(app, cache, shade, x, far)
                    if rgb is not None:
                        canvas.plot(s.px, py, rgb, bold)

        for y, x, char, rgb, bold in canvas.cells():
            app.add_char(y, x, char, (rgb, bold, False))
