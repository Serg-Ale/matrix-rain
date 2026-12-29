"""Horizon mode — the sun and the moon of an old engraving, living a slow day.

The light moves between them. By day the sun is awake, its flames long and its
gold bright, while the moon sleeps pale in the blue; at night the moon opens
its eyes and the sun is an ember. On tall screens (two stacked monitors) the
sun keeps the upper half and the moon the lower, with the horizon on the seam;
on ordinary ones they stand side by side.

Needs numpy and Pillow; without them the mode only says so.
"""

import math
import os
import random
import time

from core.charset import HALF_WIDTH_KATAKANA

from .base import Mode

try:
    import numpy as np

    from core import celestial, daylight, dots
except ImportError:
    np = None

DOT_ASPECT = 1.147          # height of a dot over its width in common terminal fonts
SEAM = 0.494                # where two stacked monitors meet, as a share of the height
TALL = 0.72                 # height over width from which the bodies are stacked
HOUR_SECONDS = 48.0         # at the default speed
HAZE, GOLD, SILVER, THREAD, STAR, CLOUD = range(6)
TAU = 2 * math.pi


def solid_dots(env=None) -> bool:
    """Whether the terminal is known to draw octants (Unicode 16) itself."""
    env = os.environ if env is None else env
    return any(name in env.get('TERM', '') for name in ('kitty', 'ghostty', 'foot'))


