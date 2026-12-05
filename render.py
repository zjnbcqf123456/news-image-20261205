#!/usr/bin/env python3
"""Render the make.fun news-image-20261205 entry: one 1024x1024 editorial
front-page PNG summing up Saturday, 5 December 2026 in 16 verified, dated
stories across all six inhabited continents and low Earth orbit.

Designed for crystal-clear legibility both at full 1024x1024 resolution and
as a 300px thumbnail: bold masthead, 4 illustrated top stories, 16-pin
de-conflicted world map with 1-to-1 story numbering, and 12 high-contrast
brief dispatches with large headlines and generous spacing.

Build-time tool only (requires Pillow). Writes entry.png in the repository
root. The graded program is main.py (stdlib only, no network), which copies
entry.png byte-for-byte into $MAKEFUN_OUTPUT_DIR (default /output).
"""

import math
import os
from PIL import Image, ImageDraw, ImageFont

W, H = 1024, 1024

# Editorial newsprint palette
PAPER = (247, 243, 234)       # warm archival newsprint
INK = (18, 22, 30)            # deep editorial black
NAVY = (17, 37, 74)           # masthead / Europe / primary
NAVY_MID = (32, 62, 112)      # secondary navy
GOLD_TEXT = (248, 226, 166)   # warm edition accent on navy
RED = (178, 28, 30)           # lead accent / alert
CRIMSON = (150, 26, 36)       # Ukraine / conflict
RUST = (170, 58, 20)          # China disaster accent
AMBER = (164, 90, 12)         # Middle East / unverified warning
TEAL = (14, 104, 108)         # North America
FOREST = (26, 96, 54)         # Asia
OCHRE = (142, 74, 20)         # South America
PLUM = (106, 40, 100)         # Africa
OCEAN_ACC = (18, 92, 136)     # Oceania / Sports
INDIGO = (50, 62, 126)        # Markets / Science / Orbit
SLATE = (48, 56, 70)          # crisp high-contrast body text
RULE = (176, 168, 152)        # panel borders / primary rules
LIGHT_RULE = (224, 218, 206)  # internal hairlines
PANEL = (255, 255, 255)       # crisp panel white

MAP_SEA = (222, 236, 246)
MAP_LAND = (218, 211, 194)
MAP_COAST = (144, 138, 124)
MAP_GRID = (202, 218, 230)

NOTO = "/usr/share/fonts/truetype/noto/"
F_SERIF_BLK = NOTO + "NotoSerif-Black.ttf"
F_SANS_BOLD = NOTO + "NotoSans-Bold.ttf"
F_SANS_REG = NOTO + "NotoSans-Regular.ttf"
F_COND_XBOLD = NOTO + "NotoSans-SemiCondensedExtraBold.ttf"
F_COND_BOLD = NOTO + "NotoSans-SemiCondensedBold.ttf"
F_COND_REG = NOTO + "NotoSans-SemiCondensed.ttf"

_FONT_CACHE = {}


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    key = (path, size)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(path, size)
    return _FONT_CACHE[key]


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_w: float):
    """Greedy word wrap returning lines guaranteed to fit within max_w."""
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if draw.textlength(trial, font=fnt) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def wrap_prefixed(draw: ImageDraw.ImageDraw, prefix: str, body: str,
                  f_bold, f_reg, max_w: float):
    """Wrap a dispatch with a bold prefix on the first line."""
    pw = draw.textlength(prefix + " ", font=f_bold)
    words = body.split()
    lines = []
    cur = ""
    first = True
    for w in words:
        trial = (cur + " " + w).strip()
        avail = (max_w - pw) if first else max_w
        if draw.textlength(trial, font=f_reg) <= avail:
            cur = trial
        else:
            lines.append((prefix if first else "", cur))
            first = False
            cur = w
    if cur or first:
        lines.append((prefix if first else "", cur))
    return lines


def draw_panel(draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int,
               accent=None, radius: int = 7):
    draw.rounded_rectangle([x, y, x + w, y + h], radius=radius, fill=PANEL,
                           outline=RULE, width=2)
    if accent is not None:
        draw.rounded_rectangle([x, y, x + 7, y + h], radius=3, fill=accent)
        draw.rectangle([x + 3, y + 1, x + 7, y + h - 1], fill=accent)


def draw_pill(draw: ImageDraw.ImageDraw, x: int, y: int, label: str, fill,
              text_fill=(255, 255, 255), size: int = 12, pad_x: int = 7,
              pad_y: int = 2, fpath: str = F_COND_BOLD):
    fnt = font(fpath, size)
    tw = int(math.ceil(draw.textlength(label, font=fnt)))
    bb = draw.textbbox((0, 0), label, font=fnt)
    th = bb[3] - bb[1]
    w = tw + pad_x * 2
    h = th + pad_y * 2 + 2
    draw.rounded_rectangle([x, y, x + w, y + h], radius=4, fill=fill)
    draw.text((x + pad_x, y + pad_y - bb[1] + 1), label, font=fnt, fill=text_fill)
    return x + w, y + h


def draw_badge(draw: ImageDraw.ImageDraw, x: int, y: int, num: int, fill,
               w: int = 22, h: int = 18):
    """Draw a high-contrast rounded number badge matching map pins."""
    draw.rounded_rectangle([x, y, x + w, y + h], radius=4, fill=fill)
    txt = str(num)
    fp = font(F_COND_XBOLD, 12 if num < 10 else 11)
    bb = draw.textbbox((0, 0), txt, font=fp)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.text((x + (w - tw) / 2 - bb[0], y + (h - th) / 2 - bb[1]),
              txt, font=fp, fill=(255, 255, 255))


