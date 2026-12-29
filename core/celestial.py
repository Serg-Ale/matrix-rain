"""Celestial engravings for the Horizon mode: fine light lines on a dark sky.

A flaming sun and a crescent moon with sleeping faces, moon phases, garlands
of beads, swirling clouds and a card frame. Everything is drawn in square
units one dot wide, enlarged with Pillow, then averaged down to braille dots.
"""

import math

import numpy as np
from PIL import Image, ImageDraw

_SS = 4
TAU = 2 * math.pi


def curve(points, steps=12):
    """A smooth line through the points (Catmull-Rom)."""
    p = np.array([points[0], *points, points[-1]], float)
    t = np.linspace(0, 1, steps, endpoint=False)[:, None]
    out = [0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)
           for a, b, c, d in zip(p, p[1:], p[2:], p[3:])]
    return np.vstack(out + [p[-1:]])


def arc(x, y, r, a0=0.0, a1=TAU, n=None):
    a = np.linspace(a0, a1, n or max(12, int(abs(a1 - a0) * r)))
    return np.stack([x + r * np.cos(a), y + r * np.sin(a)], 1)


class Plate:
    """``width x height`` dots; ``aspect`` is a dot's height over its width."""

    def __init__(self, width, height, aspect):
        self.w, self.h, self.aspect = width, height, aspect
        self.image = Image.new('L', (width * _SS, int(height * aspect * _SS)), 0)
        self.draw = ImageDraw.Draw(self.image)

    def fill(self, points, value=255):
        self.draw.polygon([(x * _SS, y * _SS) for x, y in points], fill=value)

    def disc(self, x, y, r, value=255):
        self.draw.ellipse([(x - r) * _SS, (y - r) * _SS, (x + r) * _SS, (y + r) * _SS], fill=value)

    def line(self, points, width=1.2, value=255, taper=False):
        p = np.asarray(points, float)
        seg = np.hypot(*np.diff(p, axis=0).T)
        s = np.concatenate([[0], np.cumsum(seg)])
        if s[-1] == 0:
            return
        n = max(2, int(s[-1] * _SS / 1.5))
        at = np.linspace(0, s[-1], n)
        xs, ys = np.interp(at, s, p[:, 0]) * _SS, np.interp(at, s, p[:, 1]) * _SS
        r = np.full(n, width * _SS / 2)
        if taper:
            r *= 0.4 + 0.6 * np.sin(np.linspace(0, math.pi, n)) ** 0.7
        for x, y, q in zip(xs.tolist(), ys.tolist(), r.tolist()):
            self.draw.ellipse((x - q, y - q, x + q, y + q), fill=value)

    def beads(self, points, gap=5.0, r=0.8, value=255):
        p = np.asarray(points, float)
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        for d in np.arange(0, s[-1], gap):
            self.disc(np.interp(d, s, p[:, 0]), np.interp(d, s, p[:, 1]), r, value)

    def dots(self):
        return np.asarray(self.image.resize((self.w, self.h), Image.Resampling.BOX), np.float32) / 255


def star(p, x, y, r, points=4, waist=0.16, turn=0.0, value=255):
    a = np.arange(points * 2) * math.pi / points - math.pi / 2 + turn
    q = np.where(np.arange(points * 2) % 2, r * waist, r)
    if points == 8:
        q[2::4] *= 0.55
    p.fill(np.stack([x + q * np.cos(a), y + q * np.sin(a)], 1), value)


def spiral(p, x, y, r, side, width, value, turns=1.7):
    t = np.linspace(0, 1, 60)
    a = t * turns * TAU
    p.line(np.stack([x + side * r * (1 - t) * np.cos(a), y + r * (1 - t) * np.sin(a)], 1), width, value)


