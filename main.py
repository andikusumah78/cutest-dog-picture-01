#!/usr/bin/env python3
"""Cutest Dog Picture Showdown — an AI-generated dog picture, drawn by code.

A golden retriever puppy in a sunny meadow: big round eyes, floppy ears,
open happy mouth with its tongue out, a red bandana with white dots, front
paws resting on the grass, a butterfly drifting past. Pure Python 3.13
standard library only: the PNG is encoded by hand with zlib, every shape
is drawn from vector geometry by this program, and there is no network, no
file read, no randomness and no clock: two runs produce byte-identical
output.

Run:  python3 main.py            (writes out/entry.png)
      MAKEFUN_OUTPUT_DIR=/x python3 main.py   (writes /x/entry.png)
"""

import math
import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
SKY_TOP = (206, 231, 247)
SKY_BOT = (255, 241, 216)
GLOW = (255, 250, 230)
GRASS = (172, 203, 132)
GRASS_DARK = (142, 180, 108)
GRASS_LIGHT = (192, 218, 152)
SHADOW = (96, 110, 70)

FUR = (233, 178, 92)
FUR_LIGHT = (247, 207, 142)
FUR_DARK = (198, 138, 58)
FUR_CREAM = (252, 240, 214)
EAR_DARK = (186, 122, 48)
LINE = (110, 74, 44)
BLUSH = (244, 170, 150)
NOSE = (56, 42, 34)
MOUTH = (96, 54, 44)
TONGUE = (240, 128, 138)
TONGUE_DARK = (212, 98, 110)
IRIS = (124, 84, 46)
IRIS_DARK = (96, 62, 32)
PUPIL = (52, 36, 24)
EYE_WHITE = (255, 253, 248)
BANDANA = (214, 74, 66)
BANDANA_DARK = (176, 56, 50)
PETAL = (255, 253, 246)
DAISY = (244, 196, 66)
WING = (240, 150, 60)
WING_DARK = (214, 118, 40)

# ---------------------------------------------------------------- canvas
buf = bytearray(W * H * 3)


def blend(x, y, color, alpha):
    """Blend one pixel. alpha 0..1."""
    if x < 0 or y < 0 or x >= W or y >= H or alpha <= 0.0:
        return
    i = (y * W + x) * 3
    if alpha >= 1.0:
        buf[i] = color[0]
        buf[i + 1] = color[1]
        buf[i + 2] = color[2]
        return
    a = alpha
    buf[i] = int(buf[i] * (1.0 - a) + color[0] * a + 0.5)
    buf[i + 1] = int(buf[i + 1] * (1.0 - a) + color[1] * a + 0.5)
    buf[i + 2] = int(buf[i + 2] * (1.0 - a) + color[2] * a + 0.5)


def hspan(x0f, x1f, y, color, alpha=1.0):
    """Fill a horizontal span with fractional edge coverage."""
    if y < 0 or y >= H or alpha <= 0.0:
        return
    x0 = int(math.floor(x0f))
    x1 = int(math.floor(x1f))
    if x1 < 0 or x0 >= W:
        return
    if 0 <= x0 < W:
        frac = 1.0 - (x0f - x0)
        if x0 == x1:
            frac = max(0.0, x1f - x0f)
        blend(x0, y, color, alpha * min(1.0, frac))
    if x1 != x0 and 0 <= x1 < W:
        frac = x1f - x1
        blend(x1, y, color, alpha * min(1.0, frac))
    lo = max(0, x0 + 1)
    hi = min(W - 1, x1 - 1)
    if hi >= lo:
        i = (y * W + lo) * 3
        r, g, b = color
        if alpha >= 1.0:
            for xx in range(lo, hi + 1):
                buf[i] = r
                buf[i + 1] = g
                buf[i + 2] = b
                i += 3
        else:
            for xx in range(lo, hi + 1):
                buf[i] = int(buf[i] * (1.0 - alpha) + r * alpha + 0.5)
                buf[i + 1] = int(buf[i + 1] * (1.0 - alpha) + g * alpha + 0.5)
                buf[i + 2] = int(buf[i + 2] * (1.0 - alpha) + b * alpha + 0.5)
                i += 3


def ellipse(cx, cy, rx, ry, color, alpha=1.0):
    """Filled ellipse with antialiased edges."""
    y0 = max(0, int(math.floor(cy - ry)))
    y1 = min(H - 1, int(math.ceil(cy + ry)))
    for y in range(y0, y1 + 1):
        dy = (y + 0.5 - cy) / ry
        if abs(dy) >= 1.0:
            continue
        half = rx * math.sqrt(1.0 - dy * dy)
        hspan(cx - half, cx + half, y, color, alpha)


