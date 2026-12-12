#!/usr/bin/env python3
"""Procedural renderer for the 1989 Chevrolet S10 digital dash artwork.

Every element of the real cluster was measured from rectified crops of the
reference photos ("design" units = pixels of 'Digital Dash 01.jpeg') and is
modelled here as a signed-distance shape.  Shapes are rendered with analytic
anti-aliasing, a dim "ghost" state for unlit VFD segments and a two-radius
glow for lit ones. No plastic trim or tinted glass is drawn. The calibrated
instrument groups are fitted without stretching into a 1280x720 black canvas
for the GRID Porsche 911 GT3 Cup display, with the original speedometer,
odometer and bottom-center gear-indicator arrangement.

Outputs (consumed by build_dashboard.py and create_previews.py):
    artwork/bg.png          black background, ghosts and always-lit legends
    artwork/<sprite>.png    transparent state sprites (gauge fills, digits, ...)
    artwork/*_night.png     low-glare equivalents of every image
    artwork/manifest.json   image sizes plus the canvas slot of every sprite

Usage:  python -m src.render_artwork
"""
import json
import math
import os
import time

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(HERE, "artwork")

CANVAS_W, CANVAS_H = 1280, 720
REFERENCE_W, REFERENCE_H = 1708, 960
S = 1.22                       # design px -> canvas px
OX, OY = -218.38, -590.55      # canvas = design * S + (OX, OY)
MARGIN = 20                    # transparent border around sprites (glow room)

FONT_DIRS = (r"C:\Program Files (x86)\SimHub\DashFonts", r"C:\Windows\Fonts")

# Keep the photo's lit colours, but use neutral ghosts on pure black.
CYAN = {"lit": (50, 242, 236), "glow": (30, 210, 220), "ghost": (6, 6, 6), "glass": (0, 0, 0)}
GREEN = {"lit": (100, 245, 92), "glow": (50, 220, 60), "ghost": (4, 4, 4), "glass": (0, 0, 0)}
ODO = dict(GREEN)
AMBER = {"lit": (224, 166, 68), "glow": (235, 140, 40)}
RED = {"lit": (222, 79, 65), "glow": (235, 55, 40)}
DIM_CYAN = {"lit": (40, 120, 116), "glow": None}
NIGHT_BRIGHTNESS, NIGHT_SATURATION = 0.58, 0.8


# ----------------------------------------------------------------- geometry
def P(x, y):
    """Design (photo) coordinates -> canvas pixels."""
    return (x * S + OX, y * S + OY)


def DBOX(b):
    x0, y0, x1, y1 = b
    return (x0 * S + OX, y0 * S + OY, x1 * S + OX, y1 * S + OY)


def canvas_int(x, y):
    return int(round(x * S + OX)), int(round(y * S + OY))


class Shape:
    """Signed-distance shape in canvas pixels (negative inside)."""

    def bbox(self):
        raise NotImplementedError

    def sd(self, X, Y):
        raise NotImplementedError


def _seg_d2(X, Y, ax, ay, bx, by):
    ex, ey = bx - ax, by - ay
    wx, wy = X - ax, Y - ay
    l2 = ex * ex + ey * ey
    t = np.clip((wx * ex + wy * ey) / l2, 0.0, 1.0) if l2 > 0 else 0.0
    dx, dy = wx - ex * t, wy - ey * t
    return dx * dx + dy * dy


class Poly(Shape):
    def __init__(self, pts):
        self.p = np.asarray(pts, dtype=float)

    def bbox(self):
        return (*self.p.min(axis=0), *self.p.max(axis=0))

    def sd(self, X, Y):
        p, n = self.p, len(self.p)
        d2 = np.full(X.shape, np.inf)
        inside = np.zeros(X.shape, dtype=bool)
        for i in range(n):
            ax, ay = p[i]
            bx, by = p[(i + 1) % n]
            np.minimum(d2, _seg_d2(X, Y, ax, ay, bx, by), out=d2)
            if ay != by:
                inside ^= ((ay > Y) != (by > Y)) & (X < ax + (bx - ax) * (Y - ay) / (by - ay))
        d = np.sqrt(d2)
        return np.where(inside, -d, d)


class Stroke(Shape):
    """Polyline of width w with round caps and joins."""

    def __init__(self, pts, w, closed=False):
        self.p = np.asarray(pts, dtype=float)
        self.w = w
        self.closed = closed

    def bbox(self):
        r = self.w / 2
        x0, y0 = self.p.min(axis=0)
        x1, y1 = self.p.max(axis=0)
        return (x0 - r, y0 - r, x1 + r, y1 + r)

    def sd(self, X, Y):
        p, n = self.p, len(self.p)
        d2 = np.full(X.shape, np.inf)
        for i in range(n if self.closed else n - 1):
            ax, ay = p[i]
            bx, by = p[(i + 1) % n]
            np.minimum(d2, _seg_d2(X, Y, ax, ay, bx, by), out=d2)
        return np.sqrt(d2) - self.w / 2


class Box(Shape):
    def __init__(self, x0, y0, x1, y1, r=0.0):
        self.b = (x0, y0, x1, y1)
        self.c = ((x0 + x1) / 2, (y0 + y1) / 2)
        self.h = ((x1 - x0) / 2, (y1 - y0) / 2)
        self.r = r

    def bbox(self):
        return self.b

    def sd(self, X, Y):
        qx = np.abs(X - self.c[0]) - self.h[0] + self.r
        qy = np.abs(Y - self.c[1]) - self.h[1] + self.r
        outside = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0))
        return outside + np.minimum(np.maximum(qx, qy), 0) - self.r


def DB(x0, y0, x1, y1, r=0.0):
    """Box given in design coordinates."""
    return Box(*P(x0, y0), *P(x1, y1), r=r * S)


class Circle(Shape):
    def __init__(self, cx, cy, r):
        self.cx, self.cy, self.r = cx, cy, r

    def bbox(self):
        return (self.cx - self.r, self.cy - self.r, self.cx + self.r, self.cy + self.r)

    def sd(self, X, Y):
        return np.hypot(X - self.cx, Y - self.cy) - self.r


class Union(Shape):
    def __init__(self, shapes):
        self.s = list(shapes)

    def bbox(self):
        bs = [s.bbox() for s in self.s]
        return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))

    def sd(self, X, Y):
        out = self.s[0].sd(X, Y)
        for s in self.s[1:]:
            out = np.minimum(out, s.sd(X, Y))
        return out


class Intersect(Shape):
    def __init__(self, shapes):
        self.s = list(shapes)

    def bbox(self):
        bs = [s.bbox() for s in self.s]
        return (max(b[0] for b in bs), max(b[1] for b in bs), min(b[2] for b in bs), min(b[3] for b in bs))

    def sd(self, X, Y):
        out = self.s[0].sd(X, Y)
        for s in self.s[1:]:
            out = np.maximum(out, s.sd(X, Y))
        return out


class Band(Shape):
    """Region where lo <= sd(shape) <= hi (outlines, offsets, rings)."""

    def __init__(self, shape, lo, hi):
        self.s, self.lo, self.hi = shape, lo, hi

    def bbox(self):
        x0, y0, x1, y1 = self.s.bbox()
        g = max(self.hi, 0.0)
        return (x0 - g, y0 - g, x1 + g, y1 + g)

    def sd(self, X, Y):
        d = self.s.sd(X, Y)
        return np.maximum(self.lo - d, d - self.hi)