def flames(p, x, y, r, reach, turn=0.0, count=20):
    """Engraved flames around a disc of radius r, ending at ``reach``."""
    length = reach - r
    t = np.linspace(0, 1, 36)

    def place(a, along, off):
        c, s = math.cos(a), math.sin(a)
        d = r + 3 + along * length
        return np.stack([x + d * c - off * s, y + d * s + off * c], 1)

    fine = r > 45
    for k in range(count):          # spears behind the flames
        a = turn + (k + 0.5) * TAU / count
        half = r * 0.12 * (1 - t)
        body = np.vstack([place(a, t * 0.56, half), place(a, t * 0.56, -half)[::-1]])
        p.fill(body, 0)
        p.line(body, 1.1)
        if fine:
            p.line(place(a, t[:26] * 0.56, half[:26] * 0), 0.9)
    for k in range(count):
        a = turn + k * TAU / count
        long = 1.0 if k % 2 == 0 else 0.84
        bend = r * 0.115 * np.sin(t * 1.55 * TAU * 0.92) * np.minimum(1, t * 3) * (1 - 0.35 * t)
        half = r * 0.150 * (1 - t) ** 0.72 * (1 + 0.15 * np.sin(t * math.pi))
        edge = [place(a, t * long, bend + half), place(a, t * long, bend - half)]
        body = np.vstack([edge[0], edge[1][::-1]])
        p.fill(body, 0)
        p.line(body, 1.35)
        for f, end in ((-0.42, 24), (0.05, 30), (0.5, 21)) if fine else ():     # engraved along the flame
            p.line(place(a, t[:end] * long, (bend + f * half)[:end]), 0.8)


def _eye(p, lid, low, iris, size, width):
    """An open eye in ink: the iris shows only between the lids."""
    lid, low = curve(lid), curve(low)
    shape = Image.new('L', p.image.size, 0)
    ImageDraw.Draw(shape).polygon([(a * _SS, b * _SS) for a, b in np.vstack([lid, low[::-1]])], fill=255)
    ball = p.image.copy()
    face, p.image, p.draw = p.image, ball, ImageDraw.Draw(ball)
    p.disc(*iris, size, 0)
    p.disc(*iris, size * 0.62, 255)
    p.disc(*iris, size * 0.36, 0)
    face.paste(ball, (0, 0), shape)
    p.image, p.draw = face, ImageDraw.Draw(face)
    p.line(low, width * 0.5, 0, True)
    p.line(lid, width, 0, True)


def sun_disc(p, x, y, r, lids=0.0, gaze=0.0):
    p.line(arc(x, y, r + 3.6), 1.2)
    p.disc(x, y, r)
    sun_face(p, x, y, r, lids, gaze)


def sun_face(p, x, y, r, lids=0.0, gaze=0.0):
    """``lids`` 0 is asleep, 1 awake; ``gaze`` -1..1 is where it looks."""
    def line(pts, w=1.0, taper=True):
        p.line(curve([(x + a * r, y + b * r) for a, b in pts]), max(1.0, w * r / 58), 0, taper)

    for s in (-1, 1):
        # Brow running down into a slim nose.
        line([(s * 0.60, -0.17), (s * 0.44, -0.29), (s * 0.24, -0.27), (s * 0.115, -0.13), (s * 0.075, 0.05), (s * 0.085, 0.17)], 1.45)
        line([(s * 0.085, 0.15), (s * 0.125, 0.205), (s * 0.075, 0.24), (s * 0.03, 0.232)], 1.3)
        # Sleeping eyes: a lid, its crease, and lashes.
        low = [(s * 0.175, -0.025), (s * 0.25, 0.045), (s * 0.36, 0.06), (s * 0.47, 0.025), (s * 0.54, -0.045)]
        if lids > 0.1:
            up = [(a, b - lids * k) for (a, b), k in zip(low, (0, 0.125, 0.150, 0.110, 0))]
            _eye(p, [(x + a * r, y + b * r) for a, b in up], [(x + a * r, y + b * r) for a, b in low],
                 (x + (s * 0.35 + gaze * 0.06) * r, y - 0.015 * r), 0.083 * r, max(1.2, 1.9 * r / 58))
        else:
            line(low, 2.1)
        raised = 0.035 * lids
        line([(s * 0.20, -0.09 - raised), (s * 0.31, -0.15 - raised), (s * 0.44, -0.135 - raised), (s * 0.52, -0.09 - raised)], 1.0)
        for ax, ay, dx in () if lids > 0.6 else ((0.27, 0.055, -0.01), (0.345, 0.065, 0.005), (0.42, 0.05, 0.025), (0.49, 0.015, 0.045)):
            line([(s * ax, ay), (s * (ax + dx), ay + 0.075)], 1.0, False)
        spiral(p, x + s * 0.50 * r, y + 0.30 * r, 0.125 * r, s, max(1.0, r / 60), 0)
        line([(s * 0.90, -0.12), (s * 0.915, 0.10), (s * 0.84, 0.36), (s * 0.70, 0.58)], 1.0)
        line([(s * 0.83, 0.12), (s * 0.79, 0.32), (s * 0.68, 0.49)], 0.9)
    # Small bow-shaped lips.
    p.fill([(x + a * r, y + b * r) for a, b in curve(
        [(-0.19, 0.425), (-0.07, 0.372), (0, 0.392), (0.07, 0.372), (0.19, 0.425), (0.08, 0.505), (0, 0.518), (-0.08, 0.505), (-0.19, 0.425)])], 0)
    if r > 50:
        p.line(curve([(x + a * r, y + b * r) for a, b in ((-0.15, 0.427), (-0.05, 0.437), (0, 0.430), (0.05, 0.437), (0.15, 0.427))]), 0.9, 210)
    line([(-0.07, 0.60), (0, 0.625), (0.07, 0.60)], 1.0)
    # Forehead: a jewel under a small arc of beads.
    star(p, x, y - 0.52 * r, 0.15 * r, 4, 0.30, value=0)
    for k in range(-3, 4):
        if k:
            a = -math.pi / 2 + k * 0.24
            p.disc(x + 0.78 * r * math.cos(a), y + 0.78 * r * math.sin(a), 0.026 * r + 0.2, 0)