def circle(cx, cy, r, color, alpha=1.0):
    ellipse(cx, cy, r, r, color, alpha)


def poly(points, color, alpha=1.0):
    """Filled polygon (even-odd) with antialiased span edges."""
    if len(points) < 3:
        return
    ys = [p[1] for p in points]
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(H - 1, int(math.ceil(max(ys))))
    n = len(points)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, y1p = points[i]
            x2, y2p = points[(i + 1) % n]
            if (y1p <= yc < y2p) or (y2p <= yc < y1p):
                t = (yc - y1p) / (y2p - y1p)
                xs.append(x1 + t * (x2 - x1))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            hspan(xs[k], xs[k + 1], y, color, alpha)


def dot_path(points, radius, color, alpha=1.0):
    """Draw a thick polyline as a chain of small discs."""
    for (x, y) in points:
        circle(x, y, radius, color, alpha)


def line_pts(x0, y0, x1, y1, step=1.0):
    dx, dy = x1 - x0, y1 - y0
    n = max(1, int(math.hypot(dx, dy) / step))
    return [(x0 + dx * i / n, y0 + dy * i / n) for i in range(n + 1)]


def arc_pts(cx, cy, rx, ry, a0, a1, step_deg=3.0):
    pts = []
    a = a0
    while a <= a1:
        r = math.radians(a)
        pts.append((cx + rx * math.cos(r), cy + ry * math.sin(r)))
        a += step_deg
    return pts


def daisy(cx, cy, s):
    """One small white daisy: six petals around a yellow centre."""
    for k in range(6):
        a = math.radians(k * 60.0)
        px = cx + 0.62 * s * math.cos(a)
        py = cy + 0.62 * s * math.sin(a)
        ellipse(px, py, 0.42 * s, 0.42 * s, PETAL)
    circle(cx, cy, 0.34 * s, DAISY)
    circle(cx - 2, cy - 2, 0.14 * s, (250, 220, 110))


# ---------------------------------------------------------------- background
for y in range(H):
    t = y / (H - 1)
    r = int(SKY_TOP[0] * (1 - t) + SKY_BOT[0] * t + 0.5)
    g = int(SKY_TOP[1] * (1 - t) + SKY_BOT[1] * t + 0.5)
    b = int(SKY_TOP[2] * (1 - t) + SKY_BOT[2] * t + 0.5)
    i = y * W * 3
    for x in range(W):
        buf[i] = r
        buf[i + 1] = g
        buf[i + 2] = b
        i += 3

# soft sun glow, top right
for _i in range(24):
    _f = 1.0 - _i / 24.0
    ellipse(830, 170, 330 * _f, 300 * _f, GLOW, 0.022)

# grass band along the bottom
for y in range(830, H):
    t = (y - 830) / (H - 1 - 830)
    r = int(GRASS_LIGHT[0] * (1 - t) + GRASS_DARK[0] * t + 0.5)
    g = int(GRASS_LIGHT[1] * (1 - t) + GRASS_DARK[1] * t + 0.5)
    b = int(GRASS_LIGHT[2] * (1 - t) + GRASS_DARK[2] * t + 0.5)
    i = y * W * 3
    for x in range(W):
        buf[i] = r
        buf[i + 1] = g
        buf[i + 2] = b
        i += 3
# grass horizon line
hspan(0, W, 830, GRASS_DARK, 0.35)
hspan(0, W, 831, GRASS_DARK, 0.25)

# soft shadow under the puppy
ellipse(512, 952, 310, 30, SHADOW, 0.20)
ellipse(512, 952, 250, 22, SHADOW, 0.16)

# daisies in the grass, off to the sides so the dog stays the subject
daisy(150, 900, 26)
daisy(872, 884, 24)
daisy(916, 950, 20)
daisy(108, 962, 20)

# butterfly drifting past, top left
ellipse(196, 208, 30, 20, WING)
ellipse(238, 208, 30, 20, WING)
ellipse(198, 214, 22, 13, WING_DARK, 0.6)
ellipse(236, 214, 22, 13, WING_DARK, 0.6)
dot_path(line_pts(217, 196, 217, 232, 1.5), 3, (80, 56, 40))
dot_path(line_pts(217, 196, 206, 182, 1.5), 1.6, (80, 56, 40), 0.8)
dot_path(line_pts(217, 196, 228, 182, 1.5), 1.6, (80, 56, 40), 0.8)

# ---------------------------------------------------------------- the puppy
# chest, peeking above the grass
ellipse(512, 830, 250, 170, FUR)
ellipse(512, 830, 190, 130, FUR_LIGHT, 0.7)
ellipse(512, 856, 130, 90, FUR_CREAM, 0.8)

# floppy ears, behind the head
poly([(296, 326), (404, 302), (428, 470), (402, 652), (322, 636),
      (288, 458)], FUR)