def Inset(shape, d):
    """Interior of ``shape`` shrunk by d canvas px."""
    return Band(shape, -1e9, -d)


def grid(ix0, iy0, ix1, iy1):
    return np.meshgrid(np.arange(ix0, ix1) + 0.5, np.arange(iy0, iy1) + 0.5)


class Field(Shape):
    """SDF pre-sampled at canvas pixel centres (for expensive, reused shapes)."""

    def __init__(self, shape, pad=24):
        self.b = shape.bbox()
        x0, y0, x1, y1 = self.b
        self.ix0, self.iy0 = int(math.floor(x0)) - pad, int(math.floor(y0)) - pad
        X, Y = grid(self.ix0, self.iy0, int(math.ceil(x1)) + pad, int(math.ceil(y1)) + pad)
        self.f = shape.sd(X, Y)

    def bbox(self):
        return self.b

    def sd(self, X, Y):
        c = np.floor(X).astype(int) - self.ix0
        r = np.floor(Y).astype(int) - self.iy0
        h, w = self.f.shape
        ok = (c >= 0) & (c < w) & (r >= 0) & (r < h)
        out = np.full(X.shape, 1e4)
        out[ok] = self.f[r[ok], c[ok]]
        return out


def hstrip(y0, y1):
    """Horizontal strip between design y0 and y1."""
    return Box(-1e4, y0 * S + OY, 1e4, y1 * S + OY)


def xbeyond(x, side):
    """Half plane right (side > 0) or left (side < 0) of design x."""
    cx = x * S + OX
    return Box(cx, -1e4, 1e4, 1e4) if side > 0 else Box(-1e4, -1e4, cx, 1e4)


def pchip(xs, ys):
    """Monotone cubic interpolation (Fritsch-Carlson, SciPy end conditions)."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    h = np.diff(xs)
    dl = np.diff(ys) / h
    n = len(xs)
    m = np.zeros(n)
    for k in range(1, n - 1):
        if dl[k - 1] * dl[k] > 0:
            w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
            m[k] = (w1 + w2) / (w1 / dl[k - 1] + w2 / dl[k])

    def edge(h0, h1, d0, d1):
        d = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1)
        if np.sign(d) != np.sign(d0):
            return 0.0
        if np.sign(d0) != np.sign(d1) and abs(d) > abs(3 * d0):
            return 3 * d0
        return d

    m[0] = edge(h[0], h[1], dl[0], dl[1])
    m[-1] = edge(h[-1], h[-2], dl[-1], dl[-2])

    def f(x):
        xa = np.clip(np.asarray(x, float), xs[0], xs[-1])
        i = np.clip(np.searchsorted(xs, xa) - 1, 0, n - 2)
        t = (xa - xs[i]) / h[i]
        y = ((2 * t ** 3 - 3 * t ** 2 + 1) * ys[i] + (t ** 3 - 2 * t ** 2 + t) * h[i] * m[i]
             + (3 * t ** 2 - 2 * t ** 3) * ys[i + 1] + (t ** 3 - t ** 2) * h[i] * m[i + 1])
        return float(y) if np.ndim(x) == 0 else y

    return f


# ------------------------------------------------------------ rasterising
class Mask:
    """Coverage array (0..1) whose top-left pixel sits at canvas (x, y)."""

    def __init__(self, x, y, a):
        self.x, self.y, self.a = x, y, a

    def bbox(self):
        return (self.x, self.y, self.x + self.a.shape[1], self.y + self.a.shape[0])


def raster(shape):
    if isinstance(shape, Mask):
        return shape
    x0, y0, x1, y1 = shape.bbox()
    ix0, iy0 = max(int(math.floor(x0)) - 1, 0), max(int(math.floor(y0)) - 1, 0)
    ix1, iy1 = min(int(math.ceil(x1)) + 1, REFERENCE_W), min(int(math.ceil(y1)) + 1, REFERENCE_H)
    if ix1 <= ix0 or iy1 <= iy0:
        return None
    X, Y = grid(ix0, iy0, ix1, iy1)
    return Mask(ix0, iy0, np.clip(0.5 - shape.sd(X, Y), 0.0, 1.0))


def as_list(x):
    return list(x) if isinstance(x, (list, tuple)) else [x]


def bbox_of(items):
    bs = [it.bbox() for it in as_list(items) if it is not None]
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))


def window(bb, margin=MARGIN):
    """Integer sprite window (x, y, w, h) around a canvas bbox."""
    x0, y0, x1, y1 = bb
    ix0, iy0 = max(int(math.floor(x0)) - margin, 0), max(int(math.floor(y0)) - margin, 0)
    ix1 = min(int(math.ceil(x1)) + margin, REFERENCE_W)
    iy1 = min(int(math.ceil(y1)) + margin, REFERENCE_H)
    return (ix0, iy0, ix1 - ix0, iy1 - iy0)


def cell_window(ox, oy, w, h, margin=MARGIN):
    return (ox - margin, oy - margin, int(math.ceil(w)) + 2 * margin, int(math.ceil(h)) + 2 * margin)


# ------------------------------------------------------------------ text
_FONTS = {}


def load_font(name, size=200):
    key = (name, size)
    if key not in _FONTS:
        for d in FONT_DIRS:
            path = os.path.join(d, name)
            if os.path.exists(path):
                _FONTS[key] = ImageFont.truetype(path, size)
                break
        else:
            raise FileNotFoundError("font not found: " + name)
    return _FONTS[key]


def _ink(text, font):
    f = load_font(font)
    l, t, r, b = f.getbbox(text)
    img = Image.new("L", (r - l + 40, b - t + 40), 0)
    ImageDraw.Draw(img).text((20 - l, 20 - t), text, font=f, fill=255)
    return img.crop(img.getbbox())


def ink_aspect(text, font):
    im = _ink(text, font)
    return im.width / float(im.height)


def text_mask(text, font, box, ss=6):
    """Rasterise text so its ink bounding box exactly fills canvas box (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    ink = _ink(text, font)
    ix0, iy0 = int(math.floor(x0)), int(math.floor(y0))
    ix1, iy1 = int(math.ceil(x1)), int(math.ceil(y1))
    big = Image.new("L", ((ix1 - ix0) * ss, (iy1 - iy0) * ss), 0)
    size = (max(1, int(round((x1 - x0) * ss))), max(1, int(round((y1 - y0) * ss))))
    big.paste(ink.resize(size, Image.LANCZOS), (int(round((x0 - ix0) * ss)), int(round((y0 - iy0) * ss))))
    a = np.asarray(big, dtype=float).reshape(iy1 - iy0, ss, ix1 - ix0, ss).mean(axis=(1, 3)) / 255.0
    return Mask(ix0, iy0, a)


def text_px(text, font, x, y, h, squeeze=1.0):
    """Natural-width text with ink top-left at canvas (x, y) and ink height h (canvas px)."""
    w = ink_aspect(text, font) * h * squeeze
    return text_mask(text, font, (x, y, x + w, y + h))


def text_at(text, font, x, y, h, squeeze=1.0):
    """Same as text_px but in design coordinates."""
    cx, cy = P(x, y)
    return text_px(text, font, cx, cy, h * S, squeeze)


# ---------------------------------------------------------------- glyphs
SEG_ON = {"0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg", "4": "bcfg", "5": "acdfg",
          "6": "acdefg", "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g"}


def bar_digit(ch, ox, oy, w, h, t, gap=0.9 * S, mgap=1.6 * S, flag=None):
    """Square-bar 7-segment glyph of the S10's small VFD numerals (canvas px, cell top-left).

    Corners are owned pinwheel-style - a: top-left, b: top-right, c: bottom-right,
    d: bottom-left - so a lone '1' (b + c) runs the full cell height and the top bar
    of a '5' stops short of the right column, exactly as on the real glass.
    ``flag`` adds the short serif of the coolant scale's '1' (length in canvas px).
    """
    x1, y1, ym = ox + w, oy + h, oy + h / 2
    xi = x1 - t - gap
    boxes = {"a": (ox, oy, xi, oy + t),
             "b": (x1 - t, oy, x1, ym - mgap / 2),
             "c": (x1 - t, ym + mgap / 2, x1, y1),
             "d": (ox, y1 - t, xi, y1),
             "e": (ox, ym + mgap / 2, ox + t, y1 - t - gap),
             "f": (ox, oy + t + gap, ox + t, ym - mgap / 2),
             "g": (ox + t + gap, ym - t / 2, xi, ym + t / 2)}
    shapes = [Box(*boxes[s], r=0.3 * t) for s in SEG_ON[ch]]
    if ch == "1" and flag:
        fy = oy + 0.2 * h
        shapes.append(Box(xi - flag, fy - 0.35 * t, xi, fy + 0.35 * t, r=0.3 * t))
    return shapes


LABEL_W, LABEL_H, LABEL_T = 16.0, 27.2, 4.7


def label_digit(ch, x, y, flag=None):
    """Scale-label digit of the side displays (design cell origin)."""
    ox, oy = P(x, y)
    return bar_digit(ch, ox, oy, LABEL_W * S, LABEL_H * S, LABEL_T * S, flag=flag)


# Speedometer digit segments (cell-local design units, 72 x 102 cell).
SPD_SEG = {
    "a": [(0, 0), (56, 0), (56, 14), (0, 14)],
    "d": [(0, 88), (56, 88), (56, 102), (0, 102)],
    "b": [(58, 0), (72, 0), (72, 50), (66.83, 50), (58, 41.17)],
    "c": [(58, 60.83), (66.83, 52), (72, 52), (72, 102), (58, 102)],
    "f": [(0, 16), (14, 16), (14, 41.17), (5.17, 50), (0, 50)],
    "e": [(0, 52), (5.17, 52), (14, 60.83), (14, 86), (0, 86)],
    "g": [(7, 51), (14, 44), (58, 44), (65, 51), (58, 58), (14, 58)],
}


def speedo_digit(ch, ox, oy, segs=None):
    on = SEG_ON[ch] if segs is None else segs
    return [Poly([(ox + u * S, oy + v * S) for u, v in SPD_SEG[s]]) for s in on]


ODO_W, ODO_H, ODO_T = 15.5, 25.8, 4.1


def odo_digit(ch, ox, oy):
    return bar_digit(ch, ox, oy, ODO_W * S, ODO_H * S, ODO_T * S)


def race_digit(ch, ox, oy):
    return bar_digit(ch, ox, oy, 16 * S, 30 * S, 3.6 * S)


def small_digit(ch, ox, oy):
    return bar_digit(ch, ox, oy, 12 * S, 22 * S, 3.0 * S, gap=0.8 * S, mgap=1.2 * S)


# ------------------------------------------------------------- compositing
def _box_blur(a, r, axis):
    n = a.shape[axis]
    pad = [(0, 0)] * a.ndim
    pad[axis] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad), axis=axis, dtype=np.float64)
    hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
    lo = np.take(c, np.arange(0, n), axis=axis)
    return ((hi - lo) / (2 * r + 1)).astype(np.float32)