_PROFILE = [(-0.52, -0.854), (-0.20, -0.79), (0.04, -0.61), (0.125, -0.42), (0.115, -0.29), (0.145, -0.20), (0.085, -0.08), (-0.01, 0.035), (-0.045, 0.075),
            (-0.01, 0.105), (0.085, 0.115), (0.09, 0.15), (0.035, 0.195), (0.045, 0.222), (0.10, 0.238), (0.05, 0.262), (0.055, 0.30), (0.125, 0.335),
            (0.10, 0.385), (0.075, 0.44), (0.115, 0.51), (0.15, 0.57), (0.03, 0.71), (-0.20, 0.82), (-0.52, 0.854)]


def moon(p, x, y, r, lids=0.0, gaze=0.0):
    """A crescent whose inner edge is a sleeping profile, facing left."""
    def at(pts):
        return [(x + a * r, y + b * r) for a, b in pts]

    def line(pts, w=1.0, taper=True):
        p.line(curve(at(pts)), max(1.0, w * r / 80), 0, taper)

    tip = math.atan2(0.854, -0.52)
    p.fill(np.vstack([curve(at(_PROFILE)), arc(x, y, r, tip, -tip)]))
    low = [(0.215, -0.095), (0.27, -0.045), (0.35, -0.04), (0.43, -0.09)]
    if lids > 0.1:
        up = [(a, b - lids * k) for (a, b), k in zip(low, (0, 0.085, 0.080, 0))]
        _eye(p, at(up), at(low), (x + (0.285 + gaze * 0.02) * r, y - 0.082 * r), 0.050 * r, max(1.2, 1.9 * r / 80))
    else:
        line(low, 2.2)
    line([(0.21, -0.155), (0.29, -0.20), (0.38, -0.185), (0.45, -0.135)], 1.0)
    for ax, ay, dx in () if lids > 0.6 else ((0.25, -0.055, -0.025), (0.305, -0.035, -0.008), (0.36, -0.04, 0.012), (0.41, -0.07, 0.03)):
        line([(ax, ay), (ax + dx, ay + 0.065)], 1.0, False)
    line([(0.19, -0.27), (0.29, -0.335), (0.41, -0.315), (0.50, -0.24)], 1.6)
    line([(0.07, 0.095), (0.125, 0.075), (0.12, 0.03), (0.09, 0.01)], 1.2)
    line([(0.09, 0.242), (0.155, 0.24), (0.20, 0.205)], 1.3)
    line([(0.16, 0.54), (0.28, 0.52), (0.42, 0.42)], 1.1)
    spiral(p, x + 0.385 * r, y + 0.135 * r, 0.10 * r, 1, max(1.0, r / 80), 0)
    for q, a0, a1 in ((0.93, -1.95, 1.95), (0.865, -0.95, 1.15), (0.80, -0.62, 0.82), (0.735, -0.30, 0.50)):
        p.line(arc(x, y, q * r, a0, a1), max(1.0, r / 95), 0, True)
    for a, q, size in ((-1.25, 0.72, 0.085), (-0.85, 0.66, 0.05), (1.22, 0.74, 0.07), (-1.62, 0.80, 0.045), (1.62, 0.83, 0.04)):
        star(p, x + q * r * math.cos(a), y + q * r * math.sin(a), size * r, 4, 0.28, value=0)