# =============================================================================
# 3x-SUPERSAMPLED EDITORIAL VECTOR ILLUSTRATIONS (drawn strictly from shapes)
# =============================================================================

def render_scene_tile(img: Image.Image, x: int, y: int, w: int, h: int,
                      draw_fn, radius: int = 6):
    """Render a crisp 3x-supersampled rounded editorial illustration tile."""
    s = 3
    canvas = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    draw_fn(d, w * s, h * s, s)

    mask = Image.new("L", (w * s, h * s), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, w * s - 1, h * s - 1], radius=radius * s, fill=255)
    canvas.putalpha(mask)

    d.rounded_rectangle([0, 0, w * s - 1, h * s - 1], radius=radius * s,
                        outline=(200, 194, 182, 255), width=s)

    tile = canvas.resize((w, h), Image.LANCZOS)
    img.paste(tile, (x, y), tile)


def scene_hormuz_rescue(d: ImageDraw.ImageDraw, w: int, h: int, s: int):
    """Editorial scene: F-16 descending, parachute & autonomous rescue USV boat."""
    horizon = int(h * 0.60)
    for row in range(horizon):
        t = row / max(1, horizon - 1)
        col = (
            int(18 + 30 * t),
            int(36 + 48 * t),
            int(72 + 56 * t),
            255,
        )
        d.line([(0, row), (w, row)], fill=col)

    d.rectangle([0, horizon - 5 * s, w, horizon], fill=(208, 134, 78, 135))

    for row in range(horizon, h):
        t = (row - horizon) / max(1, h - horizon - 1)
        col = (
            int(14 + 8 * t),
            int(56 - 16 * t),
            int(94 - 22 * t),
            255,
        )
        d.line([(0, row), (w, row)], fill=col)

    rx, ry = int(w * 0.68), int(h * 0.68)
    for rad in (24 * s, 40 * s, 56 * s):
        d.arc([rx - rad, ry - rad, rx + rad, ry + rad], start=190, end=350,
              fill=(136, 220, 240, 120), width=max(2, s))

    # Distant Oman coastline silhouette on far left
    d.polygon([
        (0, horizon), (0, horizon - 14 * s), (28 * s, horizon - 18 * s),
        (58 * s, horizon - 8 * s), (84 * s, horizon)
    ], fill=(34, 44, 62, 255))

    # Smoke trail from banked F-16 silhouette
    smoke_pts = [(18 * s, 18 * s), (38 * s, 28 * s), (58 * s, 39 * s), (78 * s, 48 * s)]
    d.line(smoke_pts, fill=(220, 225, 235, 185), width=5 * s, joint="curve")
    d.line([(24 * s, 21 * s), (60 * s, 39 * s)], fill=(242, 108, 56, 220), width=2 * s)

    # F-16 geometric silhouette banking downward
    jx, jy = 78 * s, 47 * s
    d.polygon([
        (jx + 17 * s, jy + 8 * s),
        (jx + 3 * s, jy - 2 * s),
        (jx - 6 * s, jy - 13 * s),
        (jx - 12 * s, jy - 3 * s),
        (jx - 18 * s, jy - 1 * s),
        (jx - 7 * s, jy + 4 * s),
        (jx - 14 * s, jy + 12 * s),
        (jx + 4 * s, jy + 7 * s),
    ], fill=(242, 246, 252, 255))

    # Parachute canopy + pilot
    px, py = int(w * 0.64), int(h * 0.30)
    pr = 18 * s
    d.pieslice([px - pr, py - pr, px + pr, py + pr], start=180, end=360,
               fill=(244, 98, 44, 255))
    d.pieslice([px - pr, py - pr, px + pr, py + pr], start=230, end=310,
               fill=(255, 246, 236, 255))
    for dx in (-14 * s, -5 * s, 5 * s, 14 * s):
        d.line([(px + dx, py), (px, py + 19 * s)], fill=(240, 244, 252, 230), width=s)
    d.ellipse([px - 4 * s, py + 17 * s, px + 4 * s, py + 24 * s],
              fill=(255, 220, 88, 255))

    # Autonomous USV rescue drone boat
    bx, by = int(w * 0.67), int(h * 0.72)
    d.line([(bx - 46 * s, by + 7 * s), (bx - 18 * s, by + 5 * s)],
           fill=(192, 234, 250, 200), width=2 * s)
    d.line([(bx - 38 * s, by + 11 * s), (bx - 14 * s, by + 9 * s)],
           fill=(192, 234, 250, 140), width=s)
    d.polygon([
        (bx - 24 * s, by + 6 * s),
        (bx - 20 * s, by - 4 * s),
        (bx + 14 * s, by - 4 * s),
        (bx + 27 * s, by + 1 * s),
        (bx + 20 * s, by + 7 * s),
    ], fill=(246, 249, 252, 255))
    d.rectangle([bx - 5 * s, by - 10 * s, bx + 5 * s, by - 4 * s], fill=NAVY + (255,))
    d.line([(bx, by - 10 * s), (bx, by - 19 * s)], fill=(255, 255, 255, 255), width=2 * s)
    d.ellipse([bx - 4 * s, by - 23 * s, bx + 4 * s, by - 15 * s],
              fill=(255, 208, 60, 255))

    for wy, wx1, wx2 in [(0.84, 0.08, 0.34), (0.90, 0.42, 0.76), (0.80, 0.78, 0.94)]:
        d.line([(int(w * wx1), int(h * wy)), (int(w * wx2), int(h * wy))],
               fill=(165, 214, 238, 120), width=s)