def gblur(a, sigma):
    """Gaussian approximation: three box passes per axis."""
    r = max(1, int(round((math.sqrt(4 * sigma * sigma + 1) - 1) / 2)))
    for axis in (0, 1):
        for _ in range(3):
            a = _box_blur(a, r, axis)
    return a


class Layer:
    """Canvas window holding an optional opaque base plus lit elements and glow."""

    def __init__(self, x0, y0, w, h, base=None):
        self.x0, self.y0, self.w, self.h = x0, y0, w, h
        self.base = None
        if base is not None:
            self.base = np.empty((h, w, 3), np.float32)
            self.base[...] = base
        self.lit = np.zeros((h, w, 3), np.float32)
        self.alpha = np.zeros((h, w), np.float32)
        self.gsrc = np.zeros((h, w, 3), np.float32)
        self.bsrc = None     # wide bloom source, only for large bright segments

    def _view(self, m):
        mh, mw = m.a.shape
        x0, y0 = max(m.x, self.x0), max(m.y, self.y0)
        x1, y1 = min(m.x + mw, self.x0 + self.w), min(m.y + mh, self.y0 + self.h)
        if x1 <= x0 or y1 <= y0:
            return None
        ls = (slice(y0 - self.y0, y1 - self.y0), slice(x0 - self.x0, x1 - self.x0))
        return ls, m.a[y0 - m.y:y1 - m.y, x0 - m.x:x1 - m.x].astype(np.float32)

    def fill(self, m, rgb):
        """Opaque paint without glow (glass, ghosts, print)."""
        if self.base is None:
            return self.light(m, rgb)
        v = self._view(m)
        if v is None:
            return
        ls, a = v
        a3 = a[..., None]
        self.base[ls] = self.base[ls] * (1 - a3) + np.asarray(rgb, np.float32) * a3

    def light(self, m, rgb, glow=None, gain=1.0, bloom=0.0):
        v = self._view(m)
        if v is None:
            return
        ls, a = v
        a3 = a[..., None]
        self.lit[ls] = self.lit[ls] * (1 - a3) + np.asarray(rgb, np.float32) * a3
        self.alpha[ls] = self.alpha[ls] * (1 - a) + a
        if glow is not None:
            src = np.asarray(glow, np.float32) * a3 * gain
            self.gsrc[ls] = np.maximum(self.gsrc[ls], src)
            if bloom:
                if self.bsrc is None:
                    self.bsrc = np.zeros_like(self.gsrc)
                self.bsrc[ls] = np.maximum(self.bsrc[ls], src * bloom)

    def _glow(self):
        if not self.gsrc.any():
            return np.zeros_like(self.gsrc)
        g = 0.8 * gblur(self.gsrc, 3.0) + 0.4 * gblur(self.gsrc, 11.0)
        if self.bsrc is not None:
            g += gblur(self.bsrc, 28.0)
        return g

    def rgb(self):
        g, a = self._glow(), self.alpha[..., None]
        out = self.base * (1 - a) + self.lit + g * (1 - 0.5 * a)
        return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), "RGB")

    def rgba(self):
        g, a = self._glow(), self.alpha[..., None]
        pm = np.clip(self.lit + g * (1 - 0.5 * a), 0, 255)
        A = np.maximum(self.alpha, pm.max(axis=2) / 255.0)
        col = pm / np.maximum(A, 1e-6)[..., None]
        out = np.dstack([np.clip(col, 0, 255), A * 255.0])
        return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), "RGBA")


