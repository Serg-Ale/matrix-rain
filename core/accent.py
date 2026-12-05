"""Reads the desktop accent color — the one place that touches the file.

The Noir theme pipeline writes the accent into ``~/.config/kdeglobals`` as
``[Colors:Window] DecorationFocus=r,g,b`` every time the theme changes, so
following the accent means watching that file. Pure palette math lives in
``core.palette.accent_gradient_stops``.
"""

import configparser
import os

KDEGLOBALS = os.path.expanduser('~/.config/kdeglobals')


def read_accent(path=KDEGLOBALS):
    """The accent as an ``(r, g, b)`` tuple, or None when unreadable."""
    parser = configparser.RawConfigParser(strict=False)
    parser.optionxform = str  # KDE keys are case-sensitive
    try:
        parser.read(path, encoding='utf-8')
        parts = parser.get('Colors:Window', 'DecorationFocus').split(',')
        rgb = tuple(int(part) for part in parts)
    except (configparser.Error, OSError, ValueError):
        return None
    if len(rgb) != 3 or any(not 0 <= c <= 255 for c in rgb):
        return None
    return rgb


def mtime(path=KDEGLOBALS):
    try:
        return os.stat(path).st_mtime
    except OSError:
        return None