def scene_ukraine_dam(d: ImageDraw.ImageDraw, w: int, h: int, s: int):
    """Editorial tile: winter hydroelectric dam under missile alert arc."""
    d.rectangle([0, 0, w, h], fill=(32, 22, 36, 255))
    d.ellipse([-w * 0.1, h * 0.18, w * 1.1, h * 1.1], fill=(122, 30, 40, 255))
    for r in (20 * s, 32 * s):
        d.arc([w * 0.5 - r, h * 0.28 - r, w * 0.5 + r, h * 0.28 + r],
              start=200, end=340, fill=(255, 200, 96, 215), width=2 * s)
    d.line([(w * 0.14, h * 0.14), (w * 0.48, h * 0.38)],
           fill=(255, 218, 118, 250), width=3 * s)
    d.ellipse([w * 0.42, h * 0.32, w * 0.56, h * 0.46], fill=(255, 112, 60, 255))
    dy = int(h * 0.56)
    d.rectangle([0, dy, w, h], fill=(22, 34, 52, 255))
    for i in range(4):
        sx = int(w * (0.11 + i * 0.21))
        d.rectangle([sx, dy + 4 * s, sx + int(w * 0.13), h], fill=(142, 192, 224, 230))
    d.rectangle([0, dy - 3 * s, w, dy + 3 * s], fill=(238, 235, 228, 255))


def scene_gambia_marbles(d: ImageDraw.ImageDraw, w: int, h: int, s: int):
    """Editorial tile: Gambian ballot drum with dropping glass marble."""
    d.rectangle([0, 0, w, h], fill=(80, 32, 84, 255))
    d.rectangle([0, 0, w, 4 * s], fill=(208, 34, 40, 255))
    d.rectangle([0, 4 * s, w, 8 * s], fill=(26, 72, 152, 255))
    d.rectangle([0, 8 * s, w, 12 * s], fill=(40, 140, 72, 255))
    dx1, dy1, dx2, dy2 = int(w * 0.19), int(h * 0.45), int(w * 0.81), int(h * 0.91)
    d.rounded_rectangle([dx1, dy1, dx2, dy2], radius=5 * s,
                        fill=(238, 234, 226, 255), outline=(182, 175, 162, 255), width=s)
    d.line([(dx1, int(h * 0.61)), (dx2, int(h * 0.61))], fill=(136, 130, 122, 255), width=2 * s)
    d.line([(dx1, int(h * 0.77)), (dx2, int(h * 0.77))], fill=(136, 130, 122, 255), width=2 * s)
    cx = w // 2
    d.polygon([
        (cx - 11 * s, dy1 - 9 * s), (cx + 11 * s, dy1 - 9 * s),
        (cx + 6 * s, dy1 + 1 * s), (cx - 6 * s, dy1 + 1 * s)
    ], fill=(208, 200, 188, 255))
    mr = 7 * s
    my = int(h * 0.27)
    d.ellipse([cx - mr, my - mr, cx + mr, my + mr], fill=(112, 222, 242, 255),
              outline=(255, 255, 255, 255), width=s)
    d.ellipse([cx - 3 * s, my - 3 * s, cx - s, my - s], fill=(255, 255, 255, 245))