def lit_ops(items, theme, gain=1.0, rgb=None, bloom=0.0):
    ops = []
    for it in as_list(items):
        m = raster(it)
        if m is not None:
            ops.append(("lit", m, rgb or theme["lit"], theme.get("glow"), gain, bloom))
    return ops


def ghost_rgb(theme, level=1.0):
    return tuple(g + (h - g) * level for g, h in zip(theme["glass"], theme["ghost"]))


class Scene:
    def __init__(self):
        self.panels = []     # (mask, rgb)                 opaque glass / print
        self.ghosts = []     # (mask, rgb)                 unlit VFD segments
        self.static = []     # (mask, rgb, glow, gain)     always-lit elements
        self.sprites = {}    # name -> (window, ops)
        self.slots = {}      # name -> {x, y, w, h, images}

    def panel(self, item, rgb):
        m = raster(item)
        if m is not None:
            self.panels.append((m, rgb))

    def ghost(self, items, theme, level=1.0):
        """Unlit segments; ``level`` < 1 fades thin legends that blur away on the real glass."""
        rgb = ghost_rgb(theme, level)
        for it in as_list(items):
            m = raster(it)
            if m is not None:
                self.ghosts.append((m, rgb))

    def lit(self, items, theme, gain=1.0):
        for it in as_list(items):
            m = raster(it)
            if m is not None:
                self.static.append((m, theme["lit"], theme.get("glow"), gain))

    def sprite(self, name, win, ops):
        self.sprites[name] = (win, ops)

    def slot(self, name, win, images):
        x, y, w, h = win
        self.slots[name] = {"x": x, "y": y, "w": w, "h": h, "images": list(images)}


# ------------------------------------------------- fuel/battery/coolant/oil
T0, TB = 612.0, 192.5
BAR_TOPS = (44.0, 61.0, 78.0, 95.0, 112.0, 123.333, 134.667, 146.0, 154.4, 162.8, 171.2, 179.6)
BAR_ENDS = tuple(t - 2.0 for t in BAR_TOPS[1:]) + (186.0,)
XL, XR = 377.6, 1366.0
LEADER_Y = (655.5, 723.5)
# Scale-label row tops per gauge (the right display sits with a slight roll).
LABEL_ROWS = {"batt": (640.9, 708.9, 772.4), "cool": (643.4, 711.4, 774.9), "oil": (641.2, 709.2, 772.7)}
LABEL_PITCH = 18.3
# Lower "foot" markers as (distance outward from the gauge axis, design y) outlines.
FOOT_CHAMFER = ((40, 776.0), (120.7, 776.0), (133.0, 788.3), (133.0, 800.0), (40, 800.0))
FOOT_BATT = ((40, 757.5), (108.2, 757.5), (134.9, 788.3), (134.9, 799.6), (40, 799.6))


def d_out(t):
    return min(57.5 + 4.437 * (math.exp(t / 65.0) - 1.0), 121.35)


def d_in(t):
    return 3.2 if t <= 30 else min(3.2 + 1.093 * (math.exp((t - 30.0) / 60.0) - 1.0), 12.8)


def horn_region(axis, side):
    ts = [float(t) for t in np.arange(0.0, TB, 1.0)] + [TB]
    outer = [P(axis + side * d_out(t), T0 + t) for t in ts]
    inner = [P(axis + side * d_in(t), T0 + t) for t in reversed(ts)]
    return Field(Poly(outer + inner), pad=24)


def horn_gauge(scene, key, axis, side, leader_x, markers=(), feet=()):
    reg = horn_region(axis, side)
    scene.lit(Band(reg, -4 * S, 0.0), CYAN)
    for y in LEADER_Y:
        xc = axis + side * (d_out(y - T0) - 1.0)
        xa, xb = sorted((leader_x, xc))
        scene.lit(DB(xa, y - 1.8, xb, y + 1.8), CYAN)
    for t0, t1 in markers:
        scene.lit(Intersect([Band(reg, 2 * S, 12.5 * S), hstrip(T0 + t0, T0 + t1),
                             xbeyond(axis + side * 40, side)]), CYAN)
    for pts in feet:     # the band keeps the same thin dark gap to the horn outline
        scene.lit(Intersect([Band(reg, 2 * S, 60 * S), Poly([P(axis + side * d, y) for d, y in pts])]), CYAN)
    bars = [raster(Intersect([Inset(reg, 6 * S), hstrip(T0 + a, T0 + b)])) for a, b in zip(BAR_TOPS, BAR_ENDS)]
    scene.ghost(bars, CYAN, 0.75)
    win = window(reg.bbox())
    names = []
    for n in range(1, 13):           # cumulative fill from the bottom bar up
        names.append("g_%s_%d" % (key, n))
        scene.sprite(names[-1], win, lit_ops(bars[12 - n:], CYAN))
    scene.slot(key, win, names)


def build_left(scene):
    horn_gauge(scene, "fuel", XL, -1, 243.0, feet=[FOOT_CHAMFER])
    horn_gauge(scene, "batt", XL, +1, 513.5, markers=[(48, 75)], feet=[FOOT_BATT])
    # F / half / E fuel symbols: ring plus a split disk.  The lower half merges
    # with the ring; the upper half is a slightly lowered disk that leaves a thin
    # dark crescent under the top of the ring.  A full "F" shows no seam.
    cut = 0.15 * S
    for y, lit_halves in ((656.0, "ul"), (723.5, "l"), (788.5, "")):
        cx, cy = P(224.2, y)
        scene.lit(Band(Circle(cx, cy, 11.4 * S), -1.35 * S, 1.35 * S), CYAN)
        upper, lower = Circle(cx, cy + 1.63 * S, 10.03 * S), Circle(cx, cy, 10.0 * S)
        if lit_halves == "ul":
            scene.lit(Union([Intersect([upper, Box(cx - 30, cy - 30, cx + 30, cy + 1)]),
                             Intersect([lower, Box(cx - 30, cy, cx + 30, cy + 30)])]), CYAN)
            continue
        halves = {"u": Intersect([upper, Box(cx - 30, cy - 30, cx + 30, cy - cut)]),
                  "l": Intersect([lower, Box(cx - 30, cy + cut, cx + 30, cy + 30)])}
        for h, shape in halves.items():
            if h in lit_halves:
                scene.lit(shape, CYAN)
            else:
                scene.ghost(shape, CYAN)
    # battery scale 18 / 14 / 10 and the "V" legends (the upper V only lights in self-test)
    for y0, txt in zip(LABEL_ROWS["batt"], ("18", "14", "10")):
        for i, ch in enumerate(txt):
            scene.lit(label_digit(ch, 507.2 + LABEL_PITCH * i, y0), CYAN)
    vee = [(525, 745), (528.6, 745), (531.25, 756.3), (533.9, 745), (537.5, 745), (533.05, 764), (529.45, 764)]
    scene.lit(Poly([P(x, y) for x, y in vee]), CYAN)
    scene.ghost(Poly([P(x, y - 66.0) for x, y in vee]), CYAN, 0.12)
    # fuel pump icon
    scene.lit(Band(DB(337.8, 623.8, 348.2, 647.3), -1.1 * S, 1.1 * S), CYAN)
    scene.lit(DB(337.8, 634.2, 348.2, 636.4), CYAN)
    scene.lit(DB(335.5, 646.1, 349.5, 648.5), CYAN)
    scene.lit(Stroke([P(348.5, 624), P(354, 627.5), P(357, 632), P(358.5, 639), P(357, 643.5), P(354.5, 643)],
                     2.0 * S), CYAN)
    # battery icon
    scene.lit(Band(DB(394.5, 629, 421.2, 644.8), -2.2 * S, 0.0), CYAN)
    for x in (401.4, 414.4):
        scene.lit(DB(x - 2.5, 627.3, x + 2.5, 629.6), CYAN)
    scene.lit([DB(398, 633.7, 404, 635.9), DB(410.7, 633.7, 416.7, 635.9), DB(412.6, 631.8, 414.8, 637.8)], CYAN)


