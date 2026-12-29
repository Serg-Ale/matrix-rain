"""The hours of the Horizon mode: what color everything is, and how awake the
sun and the moon are, at any moment of a slow day.

The colors lean on two contrasts. Light and dark: one body rules each hour and
the other fades into the sky. Warm and cool: gold burns against ultramarine by
day, silver against indigo by night, and at dawn and dusk both meet in rose
and wine. Colors mix in OKLab, so blue turns to orange through rose and not
through grey.
"""

import numpy as np

_TO_LMS = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                    [0.0883024619, 0.2817188376, 0.6299787005]])
_TO_LAB = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
                    [0.0259040371, 0.7827717662, -0.8086757660]])
_FROM_LAB, _FROM_LMS = np.linalg.inv(_TO_LAB), np.linalg.inv(_TO_LMS)


def to_lab(rgb):
    c = np.asarray(rgb, float) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return np.cbrt(c @ _TO_LMS.T) @ _TO_LAB.T


def from_lab(lab):
    c = np.clip(((np.asarray(lab, float) @ _FROM_LAB.T) ** 3) @ _FROM_LMS.T, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055) * 255


def _lab(*colors):
    return to_lab([[int(c[i:i + 2], 16) for i in (0, 2, 4)] for c in colors])


# Every material is a ramp of three colors. Sky: far from the horizon to the
# horizon. Bodies: center to the tips. Cloud: crest to base. Thread: the frame
# and garlands, from the sun's side to the moon's.
MATERIALS = ('haze', 'gold', 'silver', 'thread', 'star', 'cloud', 'sky')
HOURS = (
    {'name': 'Night', 'sun': 0.0, 'moon': 1.0, 'stars': 1.0, 'mist': 0.10,
     'sky': _lab('060818', '0e1538', '262a63'), 'haze': _lab('6f8fe0', '4c66b8', '3a4a96'),
     'gold': _lab('b9783f', '8a4a2c', '5e2b28'), 'silver': _lab('f7faff', 'c3d3f2', '7f97d6'),
     'thread': _lab('8a86b0', 'a3b0dc', 'cfdaf8'), 'star': _lab('fff3cf', 'dfe8ff', '9db4f0'), 'cloud': _lab('8d9fd8', '6474b8', '39437f')},
    {'name': 'Dawn', 'sun': 0.62, 'moon': 0.45, 'stars': 0.45, 'mist': 0.34,
     'sky': _lab('171236', '4a2558', 'a84a5c'), 'haze': _lab('b56a9a', 'ff9a86', 'ffc08a'),
     'gold': _lab('ffe9b8', 'ffab66', 'e0584e'), 'silver': _lab('eadff2', 'b9a3d4', '7f69a8'),
     'thread': _lab('ffc9a0', 'e8a0a8', 'b79ad0'), 'star': _lab('ffe6d0', 'f0c0d0', 'b090c8'), 'cloud': _lab('ffd9c0', 'f09a94', '9a5078')},
    {'name': 'Day', 'sun': 1.0, 'moon': 0.0, 'stars': 0.10, 'mist': 0.16,
     'sky': _lab('0a2a66', '14508f', '3d8aa6'), 'haze': _lab('ffd977', 'e8d9a0', 'fff0c0'),
     'gold': _lab('ffeeb0', 'ffcf4a', 'f58420'), 'silver': _lab('9fc4e0', '78a5cc', '5689b8'),
     'thread': _lab('ffe6a0', 'dfe6c8', 'a9cfe0'), 'star': _lab('fff2b8', 'ffe08a', 'cfe4f0'), 'cloud': _lab('ffffff', 'e2f0f2', '9cc6d4')},
    {'name': 'Dusk', 'sun': 0.45, 'moon': 0.62, 'stars': 0.55, 'mist': 0.38,
     'sky': _lab('180b2e', '561a48', 'b84a35'), 'haze': _lab('9a4a8a', 'ff7a4c', 'ffa850'),
     'gold': _lab('ffdc94', 'ff8440', 'bf3440'), 'silver': _lab('efe6f8', 'b3a0dc', '7560b0'),
     'thread': _lab('ffb870', 'd890a0', 'b8a4e0'), 'star': _lab('ffdcb0', 'e8b8e0', 'a898e8'), 'cloud': _lab('ffb888', 'd8627c', '6e2f66')},
)
LEVELS = ('sun', 'moon', 'stars', 'mist')
_HOLD = 0.55        # part of an hour spent still before it turns into the next


def smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def moment(hour: float) -> dict:
    """Everything at ``hour`` (0 night, 1 dawn, 2 day, 3 dusk, and around):
    levels as floats and materials as OKLab ramps."""
    i = int(np.floor(hour))
    a, b = HOURS[i % 4], HOURS[(i + 1) % 4]
    t = float(smooth((hour - i - _HOLD) / (1 - _HOLD)))
    return {'name': (a if t < 0.5 else b)['name'],
            **{k: a[k] + (b[k] - a[k]) * t for k in LEVELS + MATERIALS}}


def tinted(now: dict, accent) -> dict:
    """The same light in the desktop's colors: the accent takes the sun and
    the sky, a paler neighbor across the wheel takes the moon."""
    _, a, b = to_lab(accent)
    chroma = max(0.05, float(np.hypot(a, b)))
    hue = np.arctan2(b, a)
    out = dict(now)
    for name, turn, amount in (('sky', 0.0, 0.75), ('haze', 0.0, 0.9), ('gold', 0.0, 1.0), ('silver', 2.6, 0.45),
                               ('thread', 0.35, 0.6), ('star', 0.0, 0.35), ('cloud', 0.35, 0.55)):
        ramp = now[name].copy()
        c = chroma * amount * np.array([0.45, 0.85, 1.0])
        ramp[:, 1], ramp[:, 2] = c * np.cos(hue + turn), c * np.sin(hue + turn)
        out[name] = ramp
    return out


def ramp(lab, size: int = 64):
    """A three-color ramp as ``size`` RGB steps."""
    t = np.linspace(0, 2, size)
    return from_lab(np.stack([np.interp(t, (0, 1, 2), lab[:, k]) for k in range(3)], 1)).astype(np.float32)