class HorizonMode(Mode):
    name = 'horizon'

    def __init__(self):
        self.hour = 0.62        # opens on the night about to break
        self.clock = 0.0
        self.solid = solid_dots()
        self._goal = None
        self._stamp = None
        self._size = None
        self._tint = None

    def reset(self, app):
        self._size = None

    def skip(self, step: int) -> str:
        """Travel to the next or previous hour; returns its name."""
        base = self.hour if self._goal is None else self._goal
        self._goal = math.floor(base) + step + (0.0 if step > 0 or base % 1 < 0.6 else 1.0)
        if np is None:
            return 'Needs numpy and Pillow'
        return 'Hour: ' + daylight.HOURS[int(self._goal) % 4]['name']

    def toggle_solid(self) -> str:
        self.solid = not self.solid
        return 'Dots: ' + ('solid blocks' if self.solid else 'braille')

    # -- building ---------------------------------------------------------

    def _build(self, height, width):
        self._size = (height, width)
        c = self.canvas = dots.DotCanvas(height, width)
        rng = np.random.default_rng(7)
        W, H = float(c.dots_w), c.dots_h * DOT_ASPECT
        self.W, self.H = W, H
        self.tall = H / W > TALL
        if self.tall:
            self.seam = round(height * SEAM) * 4 * DOT_ASPECT
            R = min(self.seam * 0.44, W * 0.30)
            self.sun_at, self.moon_at = (W / 2, self.seam * 0.49), (W / 2, self.seam + (H - self.seam) * 0.51)
        else:
            self.seam = round(height * 0.87) * 4 * DOT_ASPECT
            R = min(H * 0.385, W * 0.21)
            self.sun_at, self.moon_at = (W * 0.285, H * 0.47), (W * 0.715, H * 0.47)
        self.R = R = max(12.0, R)
        self.sun_r, self.moon_r = R * 0.53, R * 0.72
        self.seam_dot = int(round(self.seam / DOT_ASPECT))
        self.margin = c.margin = 9 if min(W, H) > 120 else 0
        self._faces, self._phases, self._stars = {}, {}, {}

        # The flames, unrolled, and where each dot around the sun looks them up.
        self._flames = celestial.flame_texture(self.sun_r, R)
        self._flames[-1] = 0        # what a lookup past the tips finds
        w, h = int(R + 4) * 2, int((R + 4) / DOT_ASPECT) * 2
        xs, ys = np.meshgrid(np.arange(w) + 0.5 - w / 2, (np.arange(h) + 0.5 - h / 2) * DOT_ASPECT)
        d = np.hypot(xs, ys)
        self._ray_at = np.flatnonzero((d > self.sun_r) & (d < R + 2))
        self._ray_d = ((d.ravel()[self._ray_at] - self.sun_r) * 4).astype(np.int32)
        self._ray_a = ((np.arctan2(ys, xs) % TAU) / TAU * 4096).astype(np.int32).ravel()[self._ray_at] & 4095
        self._ray_shape = (h, w)

        # What never moves: the card's frame and the line of the horizon.
        p = celestial.Plate(c.dots_w, c.dots_h, DOT_ASPECT)
        p.line([(self.margin, self.seam), (W - self.margin, self.seam)], 1.4)
        if self.margin:
            celestial.frame(p, 3, 3, W - 3, H - 3)
        still = p.dots()
        self._still = still, dots.DotCanvas(height, width).owner
        lit = (still > 0.3).reshape(height, 4, width, 2).any(axis=(1, 3))
        self._still[1][lit] = THREAD

        # Clouds: far and slow, then near; mirrored under the line when tall.
        self._clouds = []
        for side in (-1, 1):
            for at, size, drift, speed in ((0.36, 0.13, 0.030, 0.11), (0.10, 0.23, 0.018, 0.07), (0.245, 0.15, 0.026, 0.09)):
                if at == 0.36 and not self.tall:
                    continue
                for up in (1, -1) if self.tall else (1,):
                    art = celestial.cloud(min(W * size, H * 0.42), DOT_ASPECT, up, -side)
                    self._clouds.append((art, W / 2 + side * W * (0.5 - at), W * drift, speed, side * 1.3 + at * 9, up))

        # Dust and stars, thinner near the bodies.
        n = int(W * H / 130)
        spots = rng.uniform((0, 0), (W, H), (16, 2))
        x, y = np.where(rng.random((n, 1)) < 0.7, rng.normal(spots[rng.integers(0, 16, n)], H * 0.075), rng.uniform((0, 0), (W, H), (n, 2))).T
        keep = (self._clear(x, y) > rng.random(n)) & (x > self.margin) & (x < W - self.margin) & (y > self.margin) & (y < H - self.margin)
        x, y = x[keep], y[keep]
        self._dust = x, y, rng.random(x.size) ** 0.7, rng.uniform(0.4, 1.9, x.size), rng.random(x.size) * TAU, rng.random(x.size) < 0.10
        self._sparks = []
        for _ in range(int(W * H / 5200)):
            x, y = rng.uniform((16, 16), (W - 16, H - 16)) if min(W, H) > 60 else (0, 0)
            if self._clear(x, y) > 0.55:
                self._sparks.append((x, y, float(rng.uniform(3.5, 9)), int(rng.choice((4, 4, 8, 5))), float(rng.uniform(0.3, 1.1)), float(rng.random() * TAU)))

        # Garlands from the frame: x0, x1, drop, hanging (where, length, size, points).
        long = H * (0.09 if self.tall else 0.13)
        self._garlands = [(0.03, 0.25, long, ((0.30, 0.45, 6, 4), (0.52, 0.8, 7, 8), (0.76, 0.3, 5, 5))),
                          (0.75, 0.97, long, ((0.24, 0.3, 5, 5), (0.48, 0.8, 7, 8), (0.70, 0.45, 6, 4)))]
        if self.tall:
            self._garlands += [(0.14, 0.36, long * 1.35, ((0.40, 0.5, 6, 4), (0.68, 0.9, 6, 8))),
                               (0.64, 0.86, long * 1.35, ((0.32, 0.9, 6, 8), (0.60, 0.5, 6, 4)))]

        # Where each cell sits on its material's color ramp.
        cy, cx = np.mgrid[0:height, 0:width].astype(np.float32)
        cx, cy = (cx + 0.5) * 2, (cy + 0.5) * 4 * DOT_ASPECT
        self._cells = cx, cy
        ds, dm = np.hypot(cx - self.sun_at[0], cy - self.sun_at[1]), np.hypot(cx - self.moon_at[0], cy - self.moon_at[1])
        across = cy / H if self.tall else cx / W
        gap = np.abs(cy - self.seam)
        reach = max(1.0, self.seam if self.tall else self.seam * 0.9)
        self._ramp_at = np.stack([
            1 - gap / reach, (ds - self.sun_r * 0.55) / (R - self.sun_r * 0.55), (dm - self.moon_r * 0.5) / (R * 1.05 - self.moon_r * 0.5),
            across, rng.random(cx.shape), 1 - gap / (min(W * 0.23, H * 0.42) * 0.42)]).clip(0, 0.999)
        self._sky_at = (1 - gap / reach).clip(0, 1) ** 1.5
        self._sky_at[cy > self.seam] *= 1.0 if self.tall else 0.55
        self._glow_sun, self._glow_moon = np.exp(-((ds / (R * 1.15)) ** 2)), np.exp(-((dm / (R * 1.15)) ** 2))

        # Rings of stippled light: distance of every dot to each body.
        dy, dx = np.mgrid[0:c.dots_h, 0:c.dots_w].astype(np.float32)
        dy *= DOT_ASPECT
        self._rings = []
        for bx, by in (self.sun_at, self.moon_at):
            d = np.hypot(dx - bx, dy - by)
            fall = np.exp(-((d - R) / (R * 0.95)).clip(0)) * (d > R * 1.03) * smoothstep(d / R, 1.03, 1.25)
            self._rings.append((((d / R * 190).astype(np.int32) & 255).astype(np.uint8), fall.astype(np.float32)))
        self._mist = (np.exp(-np.abs(dy - self.seam) / (H * 0.07)) * (0.65 + 0.35 * np.sin(dx / W * 23 + np.sin(dy / H * 40) * 1.6))).astype(np.float32)
        self._colors_at = None

    def _clear(self, x, y):
        """0 beside the bodies, 1 in open sky."""
        d = np.minimum(np.hypot(x - self.sun_at[0], y - self.sun_at[1]), np.hypot(x - self.moon_at[0], y - self.moon_at[1]))
        return ((d - self.R * 1.08) / (self.R * 0.5)).clip(0, 1)

    # -- pieces -----------------------------------------------------------

    def _put(self, art, x, y, material, **clip):
        """Stamp a sprite centered at a point given in square units."""
        light, mask = art
        self.canvas.stamp(light, mask, int(round(x - light.shape[1] / 2)), int(round(y / DOT_ASPECT - light.shape[0] / 2)),
                          material, **clip)

    def _star(self, x, y, size, points, material=STAR, down=False, **clip):
        size = max(1, round(size))
        key = size, points, down
        if key not in self._stars:
            n = int(size + 1) * 2
            p = celestial.Plate(n + 1, int(n / DOT_ASPECT) | 1, DOT_ASPECT)
            celestial.star(p, p.w / 2, p.h * DOT_ASPECT / 2, size, points, 0.42 if points == 5 else 0.18, math.pi if down else 0)
            art = p.dots()
            self._stars[key] = art, (art > 0.3).astype(np.float32)
        self._put(self._stars[key], x, y, material, **clip)

    def _face(self, which, lids, gaze):
        lids = round(lids * 5) / 5
        gaze = round(gaze * 2) / 2 if lids > 0.5 else 0.0
        key = which, lids, gaze
        if key not in self._faces:
            r = self.sun_r if which == 'sun' else self.moon_r
            n = int(r + 7) * 2
            p, cover = (celestial.Plate(n, int(n / DOT_ASPECT / 2) * 2, DOT_ASPECT) for _ in range(2))
            x, y = p.w / 2, p.h * DOT_ASPECT / 2
            (celestial.sun_disc if which == 'sun' else celestial.moon)(p, x, y, r, lids, gaze)
            cover.disc(x, y, r + 5)
            self._faces[key] = p.dots(), cover.dots()
        return self._faces[key]

    def _phase(self, age):
        """A small moon at a point of its month, 0..1 from new to new."""
        k = int(age * 28) % 28
        if k not in self._phases:
            r = max(4.0, self.R * 0.095)
            n = int(r + 6) * 2
            p, cover = (celestial.Plate(n, int(n / DOT_ASPECT / 2) * 2, DOT_ASPECT) for _ in range(2))
            x, y = p.w / 2, p.h * DOT_ASPECT / 2
            lit = (1 - math.cos(k / 28 * TAU)) / 2
            p.line(celestial.arc(x, y, r), 0.9)
            if lit > 0.02:
                celestial.phase(p, x, y, r, lit, 1 if k < 14 else -1)
            cover.disc(x, y, r + 4.5)
            self._phases[k] = p.dots(), cover.dots()
        return self._phases[k]

    def _draw_flames(self, x, y, energy, top, bottom):
        t = self.clock
        rows, columns = self._flames.shape
        length = self.R - self.sun_r
        d = np.arange(self._ray_d.max() + 1) / 4 / length       # 0 at the disc, 1 at the tips
        grown = 0.66 + 0.34 * energy + 0.025 * math.sin(t * 1.1)
        near = np.minimum(d / grown * length * 4, rows - 1).astype(np.int32)
        a = np.arange(512) / 512 * TAU
        swing = (0.018 + 0.030 * energy) * (d ** 1.3)[:, None]
        wave = d[:, None] * 5.0 - t * 1.9
        bend = swing * (np.sin(wave) * np.cos(3 * a) + np.cos(wave) * np.sin(3 * a)
                        + 0.5 * (np.sin(wave * 0.7) * np.cos(7 * a) + np.cos(wave * 0.7) * np.sin(7 * a)))
        turn = ((bend + t * 0.012) / TAU * columns).astype(np.int32)
        light, mask = np.zeros(self._ray_shape, np.float32), np.zeros(self._ray_shape, np.float32)
        light.ravel()[self._ray_at] = self._flames[near[self._ray_d], (self._ray_a + turn[self._ray_d, self._ray_a >> 3]) & (columns - 1)]
        mask.ravel()[self._ray_at] = self._ray_d < 4 * grown * length
        self._put((light, mask), x, y, GOLD, top=top, bottom=bottom)

    def _draw_halo(self, x, y, energy, top, bottom):
        k = np.arange(48)
        a = k * TAU / 48 + self.clock * 0.02
        rank = np.where(k % 4 == 0, 1.0, np.where(k % 2 == 0, 0.66, 0.42))
        pulse = 0.5 + 0.5 * np.sin(k * TAU / 48 * 4 - self.clock * 1.1)
        start = self.moon_r + 8
        end = start + (self.R * 1.03 - start) * rank * (0.25 + 0.75 * energy) * (0.8 + 0.2 * pulse)
        s = np.arange(start, self.R * 1.05, 0.8)[:, None]
        on = s <= end
        px, py = x + s * np.cos(a), (y + s * np.sin(a)) / DOT_ASPECT
        self.canvas.plot(px[on], py[on], SILVER, top=top, bottom=bottom)
        tip = np.flatnonzero(k % 2 == 0)
        for ox, oy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            self.canvas.plot(x + (end[tip] + 5) * np.cos(a[tip]) + ox, (y + (end[tip] + 5) * np.sin(a[tip])) / DOT_ASPECT + oy, SILVER, top=top, bottom=bottom)

    def _draw_orbits(self, x, y, turn, top, bottom):
        for q, speed, start in ((1.20, 0.055, 0.6), (1.42, -0.034, 3.8)):
            r = self.R * q
            a = np.arange(int(TAU * r / 6)) / int(TAU * r / 6) * TAU + self.clock * speed * turn
            self.canvas.plot(x + r * np.cos(a), (y + r * np.sin(a)) / DOT_ASPECT, THREAD, top=top, bottom=bottom)
            for k in range(3):
                b = start + self.clock * speed * turn * 2.2 + k * TAU / 3
                self._star(x + r * math.cos(b), y + r * math.sin(b), 2, 8, THREAD, top=top, bottom=bottom)

    def _draw_motes(self, x, y, energy, falling, top, bottom):
        """Sparks thrown out by the sun; silver that drips from the moon."""
        n = int(110 * energy)
        if n < 1:
            return
        k = np.arange(n)
        seed = (k * 0.61803) % 1
        life = (self.clock * (0.055 + 0.05 * seed) + (k * 0.7548) % 1) % 1
        if falling:
            px = x + (seed * 2 - 1) * self.R * 1.05 + 4 * np.sin(life * 9 + k)
            py = y + self.R * (0.55 + life * 1.1) * (1 - 0.25 * np.abs(seed * 2 - 1))
        else:
            a = seed * TAU + 0.5 * np.sin(life * 3 + k)
            r = self.R * (0.96 + 0.75 * life)
            px, py = x + r * np.cos(a), y + r * np.sin(a)
        fresh = life < 0.35 + 0.65 * ((k * 0.37) % 1)
        for tail in (0, 1) if falling else (0,):
            self.canvas.plot(px[fresh], py[fresh] / DOT_ASPECT - tail, SILVER if falling else GOLD, top=top, bottom=bottom)

    def _draw_sky(self, stars):
        x, y, rank, speed, phase, big = self._dust
        on = rank * 0.9 + 0.1 * np.sin(phase * 3) < 0.12 + 0.88 * stars
        on &= np.sin(phase + self.clock * speed) > -0.45
        px, py = x[on], y[on] / DOT_ASPECT
        self.canvas.plot(px, py, STAR)
        b = big[on]
        for ox, oy in ((1, 0), (0, 1), (1, 1)):
            self.canvas.plot(px[b] + ox, py[b] + oy, STAR)
        for i, (x, y, size, points, speed, phase) in enumerate(self._sparks):
            size *= (0.25 + 0.75 * stars) * (0.72 + 0.28 * math.sin(phase + self.clock * speed * 1.6))
            if size > 1.6:
                self._star(x, y, size, points)

    def _draw_garlands(self):
        t = self.clock
        f = np.linspace(0, 1, max(12, int(self.W * 0.22 / 3.9)))
        for side in (1, -1) if self.tall else (1,):
            edge = self.margin if side > 0 else self.H - self.margin
            for i, (x0, x1, drop, hangs) in enumerate(self._garlands):
                sway = math.sin(t * 0.55 + i * 1.7 + side) * drop * 0.10

                def on_thread(f, x0=x0, x1=x1, drop=drop, sway=sway):
                    slack = 4 * f * (1 - f)
                    return self.W * (x0 + (x1 - x0) * f) + sway * slack, edge + side * drop * slack

                x, y = on_thread(f)
                self.canvas.plot(x, y / DOT_ASPECT, THREAD)
                self.canvas.plot(x[::4] + 1, y[::4] / DOT_ASPECT, THREAD)
                for at, length, size, points in hangs:
                    x, y = on_thread(at)
                    length *= drop
                    lean = 0.13 * math.sin(t * 0.9 + at * 9 + i + side)
                    s = np.arange(0, length, 4.6)
                    self.canvas.plot(x + s * lean, (y + side * s) / DOT_ASPECT, THREAD)
                    size = min(size, self.R * 0.09 + 1)
                    self._star(x + length * lean, y + side * (length + size), size, points, THREAD, side < 0)

    def _draw_phases(self):
        month = self.clock / 90
        if self.tall:
            for body, v in ((self.sun_at, -1), (self.moon_at, 1)):
                for side in (-1, 1):
                    for i, angle in enumerate((-17, 8, 32)):
                        a = math.radians(angle)
                        r = 1.66 * self.R
                        self._put(self._phase(month + (i * v * side) / 7 + (0.5 if side > 0 else 0.0)), body[0] + side * r * math.cos(a),
                                  body[1] + 0.92 * v * r * math.sin(a) + 2 * math.sin(self.clock * 0.5 + i), SILVER)
        else:
            for i in range(5):
                self._put(self._phase(month + i / 6), self.W / 2, self.H * (0.17 + 0.145 * i) + 2 * math.sin(self.clock * 0.5 + i), SILVER)

    def _meteor(self, app, stars):
        """Now and then a star falls, written in the rain's own alphabet."""
        t = self.clock / 11.0
        n, t = int(t), (t % 1) * 7
        rnd = random.Random(n)
        if stars < 0.3 or t > 1.4:
            return
        lower = self.tall and rnd.random() < 0.5
        way = rnd.choice((-1, 1))
        x0 = app.width * (rnd.uniform(0.04, 0.2) if way > 0 else rnd.uniform(0.8, 0.96))
        y0 = app.height * ((SEAM + 0.06 if lower else 0.05) + rnd.uniform(0.0, 0.06))
        head = t * app.width * 0.17
        for k in range(16):
            d = head - k
            x, y = int(x0 + way * d), int(y0 + d * 0.36)
            cx, cy = x * 2.0, y * 4 * DOT_ASPECT
            if d < 0 or t > 1.0 and k < (t - 1) * 40 or not 6 < x < app.width - 6 or not 3 < y < app.height - 3 or self._clear(cx, cy) < 0.3:
                continue
            tone = self._table[STAR][8] * (1 - k / 17) ** 0.8 + self._sky[y, x] * (1 - (1 - k / 17) ** 0.8)
            app.add_char(y, x, rnd.choice(HALF_WIDTH_KATAKANA), (tuple(int(v) for v in tone), False, False))

    # -- light ------------------------------------------------------------

    def _light(self, now, sun, moon):
        """Turn materials into ink, and the sky into background."""
        self._table = np.stack([daylight.ramp(now[name]) for name in daylight.MATERIALS])
        cx, cy = self._cells
        at = (self._ramp_at * 64).astype(np.int32)
        owner = self.canvas.owner
        ink = self._table[owner, np.take_along_axis(at, owner[None].astype(np.int64), 0)[0]]

        # Foil catching the light: a gleam crosses each body from time to time.
        for (x, y), material, level, wait in ((self.sun_at, GOLD, sun, 9.0), (self.moon_at, SILVER, moon, 12.0)):
            u = ((cx - x) * 0.8 + (cy - y) * 0.6) / self.R
            front = (self.clock % wait) / wait * 5.0 - 1.6
            shine = np.exp(-(((u - front) / 0.16) ** 2)) * (0.20 + 0.35 * level) * (owner == material)
            ink += (255 - ink) * shine[..., None]

        # The sky repaints slowly: a few times a second is enough.
        if self._colors_at is None or self.clock - self._colors_at > 0.3 or self.clock < self._colors_at:
            self._colors_at = self.clock
            sky = self._table[6][(self._sky_at * 63).astype(np.int32)]
            glow = (self._glow_sun * (0.05 + 0.20 * sun))[..., None] * self._table[GOLD][34]
            sky = sky + glow + (self._glow_moon * (0.03 + 0.20 * moon))[..., None] * self._table[SILVER][34]
            self._sky = sky
            self._backs = dots.pack(sky, 4)
        return dots.pack(ink, 8), self._backs

    def _haze(self, now, sun, moon):
        haze = self._mist * float(now['mist'])
        wave = 0.5 + 0.5 * np.sin(np.arange(256) / 256 * TAU)
        wave = (wave ** 3).astype(np.float32)
        for (rings, fall), level, speed in zip(self._rings, (sun, moon), (30, 18)):
            if level > 0.08:
                shift = int(self.clock * speed) & 255
                haze = haze + np.roll(wave, shift)[rings] * fall * (0.24 * level)
        return haze

    def _awake(self, level, seed):
        """How open the eyes are, blinks included, and where they look."""
        lids = float(daylight.smooth((level - 0.38) / 0.3))
        beat = (self.clock + seed) % 7.3
        if beat < 0.36:
            lids *= abs(beat - 0.18) / 0.18
        return lids, math.sin((self.clock + seed) * 0.23) * 1.4

    def _advance(self, app):
        now = time.monotonic()
        step = 0.0 if self._stamp is None else min(0.2, now - self._stamp)
        self._stamp = now
        self.tick(step * (0.3 + 1.4 * app.base_speed))

    def tick(self, seconds: float):
        self.clock += seconds
        if self._goal is None:
            self.hour += seconds / HOUR_SECONDS
        else:           # asked for another hour: get there in a few seconds
            left = self._goal - self.hour
            self.hour += math.copysign(min(abs(left), seconds * 0.45), left)
            if abs(self._goal - self.hour) < 1e-6:
                self._goal = None

    def render(self, app):
        if np is None:
            text = 'Horizon needs numpy and Pillow (pacman -S python-numpy python-pillow)'
            app.draw_text(app.height // 2, max(0, (app.width - len(text)) // 2), text)
            return
        if self._size != (app.height, app.width):
            self._build(app.height, app.width)
        self._advance(app)
        now = daylight.moment(self.hour)
        if app.follow_accent:
            now = daylight.tinted(now, app.follow_accent)
        if app.follow_accent != self._tint:
            self._tint, self._colors_at = app.follow_accent, None
        sun, moon, stars = float(now['sun']), float(now['moon']), float(now['stars'])

        c = self.canvas
        c.load(*self._still)
        above = {'top': 0, 'bottom': self.seam_dot}
        below = {'top': self.seam_dot + 1, 'bottom': c.dots_h} if self.tall else above
        # Asleep, a body sinks toward the horizon; awake it floats, breathing.
        sx, sy = self.sun_at
        mx, my = self.moon_at
        sy += self.R * (0.20 * (1 - daylight.smooth(sun * 1.6)) + 0.012 * math.sin(self.clock * 0.7))
        my += self.R * ((-0.20 if self.tall else 0.20) * (1 - daylight.smooth(moon * 1.6)) + 0.012 * math.sin(self.clock * 0.6 + 2))

        self._draw_sky(stars * min(1.0, app.density / 7))
        self._draw_orbits(sx, sy, 1, **above)
        self._draw_orbits(mx, my, -1, **below)
        self._draw_garlands()
        self._draw_phases()
        self._draw_motes(sx, sy, sun, False, **above)
        self._draw_motes(mx, my, moon, True, **below)
        self._draw_flames(sx, sy, sun, **above)
        self._draw_halo(mx, my, moon, **below)
        self._put(self._face('sun', *self._awake(sun, 0.0)), sx, sy, GOLD, **above)
        self._put(self._face('moon', *self._awake(moon, 3.1)), mx, my, SILVER, **below)
        for (light, mask), x, drift, speed, phase, up in self._clouds:
            x += drift * math.sin(self.clock * speed + phase)
            h = light.shape[0]
            c.stamp(light, mask, int(round(x - light.shape[1] / 2)), self.seam_dot - h if up > 0 else self.seam_dot + 1, CLOUD)

        masks = c.masks(self._haze(now, sun, moon))
        inks, backs = self._light(now, sun, moon)
        self._meteor(app, stars)
        app.screen.set_layer(dots.Layer(masks, inks, backs, c.owner > 0 if self.solid else None))


def smoothstep(x, lo, hi):
    return daylight.smooth((x - lo) / (hi - lo))