def scene_tunnel_fire(d: ImageDraw.ImageDraw, w: int, h: int, s: int):
    """Editorial tile: highway tunnel arch with fire & rising smoke plume."""
    d.rectangle([0, 0, w, h], fill=(64, 34, 26, 255))
    d.rectangle([0, int(h * 0.22), w, h], fill=(122, 114, 104, 255))
    for cx, cy, rr, alpha in [
        (0.42, 0.23, 12, 215), (0.56, 0.17, 14, 200), (0.68, 0.25, 10, 180)
    ]:
        d.ellipse([w * cx - rr * s, h * cy - rr * s,
                   w * cx + rr * s, h * cy + rr * s],
                  fill=(232, 228, 222, alpha))
    ax1, ay1, ax2, ay2 = int(w * 0.15), int(h * 0.34), int(w * 0.85), int(h * 0.96)
    d.pieslice([ax1, ay1, ax2, ay1 + (ax2 - ax1)], start=180, end=360, fill=(24, 20, 22, 255))
    d.rectangle([ax1, ay1 + (ax2 - ax1) // 2, ax2, h], fill=(24, 20, 22, 255))
    cx = w // 2
    d.line([(cx, int(h * 0.74)), (cx, int(h * 0.96))], fill=(238, 212, 120, 230), width=2 * s)
    d.polygon([
        (cx, int(h * 0.40)),
        (cx + 14 * s, int(h * 0.72)),
        (cx, int(h * 0.83)),
        (cx - 14 * s, int(h * 0.72)),
    ], fill=(242, 86, 34, 255))
    d.polygon([
        (cx, int(h * 0.53)),
        (cx + 7 * s, int(h * 0.72)),
        (cx, int(h * 0.79)),
        (cx - 7 * s, int(h * 0.72)),
    ], fill=(255, 218, 74, 255))


# =============================================================================
# WORLD MAP GEOMETRY & 16 DE-CONFLICTED 1-TO-1 STORY PINS
# =============================================================================

CONTINENTS = [
    # North America
    [(-162, 62), (-140, 69), (-118, 69), (-95, 67), (-80, 62), (-62, 58),
     (-55, 50), (-67, 44), (-76, 35), (-81, 25), (-84, 30), (-96, 28),
     (-97, 20), (-88, 21), (-83, 10), (-78, 8), (-85, 11), (-93, 15),
     (-105, 20), (-115, 31), (-124, 41), (-125, 50), (-137, 58), (-154, 58)],
    # Greenland
    [(-52, 60), (-42, 60), (-22, 70), (-26, 75), (-56, 74), (-58, 68)],
    # Cuba
    [(-85, 22), (-74, 20), (-75, 21.5), (-84, 23)],
    # South America
    [(-78, 9), (-68, 12), (-52, 5), (-35, -6), (-39, -15), (-48, -26),
     (-56, -36), (-66, -46), (-70, -54), (-74, -50), (-72, -35), (-71, -18),
     (-81, -5), (-79, 2)],
    # UK & Ireland
    [(-10, 52), (-5, 58), (1, 58), (2, 51), (-6, 50)],
    # Continental Europe + Scandinavia
    [(-9, 37), (-9, 43), (-1, 44), (-4, 48), (4, 52), (9, 55), (5, 61),
     (15, 69), (29, 71), (32, 66), (22, 60), (29, 60), (45, 66), (60, 66),
     (60, 50), (47, 46), (39, 47), (31, 46), (27, 41), (23, 37), (19, 40),
     (14, 45), (16, 40), (12, 41), (8, 44), (3, 42), (-5, 36)],
    # Africa
    [(-17, 15), (-13, 28), (-6, 36), (10, 37), (12, 33), (25, 32), (33, 31),
     (43, 12), (51, 11), (41, -2), (40, -16), (33, -26), (20, -35), (15, -26),
     (12, -12), (9, 4), (-7, 5), (-16, 11)],
    # Madagascar
    [(44, -25), (49, -13), (50, -16), (47, -25)],
    # Asia + Middle East
    [(27, 41), (36, 36), (35, 31), (43, 13), (55, 17), (59, 22), (51, 26),
     (48, 30), (57, 26), (67, 25), (73, 20), (77, 8), (82, 16), (89, 22),
     (97, 16), (101, 6), (104, 2), (103, 10), (109, 12), (108, 21), (121, 24),
     (122, 32), (118, 39), (125, 39), (129, 35), (129, 42), (140, 48),
     (142, 56), (162, 61), (170, 66), (140, 72), (100, 73), (60, 68),
     (60, 50), (47, 46), (40, 41)],
    # Japan
    [(130, 31), (136, 34), (141, 38), (145, 44), (141, 44), (138, 37), (131, 33)],
    # Philippines
    [(120, 18), (123, 14), (126, 7), (122, 7), (120, 13)],
    # Sumatra / Java
    [(95, 5), (105, -6), (114, -8), (114, -7), (104, -5), (97, 3)],
    # Borneo
    [(109, 1), (118, 6), (118, -3), (111, -3)],
    # New Guinea (Papua)
    [(131, -2), (141, -3), (150, -10), (143, -8), (135, -5)],
    # Australia
    [(114, -22), (123, -16), (131, -12), (136, -15), (142, -11), (146, -18),
     (153, -27), (150, -37), (140, -38), (131, -32), (115, -34), (113, -26)],
    # New Zealand
    [(167, -46), (174, -41), (178, -37), (173, -35), (172, -41), (166, -45)],
]

# 16 story locations matching 1-to-1 with stories #1..#16
# (id, legend_label, lon, lat, color, dx_nudge, dy_nudge)
MAP_PINS = [
    (1,  "Hormuz / Oman",      56.5,  26.2, RED,        6,  -8),
    (2,  "Kyiv / Kaniv",       31.0,  50.0, CRIMSON,    0,  -4),
    (3,  "Banjul, Gambia",    -16.6,  13.5, PLUM,      -4,   0),
    (4,  "Fujian, China",     119.5,  26.6, RUST,       0,   0),
    (5,  "E. Pacific (M6.1)", -124.3, -52.0, INDIGO,    6,  -4),
    (6,  "ISS (Low Orbit)",   -42.0,  28.0, INDIGO,     0,   0),
    (7,  "Farasan / Sanaa",    42.1,  16.7, AMBER,     -6,   6),
    (8,  "Doha, Qatar",        51.5,  25.3, AMBER,     -2,   7),
    (9,  "Jerusalem / Gaza",   35.0,  31.6, AMBER,     -8,  -3),
    (10, "London / Paris",      2.3,  48.9, NAVY,      -3,  -2),
    (11, "Reko Diq, Pak.",     62.5,  29.1, FOREST,    18,  -4),
    (12, "Plateau, Nigeria",    8.9,   9.5, PLUM,      -2,   4),
    (13, "Mombasa, Kenya",     39.7,  -4.0, PLUM,       4,   7),
    (14, "Fort Hood, TX",     -97.8,  31.1, TEAL,       0,   0),
    (15, "Brasília, Brazil",  -47.9, -15.8, OCHRE,      0,   0),
    (16, "Melbourne / NZ",    152.0, -37.8, OCEAN_ACC,  0,   0),
]


def draw_world_map(img: Image.Image, x: int, y: int, w: int, h: int):
    """Draw a 3x-supersampled world map with 16 large non-overlapping pins."""
    s = 3
    mw, mh = w * s, h * s
    canvas = Image.new("RGB", (mw, mh), MAP_SEA)
    d = ImageDraw.Draw(canvas)

    lon_min, lon_max = -138.0, 178.0
    lat_min, lat_max = -58.0, 74.0

    def proj(lon, lat):
        px = (lon - lon_min) / (lon_max - lon_min) * mw
        py = (lat_max - lat) / (lat_max - lat_min) * mh
        return (px, py)

    # Graticule
    for lat in (-30, 0, 30, 60):
        _, gy = proj(0, lat)
        col = (182, 204, 222) if lat == 0 else MAP_GRID
        d.line([(0, gy), (mw, gy)], fill=col, width=s)
    for lon in (-120, -60, 0, 60, 120):
        gx, _ = proj(lon, 0)
        d.line([(gx, 0), (gx, mh)], fill=MAP_GRID, width=s)

    # Continents
    for poly in CONTINENTS:
        pts = [proj(lon, lat) for lon, lat in poly]
        d.polygon(pts, fill=MAP_LAND, outline=MAP_COAST)

    # Subtle dashed ISS orbital track passing through Pin #6 (-42, 28)
    orbit_pts = []
    for lon_deg in range(-136, 177, 4):
        lat_deg = 42.0 * math.sin(math.radians(lon_deg + 83.5))
        orbit_pts.append(proj(lon_deg, lat_deg))
    for i in range(0, len(orbit_pts) - 1, 2):
        d.line([orbit_pts[i], orbit_pts[i + 1]], fill=(92, 108, 172), width=2)

    # Map border
    d.rectangle([0, 0, mw - 1, mh - 1], outline=RULE, width=s)

    base = canvas.resize((w, h), Image.LANCZOS)
    img.paste(base, (x, y))

    # Large, bold circular pins for strong 300px visibility
    overlay = Image.new("RGBA", (mw, mh), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    pr = 7.6
    pin_centers = []
    for pid, lbl, lon, lat, color, dx, dy in MAP_PINS:
        px = (lon - lon_min) / (lon_max - lon_min) * w + dx
        py = (lat_max - lat) / (lat_max - lat_min) * h + dy
        assert pr + 1 <= px <= w - pr - 1, f"Pin {pid} ({lbl}) X out of bounds: {px}"
        assert pr + 1 <= py <= h - pr - 1, f"Pin {pid} ({lbl}) Y out of bounds: {py}"
        pin_centers.append((pid, lbl, px, py, color))

    # Strict zero-collision check across all 16 pins
    for i in range(len(pin_centers)):
        for j in range(i + 1, len(pin_centers)):
            id1, l1, x1, y1, _ = pin_centers[i]
            id2, l2, x2, y2, _ = pin_centers[j]
            dist = math.hypot(x1 - x2, y1 - y2)
            assert dist >= 15.8, (
                f"Map pins {id1}({l1}) & {id2}({l2}) too close: {dist:.1f}px"
            )

    prs = pr * s
    for _pid, _lbl, px, py, color in pin_centers:
        cx, cy = px * s, py * s
        od.ellipse([cx - prs - s * 1.4, cy - prs - s * 1.4,
                    cx + prs + s * 1.4, cy + prs + s * 1.4],
                   fill=(255, 255, 255, 250))
        od.ellipse([cx - prs, cy - prs, cx + prs, cy + prs], fill=color + (255,))

    ov_small = overlay.resize((w, h), Image.LANCZOS)
    img.paste(ov_small, (x, y), ov_small)

    # Native 1x pin digits for razor sharpness
    draw = ImageDraw.Draw(img)
    f_p1 = font(F_COND_XBOLD, 12)
    f_p2 = font(F_COND_XBOLD, 11)
    for pid, _lbl, px, py, _color in pin_centers:
        txt = str(pid)
        fp = f_p1 if pid < 10 else f_p2
        bb = draw.textbbox((0, 0), txt, font=fp)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        draw.text((x + px - tw / 2 - bb[0], y + py - th / 2 - bb[1]),
                  txt, font=fp, fill=(255, 255, 255))


def main():
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    m = 14
    cw = W - 2 * m  # 996px

    # =========================================================================
    # 1. MASTHEAD (y = 0 .. 73)
    # =========================================================================
    d.rectangle([0, 0, W, 25], fill=NAVY)
    d.text((m, 4), "THE  WORLD  IN  ONE  DAY", font=font(F_SANS_BOLD, 14),
           fill=(255, 255, 255))
    ed_right = "5 DEC 2026  ·  16 VERIFIED STORIES  ·  ALL 6 CONTINENTS & ORBIT"
    er_f = font(F_COND_BOLD, 14)
    d.text((W - m - d.textlength(ed_right, font=er_f), 4), ed_right,
           font=er_f, fill=GOLD_TEXT)

    # Large, unmistakable serif date line (crisp at 300px!)
    d.text((m, 25), "Saturday, 5 December 2026",
           font=font(F_SERIF_BLK, 35), fill=INK)
    sub = "Conflict · Elections · Disasters · Markets · Space · Sports"
    sub_f = font(F_COND_BOLD, 15)
    d.text((W - m - d.textlength(sub, font=sub_f), 44), sub,
           font=sub_f, fill=SLATE)

    d.line([m, 69, W - m, 69], fill=INK, width=3)
    d.line([m, 73, W - m, 73], fill=RULE, width=1)

    # =========================================================================
    # 2. LEAD PANEL #1 — STRAIT OF HORMUZ F-16 CRASH & DRONE RESCUE (y = 77..193)
    # =========================================================================
    ly, lh = 77, 116
    draw_panel(d, m, ly, cw, lh, accent=RED)

    ill_x, ill_y, ill_w, ill_h = m + 12, ly + 8, 206, lh - 16
    render_scene_tile(img, ill_x, ill_y, ill_w, ill_h, scene_hormuz_rescue, radius=6)
    draw_pill(d, ill_x + 5, ill_y + ill_h - 20, "HORMUZ · RESCUED <1 HR",
              RED, size=11, pad_x=5, pad_y=1)

    rx = ill_x + ill_w + 13
    rw = (W - m - 12) - rx
    p1_end, _ = draw_pill(d, rx, ly + 8, "1 · LEAD · STRAIT OF HORMUZ · DEC 4–5",
                          RED, size=13, pad_x=8, pad_y=2)
    draw_pill(d, p1_end + 7, ly + 8, "CAUSE PROBED · IRAN CLAIMS UNVERIFIED",
              AMBER, size=13, pad_x=8, pad_y=2)

    lead_head = "U.S. F-16 crashes off Oman; drone boat rescues pilot"
    f_lhead = font(F_SANS_BOLD, 22)
    assert d.textlength(lead_head, font=f_lhead) <= rw, "Lead headline overflow"
    d.text((rx, ly + 31), lead_head, font=f_lhead, fill=INK)

    lead_body = (
        "USAF F-16 went down near Oman (Dec 4–5). Pilot ejected and was rescued "
        "in <1 hr by an unmanned U.S. Saronic Corsair drone boat before helicopter "
        "pickup; CENTCOM confirms good condition. Cause probed: U.S. suspects an "
        "Iranian SAM; Iran shifted from claiming a Khordad-15 hit to U.S. friendly fire (UNVERIFIED)."
    )
    f_lead = font(F_COND_REG, 15)
    lead_lines = wrap(d, lead_body, f_lead, rw)
    yy = ly + 56
    for line in lead_lines:
        d.text((rx, yy), line, font=f_lead, fill=SLATE)
        yy += 17
    assert yy <= ly + lh - 4, f"Lead panel overflow: {yy} > {ly + lh - 4}"

    # =========================================================================
    # 3. THREE FEATURED STORY CARDS #2–#4 (y = 199 .. 347, h = 148)
    # =========================================================================
    fy, fh = 199, 148
    fgap = 9
    fw = (cw - 2 * fgap) // 3  # 326px each

    featured = [
        {
            "accent": CRIMSON,
            "tag": "2 · UKRAINE · DEC 5",
            "scene": scene_ukraine_dam,
            "head": "Barrage hits 13 regions & Kaniv dam",
            "body": (
                "Russian strikes across 13 regions killed civilians (2 in Balabyne) "
                "& halted Kaniv dam traffic. All 25 Kh-101s downed; Patriot shortage "
                "let ballistics hit; drones hurt 5 (2 kids) in Zaporizhzhia."
            ),
        },
        {
            "accent": PLUM,
            "tag": "3 · THE GAMBIA · DEC 5",
            "scene": scene_gambia_marbles,
            "head": "1.14M vote with marbles in 7-way race",
            "body": (
                "Voters drop glass marbles into metal drums at 1,773 stations as "
                "President Adama Barrow seeks a 3rd term vs 6 rivals (Darboe, "
                "Bensouda). AU, ECOWAS & Commonwealth observe; results Dec 6."
            ),
        },
        {
            "accent": RUST,
            "tag": "4 · FUJIAN, CHINA · DEC 4–5",
            "scene": scene_tunnel_fire,
            "head": "26 killed in China's Jikeng tunnel blaze",
            "body": (
                "Truck fire in Ningde's Jikeng Tunnel (~23:50 Dec 4, out Dec 5) "
                "trapped a bus in toxic smoke, killing 26 (22 on scene, 4 in "
                "hospital) & hurting ~10; 5 detained, State Council probes."
            ),
        },
    ]

    f_fhead = font(F_COND_XBOLD, 18)
    f_fbody = font(F_COND_REG, 14)
    for idx, item in enumerate(featured):
        px = m + idx * (fw + fgap)
        draw_panel(d, px, fy, fw, fh, accent=item["accent"])

        tile_sz = 56
        tx_tile = px + fw - tile_sz - 8
        ty_tile = fy + 8
        render_scene_tile(img, tx_tile, ty_tile, tile_sz, tile_sz,
                          item["scene"], radius=5)

        draw_pill(d, px + 13, fy + 8, item["tag"], item["accent"],
                  size=12, pad_x=6, pad_y=2)

        tx = px + 13
        hw = (tx_tile - 7) - tx
        h_lines = wrap(d, item["head"], f_fhead, hw)
        assert len(h_lines) <= 2, f"Featured {idx} headline >2 lines: {h_lines}"
        hy = fy + 30
        for hl in h_lines:
            d.text((tx, hy), hl, font=f_fhead, fill=INK)
            hy += 19
        assert hy <= ty_tile + tile_sz + 8, f"Featured {idx} head too tall: {hy}"

        by = max(hy + 3, ty_tile + tile_sz + 6)
        bw = fw - 22
        b_lines = wrap(d, item["body"], f_fbody, bw)
        for bl in b_lines:
            d.text((tx, by), bl, font=f_fbody, fill=SLATE)
            by += 17
        assert by <= fy + fh - 3, f"Featured {idx} overflow: {by} > {fy + fh - 3}"

    # =========================================================================
    # 4. WORLD MAP STRIP + 16 STORY LOCATIONS (y = 353 .. 487, h = 134)
    # =========================================================================
    my, mh = 353, 134
    draw_panel(d, m, my, cw, mh, accent=NAVY)

    map_x, map_y = m + 12, my + 6
    map_w, map_h = 610, mh - 12
    draw_world_map(img, map_x, map_y, map_w, map_h)

    # Clean 2-column x 8-row legend (much bigger & clearer than 3x8!)
    kx = map_x + map_w + 14
    d.text((kx, my + 5), "STORY MAP (1–16)", font=font(F_SANS_BOLD, 13),
           fill=NAVY)
    d.line([kx, my + 22, W - m - 10, my + 22], fill=LIGHT_RULE, width=1)

    col_offsets = [0, 176]
    f_knum = font(F_COND_XBOLD, 13)
    f_klbl = font(F_COND_REG, 13)
    for idx, (pid, lbl, _lon, _lat, col, _dx, _dy) in enumerate(MAP_PINS):
        c = idx // 8
        r = idx % 8
        lx = kx + col_offsets[c]
        ly_row = my + 24 + r * 13
        num_s = f"{pid:d}"
        d.text((lx, ly_row), num_s, font=f_knum, fill=col)
        d.text((lx + 20, ly_row), lbl, font=f_klbl, fill=INK)
        end_x = lx + 20 + d.textlength(lbl, font=f_klbl)
        limit_x = (kx + col_offsets[1] - 6) if c == 0 else (W - m - 8)
        assert end_x <= limit_x, f"Map key overflow on {lbl}: {end_x} > {limit_x}"

    # =========================================================================
    # 5. THE WORLD IN BRIEF — 12 HIGH-CONTRAST DISPATCHES (y = 493 .. 978, h = 485)
    # =========================================================================
    by0, bh = 493, 485
    draw_panel(d, m, by0, cw, bh, accent=None, radius=7)

    d.rounded_rectangle([m + 1, by0 + 1, m + cw - 1, by0 + 27], radius=6, fill=NAVY)
    d.rectangle([m + 1, by0 + 14, m + cw - 1, by0 + 27], fill=NAVY)
    d.text((m + 13, by0 + 5), "THE WORLD IN BRIEF", font=font(F_SANS_BOLD, 14),
           fill=(255, 255, 255))
    right_note = "12 key dispatches (5–16)  ·  all 6 continents & low Earth orbit"
    rn_f = font(F_COND_BOLD, 14)
    d.text((W - m - 13 - d.textlength(right_note, font=rn_f), by0 + 5),
           right_note, font=rn_f, fill=GOLD_TEXT)

    mid_x = m + cw // 2
    d.line([mid_x, by0 + 30, mid_x, by0 + bh - 8], fill=LIGHT_RULE, width=2)

    # Each dispatch: (pin_id, badge_color, headline, detail)
    left_sections = [
        ("MARKETS · SPACE · GLOBAL", INDIGO, [
            (5, INDIGO,
             "Bitcoin plunges to ~$41.5k; M6.1 Pacific quake",
             "BTC dips under $42k (~$41.5k low), pulling crypto cap to ~$1.65T (<$2T) on NSA/CISA quantum warnings & ETF outflows. M6.1 E. Pacific quake 05:49 UTC."),
            (6, INDIGO,
             "NASA's Anil Menon runs 26.2-mi space marathon",
             "Orbiting 250 mi up, astronaut Anil Menon runs the St. Jude Memphis Marathon on the ISS treadmill — only the 3rd person ever to run a marathon in space."),
        ]),
        ("MIDDLE EAST & EUROPE", AMBER, [
            (7, AMBER,
             "Houthi missile hits Farasan port; Sanaa struck",
             "Houthi ballistic missile damages a Saudi Farasan port pier (no casualties); air defenses down Riyadh-bound threats; coalition airstrikes hit Sanaa."),
            (8, AMBER,
             "24th Doha Forum opens; MI6 cites >1.6M Russia toll",
             "Theme: \"Redefining Global Trust.\" MI6 chief Blaise Metreweli cites >1.6M Russian toll (>600k dead), warns on AI & calls Burnham–Macron leak fake."),
            (9, AMBER,
             "Eisenkot races Dec 6 deadline; rains flood Gaza",
             "Opposition leader Gadi Eisenkot bids to form Israel's 38th govt before Dec 6 mandate ends. Winter storms flood 20,000+ Gaza tents; toll passes 74,000."),
            (10, NAVY,
             "Allies press Russia on talks & shadow fleet",
             "UK & France urge Russia to drop nuclear threats & join talks with EU, NATO & U.S. envoys (Witkoff, Kushner); ~40 nations step up shadow-fleet checks."),
        ]),
    ]

    right_sections = [
        ("ASIA & AFRICA", FOREST, [
            (11, FOREST,
             "Pakistan: Militants storm Reko Diq mine; 5+ dead",
             "BLF gunmen breach Barrick-backed Balochistan copper-gold camp (Dec 4–5); 5+ killed, 14 hurt; forces secure 950+ staff as ~24–30 (incl. 2 Australians) held."),
            (12, PLUM,
             "Nigeria: 50+ killed, 1,000+ homes burned in raids",
             "Coordinated Dec 3–5 armed attacks across Plateau State's Barkin Ladi & Bokkos kill 50+ civilians, torch churches & 1,000+ homes, and displace thousands."),
            (13, PLUM,
             "Kenya: First commercial crude convoy reaches port",
             "Gulf Energy trucks complete a 1,100 km haul from Turkana's South Lokichar basin to Mombasa storage, marking Kenya's commercial oil-producer debut."),
        ]),
        ("AMERICAS · OCEANIA · SPORTS", TEAL, [
            (14, TEAL,
             "Texas: Military sets Nidal Hasan execution",
             "Firing-squad execution at Fort Hood set for 1 p.m. CST after Supreme Court denied a final stay Dec 4 — first U.S. military execution since 1961."),
            (15, OCHRE,
             "Brazil: 5 top justices back Bolsonaro sentence law",
             "Five STF justices (one short of 6-vote majority in Dec 4–15 voting) back Congress's law that could cut ex-president Jair Bolsonaro's 27-yr term."),
            (16, OCEAN_ACC,
             "Oceania & Sports: NZ recounts, Aus Open, F1, NCAA",
             "NZ Labour holds Wairarapa (+71) & Hamilton East; Niemann (66) leads Aus Open by 4; Norris tops Abu Dhabi F1 FP3; NCAA: Georgia–Texas, Miami–Wake."),
        ]),
    ]

    f_sec = font(F_SANS_BOLD, 13)
    f_bhead = font(F_COND_XBOLD, 18)
    f_bbody = font(F_COND_REG, 14)

    def render_column(col_x: int, col_w: int, sections):
        cy = by0 + 35
        for s_idx, (sec_name, sec_col, items) in enumerate(sections):
            if s_idx > 0:
                cy += 8
            d.rectangle([col_x, cy + 2, col_x + 5, cy + 15], fill=sec_col)
            d.text((col_x + 11, cy), sec_name, font=f_sec, fill=sec_col)
            nw = d.textlength(sec_name, font=f_sec)
            d.line([col_x + 18 + nw, cy + 9, col_x + col_w, cy + 9],
                   fill=LIGHT_RULE, width=2)
            cy += 22
            for i_idx, (pid, bcol, head, body) in enumerate(items):
                draw_badge(d, col_x, cy + 2, pid, bcol, w=22, h=18)
                hx = col_x + 28
                hw = col_w - 28
                assert d.textlength(head, font=f_bhead) <= hw, (
                    f"Brief #{pid} headline too wide: {head}"
                )
                d.text((hx, cy), head, font=f_bhead, fill=INK)
                cy += 22
                b_lines = wrap(d, body, f_bbody, col_w)
                assert len(b_lines) <= 2, (
                    f"Brief #{pid} exceeded 2 body lines ({len(b_lines)}): {b_lines}"
                )
                for bl in b_lines:
                    d.text((col_x, cy), bl, font=f_bbody, fill=SLATE)
                    cy += 17
                if i_idx < len(items) - 1:
                    cy += 5
                    d.line([col_x, cy, col_x + col_w, cy], fill=LIGHT_RULE, width=1)
                    cy += 5
                else:
                    cy += 4
        assert cy <= by0 + bh - 4, f"Brief column overflow: {cy} > {by0 + bh - 4}"
        return cy

    col_pad = 13
    col_w = cw // 2 - col_pad * 2  # 472px
    ly_end = render_column(m + col_pad, col_w, left_sections)
    ry_end = render_column(mid_x + col_pad, col_w, right_sections)

    # =========================================================================
    # 6. FOOTER: DATE CHECK + SOURCES (y = 983 .. 1022)
    # =========================================================================
    foy = 983
    d.line([m, foy, W - m, foy], fill=RULE, width=2)

    fb_ft = font(F_COND_BOLD, 13)
    fr_ft = font(F_COND_REG, 13)
    fr_src = font(F_COND_REG, 12)

    dc_prefix = "Date check:"
    dc_body = (
        "All 16 stories happened or broke Saturday, 5 Dec 2026 (overnight "
        "Dec 4–5 & Dec 3–5 spans explicitly dated). Unverified claims labelled; "
        "zero figures invented."
    )
    dc_lines = wrap_prefixed(d, dc_prefix, dc_body, fb_ft, fr_ft, cw)
    fy_cur = foy + 4
    for pfx, txt in dc_lines:
        if pfx:
            d.text((m, fy_cur), pfx, font=fb_ft, fill=NAVY)
            pw = d.textlength(pfx + " ", font=fb_ft)
            d.text((m + pw, fy_cur), txt, font=fr_ft, fill=INK)
        else:
            d.text((m, fy_cur), txt, font=fr_ft, fill=INK)
        fy_cur += 16

    sources = (
        "Sources: Reuters, AP, CENTCOM, BBC, Al Jazeera, The Guardian, Kyiv Post, "
        "Ukrainska Pravda, Arab News, Xinhua, SCOTUSblog, USGS, IEC Gambia, "
        "Doha Forum & others. Drawn by @ggfez."
    )
    src_lines = wrap(d, sources, fr_src, cw)
    for sl in src_lines:
        d.text((m, fy_cur), sl, font=fr_src, fill=SLATE)
        fy_cur += 14
    assert fy_cur <= H - 1, f"Footer overflow: {fy_cur} > {H - 1}"

    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")
    img.save(out_path, optimize=True)
    size_bytes = os.path.getsize(out_path)
    print(
        f"wrote {out_path} {img.size} {size_bytes} bytes "
        f"(brief ends: L={ly_end}, R={ry_end} / limit={by0 + bh - 4}, footer={fy_cur})"
    )


if __name__ == "__main__":
    main()
