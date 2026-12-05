#!/usr/bin/env python3
"""Render the make.fun news-image-20261205 entry: one 1024x1024 editorial
front-page PNG summing up Saturday, 5 December 2026 in 32 verified, dated
stories across all six inhabited continents and low Earth orbit.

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
INK = (20, 24, 32)            # deep editorial black
NAVY = (17, 37, 74)           # masthead / Europe / primary
NAVY_MID = (32, 62, 112)      # map header / secondary navy
GOLD_TEXT = (245, 224, 168)   # warm edition accent on navy
RED = (176, 30, 32)           # lead accent / alert
CRIMSON = (148, 28, 36)       # Ukraine / conflict
RUST = (168, 58, 22)          # China disaster accent
AMBER = (166, 92, 12)         # Middle East / unverified warning
TEAL = (14, 104, 108)         # North America
FOREST = (28, 94, 54)         # Asia
OCHRE = (140, 74, 22)         # South America
PLUM = (104, 42, 98)          # Africa
OCEAN_ACC = (20, 92, 134)     # Oceania
INDIGO = (52, 64, 124)        # Science / Markets / Global
SLATE = (56, 65, 80)          # crisp readable body text
MUTED = (96, 104, 118)        # subtle metadata
RULE = (182, 174, 158)        # panel borders / primary rules
LIGHT_RULE = (224, 218, 206)  # internal hairlines
PANEL = (255, 255, 255)       # crisp panel white

MAP_SEA = (224, 237, 246)
MAP_LAND = (218, 212, 196)
MAP_COAST = (148, 142, 128)
MAP_GRID = (204, 220, 232)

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
        draw.rounded_rectangle([x, y, x + 6, y + h], radius=3, fill=accent)
        draw.rectangle([x + 3, y + 1, x + 6, y + h - 1], fill=accent)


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

    # Rounded mask
    mask = Image.new("L", (w * s, h * s), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, w * s - 1, h * s - 1], radius=radius * s, fill=255)
    canvas.putalpha(mask)

    # Subtle crisp border
    d.rounded_rectangle([0, 0, w * s - 1, h * s - 1], radius=radius * s,
                        outline=(210, 204, 192, 255), width=s)

    tile = canvas.resize((w, h), Image.LANCZOS)
    img.paste(tile, (x, y), tile)


def scene_hormuz_rescue(d: ImageDraw.ImageDraw, w: int, h: int, s: int):
    """Editorial scene: F-16 descending, parachute & autonomous rescue USV boat."""
    # Deep twilight sky gradient
    horizon = int(h * 0.60)
    for row in range(horizon):
        t = row / max(1, horizon - 1)
        col = (
            int(20 + 28 * t),
            int(38 + 46 * t),
            int(74 + 54 * t),
            255,
        )
        d.line([(0, row), (w, row)], fill=col)

    # Horizon warm amber glow
    d.rectangle([0, horizon - 4 * s, w, horizon], fill=(198, 128, 76, 120))

    # Strait of Hormuz sea
    for row in range(horizon, h):
        t = (row - horizon) / max(1, h - horizon - 1)
        col = (
            int(16 + 8 * t),
            int(58 - 16 * t),
            int(94 - 22 * t),
            255,
        )
        d.line([(0, row), (w, row)], fill=col)

    # Subtle radar arcs around rescue zone
    rx, ry = int(w * 0.68), int(h * 0.68)
    for rad in (22 * s, 36 * s, 50 * s):
        d.arc([rx - rad, ry - rad, rx + rad, ry + rad], start=190, end=350,
              fill=(130, 215, 235, 110), width=max(2, s))

    # Distant Oman coastline silhouette on far left
    d.polygon([
        (0, horizon), (0, horizon - 12 * s), (26 * s, horizon - 16 * s),
        (54 * s, horizon - 7 * s), (78 * s, horizon)
    ], fill=(38, 48, 66, 255))

    # Smoke trail from banked F-16 silhouette (left-center)
    smoke_pts = [(18 * s, 18 * s), (36 * s, 26 * s), (54 * s, 36 * s), (72 * s, 45 * s)]
    d.line(smoke_pts, fill=(215, 220, 230, 170), width=4 * s, joint="curve")
    d.line([(24 * s, 20 * s), (56 * s, 36 * s)], fill=(235, 110, 62, 200), width=2 * s)

    # F-16 geometric silhouette banking downward
    jx, jy = 72 * s, 44 * s
    d.polygon([
        (jx + 15 * s, jy + 7 * s),   # nose
        (jx + 2 * s, jy - 2 * s),    # cockpit top
        (jx - 6 * s, jy - 11 * s),   # tail fin tip
        (jx - 11 * s, jy - 3 * s),   # rear fuselage
        (jx - 16 * s, jy - 1 * s),   # exhaust
        (jx - 6 * s, jy + 4 * s),    # wing root
        (jx - 13 * s, jy + 11 * s),  # lower wingtip
        (jx + 3 * s, jy + 6 * s),
    ], fill=(238, 242, 248, 255))

    # Parachute canopy + pilot (center-right)
    px, py = int(w * 0.64), int(h * 0.30)
    pr = 16 * s
    d.pieslice([px - pr, py - pr, px + pr, py + pr], start=180, end=360,
               fill=(242, 102, 48, 255))
    d.pieslice([px - pr, py - pr, px + pr, py + pr], start=230, end=310,
               fill=(255, 245, 235, 255))
    # Shroud lines
    for dx in (-13 * s, -4 * s, 4 * s, 13 * s):
        d.line([(px + dx, py), (px, py + 17 * s)], fill=(235, 240, 248, 220), width=s)
    # Pilot dot
    d.ellipse([px - 3 * s, py + 15 * s, px + 3 * s, py + 21 * s],
              fill=(255, 218, 92, 255))

    # Autonomous USV rescue drone boat (bottom-right)
    bx, by = int(w * 0.67), int(h * 0.72)
    # Wake lines
    d.line([(bx - 42 * s, by + 6 * s), (bx - 16 * s, by + 5 * s)],
           fill=(185, 230, 248, 190), width=2 * s)
    d.line([(bx - 36 * s, by + 10 * s), (bx - 12 * s, by + 8 * s)],
           fill=(185, 230, 248, 130), width=s)
    # Sleek USV hull
    d.polygon([
        (bx - 22 * s, by + 5 * s),
        (bx - 18 * s, by - 3 * s),
        (bx + 12 * s, by - 3 * s),
        (bx + 24 * s, by + 1 * s),
        (bx + 18 * s, by + 6 * s),
    ], fill=(242, 246, 250, 255))
    # Sensor mast + glowing rescue beacon
    d.rectangle([bx - 4 * s, by - 9 * s, bx + 4 * s, by - 3 * s], fill=NAVY + (255,))
    d.line([(bx, by - 9 * s), (bx, by - 17 * s)], fill=(255, 255, 255, 255), width=2 * s)
    d.ellipse([bx - 4 * s, by - 21 * s, bx + 4 * s, by - 13 * s],
              fill=(255, 206, 64, 255))

    # Subtle water ripples
    for wy, wx1, wx2 in [(0.84, 0.08, 0.34), (0.90, 0.42, 0.76), (0.80, 0.78, 0.94)]:
        d.line([(int(w * wx1), int(h * wy)), (int(w * wx2), int(h * wy))],
               fill=(160, 210, 235, 110), width=s)


def scene_ukraine_dam(d: ImageDraw.ImageDraw, w: int, h: int, s: int):
    """Editorial tile: winter hydroelectric dam & Kyiv skyline under alert arc."""
    d.rectangle([0, 0, w, h], fill=(34, 24, 38, 255))
    # Sky glow
    d.ellipse([-w * 0.1, h * 0.2, w * 1.1, h * 1.1], fill=(116, 32, 40, 255))
    # Alert radar arcs
    for r in (18 * s, 28 * s):
        d.arc([w * 0.5 - r, h * 0.28 - r, w * 0.5 + r, h * 0.28 + r],
              start=200, end=340, fill=(255, 196, 92, 200), width=2 * s)
    # Incoming streak
    d.line([(w * 0.16, h * 0.16), (w * 0.48, h * 0.38)],
           fill=(255, 214, 112, 245), width=2 * s)
    d.ellipse([w * 0.44, h * 0.34, w * 0.54, h * 0.44], fill=(255, 112, 64, 255))
    # Dam wall silhouette
    dy = int(h * 0.56)
    d.rectangle([0, dy, w, h], fill=(24, 34, 52, 255))
    # Dam spillways
    for i in range(4):
        sx = int(w * (0.12 + i * 0.21))
        d.rectangle([sx, dy + 4 * s, sx + int(w * 0.13), h], fill=(138, 188, 218, 220))
    # Dam road deck
    d.rectangle([0, dy - 3 * s, w, dy + 3 * s], fill=(235, 232, 224, 255))


def scene_gambia_marbles(d: ImageDraw.ImageDraw, w: int, h: int, s: int):
    """Editorial tile: Gambian ballot drum with dropping glass marble."""
    d.rectangle([0, 0, w, h], fill=(78, 34, 82, 255))
    # Subtle Gambia flag stripe accent at top
    d.rectangle([0, 0, w, 4 * s], fill=(206, 36, 42, 255))
    d.rectangle([0, 4 * s, w, 7 * s], fill=(28, 72, 148, 255))
    d.rectangle([0, 7 * s, w, 10 * s], fill=(42, 136, 70, 255))
    # Metal ballot drum
    dx1, dy1, dx2, dy2 = int(w * 0.20), int(h * 0.44), int(w * 0.80), int(h * 0.90)
    d.rounded_rectangle([dx1, dy1, dx2, dy2], radius=5 * s,
                        fill=(235, 232, 224, 255), outline=(185, 178, 165, 255), width=s)
    # Drum bands
    d.line([(dx1, int(h * 0.60)), (dx2, int(h * 0.60))], fill=(140, 134, 126, 255), width=2 * s)
    d.line([(dx1, int(h * 0.76)), (dx2, int(h * 0.76))], fill=(140, 134, 126, 255), width=2 * s)
    # Funnel neck on drum
    cx = w // 2
    d.polygon([
        (cx - 10 * s, dy1 - 8 * s), (cx + 10 * s, dy1 - 8 * s),
        (cx + 5 * s, dy1 + 1 * s), (cx - 5 * s, dy1 + 1 * s)
    ], fill=(205, 198, 186, 255))
    # Glass marble dropping into funnel
    mr = 6 * s
    my = int(h * 0.26)
    d.ellipse([cx - mr, my - mr, cx + mr, my + mr], fill=(116, 218, 238, 255),
              outline=(255, 255, 255, 255), width=s)
    d.ellipse([cx - 3 * s, my - 3 * s, cx - s, my - s], fill=(255, 255, 255, 240))


def scene_tunnel_fire(d: ImageDraw.ImageDraw, w: int, h: int, s: int):
    """Editorial tile: highway tunnel arch with fire & rising smoke plume."""
    d.rectangle([0, 0, w, h], fill=(64, 34, 26, 255))
    # Hillside / concrete portal
    d.rectangle([0, int(h * 0.22), w, h], fill=(122, 114, 104, 255))
    # Smoke plumes rising above portal
    for cx, cy, rr, alpha in [
        (0.42, 0.24, 11, 210), (0.56, 0.18, 13, 195), (0.68, 0.26, 9, 175)
    ]:
        d.ellipse([w * cx - rr * s, h * cy - rr * s,
                   w * cx + rr * s, h * cy + rr * s],
                  fill=(228, 224, 218, alpha))
    # Tunnel arch opening
    ax1, ay1, ax2, ay2 = int(w * 0.16), int(h * 0.34), int(w * 0.84), int(h * 0.96)
    d.pieslice([ax1, ay1, ax2, ay1 + (ax2 - ax1)], start=180, end=360, fill=(26, 22, 24, 255))
    d.rectangle([ax1, ay1 + (ax2 - ax1) // 2, ax2, h], fill=(26, 22, 24, 255))
    # Highway lane dashes
    cx = w // 2
    d.line([(cx, int(h * 0.74)), (cx, int(h * 0.96))], fill=(235, 210, 120, 220), width=2 * s)
    # Flame inside tunnel
    d.polygon([
        (cx, int(h * 0.42)),
        (cx + 12 * s, int(h * 0.72)),
        (cx, int(h * 0.82)),
        (cx - 12 * s, int(h * 0.72)),
    ], fill=(238, 86, 36, 255))
    d.polygon([
        (cx, int(h * 0.54)),
        (cx + 6 * s, int(h * 0.72)),
        (cx, int(h * 0.78)),
        (cx - 6 * s, int(h * 0.72)),
    ], fill=(255, 214, 76, 255))


# =============================================================================
# WORLD MAP GEOMETRY & 24 DE-CONFLICTED STORY LOCATION PINS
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

# 24 story locations (id, label, lon, lat, color, dx_nudge, dy_nudge)
MAP_PINS = [
    (1,  "Hormuz",       56.5,  26.2, RED,        5,  -4),
    (2,  "Kyiv/Kaniv",   31.0,  50.0, CRIMSON,    0,  -3),
    (3,  "Banjul",      -16.6,  13.5, PLUM,      -2,   0),
    (4,  "Fujian",      119.5,  26.6, RUST,      -4,   1),
    (5,  "London",       -0.1,  51.5, NAVY,      -6,  -3),
    (6,  "Brussels",      4.4,  50.8, NAVY,       6,   4),
    (7,  "Doha/UAE",     51.5,  25.3, AMBER,     -4,   4),
    (8,  "Farasan",      42.1,  16.7, AMBER,     -1,   4),
    (9,  "Gaza/Jerus.",  35.0,  31.6, AMBER,     -6,  -2),
    (10, "Reko Diq",     62.5,  29.1, FOREST,    10,  -4),
    (11, "Seoul",       127.0,  37.6, FOREST,     3,  -3),
    (12, "Manila",      121.0,  14.6, FOREST,     4,   3),
    (13, "Yangon",       96.2,  16.9, FOREST,     0,   0),
    (14, "Kamchatka",   161.3,  56.6, FOREST,    -2,   0),
    (15, "Plateau",       8.9,   9.5, PLUM,      -3,   2),
    (16, "Darfur",       24.9,  12.1, PLUM,       1,   2),
    (17, "Mombasa",      39.7,  -4.0, PLUM,       2,   2),
    (18, "Cape Town",    18.4, -33.9, PLUM,       0,   0),
    (19, "Fort Hood",   -97.8,  31.1, TEAL,       0,  -3),
    (20, "Mexico City", -99.1,  19.4, TEAL,       0,   4),
    (21, "Bogotá",      -74.1,   4.7, OCHRE,      0,   0),
    (22, "Brasília",    -47.9, -15.8, OCHRE,      2,   0),
    (23, "Montevideo",  -56.2, -34.9, OCHRE,      0,   0),
    (24, "Melb. / NZ",  148.0, -37.8, OCEAN_ACC,  0,   0),
]


def draw_world_map(img: Image.Image, x: int, y: int, w: int, h: int):
    """Draw a 3x-supersampled world map with 24 guaranteed non-overlapping pins."""
    s = 3
    mw, mh = w * s, h * s
    canvas = Image.new("RGB", (mw, mh), MAP_SEA)
    d = ImageDraw.Draw(canvas)

    lon_min, lon_max = -138.0, 178.0
    lat_min, lat_max = -52.0, 74.0

    def proj(lon, lat):
        px = (lon - lon_min) / (lon_max - lon_min) * mw
        py = (lat_max - lat) / (lat_max - lat_min) * mh
        return (px, py)

    # Graticule
    for lat in (-30, 0, 30, 60):
        _, gy = proj(0, lat)
        col = (188, 208, 224) if lat == 0 else MAP_GRID
        d.line([(0, gy), (mw, gy)], fill=col, width=s)
    for lon in (-120, -60, 0, 60, 120):
        gx, _ = proj(lon, 0)
        d.line([(gx, 0), (gx, mh)], fill=MAP_GRID, width=s)

    # Continents
    for poly in CONTINENTS:
        pts = [proj(lon, lat) for lon, lat in poly]
        d.polygon(pts, fill=MAP_LAND, outline=MAP_COAST)

    # Map border
    d.rectangle([0, 0, mw - 1, mh - 1], outline=RULE, width=s)

    base = canvas.resize((w, h), Image.LANCZOS)
    img.paste(base, (x, y))

    # Supersampled circular pins
    overlay = Image.new("RGBA", (mw, mh), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    pr = 6.2
    pin_centers = []
    for pid, lbl, lon, lat, color, dx, dy in MAP_PINS:
        px = (lon - lon_min) / (lon_max - lon_min) * w + dx
        py = (lat_max - lat) / (lat_max - lat_min) * h + dy
        assert pr + 1 <= px <= w - pr - 1, f"Pin {pid} ({lbl}) X out of bounds: {px}"
        assert pr + 1 <= py <= h - pr - 1, f"Pin {pid} ({lbl}) Y out of bounds: {py}"
        pin_centers.append((pid, lbl, px, py, color))

    # Verify zero pin collisions
    for i in range(len(pin_centers)):
        for j in range(i + 1, len(pin_centers)):
            id1, l1, x1, y1, _ = pin_centers[i]
            id2, l2, x2, y2, _ = pin_centers[j]
            dist = math.hypot(x1 - x2, y1 - y2)
            assert dist >= 12.2, (
                f"Map pins {id1}({l1}) & {id2}({l2}) too close: {dist:.1f}px"
            )

    prs = pr * s
    for _pid, _lbl, px, py, color in pin_centers:
        cx, cy = px * s, py * s
        od.ellipse([cx - prs - s, cy - prs - s, cx + prs + s, cy + prs + s],
                   fill=(255, 255, 255, 245))
        od.ellipse([cx - prs, cy - prs, cx + prs, cy + prs], fill=color + (255,))

    ov_small = overlay.resize((w, h), Image.LANCZOS)
    img.paste(ov_small, (x, y), ov_small)

    # Native 1x pin numbers for razor sharpness
    draw = ImageDraw.Draw(img)
    f_p1 = font(F_COND_XBOLD, 10)
    f_p2 = font(F_COND_XBOLD, 9)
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
    # 1. MASTHEAD (y = 0 .. 64)
    # =========================================================================
    # Top deep-navy masthead ribbon (pops cleanly at 300px thumbnail!)
    d.rectangle([0, 0, W, 22], fill=NAVY)
    d.text((m, 3), "THE  WORLD  IN  ONE  DAY", font=font(F_SANS_BOLD, 13),
           fill=(255, 255, 255))
    ed_right = "NO. 05 DEC 2026  ·  32 VERIFIED STORIES  ·  6 CONTINENTS & ORBIT"
    er_f = font(F_COND_BOLD, 13)
    d.text((W - m - d.textlength(ed_right, font=er_f), 3), ed_right,
           font=er_f, fill=GOLD_TEXT)

    # Authoritative serif date line
    d.text((m, 23), "Saturday, 5 December 2026",
           font=font(F_SERIF_BLK, 31), fill=INK)
    sub = "Conflict · Elections · Disasters · Diplomacy · Markets · Science · Sports"
    sub_f = font(F_COND_REG, 14)
    d.text((W - m - d.textlength(sub, font=sub_f), 38), sub,
           font=sub_f, fill=SLATE)

    d.line([m, 62, W - m, 62], fill=INK, width=3)
    d.line([m, 66, W - m, 66], fill=RULE, width=1)

    # =========================================================================
    # 2. LEAD PANEL — STRAIT OF HORMUZ F-16 CRASH & DRONE RESCUE (y = 69..173)
    # =========================================================================
    ly, lh = 69, 104
    draw_panel(d, m, ly, cw, lh, accent=RED)

    # Left 3x-supersampled editorial illustration (192 x 88)
    ill_x, ill_y, ill_w, ill_h = m + 12, ly + 8, 192, lh - 16
    render_scene_tile(img, ill_x, ill_y, ill_w, ill_h, scene_hormuz_rescue, radius=6)
    # Crisp caption chip overlaid at bottom-left of illustration
    draw_pill(d, ill_x + 5, ill_y + ill_h - 18, "HORMUZ · PILOT RESCUED <1 HR",
              (176, 30, 32), size=10, pad_x=5, pad_y=1)

    # Right narrative block
    rx = ill_x + ill_w + 12
    rw = (W - m - 12) - rx
    p1_end, _ = draw_pill(d, rx, ly + 7, "LEAD · STRAIT OF HORMUZ · DEC 5",
                          RED, size=12, pad_x=7, pad_y=2)
    draw_pill(d, p1_end + 6, ly + 7, "CAUSE PROBED · IRAN CLAIMS UNVERIFIED",
              AMBER, size=12, pad_x=7, pad_y=2)

    d.text((rx, ly + 27),
           "U.S. F-16 crashes off Oman; unmanned drone boat rescues pilot",
           font=font(F_SANS_BOLD, 18), fill=INK)

    lead_body = (
        "A USAF F-16 went down near the Strait of Hormuz off Oman on escort duty "
        "(Dec 4–5). The pilot ejected and was rescued in <1 hr by an unmanned U.S. "
        "Saronic Corsair drone boat before helicopter pickup; CENTCOM says he is "
        "in good condition. U.S. officials suspect an Iranian SAM; Iran shifted "
        "from claiming a Khordad 15 shootdown to alleging U.S. friendly fire "
        "(claims unverified)."
    )
    f_lead = font(F_COND_REG, 13)
    lead_lines = wrap(d, lead_body, f_lead, rw)
    yy = ly + 50
    for line in lead_lines:
        d.text((rx, yy), line, font=f_lead, fill=SLATE)
        yy += 15
    assert yy <= ly + lh - 3, f"Lead panel overflow: {yy} > {ly + lh - 3}"

    # =========================================================================
    # 3. THREE FEATURED STORY CARDS (y = 178 .. 300, h = 122)
    # =========================================================================
    fy, fh = 178, 122
    fgap = 9
    fw = (cw - 2 * fgap) // 3  # 326px each

    featured = [
        {
            "accent": CRIMSON,
            "tag": "UKRAINE · DEC 5",
            "scene": scene_ukraine_dam,
            "head": "Barrage kills 8+; Kaniv dam & city square hit",
            "body": (
                "Dec 4–5 Russian strikes across 13 regions killed 8+ and hit Kaniv "
                "hydro dam (traffic halted); 25 Kh-101s downed, Patriot shortage let "
                "ballistics hit. Dec 5 drones hit Zaporizhzhia square (5 hurt, 2 kids)."
            ),
        },
        {
            "accent": PLUM,
            "tag": "THE GAMBIA · DEC 5",
            "scene": scene_gambia_marbles,
            "head": "1.14M vote with glass marbles in 7-way race",
            "body": (
                "Voters drop glass marbles into metal drums at 1,773 stations as "
                "President Adama Barrow seeks a 3rd term vs 6 rivals (Darboe, "
                "Bensouda, Touray). AU, ECOWAS & Commonwealth observe; results Dec 6."
            ),
        },
        {
            "accent": RUST,
            "tag": "FUJIAN, CHINA · DEC 5",
            "scene": scene_tunnel_fire,
            "head": "26 killed in Jikeng expressway tunnel fire",
            "body": (
                "A truck blaze in Ningde's Jikeng Tunnel (Shenyang–Haikou Expy, "
                "~23:50 Dec 4, out Dec 5) trapped a bus in smoke, killing 26 (22 on "
                "scene, 4 in hospital) — China's deadliest tunnel fire in decades."
            ),
        },
    ]

    f_fhead = font(F_COND_XBOLD, 15)
    f_fbody = font(F_COND_REG, 13)
    for idx, item in enumerate(featured):
        px = m + idx * (fw + fgap)
        draw_panel(d, px, fy, fw, fh, accent=item["accent"])

        # Crisp 48x48 editorial scene tile in top-right of card
        tile_sz = 48
        tx_tile = px + fw - tile_sz - 8
        ty_tile = fy + 7
        render_scene_tile(img, tx_tile, ty_tile, tile_sz, tile_sz,
                          item["scene"], radius=5)

        draw_pill(d, px + 12, fy + 7, item["tag"], item["accent"],
                  size=11, pad_x=6, pad_y=2)

        # Headline sits cleanly left of the illustration tile
        tx = px + 12
        hw = (tx_tile - 7) - tx
        h_lines = wrap(d, item["head"], f_fhead, hw)
        hy = fy + 25
        for hl in h_lines:
            d.text((tx, hy), hl, font=f_fhead, fill=INK)
            hy += 15
        assert hy <= ty_tile + tile_sz + 4, f"Featured {idx} head too tall: {hy}"

        # Full-width body below tile & headline
        by = max(hy + 2, ty_tile + tile_sz + 3)
        bw = fw - 20
        b_lines = wrap(d, item["body"], f_fbody, bw)
        for bl in b_lines:
            d.text((tx, by), bl, font=f_fbody, fill=SLATE)
            by += 14
        assert by <= fy + fh - 3, f"Featured {idx} overflow: {by} > {fy + fh - 3}"

    # =========================================================================
    # 4. WORLD MAP STRIP + 24 STORY LOCATIONS (y = 305 .. 433, h = 128)
    # =========================================================================
    my, mh = 305, 128
    draw_panel(d, m, my, cw, mh, accent=NAVY)

    map_x, map_y = m + 12, my + 5
    map_w, map_h = 600, mh - 10
    draw_world_map(img, map_x, map_y, map_w, map_h)

    # Legend on right (3 columns x 8 rows = 24 locations)
    kx = map_x + map_w + 12
    d.text((kx, my + 4), "STORY LOCATIONS (1–24)", font=font(F_SANS_BOLD, 12),
           fill=NAVY)
    d.line([kx, my + 19, W - m - 10, my + 19], fill=LIGHT_RULE, width=1)

    col_offsets = [0, 120, 240]
    f_knum = font(F_COND_XBOLD, 12)
    f_klbl = font(F_COND_REG, 12)
    for idx, (pid, lbl, _lon, _lat, col, _dx, _dy) in enumerate(MAP_PINS):
        c = idx // 8
        r = idx % 8
        lx = kx + col_offsets[c]
        ly_row = my + 21 + r * 13
        num_s = f"{pid}"
        d.text((lx, ly_row), num_s, font=f_knum, fill=col)
        nw = d.textlength(num_s + " ", font=f_knum)
        d.text((lx + nw, ly_row), lbl, font=f_klbl, fill=INK)
        end_x = lx + nw + d.textlength(lbl, font=f_klbl)
        limit_x = (kx + col_offsets[c + 1] - 4) if c < 2 else (W - m - 6)
        assert end_x <= limit_x, f"Map key overflow on {lbl}: {end_x} > {limit_x}"

    # =========================================================================
    # 5. THE WORLD IN BRIEF — 28 DATED DISPATCHES (y = 438 .. 972, h = 534)
    # =========================================================================
    by0, bh = 438, 534
    draw_panel(d, m, by0, cw, bh, accent=None, radius=7)

    # Section title bar
    d.rounded_rectangle([m + 1, by0 + 1, m + cw - 1, by0 + 23], radius=6, fill=NAVY)
    d.rectangle([m + 1, by0 + 13, m + cw - 1, by0 + 23], fill=NAVY)
    d.text((m + 12, by0 + 4), "THE WORLD IN BRIEF", font=font(F_SANS_BOLD, 13),
           fill=(255, 255, 255))
    right_note = "28 dated dispatches  ·  all 6 continents & low Earth orbit"
    rn_f = font(F_COND_REG, 13)
    d.text((W - m - 12 - d.textlength(right_note, font=rn_f), by0 + 4),
           right_note, font=rn_f, fill=(215, 228, 246))

    mid_x = m + cw // 2
    d.line([mid_x, by0 + 26, mid_x, by0 + bh - 8], fill=LIGHT_RULE, width=2)

    left_sections = [
        ("EUROPE", NAVY, [
            ("Dec 5 · DOHA / UK & FRANCE:",
             "MI6 chief Metreweli puts Russian toll >1.6M (>600k dead) & warns on AI risk; UK & France call Burnham–Macron leak fake."),
            ("Dec 5 · BRUSSELS / KYIV:",
             "EU, NATO, Ukraine, UK, France, Germany, Italy, Poland & US envoys (Witkoff, Kushner) declare alignment and press Russia for a peace-talks date."),
            ("Dec 5 · LONDON & PARIS:",
             "UK and France co-host European diplomats to tighten sanctions and maritime enforcement against Russia's oil \"shadow fleet.\""),
            ("Dec 5 · LONDON:",
             "Three Channel 4 directors resign after uproar over dropping a Huw Edwards film; BBC opens independent review of Israel–Palestine coverage."),
        ]),
        ("MIDDLE EAST", AMBER, [
            ("Dec 5 · SAUDI ARABIA / YEMEN:",
             "Houthi missile hits Farasan port pier & truck (fire, no casualties); Saudi defenses down Riyadh-bound threats; counter-strikes hit Sanaa."),
            ("Dec 5 · DOHA, QATAR:",
             "24th Doha Forum opens (Dec 5–6, \"Redefining Global Trust\"), spotlighting Gaza ceasefire hurdles, Ukraine diplomacy and AI governance."),
            ("Dec 5 · JERUSALEM:",
             "Opposition leader Gadi Eisenkot races Dec 6 deadline to form Israel's 38th government after rejecting Netanyahu's power-sharing offer."),
            ("Dec 5 · GAZA:",
             "Heavy winter rains flood displacement tent camps, deepening shelter and aid shortages; Gaza health officials report conflict toll past 74,000."),
            ("Dec 5 · ABU DHABI:",
             "Formula 1's 2026 season finale enters Dec 5 FP3 (Lando Norris fastest) and decisive evening qualifying at Yas Marina Circuit."),
        ]),
        ("AFRICA", PLUM, [
            ("Dec 5 · PLATEAU, NIGERIA:",
             "Coordinated village attacks across Barkin Ladi (Dec 3–5) kill 30+ people and burn over 1,000 homes, displacing thousands."),
            ("Dec 5 · MOMBASA, KENYA:",
             "First commercial crude convoy from Turkana's South Lokichar basin reaches Mombasa storage for export — Kenya's oil-producer debut."),
            ("Dec 5 · CAPE TOWN / DARFUR:",
             "Blaze destroys ~100 homes in Samora Machel (no deaths); UN chief condemns Dec 3 drone strike on Nyala aid hub in Darfur."),
        ]),
        ("OCEANIA", OCEAN_ACC, [
            ("Dec 5 · WELLINGTON / MELB.:",
             "NZ Labour holds Wairarapa (+71) & Hamilton East (+189) after recounts; Chile's Joaquin Niemann (66) leads Australian Open golf by 4."),
            ("Dec 5 · FIJI / PAPUA:",
             "Japan FM Motegi meets Pacific ministers in Suva (PALM talks); Indonesia's Papua unrest toll stands at 62 dead, 69 hurt."),
        ]),
    ]

    right_sections = [
        ("ASIA", FOREST, [
            ("Dec 5 · PAKISTAN (REKO DIQ):",
             "Separatists storm Balochistan copper-gold mine camp; 5+ killed, foreign staff (incl. Australians) held; >950 secured."),
            ("Dec 5 · SEOUL:",
             "High Court cuts ex-president Yoon Suk Yeol's prison term from 30 to 23 years in North Korea drone-incursion pretext case (life term appealed)."),
            ("Dec 5 · MANILA:",
             "Philippine VP Sara Duterte testifies at her Senate impeachment trial over asset and fund charges amid mass protests and tight security."),
            ("Dec 5 · YANGON & MANDALAY:",
             "Nationalist and monk-led crowds march against the ICJ's landmark ruling holding Myanmar responsible for Rohingya genocide."),
            ("Dec 5 · KAMCHATKA, RUSSIA:",
             "Shiveluch volcano's explosive eruption sends a 10 km (33,000 ft) ash plume into North Pacific flight lanes (Dec 4–5 aviation alerts)."),
        ]),
        ("NORTH AMERICA", TEAL, [
            ("Dec 5 · FORT HOOD, TEXAS:",
             "U.S. military sets firing-squad execution of ex-Maj. Nidal Hasan (1 p.m. CST) after SCOTUS denied stay Dec 4 — first since 1961."),
            ("Dec 5 · MEXICO CITY:",
             "President Claudia Sheinbaum reports 138 public officials (incl. 26 sitting mayors) arrested under \"Operation Swarm\" anti-corruption probes."),
            ("Dec 5 · UNITED STATES:",
             "Final traditional \"Championship Saturday\" kicks off (Georgia–Texas SEC, Miami–Wake ACC); ex-NSA Bolton sentenced to 6 mos (Dec 4–5)."),
        ]),
        ("SOUTH AMERICA", OCHRE, [
            ("Dec 5 · BRASÍLIA, BRAZIL:",
             "Five Supreme Court justices vote to uphold Congress's law that could cut ex-president Jair Bolsonaro's 27-year sentence (6 needed for majority)."),
            ("Dec 5 · MONTEVIDEO / MERCOSUR:",
             "Rift deepens after Dec 4 summit: Brazil's Lula warns separate trade deals cross a \"red line\"; South Korea resumes FTA talks."),
            ("Dec 5 · BOGOTÁ & CHUBUT:",
             "Colombia arrests 3 FARC-dissident suspects over Caracol/RCN bombings; Argentina probes toxic Rada Tilly coastal chemical spill."),
        ]),
        ("SCIENCE · MARKETS · GLOBAL", INDIGO, [
            ("Dec 5 · ORBIT (ISS) & SCIENCE:",
             "NASA astronaut Anil Menon runs 26.2-mi marathon on ISS treadmill (3rd in space); Univ. of Utah maps MCT1 heart-energy backup."),
            ("Dec 5 · MARKETS & PACIFIC:",
             "Crypto cap dips under $2T (BTC ~$50k) on NSA/CISA quantum-encryption warning & AI slump; M6.1 East Pacific quake (05:49 UTC)."),
            ("Dec 5 · UNITED NATIONS:",
             "World Soil Day (\"Tackle soil compaction, boost food production\") & International Volunteer Day spotlight global food security."),
        ]),
    ]

    f_sec = font(F_SANS_BOLD, 12)
    fb_br = font(F_COND_BOLD, 13)
    fr_br = font(F_COND_REG, 13)

    def render_column(col_x: int, col_w: int, sections):
        cy = by0 + 28
        for s_idx, (sec_name, sec_col, items) in enumerate(sections):
            if s_idx > 0:
                cy += 5
            d.rectangle([col_x, cy + 2, col_x + 4, cy + 14], fill=sec_col)
            d.text((col_x + 9, cy), sec_name, font=f_sec, fill=sec_col)
            nw = d.textlength(sec_name, font=f_sec)
            d.line([col_x + 15 + nw, cy + 8, col_x + col_w, cy + 8],
                   fill=LIGHT_RULE, width=1)
            cy += 16
            for prefix, body in items:
                lines = wrap_prefixed(d, prefix, body, fb_br, fr_br, col_w)
                assert len(lines) <= 2, f"Brief exceeded 2 lines ({len(lines)}): {prefix} -> {lines[-1]}"
                for pfx, txt in lines:
                    if pfx:
                        d.text((col_x, cy), pfx, font=fb_br, fill=INK)
                        pw = d.textlength(pfx + " ", font=fb_br)
                        d.text((col_x + pw, cy), txt, font=fr_br, fill=SLATE)
                    else:
                        d.text((col_x, cy), txt, font=fr_br, fill=SLATE)
                    cy += 14
                cy += 2
        assert cy <= by0 + bh - 4, f"Brief column overflow: {cy} > {by0 + bh - 4}"
        return cy

    col_pad = 11
    col_w = cw // 2 - col_pad * 2  # 476px
    ly_end = render_column(m + col_pad, col_w, left_sections)
    ry_end = render_column(mid_x + col_pad, col_w, right_sections)

    # =========================================================================
    # 6. FOOTER: DATE CHECK + SOURCES (y = 976 .. 1022)
    # =========================================================================
    foy = 976
    d.line([m, foy, W - m, foy], fill=RULE, width=2)

    fb_ft = font(F_COND_BOLD, 12)
    fr_ft = font(F_COND_REG, 12)

    dc_prefix = "Date check:"
    dc_body = (
        "All 32 stories happened or broke on Saturday, 5 Dec 2026 (overnight "
        "Dec 4–5 & prior-day context explicitly dated). Unverified claims "
        "labelled; zero figures invented."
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
        fy_cur += 14

    sources = (
        "Sources: Reuters, AP, CENTCOM, BBC, Al Jazeera, The Guardian, Kyiv "
        "Independent, Ukrainska Pravda, Kyiv Post, CBS News, Arab News, Xinhua, "
        "SCOTUSblog, NK News, El País, MercoPress, NASA, USGS, UN FAO, IEC "
        "Gambia, Doha Forum & others. Drawn by @ggfez."
    )
    src_lines = wrap(d, sources, fr_ft, cw)
    for sl in src_lines:
        d.text((m, fy_cur), sl, font=fr_ft, fill=SLATE)
        fy_cur += 13
    assert fy_cur <= H - 2, f"Footer overflow: {fy_cur} > {H - 2}"

    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")
    img.save(out_path, optimize=True)
    size_bytes = os.path.getsize(out_path)
    print(
        f"wrote {out_path} {img.size} {size_bytes} bytes "
        f"(brief ends: L={ly_end}, R={ry_end} / limit={by0 + bh - 4}, footer={fy_cur})"
    )


if __name__ == "__main__":
    main()