def build_right(scene):
    horn_gauge(scene, "cool", XR, -1, 1242.6, markers=[(48, 75)])
    horn_gauge(scene, "oil", XR, +1, 1468.8, feet=[FOOT_CHAMFER])
    specs = (
        ("cool", 1189.5, 3.0 * S,
         (("F", ("260", "200", "100"), "\u00b0F", (1201.5, 743.0, 1223.0, 762.5)),
          ("C", ("125", " 95", " 40"), "\u00b0C", (1201.5, 680.5, 1223.0, 697.5)))),
        ("oil", 1471.7, None,
         (("PSI", (" 80", " 40", "  0"), "PSI", (1483.0, 745.0, 1515.5, 762.0)),
          ("KPA", ("550", "275", "  0"), "kPa", (1483.0, 680.5, 1516.0, 696.8)))),
    )
    for key, x0, flag, variants in specs:
        rows_y = LABEL_ROWS[key]
        masks, cells = {}, {}
        for unit, rows, legend, box in variants:
            ms = []
            for r, (y0, txt) in enumerate(zip(rows_y, rows)):
                for i, ch in enumerate(txt):
                    if ch != " ":
                        cells[(r, i)] = cells.get((r, i), False) or ch == "1"
                        ms += [raster(s) for s in label_digit(ch, x0 + LABEL_PITCH * i, y0, flag)]
            leg = text_mask(legend, "arial.ttf", DBOX(box))
            ms.append(leg)
            masks[unit] = ms
            scene.ghost(leg, CYAN, 0.25)
        # every label cell is a full 7-segment digit on the glass; unused segments stay faint
        for (r, i), has_one in sorted(cells.items()):
            cx = x0 + LABEL_PITCH * i
            ghost = label_digit("8", cx, rows_y[r])
            if has_one and flag:
                ghost += label_digit("1", cx, rows_y[r], flag)
            scene.ghost(ghost, CYAN, 0.25)
        win = window(bbox_of([m for ms in masks.values() for m in ms]))
        names = []
        for unit, ms in masks.items():
            names.append("lbl_%s_%s" % (key, unit))
            scene.sprite(names[-1], win, lit_ops(ms, CYAN))
        scene.slot(key + "_lbl", win, names)
    # thermometer icon
    scene.lit([Stroke([P(1335, 623), P(1335, 637)], 4 * S), Circle(*P(1335, 639.5), 3 * S)], CYAN)
    scene.lit([DB(1338, y - 0.9, 1343, y + 0.9) for y in (624.5, 629.0, 633.5)], CYAN)
    for y0, broken in ((640.5, True), (645.5, False)):
        pts = [(x, y0 + 1.2 * math.sin(2 * math.pi * (x - 1319) / 12.4)) for x in np.linspace(1319, 1350, 63)]
        parts = [[p for p in pts if p[0] <= 1330.6], [p for p in pts if p[0] >= 1339.4]] if broken else [pts]
        for part in parts:
            scene.lit(Stroke([P(*p) for p in part], 1.8 * S), CYAN)
    # oil can icon
    loop = [P(1384 + 3.1 * math.cos(a), 628 + 2.1 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 48, endpoint=False)]
    scene.lit(Stroke(loop, 1.8 * S, closed=True), CYAN)
    scene.lit([DB(1393, 626.4, 1396, 629.6),
               Poly([P(1387, 630.3), P(1404.5, 630.3), P(1402.5, 637.4), P(1388.5, 637.4)]),
               Stroke([P(1404.5, 630.8), P(1412.5, 626.4)], 2.0 * S),
               Union([Circle(*P(1413.7, 635.0), 1.7 * S),
                      Poly([P(1413.7, 631.0), P(1415.35, 634.6), P(1412.05, 634.6)])])], CYAN)


# ------------------------------------------------------------ tachometer
ENV = pchip((1182, 1290, 1314, 1338, 1356, 1380, 1404, 1422, 1446, 1470, 1494, 1512, 1524, 1536),
            (1035.8, 1034.8, 1032.7, 1029.2, 1025.5, 1019.8, 1013.5, 1008.1, 1000.4, 992.2, 985.3,
             981.3, 979.9, 979.6))
TACH_CENTERS = (1185.0, 1238.0, 1294.0, 1350.0, 1405.0, 1461.5, 1518.0)
TACH_SCALES = ((6000, 100), (7200, 100), (8400, 100), (9000, 100), (9600, 100),
               (12000, 1000), (18000, 1000), (24000, 1000))
TNUM_TOP, TNUM_H, TNUM_W, TNUM_STROKE, TNUM_SEP = 1117.7, 26.7, 16.6, 4.3, 4.6


def tach_bnd(k):
    return 1178.75 + 14.75 * k


def tach_number(txt, cx):
    """Scale numeral centred (by ink) on cx; the '1' is a bare stem with no flag."""
    widths = [TNUM_STROKE if ch == "1" else TNUM_W for ch in txt]
    x = cx - (sum(widths) + TNUM_SEP * (len(txt) - 1)) / 2
    shapes = []
    for ch, w in zip(txt, widths):
        ox, oy = P(x, TNUM_TOP)
        shapes += bar_digit(ch, ox, oy, w * S, TNUM_H * S, TNUM_STROKE * S)
        x += w + TNUM_SEP
    return shapes


def tach_legend(mult):
    """'RPM x100' legend: EurasiaEx text plus a drawn multiplication cross (the font has none)."""
    font = "EurasiaEx-Regular.ttf"
    ms = [text_mask("RPM", font, DBOX((1176.45, 1008.7, 1243.6, 1024.7)))]
    x0, y0, x1, y1 = 1249.3, 1011.4, 1264.6, 1023.2
    clip = DB(x0, y0, x1, y1)
    for a, b in (((x0, y0), (x1, y1)), ((x0, y1), (x1, y0))):
        ms.append(raster(Intersect([Stroke([P(*a), P(*b)], 3.0 * S), clip])))
    digits = str(mult)
    w = 52.0 * ink_aspect(digits, font) / ink_aspect("100", font)
    ms.append(text_mask(digits, font, DBOX((1268.2, 1008.4, 1268.2 + w, 1025.0))))
    return ms