def phase(p, x, y, r, lit, side):
    """A small moon ``lit`` 0..1, its bright limb on ``side``."""
    a = np.linspace(-math.pi / 2, math.pi / 2, 30)
    limb = np.stack([x + side * r * np.cos(a), y + r * np.sin(a)], 1)
    inner = np.stack([x + side * r * (1 - 2 * lit) * np.cos(a), y + r * np.sin(a)], 1)
    p.fill(np.vstack([limb, inner[::-1]]))
    p.line(arc(x, y, r + 3.2, (0 if side > 0 else math.pi) - 0.9, (0 if side > 0 else math.pi) + 0.9), 1.0, taper=True)


def cloud(width, aspect, up=1, flip=1):
    """A scalloped cloud resting on the horizon: (light, mask). ``up`` -1 is
    its reflection, hanging under the line."""
    lobes = [(-0.51, 0.045, 0.06), (-0.40, 0.10, 0.12), (-0.24, 0.20, 0.155), (-0.03, 0.27, 0.19), (0.19, 0.18, 0.155), (0.36, 0.10, 0.12),
             (0.48, 0.045, 0.07)]
    w, tall = int(width * 1.24), 0.49 * width
    h = int(tall / aspect)
    base = tall if up > 0 else 0
    spots = [(w / 2 + flip * a * width, base - up * b * width, c * width) for a, b, c in lobes]
    ink, cover = Plate(w, h, aspect), Plate(w, h, aspect)
    for cx, cy, r in spots:
        cover.disc(cx, cy, r + 3)
        ink.disc(cx, cy, r)
    for p in (cover, ink):
        p.fill([(spots[0][0], base), *((cx, cy) for cx, cy, _ in spots), (spots[-1][0], base)])
    t = np.linspace(0, 1, 60)
    for cx, cy, r in spots:
        if r >= 5:
            a = up * (-math.pi * 0.95 + t * TAU * 1.55) * flip + (0 if flip > 0 else math.pi)
            q = r * 0.86 * (1 - t * 0.86)
            ink.line(np.stack([cx + q * np.cos(a), cy + q * np.sin(a)], 1), 1.1, 0)
    return ink.dots(), cover.dots()


def frame(p, x0, y0, x1, y1, radius=16):
    for inset, width in ((0, 1.6), (5, 0.9)):
        r = radius - inset * 0.5
        a, b, c, d = x0 + inset, y0 + inset, x1 - inset, y1 - inset
        p.line(np.vstack([arc(c - r, b + r, r, -math.pi / 2, 0), arc(c - r, d - r, r, 0, math.pi / 2),
                          arc(a + r, d - r, r, math.pi / 2, math.pi), arc(a + r, b + r, r, math.pi, 1.5 * math.pi), [(c - r, b)]]), width)


def flame_texture(r, reach, angles=4096):
    """The flames unrolled: rows are quarter dots away from the disc, columns
    are the angle. Waving and turning them is then only a matter of lookup."""
    side = int(2 * reach + 8)
    p = Plate(side, side, 1.0)
    flames(p, side / 2, side / 2, r, reach)
    source = np.asarray(p.image, np.float32) / 255
    d = (r + np.arange(int((reach - r + 3) * _SS)) / _SS)[:, None]
    a = np.arange(angles) * TAU / angles
    xs = ((side / 2 + d * np.cos(a)) * _SS).astype(int)
    ys = ((side / 2 + d * np.sin(a)) * _SS).astype(int)
    sheet = source[np.clip(ys, 0, side * _SS - 1), np.clip(xs, 0, side * _SS - 1)]
    # Averaged over about a dot, so one lookup per dot is enough.
    wide = max(1, round(angles / TAU / (r + reach) * 2 / 2))
    sheet = sum(np.roll(sheet, k, 1) for k in range(-wide, wide + 1)) / (2 * wide + 1)
    return (sum(np.roll(sheet, k, 0) for k in (-1, 0, 1)) / 3).astype(np.float32)