poly([(728, 326), (620, 302), (596, 470), (622, 652), (702, 636),
      (736, 458)], FUR)
# ear inner shading and fold
poly([(316, 356), (396, 340), (410, 470), (390, 606), (338, 594),
      (312, 458)], EAR_DARK, 0.45)
poly([(708, 356), (628, 340), (614, 470), (634, 606), (686, 594),
      (712, 458)], EAR_DARK, 0.45)
dot_path(line_pts(404, 302, 336, 318), 3, FUR_DARK, 0.35)
dot_path(line_pts(620, 302, 688, 318), 3, FUR_DARK, 0.35)

# head
ellipse(512, 500, 206, 196, FUR)
# forehead highlight
ellipse(512, 420, 128, 78, FUR_LIGHT, 0.6)
# lighter muzzle and cheeks
ellipse(512, 580, 142, 96, FUR_LIGHT, 0.75)
ellipse(512, 606, 106, 62, FUR_CREAM, 0.85)

# eyebrows: two soft raised arcs
dot_path(arc_pts(438, 452, 44, 26, 200, 340, 4), 4, FUR_DARK, 0.5)
dot_path(arc_pts(586, 452, 44, 26, 200, 340, 4), 4, FUR_DARK, 0.5)

# eyes: big, round, bright
for ex in (438, 586):
    ellipse(ex, 472, 48, 54, EYE_WHITE)
    circle(ex, 476, 35, IRIS)
    circle(ex, 476, 25, IRIS_DARK, 0.5)
    ellipse(ex, 478, 16, 24, PUPIL)
    circle(ex - 13, 458, 11, (255, 255, 255))
    circle(ex + 12, 490, 5, (255, 255, 255), 0.9)
    # upper lash line
    dot_path(arc_pts(ex, 472, 48, 54, 195, 345, 4), 3, LINE, 0.5)

# blush
ellipse(384, 556, 34, 20, BLUSH, 0.45)
ellipse(640, 556, 34, 20, BLUSH, 0.45)

# nose: big, dark, shiny
ellipse(512, 556, 52, 36, NOSE)
ellipse(512, 548, 40, 22, (72, 54, 44), 0.6)
circle(496, 544, 10, (255, 255, 255), 0.85)
circle(524, 566, 5, (255, 255, 255), 0.5)

# happy open mouth with the tongue out
ellipse(512, 622, 68, 42, MOUTH)
ellipse(512, 636, 42, 32, TONGUE)
ellipse(512, 640, 30, 22, TONGUE_DARK, 0.35)
dot_path(line_pts(512, 614, 512, 652, 1.5), 2, TONGUE_DARK, 0.6)
# mouth corners curving up
dot_path(arc_pts(452, 606, 26, 18, 90, 200, 4), 2.5, LINE, 0.7)
dot_path(arc_pts(572, 606, 26, 18, 340, 90, 4), 2.5, LINE, 0.7)

# red bandana with white dots across the neck
poly([(306, 706), (718, 706), (512, 838)], BANDANA)
poly([(306, 706), (718, 706), (512, 762)], BANDANA_DARK, 0.35)
# knot at the front
circle(512, 712, 26, BANDANA_DARK)
circle(512, 712, 18, BANDANA)
# polka dots on the bandana
for (dx, dy) in ((-160, 726), (-96, 748), (-40, 770), (28, 776), (92, 752),
                 (156, 728), (-120, 716), (60, 720), (120, 716), (0, 800)):
    circle(512 + dx, dy, 7, (255, 250, 240), 0.9)

# front paws resting on the grass
ellipse(414, 902, 72, 42, FUR)
ellipse(610, 902, 72, 42, FUR)
ellipse(414, 892, 72, 34, FUR_LIGHT, 0.8)
ellipse(610, 892, 72, 34, FUR_LIGHT, 0.8)
# toe lines
for px in (414, 610):
    for tx in (px - 22, px + 2, px + 26):
        dot_path(line_pts(tx, 902, tx, 924, 1.5), 1.8, LINE, 0.5)

# ---------------------------------------------------------------- PNG encode
def chunk(ctype, data):
    out = struct.pack(">I", len(data)) + ctype + data
    out += struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
    return out


raw = bytearray()
for y in range(H):
    raw.append(0)  # filter: none
    raw += buf[y * W * 3:(y + 1) * W * 3]

png = b"\x89PNG\r\n\x1a\n"
png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
png += chunk(b"IEND", b"")

outdir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "out"
os.makedirs(outdir, exist_ok=True)
path = os.path.join(outdir, "entry.png")
with open(path, "wb") as f:
    f.write(png)
print("wrote %s (%d bytes)" % (path, len(png)))