def build_tach(scene):
    xs = np.linspace(1177.0, 1538.25, 160)
    scene.lit(Poly([P(x, ENV(x)) for x in xs] + [P(x, ENV(x) + 3.6) for x in xs[::-1]]), CYAN)
    scene.lit([DB(1177, ENV(1182) + 1, 1182, 1105.5),            # left frame + "0" tick
               DB(1533.75, ENV(1536) + 1, 1538.25, 1063),       # right frame
               DB(1177, 1083.6, 1470, 1087.5)], CYAN)           # baseline
    for k in range(2, 19, 2):
        major = k % 4 == 0
        hw = 2.6 if major else 2.2
        scene.lit(DB(tach_bnd(k) - hw, 1086, tach_bnd(k) + hw, 1105.5 if major else 1095), CYAN)
    scene.lit(DB(1475, 1069.5, 1499.5, 1104), AMBER, gain=0.2)
    scene.lit(DB(1504.5, 1069.5, 1529.5, 1104), RED, gain=0.2)
    scene.lit(text_mask("TACHOMETER", "EurasiaEx-Bold.ttf", DBOX((1180, 984.3, 1318, 1002.3))), CYAN)
    scene.ghost(text_mask("V6", "EurasiaEx-Bold.ttf", DBOX((1333, 983, 1357, 1001))), CYAN)

    bars = []
    for k in range(1, 25):
        xa = 1183.0 if k == 1 else tach_bnd(k - 1) + 1.0
        xb = tach_bnd(k) - 1.0
        yb = 1081.5 if k <= 20 else 1063.0
        top = [P(x, ENV(x) + 5.6) for x in np.linspace(xa, xb, 6)]
        bars.append(raster(Poly(top + [P(xb, yb), P(xa, yb)])))
    scene.ghost(bars, CYAN, 0.7)
    win = window(bbox_of(bars))
    for n in range(1, 25):
        scene.sprite("tach_%d" % n, win, lit_ops(bars[:n], CYAN))
    scene.slot("tach", win, ["tach_%d" % n for n in range(1, 25)])

    sets = {}
    for fs, mult in TACH_SCALES:
        ms = []
        for i, cx in enumerate(TACH_CENTERS):
            ms += [raster(s) for s in tach_number(str(fs * i // 6 // mult), cx)]
        sets[fs] = ms + tach_legend(mult)
    win = window(bbox_of([m for ms in sets.values() for m in ms]))
    for fs, ms in sets.items():
        scene.sprite("tl_%d" % fs, win, lit_ops(ms, CYAN))
    scene.slot("tach_lbl", win, ["tl_%d" % fs for fs, _ in TACH_SCALES])


# ---------------------------------------------------------- speedometer
SPD_ORIGINS = tuple(canvas_int(x, 698) for x in (709, 792, 875))   # (647|748|849, 261)
SPD_MARGIN = MARGIN


def build_speedo(scene):
    for i, (ox, oy) in enumerate(SPD_ORIGINS):
        scene.ghost(speedo_digit("8", ox, oy, segs="bc" if i == 0 else None), GREEN, 0.35)
    ref = SPD_ORIGINS[0]
    names = []
    for d in "0123456789":
        names.append("sd_" + d)
        scene.sprite(names[-1], cell_window(ref[0], ref[1], 72 * S, 102 * S, SPD_MARGIN),
                     lit_ops(speedo_digit(d, *ref), GREEN))
    for i, (ox, oy) in enumerate(SPD_ORIGINS):
        scene.slot("spd%d" % i, cell_window(ox, oy, 72 * S, 102 * S, SPD_MARGIN), names)

    mph = text_mask("MPH", "arialbd.ttf", DBOX((762, 605, 812, 622)))
    kmh = text_mask("km/h", "arialbd.ttf", DBOX((762, 668, 817, 685)))
    scene.ghost([mph, kmh], GREEN, 0.3)
    win = window(bbox_of([mph, kmh]))
    scene.sprite("spd_mph", win, lit_ops(mph, GREEN))
    scene.sprite("spd_kmh", win, lit_ops(kmh, GREEN))
    scene.slot("spd_unit", win, ["spd_mph", "spd_kmh"])

    rings = {"l": [], "r": []}
    for inset in (11.0, 5.5, 0.0):
        # Mitered insets keep the smaller arrows' shoulders square, not curved.
        tip = 823 + inset * math.hypot(35, 30) / 30
        top = 621 + inset * (30 + math.hypot(35, 30)) / 35
        left = [(tip, 651), (858 - inset, top), (858 - inset, 636 + inset),
                (878 - inset, 636 + inset), (878 - inset, 666 - inset),
                (858 - inset, 666 - inset), (858 - inset, 1302 - top)]
        for key, pts in (("l", left), ("r", [(1768 - x, y) for x, y in left])):
            outline = Poly([P(*p) for p in pts])
            rings[key].append(raster(Band(outline, -2.6 * S, 0.0)))
    for shapes in rings.values():
        scene.ghost(shapes, GREEN, 0.3)
    # Keep the old horizontal bounds, including the raster's 1px antialias padding.
    win = window(DBOX((814, 621, 954, 681)), margin=MARGIN + 1)
    names = []
    for mode, sides in (("l", ("l",)), ("r", ("r",)), ("both", ("l", "r"))):
        for index, stage in enumerate(("small", "medium", "large")):
            name = "arrows_%s_%s" % (mode, stage)
            scene.sprite(name, win, lit_ops([rings[side][index] for side in sides], GREEN))
            names.append(name)
    scene.slot("turn_arrows", win, names)


# ------------------------------------------------------------- odometer
ODO_ORIGINS = tuple(canvas_int(805 + 23.35 * k + (7 if k == 7 else 0), 930.6) for k in range(8))


def build_odometer(scene):
    for ox, oy in ODO_ORIGINS:
        scene.ghost(odo_digit("8", ox, oy), ODO, 0.2)
    ref = ODO_ORIGINS[0]
    names = []
    for d in "0123456789-":
        names.append("od_" + ("dash" if d == "-" else d))
        scene.sprite(names[-1], cell_window(ref[0], ref[1], ODO_W * S, ODO_H * S), lit_ops(odo_digit(d, *ref), GREEN))
    for i, (ox, oy) in enumerate(ODO_ORIGINS):
        scene.slot("odo%d" % i, cell_window(ox, oy, ODO_W * S, ODO_H * S), names)
    dot_x = 805 + 23.35 * 6 + ODO_W + 5
    dot = DB(dot_x, 930.6 + ODO_H - 4.1, dot_x + 4.1, 930.6 + ODO_H)
    win = window(dot.bbox())
    scene.sprite("odo_dot", win, lit_ops(dot, GREEN))
    scene.slot("odo_dot", win, ["odo_dot"])


# ------------------------------------------------------------- gear lens
LENS_LIT = (184, 221, 139)
LENS_GLOW = (110, 200, 100)
LENS_PRINT = (62, 86, 73)
POINTER = (246, 54, 42)
POINTER_GLOW = (235, 40, 30)
LENS_BASE = 1128.3
GEAR_COUNTS = range(4, 9)


def gear_labels(n):
    return ["R", "N"] + [str(i) for i in range(1, n + 1)]


def build_gear(scene):
    scene.panel(text_mask("UNLEADED  FUEL ONLY", "arialbd.ttf", DBOX((730, 1049, 981, 1066))), LENS_PRINT)
    win = window(DBOX((676, 1079, 1040, 1149)))
    lens, sel = [], []
    for n in GEAR_COUNTS:
        labels = gear_labels(n)
        pitch = min(38.0, 340.0 / len(labels))
        h = min(26.7, pitch * 0.8)
        masks, lefts = [], []
        for i, lab in enumerate(labels):
            cx = 860.0 + (i - (len(labels) - 1) / 2.0) * pitch
            w = ink_aspect(lab, "arialbd.ttf") * h * 1.2       # the lens print is ~20% extended
            masks.append(text_mask(lab, "arialbd.ttf", DBOX((cx - w / 2, LENS_BASE - h, cx + w / 2, LENS_BASE))))
            lefts.append(cx - w / 2)
        lens.append("glens_%d" % n)
        scene.sprite(lens[-1], win, [("lit", m, LENS_LIT, LENS_GLOW, 0.35) for m in masks])
        for i, x0 in enumerate(lefts):
            xr = x0 + 1.5
            ptr = raster(Poly([P(xr - 11, 1088.3), P(xr, 1088.3), P(xr, 1133.3), P(xr - 16, 1133.3)]))
            sel.append("gsel_%d_%d" % (n, i))
            scene.sprite(sel[-1], win, [("lit", ptr, POINTER, POINTER_GLOW, 0.9)])
    scene.slot("glens", win, lens)
    scene.slot("gsel", win, sel)


# ------------------------------------------------------- flag telltale
FLAG_TYPES = (("checkered", "CHECKERED FLAG", (235, 240, 240)),
              ("red", "RED FLAG", (255, 60, 50)),
              ("black", "BLACK FLAG", (235, 240, 240)),
              ("orange", "ORANGE FLAG", (255, 140, 30)),
              ("yellow", "YELLOW FLAG", (255, 214, 40)),
              ("blue", "BLUE FLAG", (70, 150, 255)),
              ("white", "WHITE FLAG", (235, 240, 240)),
              ("green", "GREEN FLAG", (60, 230, 100)))


def build_flags(scene):
    win = window(DBOX((215, 846, 640, 950)))

    def wave(x):
        return 3.0 * math.sin((x - 234.0) / 58.0 * 2 * math.pi)

    xs = np.linspace(234, 292, 40)
    cloth = Poly([P(x, 868 + wave(x)) for x in xs] + [P(x, 906 + wave(x)) for x in xs[::-1]])
    cloth_m = raster(cloth)
    pole = raster(DB(229.5, 864, 234, 934, r=1))
    names = []
    for key, text, rgb in FLAG_TYPES:
        glow = tuple(int(c * 0.85) for c in rgb)
        ops = [("lit", pole, tuple(int(c * 0.8) for c in rgb), glow, 0.4)]
        if key == "checkered":
            ops.append(("lit", cloth_m, (25, 25, 25), None, 1.0))
            for i in range(6):
                xa, xb = 234 + i * 58 / 6.0, 234 + (i + 1) * 58 / 6.0
                for j in range(i % 2, 4, 2):
                    ya, yb = 868 + j * 9.5, 868 + (j + 1) * 9.5
                    quad = Poly([P(xa, ya + wave(xa)), P(xb, ya + wave(xb)), P(xb, yb + wave(xb)), P(xa, yb + wave(xa))])
                    ops.append(("lit", raster(Intersect([quad, cloth])), rgb, glow, 0.5))
        elif key == "black":
            ops.append(("lit", cloth_m, (14, 14, 14), None, 1.0))
            ops.append(("lit", raster(Band(cloth, -2.0 * S, 0.0)), rgb, glow, 0.6))
        else:
            ops.append(("lit", cloth_m, rgb, glow, 0.7))
        ops.append(("lit", text_at(text, "ARIALNB.TTF", 306, 874, 26), rgb, glow, 0.8))
        names.append("flag_" + key)
        scene.sprite(names[-1], win, ops)
    scene.slot("flag", win, names)


# ------------------------------------------------------------ race panel
RACE_BOX = (206.0, 966.0, 644.0, 1158.0)
RACE_ROWS = (990.0, 1047.0, 1104.0)
TIME_CELLS = (258.0, 286.0, 306.0, 330.0, 350.0, 370.0)          # m : s s . s s s
TEMP_BLOCKS = (("tire", "TIRE", 976.0, (994.0, 1030.0), 3),
               ("brake", "BRAKE", 1072.0, (1090.0, 1126.0), 4))
CORNERS = (("fl", 0, 0), ("fr", 0, 1), ("rl", 1, 0), ("rr", 1, 1))


def build_race(scene):
    win = window(DBOX(RACE_BOX))
    ops = []

    def ghost(shapes):
        ops.extend(("fill", raster(s), ghost_rgb(CYAN, 0.4)) for s in shapes)

    time_cells, temp_cells, unit_pos = [], [], []
    for r, top in enumerate(RACE_ROWS):
        ops.extend(lit_ops(text_at(("LAP", "LAST", "BEST")[r], "arialbd.ttf", 216.0, top + 9.0, 12.0), CYAN, 0.6))
        for c, x in enumerate(TIME_CELLS):
            ox, oy = canvas_int(x, top)
            time_cells.append(("lap%d_%d" % (r, c), ox, oy))
            ghost(race_digit("8", ox, oy))
        ops.extend(lit_ops([DB(278.2, top + 7.2, 281.8, top + 10.8), DB(278.2, top + 19.2, 281.8, top + 22.8),
                            DB(324.2, top + 26.4, 327.8, top + 30.0)], CYAN, 0.8))
    lap_ops_count = len(ops)
    ops.extend(lit_ops(DB(403.2, 976.0, 404.8, 1152.0), DIM_CYAN))
    for key, legend, top, rows, ndig in TEMP_BLOCKS:
        lx, ly = canvas_int(416.0, top + 2.0)
        lm = text_px(legend, "arialbd.ttf", lx, ly, 12 * S)
        ops.extend(lit_ops(lm, CYAN, 0.6))
        unit_pos.append((key + "_unit", lm.x + lm.a.shape[1] + 7, ly))
        for corner, ri, ci in CORNERS:
            right = (526.0, 626.0)[ci]
            for i in range(ndig):
                ox, oy = canvas_int(right - 12.0 - 15.0 * (ndig - 1 - i), rows[ri])
                temp_cells.append(("%s_%s_%d" % (key, corner, i), ox, oy))
                ghost(small_digit("8", ox, oy))
        mid = (rows[0] + 22.0 + rows[1]) / 2.0
        ops.extend(lit_ops([DB(546.7, rows[0], 548.3, rows[1] + 22.0), DB(436.0, mid - 0.8, 636.0, mid + 0.8)], DIM_CYAN))
    scene.sprite("race_static", win, ops)
    scene.slot("race_static", win, ["race_static"])
    scene.slot("vehicle_static", win, ["vehicle_static"])

    for prefix, cells, fn, w, h in (("rt", time_cells, race_digit, 16 * S, 30 * S),
                                    ("rs", temp_cells, small_digit, 12 * S, 22 * S)):
        _, rx, ry = cells[0]
        names = []
        for d in "0123456789-":
            names.append("%s_%s" % (prefix, "dash" if d == "-" else d))
            scene.sprite(names[-1], cell_window(rx, ry, w, h), lit_ops(fn(d, rx, ry), CYAN))
        for slot, ox, oy in cells:
            scene.slot(slot, cell_window(ox, oy, w, h), names)

    _, ux, uy = unit_pos[0]
    units = {u: text_px("\u00b0" + u, "arialbd.ttf", ux, uy, 12 * S) for u in "FC"}
    uwin = window(bbox_of(list(units.values())))
    for u, m in units.items():
        scene.sprite("ru_" + u, uwin, lit_ops(m, CYAN, 0.6))
    for slot, x, y in unit_pos:
        scene.slot(slot, (uwin[0] + x - ux, uwin[1] + y - uy, uwin[2], uwin[3]), ["ru_F", "ru_C"])
    build_vehicle_status(scene, win, ops[lap_ops_count:])


def build_vehicle_status(scene, win, temperature_ops):
    """Replace only the lap-time column, retaining the race panel's exact transform."""
    ops = list(temperature_ops)
    rows = (("abs", "ABS", 983), ("tc", "TC", 1025),
            ("lights", "LIGHTS", 1067), ("wiper", "WIPER", 1109))
    for key, label, top in rows:
        ops.extend(lit_ops(text_at(label, "arialbd.ttf", 216, top + 9, 12), CYAN, 0.6))
        if key != "lights":
            for cell, x in enumerate((348, 370)):
                ox, oy = canvas_int(x, top)
                ops.extend(("fill", raster(s), ghost_rgb(CYAN, 0.4)) for s in race_digit("8", ox, oy))
                scene.slot("vehicle_%s_%d" % (key, cell), cell_window(ox, oy, 16 * S, 30 * S),
                           ["vs_" + d for d in "0123456789"] + ["vs_dash"])
    ox, oy = canvas_int(348, 983)
    for digit in "0123456789-":
        scene.sprite("vs_" + ("dash" if digit == "-" else digit),
                     cell_window(ox, oy, 16 * S, 30 * S), lit_ops(race_digit(digit, ox, oy), CYAN))

    for key, top, x0, x1 in (("lights", 1067, 278, 388), ("state", 1109, 290, 335)):
        status_win = window(DBOX((x0, top, x1, top + 30)))
        names = []
        for state, word in (("on", "ON"), ("off", "OFF"), ("unknown", "--")):
            text_x = 336 if key == "lights" else x0
            if state == "unknown":
                dashes = [shape for x in (text_x, text_x + 22)
                          for shape in race_digit("-", *canvas_int(x, top))]
                status_ops = lit_ops(dashes, CYAN, 0.6)
            else:
                status_ops = lit_ops(text_at(word, "arialbd.ttf", text_x, top + 7, 17), CYAN, 0.6)
            if key == "lights":
                lamp = [Stroke([P(312, top + 4), P(303, top + 5), P(298, top + 11),
                                P(298, top + 19), P(303, top + 25), P(312, top + 26),
                                P(312, top + 4)], 1.7 * S)]
                lamp += [Stroke([P(283, top + y), P(294, top + y)], 1.7 * S) for y in (7, 15, 23)]
                if state == "on":
                    status_ops += lit_ops(lamp, CYAN, 0.6)
                else:
                    status_ops += [("fill", raster(s), (35, 35, 35)) for s in lamp]
            name = "vs_%s_%s" % (key, state)
            scene.sprite(name, status_win, status_ops)
            names.append(name)
        scene.slot("vehicle_lights" if key == "lights" else "vehicle_wiper_state", status_win, names)
    scene.sprite("vehicle_static", win, ops)


# ------------------------------------------------------------------ main
LAYOUT = (
    (build_left, (0, 0, 376, 288)),
    (build_speedo, (408, 0, 464, 296)),
    (build_right, (904, 0, 376, 288)),
    (build_flags, (0, 370, 400, 120)),
    (build_odometer, (448, 400, 384, 80)),
    (build_gear, (448, 578, 384, 142)),
    (build_race, (0, 504, 432, 216)),
    (build_tach, (848, 496, 432, 224)),
)


def render_layer(win, ops, base=None):
    x, y, w, h = win
    layer = Layer(x, y, w, h, base)
    for op in ops:
        if op[0] == "fill":
            layer.fill(op[1], op[2])
        else:
            layer.light(*op[1:])
    return layer


def fit_scene(scene, target):
    """Fit a calibrated group uniformly, moving its static art and slots together."""
    boxes = [(s["x"], s["y"], s["x"] + s["w"], s["y"] + s["h"]) for s in scene.slots.values()]
    for m, *_ in scene.panels + scene.ghosts + scene.static:
        x0, y0, x1, y1 = m.bbox()
        boxes.append((x0 - MARGIN, y0 - MARGIN, x1 + MARGIN, y1 + MARGIN))
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    source = (x0, y0, x1 - x0, y1 - y0)
    tx, ty, tw, th = target
    scale = min(tw / source[2], th / source[3])
    left = tx + (tw - source[2] * scale) / 2
    top = ty + (th - source[3] * scale) / 2

    def place(win):
        x, y, w, h = win
        return (round(left + (x - x0) * scale), round(top + (y - y0) * scale),
                max(1, round(w * scale)), max(1, round(h * scale)))

    bg_ops = ([("fill", m, rgb) for m, rgb in scene.panels + scene.ghosts]
              + [("lit", m, rgb, glow, gain) for m, rgb, glow, gain in scene.static])
    position = place(source)
    background = render_layer(source, bg_ops).rgba().resize(position[2:], Image.Resampling.LANCZOS)
    images = {}
    for name, (win, ops) in scene.sprites.items():
        images[name] = render_layer(win, ops).rgba().resize(place(win)[2:], Image.Resampling.LANCZOS)
    slots = {}
    for name, info in scene.slots.items():
        x, y, w, h = place((info["x"], info["y"], info["w"], info["h"]))
        slots[name] = {"x": x, "y": y, "w": w, "h": h, "images": info["images"]}
    return position[:2], background, images, slots


def night_image(image):
    """The same image/alpha with reduced luminance and saturation, as on the Z06."""
    rgb = ImageEnhance.Color(image.convert("RGB")).enhance(NIGHT_SATURATION)
    rgb = rgb.point(lambda p: round(p * NIGHT_BRIGHTNESS))
    if image.mode == "RGBA":
        rgb.putalpha(image.getchannel("A"))
    return rgb


def main():
    t_start = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    for f in os.listdir(OUT_DIR):
        if f.endswith(".png") or f == "manifest.json":
            os.remove(os.path.join(OUT_DIR, f))

    background = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 255))
    rendered = {}
    slots = {"bg": {"x": 0, "y": 0, "w": CANVAS_W, "h": CANVAS_H, "images": ["bg"]}}
    for build, target in LAYOUT:
        scene = Scene()
        build(scene)
        position, static, sprites, group_slots = fit_scene(scene, target)
        if set(sprites) & set(rendered) or set(group_slots) & set(slots):
            raise ValueError("Duplicate image or slot in %s" % build.__name__)
        background.alpha_composite(static, dest=position)
        rendered.update(sprites)
        slots.update(group_slots)
    rendered["bg"] = background.convert("RGB")
    images = {}
    for name, day in rendered.items():
        for image_name, image in ((name, day), (name + "_night", night_image(day))):
            image.save(os.path.join(OUT_DIR, image_name + ".png"), compress_level=9)
            images[image_name] = {"file": image_name + ".png", "w": image.width, "h": image.height}
    for info in slots.values():
        info["images"] = info["images"] + [name + "_night" for name in info["images"]]
    for sname, s in slots.items():
        for img in s["images"]:
            if (images[img]["w"], images[img]["h"]) != (s["w"], s["h"]):
                raise SystemExit("size mismatch: slot %s image %s" % (sname, img))

    manifest = {"canvas": [CANVAS_W, CANVAS_H], "images": images, "slots": slots}
    with open(os.path.join(OUT_DIR, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1)
    print("rendered %d images, %d slots in %.1fs" % (len(images), len(slots), time.time() - t_start))


if __name__ == "__main__":
    main()
