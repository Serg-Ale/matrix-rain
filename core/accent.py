"""Reads the desktop accent color — the one place that touches the file.

Omarchy keeps the current theme's colors in ``colors.toml`` (``accent =
"#rrggbb"``); on KDE the Noir theme pipeline writes the accent into
``~/.config/kdeglobals`` as ``[Colors:Window] DecorationFocus=r,g,b``. Both
are rewritten when the theme changes, so following the accent means watching
that file. Pure palette math lives in ``core.palette.accent_gradient_stops``.
"""

import configparser
import os
import re

OMARCHY = tuple(os.path.expanduser(base + '/omarchy/current/theme/colors.toml') for base in ('~/.local/state', '~/.config'))
KDEGLOBALS = os.path.expanduser('~/.config/kdeglobals')


def source():
    """The file this desktop keeps its accent in."""
    return next((path for path in OMARCHY if os.path.exists(path)), KDEGLOBALS)


def _read_toml(path):
    try:
        with open(path, encoding='utf-8') as f:
            found = re.search(r'^accent\s*=\s*["\']#([0-9a-fA-F]{6})["\']', f.read(), re.MULTILINE)
    except (OSError, ValueError):
        return None
    return tuple(bytes.fromhex(found.group(1))) if found else None


def read_accent(path=None):
    """The accent as an ``(r, g, b)`` tuple, or None when unreadable."""
    path = path or source()
    if path.endswith('.toml'):
        return _read_toml(path)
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


def mtime(path=None):
    """A stamp that differs whenever the file was rewritten or replaced."""
    try:
        stat = os.stat(path or source())
        return stat.st_mtime_ns, stat.st_ino
    except OSError:
        return None
