"""Raw-ANSI terminal writer.

``curses`` stays responsible for input, resize detection, and entering/
leaving the alternate screen (see core.app.App) — actual drawing bypasses
its color-pair system entirely and writes true-color/256-color ANSI
sequences directly. ``curses``' pair system can't reliably do true 24-bit
color per cell (most terminfo entries cap ``COLORS`` at 256 even when the
terminal itself supports more), so ``Screen`` is the only thing that ever
writes characters to the terminal.

Only App touches this module — mode plugins never do; they go through
App.add_char/App.add_background/App.get_color instead (see modes/base.py).
"""

import sys
import unicodedata

from . import bloom as bloom_engine
from . import color as color_engine

_CSI = '\x1b['
_RESET = _CSI + '0m'
_RESET_BG = _CSI + '49m'


def _move(row: int, col: int) -> str:
    return '{0}{1};{2}H'.format(_CSI, row + 1, col + 1)


class Screen:
    """One frame's worth of cells: fill them, then flush once.

    Two layers per cell: a foreground character (``set_cell``) and a
    background-only fill (``set_bg``) for depth/wash effects that don't
    have a character of their own (e.g. Pulse's gradient wash). A
    foreground character always wins where both are set for the same
    cell — see `flush`.
    """

    def __init__(self, height: int, width: int):
        self.height = height
        self.width = width
        self._cells = self._blank_grid(height, width)
        self._bg = self._blank_grid(height, width)
        self.layer = None       # a core.dots.Layer under the characters, this frame
        self._painter = None    # writes frames that have one (see core/painter.py)

    @staticmethod
    def _blank_grid(height: int, width: int):
        return [[None] * width for _ in range(height)]

    def resize(self, height: int, width: int):
        self.height = height
        self.width = width
        self._cells = self._blank_grid(height, width)
        self._bg = self._blank_grid(height, width)
        self.layer = None
        self._painter = None

    def clear(self):
        """Start a new frame. Every cell not re-set before flush() draws blank."""
        self._cells = self._blank_grid(self.height, self.width)
        self._bg = self._blank_grid(self.height, self.width)
        self.layer = None

    def set_layer(self, layer):
        """Put a full-screen dot layer under this frame's characters. It
        replaces the background fills."""
        self.layer = layer

    def set_cell(self, y: int, x: int, char: str, rgb, bold: bool = False, reverse: bool = False):
        """Queue one foreground character cell. Out-of-bounds is a no-op —
        the same safety curses' addstr + try/except curses.error used to
        give every mode."""
        if 0 <= y < self.height and 0 <= x < self.width:
            self._cells[y][x] = (char, rgb, bold, reverse)

    def set_bg(self, y: int, x: int, rgb):
        """Queue a background-only fill for one cell. Only shows through
        where no foreground character is drawn on top this frame."""
        if 0 <= y < self.height and 0 <= x < self.width:
            self._bg[y][x] = rgb

    def apply_bloom(self, strength: float = 0.5):
        """Light up the empty cells around bright characters.

        Adds a faint tint (see core.bloom) to the background of every cell
        that has no character this frame, on top of any fill already there.
        Call after the modes drew and before overlays like the control panel.
        """
        sources = [
            (y, x, cell[1])
            for y, row in enumerate(self._cells)
            for x, cell in enumerate(row)
            if cell is not None
        ]
        glow = bloom_engine.compute_glow(sources, self.height, self.width, strength)
        for (y, x), rgb in glow.items():
            if self._cells[y][x] is None:
                base = self._bg[y][x]
                self._bg[y][x] = rgb if base is None else bloom_engine.add_rgb(base, rgb)

    def extract(self, top: int, left: int, height: int, width: int):
        """Cells inside a rectangle, in rectangle-local coordinates, as
        ``(cells, bgs)``: ``cells`` are ``(y, x, char, rgb, bold, reverse)``
        and ``bgs`` are ``(y, x, rgb)`` for fills no character covers —
        the same foreground-wins rule flush() applies. Parts of the
        rectangle outside the screen are skipped, and a full-width
        character on the rectangle's last column is dropped."""
        if self.layer is not None:
            self._flatten_layer()
        cells, bgs = [], []
        for y in range(max(0, -top), min(height, self.height - top)):
            for x in range(max(0, -left), min(width, self.width - left)):
                cell = self._cells[top + y][left + x]
                if cell is not None:
                    char, rgb, bold, reverse = cell
                    # A full-width character on the last column would
                    # spill into whatever sits beside the rectangle, so
                    # it's dropped — its cell then reads as bg-only.
                    if not (x == width - 1 and unicodedata.east_asian_width(char) in ('W', 'F')):
                        cells.append((y, x, char, rgb, bold, reverse))
                        continue
                bg = self._bg[top + y][left + x]
                if bg is not None:
                    bgs.append((y, x, bg))
        return cells, bgs

    def _flatten_layer(self):
        """Turn the dot layer into plain cells and fills, which is what the
        video wall slices and sends. A dot cell loses its background there."""
        layer, self.layer = self.layer, None
        rows = zip(self._cells, self._bg, layer.codes.tolist(), layer.inks.tolist(), layer.backs.tolist())
        for cells, bgs, codes, inks, backs in rows:
            for x, (code, ink, back) in enumerate(zip(codes, inks, backs)):
                bgs[x] = (back >> 16, back >> 8 & 255, back & 255)
                if cells[x] is None and code != 32:
                    cells[x] = (chr(code), (ink >> 16, ink >> 8 & 255, ink & 255), False, False)

    def load(self, cells, bgs):
        """Start a new frame from ``extract()``'s output — the receiving
        side of a rectangle shipped from another Screen. Anything outside
        this screen is ignored, same as set_cell/set_bg."""
        self.clear()
        for y, x, char, rgb, bold, reverse in cells:
            self.set_cell(y, x, char, rgb, bold, reverse)
        for y, x, rgb in bgs:
            self.set_bg(y, x, rgb)

    def flush(self, truecolor: bool):
        """Write the whole frame to the terminal in one shot."""
        if self.layer is not None:
            from .painter import Painter
            if self._painter is None or self._painter.truecolor != truecolor:
                self._painter = Painter(self.height, self.width, truecolor)
            sys.stdout.write(self._painter.frame(self.layer, self._cells))
            sys.stdout.flush()
            return
        self._painter = None    # what it remembers of the terminal is stale now
        out = [_move(0, 0)]
        for y in range(self.height):
            out.append(_move(y, 0))
            # Tracks the background color actually active on the terminal
            # right now (None means "default/reset") — one meaning, kept
            # in sync by every branch below: a character write always
            # resets it (via _RESET_BG), a bg-only run sets it, and a
            # blank cell resets it if something was active.
            active_bg = None
            for x in range(self.width):
                if y == self.height - 1 and x == self.width - 1:
                    # The bottom-right corner: writing here makes most
                    # terminals auto-wrap and try to scroll the whole
                    # screen up a line (there's no "next line" to wrap
                    # into). curses used to dodge this by swallowing the
                    # curses.error it raises on that exact cell — we just
                    # never draw it, same effect.
                    continue

                cell = self._cells[y][x]
                if cell is not None:
                    char, rgb, bold, reverse = cell
                    # Re-anchor the cursor before every character:
                    # full-width Katakana render as 2 terminal cells in
                    # most fonts, and relying on the terminal's auto
                    # cursor-advance after one drifts every following
                    # cell on the row — same lesson from the
                    # background-depth prototype on issue #1.
                    out.append(_move(y, x))
                    # Always reset the background too: a prior bg-only
                    # run on this row would otherwise bleed through
                    # behind this character.
                    prefix = color_engine.ansi_fg(rgb, truecolor) + _RESET_BG
                    if bold:
                        prefix += _CSI + '1m'
                    if reverse:
                        prefix += _CSI + '7m'
                    out.append(prefix)
                    out.append(char)
                    if bold or reverse:
                        # bold/reverse are sticky SGR state — without this,
                        # the first bold or reversed cell in a frame would
                        # bleed bold/reverse into every following cell (no
                        # foreground color choice turns them back off).
                        out.append(_RESET)
                    active_bg = None
                    continue

                bg_rgb = self._bg[y][x]
                if bg_rgb is not None:
                    if bg_rgb != active_bg:
                        out.append(color_engine.ansi_bg(bg_rgb, truecolor))
                        active_bg = bg_rgb
                    out.append(' ')
                    continue

                if active_bg is not None:
                    out.append(_RESET)
                    active_bg = None
                out.append(' ')

        out.append(_RESET)
        sys.stdout.write(''.join(out))
        sys.stdout.flush()
