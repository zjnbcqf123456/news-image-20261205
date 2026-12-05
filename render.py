#!/usr/bin/env python3
"""Deterministic renderer for `The World in One Day` (Saturday, 5 December 2026).

Produces a 1024x1024 print-inspired broadsheet newspaper front page (`entry.png`)
covering 16 verified global stories across all 6 inhabited continents and
Low-Earth Orbit. All vector illustrations and the world map are rendered at 3x
supersampling and downsampled with Lanczos filtering. Every section enforces
programmatic bounding-box overflow assertions, and the world map asserts zero
overlap across all 16 numbered pins.
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Canvas & Palette Constants
# ---------------------------------------------------------------------------
WIDTH = 1024
HEIGHT = 1024
SS = 3  # 3x supersampling for illustrations and world map
MARGIN_X = 20
CONTENT_W = WIDTH - 2 * MARGIN_X  # 984 px

# Warm archival broadsheet palette
PAPER_BG = (245, 239, 228)       # #F5EFE4 warm newsprint cream
PAPER_ALT = (237, 229, 214)      # #EDE5D6 subtle tinted box fill
PAPER_BAND = (241, 234, 221)     # subtle stripe tone
INK_BLACK = (20, 20, 18)         # #141412 primary headline ink
INK_DARK = (46, 44, 40)          # #2E2C28 body copy ink
INK_MUTED = (95, 90, 81)         # #5F5A51 captions / sources
RULE_DARK = (32, 30, 27)         # #201E1B primary dividers
RULE_LIGHT = (186, 177, 162)     # #BAB1A2 column hairlines

# Restrained broadsheet editorial accents
ACCENT_RED = (164, 29, 29)       # #A41D1D breaking / conflict / disaster
ACCENT_NAVY = (26, 58, 92)       # #1A3A5C diplomacy / elections / law
ACCENT_AMBER = (176, 92, 20)     # #B05C14 markets / orbit / unverified
ACCENT_TEAL = (29, 94, 74)       # #1D5E4A energy / oceania / sport
BADGE_WHITE = (252, 249, 242)

# Map palette
MAP_OCEAN_TOP = (206, 222, 234)
MAP_OCEAN_BOT = (220, 232, 240)
MAP_LAND = (234, 225, 203)
MAP_LAND_EDGE = (126, 117, 100)
MAP_GRID = (178, 198, 212)
MAP_EQUATOR = (140, 165, 184)
MAP_ORBIT = (198, 70, 34)

# Font directory
FONT_DIR = Path("/usr/share/fonts/truetype/noto")
FONT_SERIF_BLACK = FONT_DIR / "NotoSerif-Black.ttf"
FONT_SERIF_BOLD = FONT_DIR / "NotoSerif-Bold.ttf"
FONT_SANS_BLACK = FONT_DIR / "NotoSans-SemiCondensedBlack.ttf"
FONT_SANS_BOLD = FONT_DIR / "NotoSans-SemiCondensedBold.ttf"
FONT_SANS_SEMI = FONT_DIR / "NotoSans-SemiCondensedSemiBold.ttf"
FONT_SANS_REG = FONT_DIR / "NotoSans-SemiCondensed.ttf"
FONT_SANS_ITALIC = FONT_DIR / "NotoSans-SemiCondensedItalic.ttf"

_FONT_CACHE: dict[tuple[Path, int], ImageFont.FreeTypeFont] = {}


def load_font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    key = (path, size)
    if key not in _FONT_CACHE:
        assert path.is_file(), f"Required font missing: {path}"
        _FONT_CACHE[key] = ImageFont.truetype(str(path), size=size)
    return _FONT_CACHE[key]


# ---------------------------------------------------------------------------
# Typography & Layout Assertion Helpers
# ---------------------------------------------------------------------------
def measure_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> float:
    return float(draw.textlength(text, font=font))


def wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_width: float,
    section_name: str,
) -> list[str]:
    """Word-wrap text strictly within max_width pixels."""
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    assert measure_text(draw, current, font) <= max_width + 0.5, (
        f"[{section_name}] Single word overflows max_width ({max_width}): {current!r}"
    )
    for word in words[1:]:
        candidate = f"{current} {word}"
        if measure_text(draw, candidate, font) <= max_width:
            current = candidate
        else:
            lines.append(current)
            assert measure_text(draw, word, font) <= max_width + 0.5, (
                f"[{section_name}] Single word overflows max_width ({max_width}): {word!r}"
            )
            current = word
    lines.append(current)
    for line in lines:
        w = measure_text(draw, line, font)
        assert w <= max_width + 0.5, (
            f"[{section_name}] Line width overflow ({w:.1f} > {max_width:.1f}): {line!r}"
        )
    return lines


def draw_wrapped_block(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int],
    line_height: int,
    section_name: str,
    align: str = "left",
) -> int:
    """Draw wrapped text inside box (x0, y0, x1, y1), asserting no overflow."""
    x0, y0, x1, y1 = box
    max_w = x1 - x0
    lines = wrap_text(draw, text, font, max_w, section_name)
    y = y0
    for line in lines:
        lw = measure_text(draw, line, font)
        if align == "center":
            lx = x0 + (max_w - lw) / 2.0
        elif align == "right":
            lx = x1 - lw
        else:
            lx = float(x0)
        draw.text((lx, y), line, font=font, fill=fill)
        y += line_height
    assert y - (line_height - font.size) <= y1 + 1, (
        f"[{section_name}] Vertical text overflow: end_y={y} exceeds box bottom y1={y1} "
        f"(lines={len(lines)})"
    )
    return y


def draw_single_line_checked(
    draw: ImageDraw.ImageDraw,
    x: float,
    y: float,
    max_width: float,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int],
    section_name: str,
    align: str = "left",
) -> float:
    w = measure_text(draw, text, font)
    assert w <= max_width + 0.5, (
        f"[{section_name}] Single-line overflow ({w:.1f} > {max_width:.1f}): {text!r}"
    )
    if align == "center":
        tx = x + (max_width - w) / 2.0
    elif align == "right":
        tx = x + max_width - w
    else:
        tx = x
    draw.text((tx, y), text, font=font, fill=fill)
    return w


def draw_centered_in_bar(
    draw: ImageDraw.ImageDraw,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int],
    section_name: str,
    align: str = "center",
    pad_x: float = 8.0,
) -> float:
    """Draw single-line text vertically centered inside a horizontal bar."""
    max_w = (x1 - x0) - 2 * pad_x
    w = measure_text(draw, text, font)
    assert w <= max_w + 0.5, (
        f"[{section_name}] Bar text overflow ({w:.1f} > {max_w:.1f}): {text!r}"
    )
    bbox = draw.textbbox((0, 0), text, font=font)
    th = bbox[3] - bbox[1]
    ty = y0 + ((y1 - y0) - th) / 2.0 - bbox[1]
    if align == "center":
        tx = x0 + ((x1 - x0) - w) / 2.0
    elif align == "right":
        tx = x1 - pad_x - w
    else:
        tx = x0 + pad_x
    draw.text((tx, ty), text, font=font, fill=fill)
    return w


def draw_pin_badge(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    radius: float,
    number: int,
    fill: tuple[int, int, int],
    outline: tuple[int, int, int] = BADGE_WHITE,
    outline_w: int = 1,
    font_size: int | None = None,
) -> None:
    """Draw a crisp circular numbered pin badge."""
    draw.ellipse(
        (cx - radius, cy - radius, cx + radius, cy + radius),
        fill=fill,
        outline=outline,
        width=outline_w,
    )
    label = str(number)
    fs = font_size if font_size is not None else max(8, int(round(radius * 1.25)))
    font = load_font(FONT_SANS_BLACK, fs)
    bbox = draw.textbbox((0, 0), label, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = cx - tw / 2.0 - bbox[0]
    ty = cy - th / 2.0 - bbox[1]
    draw.text((tx, ty), label, font=font, fill=BADGE_WHITE)


def draw_inline_rich_paragraph(
    draw: ImageDraw.ImageDraw,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    segments: Sequence[tuple[str, ImageFont.FreeTypeFont, tuple[int, int, int]]],
    line_height: int,
    section_name: str,
    first_line_indent: int = 0,
) -> int:
    """Flow mixed-style text segments across lines inside (x0, y0, x1, y1)."""
    tokens: list[tuple[str, ImageFont.FreeTypeFont, tuple[int, int, int]]] = []
    for seg_text, seg_font, seg_fill in segments:
        for word in seg_text.split():
            tokens.append((word, seg_font, seg_fill))

    lines: list[list[tuple[str, ImageFont.FreeTypeFont, tuple[int, int, int]]]] = []
    cur_line: list[tuple[str, ImageFont.FreeTypeFont, tuple[int, int, int]]] = []
    cur_w = float(first_line_indent)
    max_w = float(x1 - x0)

    for word, font, fill in tokens:
        space_w = measure_text(draw, " ", font) if cur_line else 0.0
        word_w = measure_text(draw, word, font)
        if cur_line and cur_w + space_w + word_w > max_w:
            lines.append(cur_line)
            cur_line = [(word, font, fill)]
            cur_w = word_w
        else:
            cur_line.append((word, font, fill))
            cur_w += space_w + word_w
    if cur_line:
        lines.append(cur_line)

    y = y0
    for idx, line in enumerate(lines):
        cx = float(x0 + (first_line_indent if idx == 0 else 0))
        for w_idx, (word, font, fill) in enumerate(line):
            if w_idx > 0:
                cx += measure_text(draw, " ", font)
            draw.text((cx, y), word, font=font, fill=fill)
            cx += measure_text(draw, word, font)
        assert cx <= x1 + 0.8, (
            f"[{section_name}] Rich line overflow: {cx:.1f} > {x1}"
        )
        y += line_height

    assert y - 2 <= y1, (
        f"[{section_name}] Rich paragraph vertical overflow: end_y={y} > max_y={y1}"
    )
    return y


# ---------------------------------------------------------------------------
# 3x Supersampled Editorial Illustrations
# ---------------------------------------------------------------------------
def _vertical_gradient(
    width: int,
    height: int,
    stops: Sequence[tuple[float, tuple[int, int, int]]],
) -> Image.Image:
    """Create a smooth deterministic multi-stop vertical gradient image."""
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)
    for y in range(height):
        t = y / max(1, height - 1)
        c0 = stops[0][1]
        c1 = stops[-1][1]
        local_t = 0.0
        for i in range(len(stops) - 1):
            t0, col0 = stops[i]
            t1, col1 = stops[i + 1]
            if t0 <= t <= t1:
                c0, c1 = col0, col1
                local_t = (t - t0) / max(1e-6, t1 - t0)
                break
        col = tuple(int(round(c0[k] + (c1[k] - c0[k]) * local_t)) for k in range(3))
        draw.line((0, y, width, y), fill=col)
    return img


def render_lead_hormuz_art(target_w: int, target_h: int) -> Image.Image:
    """3x supersampled editorial illustration for Pin 1: F-16 & Saronic Corsair USV."""
    w, h = target_w * SS, target_h * SS
    horizon_y = int(h * 0.56)

    # Twilight-to-dawn Persian Gulf sky
    canvas = _vertical_gradient(
        w,
        h,
        [
            (0.00, (14, 29, 49)),
            (0.32, (26, 56, 86)),
            (0.50, (66, 98, 126)),
            (0.56, (194, 124, 68)),
            (0.57, (21, 52, 79)),
            (0.78, (15, 40, 64)),
            (1.00, (10, 26, 44)),
        ],
    ).convert("RGBA")
    draw = ImageDraw.Draw(canvas, "RGBA")

    # Warm horizon haze glow
    draw.ellipse(
        (int(w * 0.45), horizon_y - int(h * 0.14), int(w * 0.92), horizon_y + int(h * 0.08)),
        fill=(228, 152, 84, 70),
    )

    # Distant Omani Musandam mountain ridge along horizon
    ridge = [
        (0, horizon_y),
        (int(w * 0.08), horizon_y - int(h * 0.06)),
        (int(w * 0.18), horizon_y - int(h * 0.10)),
        (int(w * 0.28), horizon_y - int(h * 0.05)),
        (int(w * 0.40), horizon_y - int(h * 0.12)),
        (int(w * 0.52), horizon_y - int(h * 0.04)),
        (int(w * 0.65), horizon_y - int(h * 0.08)),
        (int(w * 0.78), horizon_y - int(h * 0.03)),
        (int(w * 0.90), horizon_y - int(h * 0.07)),
        (w, horizon_y - int(h * 0.02)),
        (w, horizon_y + 4),
        (0, horizon_y + 4),
    ]
    draw.polygon(ridge, fill=(22, 34, 48, 255))

    # Downed F-16 distant smoke plume & plunging silhouette (upper right)
    smoke_pts = [
        (int(w * 0.63), int(h * 0.14)),
        (int(w * 0.72), int(h * 0.22)),
        (int(w * 0.79), int(h * 0.34)),
        (int(w * 0.85), int(h * 0.48)),
    ]
    for idx, (sx, sy) in enumerate(smoke_pts):
        rad = int(h * (0.024 + idx * 0.011))
        draw.ellipse((sx - rad, sy - rad, sx + rad, sy + rad), fill=(215, 206, 194, 95))
    draw.line(smoke_pts, fill=(230, 158, 92, 170), width=4 * SS)
    # Tiny plunging jet silhouette + ember glow
    jx, jy = int(w * 0.85), int(h * 0.47)
    draw.ellipse((jx - 14 * SS, jy - 8 * SS, jx + 14 * SS, jy + 8 * SS), fill=(242, 118, 42, 190))
    jet_poly = [
        (jx + 11 * SS, jy + 7 * SS),
        (jx - 6 * SS, jy - 5 * SS),
        (jx - 10 * SS, jy - 1 * SS),
        (jx - 1 * SS, jy + 3 * SS),
    ]
    draw.polygon(jet_poly, fill=(18, 22, 28, 255))

    # Searchlight cone from U.S. rescue helicopter (upper left-center)
    hx, hy = int(w * 0.27), int(h * 0.17)
    beam = [
        (hx + 8 * SS, hy + 7 * SS),
        (int(w * 0.49), int(h * 0.77)),
        (int(w * 0.74), int(h * 0.77)),
    ]
    draw.polygon(beam, fill=(252, 232, 165, 42))
    # Inner softer core of searchlight
    beam_core = [
        (hx + 8 * SS, hy + 7 * SS),
        (int(w * 0.55), int(h * 0.76)),
        (int(w * 0.69), int(h * 0.76)),
    ]
    draw.polygon(beam_core, fill=(255, 240, 190, 28))

    # U.S. rescue helicopter silhouette
    # Main rotor blur
    draw.line((hx - 36 * SS, hy - 8 * SS, hx + 34 * SS, hy - 8 * SS), fill=(235, 235, 235, 200), width=2 * SS)
    draw.line((hx - 2 * SS, hy - 8 * SS, hx - 2 * SS, hy - 2 * SS), fill=(20, 26, 34, 255), width=2 * SS)
    # Tail boom & rotor
    draw.polygon(
        [
            (hx - 14 * SS, hy),
            (hx - 42 * SS, hy - 4 * SS),
            (hx - 44 * SS, hy - 1 * SS),
            (hx - 14 * SS, hy + 4 * SS),
        ],
        fill=(18, 24, 32, 255),
    )
    draw.ellipse((hx - 47 * SS, hy - 9 * SS, hx - 39 * SS, hy - 1 * SS), outline=(225, 225, 225, 190), width=SS)
    # Fuselage & cockpit glass
    draw.rounded_rectangle(
        (hx - 18 * SS, hy - 3 * SS, hx + 18 * SS, hy + 10 * SS),
        radius=5 * SS,
        fill=(22, 28, 36, 255),
    )
    draw.polygon(
        [(hx + 5 * SS, hy - 1 * SS), (hx + 16 * SS, hy + 2 * SS), (hx + 14 * SS, hy + 6 * SS), (hx + 5 * SS, hy + 6 * SS)],
        fill=(152, 204, 234, 230),
    )
    # Navigation light
    draw.ellipse((hx + 16 * SS, hy + 6 * SS, hx + 20 * SS, hy + 10 * SS), fill=(240, 66, 52, 255))

    # Parachute canopy descending over the sea (center-right)
    px, py = int(w * 0.57), int(h * 0.29)
    pr = 23 * SS
    draw.pieslice((px - pr, py - pr, px + pr, py + pr), 180, 360, fill=(214, 72, 38, 255), outline=(248, 242, 232, 255), width=SS)
    draw.pieslice((px - pr, py - pr, px + pr, py + pr), 220, 320, fill=(246, 240, 228, 255))
    draw.pieslice((px - pr, py - pr, px + pr, py + pr), 255, 285, fill=(214, 72, 38, 255))
    # Suspension lines down to pilot
    pilot_x, pilot_y = px, py + 31 * SS
    for ang in (-0.85, -0.35, 0.35, 0.85):
        draw.line((px + pr * ang, py, pilot_x, pilot_y - 3 * SS), fill=(235, 230, 220, 190), width=SS)
    draw.ellipse((pilot_x - 3 * SS, pilot_y - 5 * SS, pilot_x + 3 * SS, pilot_y + 1 * SS), fill=(25, 25, 25, 255))
    draw.line((pilot_x, pilot_y + 1 * SS, pilot_x, pilot_y + 7 * SS), fill=(25, 25, 25, 255), width=2 * SS)

    # Layered stylized sea swells & horizon shimmer
    for row in range(6):
        wy = horizon_y + int((h - horizon_y) * (row + 0.5) / 6.2)
        wave_col = (34 + row * 4, 78 + row * 6, 112 + row * 5, 160)
        pts = []
        for x in range(0, w + 12 * SS, 10 * SS):
            dy = math.sin(x / (22.0 * SS) + row * 1.4) * (2.5 * SS)
            pts.append((x, wy + dy))
        draw.line(pts, fill=wave_col, width=max(2, SS))

    # Rescue flare & orange raft in water (right foreground)
    rx, ry = int(w * 0.70), int(h * 0.74)
    draw.ellipse((rx - 22 * SS, ry - 14 * SS, rx + 22 * SS, ry + 14 * SS), fill=(245, 132, 48, 80))
    draw.rounded_rectangle((rx - 14 * SS, ry - 3 * SS, rx + 14 * SS, ry + 5 * SS), radius=3 * SS, fill=(232, 92, 34, 255), outline=(45, 20, 12, 255), width=SS)
    draw.ellipse((rx - 3 * SS, ry - 8 * SS, rx + 3 * SS, ry - 2 * SS), fill=(255, 240, 175, 255))

    # Hero foreground: Saronic Corsair Unmanned Surface Vessel (USV) cutting toward raft
    # White V-wake trail behind boat
    wake = [
        (int(w * 0.02), int(h * 0.87)),
        (int(w * 0.36), int(h * 0.78)),
        (int(w * 0.52), int(h * 0.82)),
        (int(w * 0.02), int(h * 0.96)),
    ]
    draw.polygon(wake, fill=(224, 238, 246, 115))
    draw.line([(int(w * 0.04), int(h * 0.89)), (int(w * 0.42), int(h * 0.81))], fill=(245, 250, 255, 200), width=2 * SS)

    # Stealth angular USV hull
    hull = [
        (int(w * 0.16), int(h * 0.80)),
        (int(w * 0.44), int(h * 0.74)),
        (int(w * 0.57), int(h * 0.78)),  # sharp wave-piercing bow
        (int(w * 0.51), int(h * 0.84)),
        (int(w * 0.17), int(h * 0.86)),
    ]
    draw.polygon(hull, fill=(44, 54, 66, 255), outline=(16, 20, 26, 255))
    # Deck highlight & low-profile autonomous cabin
    deck = [
        (int(w * 0.21), int(h * 0.78)),
        (int(w * 0.43), int(h * 0.73)),
        (int(w * 0.53), int(h * 0.77)),
        (int(w * 0.44), int(h * 0.79)),
    ]
    draw.polygon(deck, fill=(84, 98, 114, 255))
    cabin = [
        (int(w * 0.27), int(h * 0.76)),
        (int(w * 0.34), int(h * 0.70)),
        (int(w * 0.42), int(h * 0.71)),
        (int(w * 0.45), int(h * 0.75)),
    ]
    draw.polygon(cabin, fill=(28, 36, 46, 255), outline=(145, 165, 185, 220))
    # Autonomous sensor mast & radar dome
    mx, my = int(w * 0.36), int(h * 0.70)
    draw.line((mx, my, mx - 2 * SS, my - 14 * SS), fill=(215, 225, 235, 255), width=2 * SS)
    draw.ellipse((mx - 5 * SS, my - 17 * SS, mx + 1 * SS, my - 11 * SS), fill=(242, 245, 248, 255))
    draw.line((mx - 6 * SS, my - 10 * SS, mx + 4 * SS, my - 10 * SS), fill=(215, 225, 235, 255), width=SS)
    # Bow spray
    draw.polygon(
        [(int(w * 0.55), int(h * 0.79)), (int(w * 0.60), int(h * 0.75)), (int(w * 0.59), int(h * 0.82))],
        fill=(242, 248, 252, 210),
    )

    # Subtle bottom-right location tag strip
    tag_font = load_font(FONT_SANS_BOLD, 9 * SS)
    tag_text = "STRAIT OF HORMUZ · SARONIC CORSAIR USV"
    tw = draw.textlength(tag_text, font=tag_font)
    pad_x, pad_y = 6 * SS, 3 * SS
    draw.rectangle(
        (w - tw - 2 * pad_x - 4 * SS, h - 16 * SS, w - 4 * SS, h - 4 * SS),
        fill=(14, 22, 32, 205),
    )
    draw.text((w - tw - pad_x - 4 * SS, h - 15 * SS), tag_text, font=tag_font, fill=(242, 236, 224, 255))

    # Crisp dark print frame
    draw.rectangle((0, 0, w - 1, h - 1), outline=(28, 26, 24, 255), width=2 * SS)
    return canvas.convert("RGB").resize((target_w, target_h), Image.Resampling.LANCZOS)


def render_card_ukraine_art(target_w: int, target_h: int) -> Image.Image:
    """3x supersampled art for Pin 2: Ukraine 13-oblast barrage & Kaniv dam."""
    w, h = target_w * SS, target_h * SS
    canvas = _vertical_gradient(
        w,
        h,
        [
            (0.0, (14, 24, 42)),
            (0.62, (32, 48, 74)),
            (0.70, (22, 38, 56)),
            (1.0, (12, 24, 38)),
        ],
    ).convert("RGBA")
    draw = ImageDraw.Draw(canvas, "RGBA")

    # Radar arcs in sky
    rcx, rcy = int(w * 0.16), int(h * 0.72)
    for r in (int(h * 0.35), int(h * 0.58), int(h * 0.82)):
        draw.arc((rcx - r, rcy - r, rcx + r, rcy + r), 255, 355, fill=(104, 178, 162, 75), width=SS)

    # Kaniv hydroelectric dam silhouette across Dnieper river
    dam_top = int(h * 0.56)
    dam_bot = int(h * 0.78)
    draw.rectangle((0, dam_top, w, dam_bot), fill=(36, 44, 56, 255))
    # Roadway deck along top of dam
    draw.line((0, dam_top, w, dam_top), fill=(168, 176, 188, 220), width=2 * SS)
    # Spillway piers & arched gates
    num_bays = 11
    bay_w = w / num_bays
    for i in range(num_bays):
        bx0 = int(i * bay_w + bay_w * 0.18)
        bx1 = int((i + 1) * bay_w - bay_w * 0.18)
        draw.rectangle((bx0, dam_top + 4 * SS, bx1, dam_bot), fill=(18, 28, 42, 255))
        # Water spill foam
        draw.rectangle((bx0 + 2 * SS, dam_bot - 2 * SS, bx1 - 2 * SS, dam_bot + 6 * SS), fill=(158, 194, 218, 120))

    # Dam damage glow & rising smoke plume (right-center bay)
    dx, dy = int(w * 0.64), dam_top + 2 * SS
    draw.ellipse((dx - 24 * SS, dy - 18 * SS, dx + 24 * SS, dy + 16 * SS), fill=(224, 86, 36, 120))
    draw.ellipse((dx - 11 * SS, dy - 8 * SS, dx + 11 * SS, dy + 8 * SS), fill=(252, 182, 76, 220))
    for i in range(5):
        sx = dx + i * 7 * SS
        sy = dy - (8 + i * 9) * SS
        sr = (8 + i * 4) * SS
        draw.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(34, 34, 38, 145))

    # Intercepted Kh-101 cruise missile trails & starburst flashes
    intercepts = [
        ((int(w * 0.94), int(h * 0.08)), (int(w * 0.44), int(h * 0.25))),
        ((int(w * 0.82), int(h * 0.04)), (int(w * 0.27), int(h * 0.32))),
        ((int(w * 0.98), int(h * 0.26)), (int(w * 0.76), int(h * 0.34))),
    ]
    for (x0, y0), (x1, y1) in intercepts:
        draw.line((x0, y0, x1, y1), fill=(240, 214, 152, 180), width=2 * SS)
        # Starburst intercept flash
        draw.ellipse((x1 - 7 * SS, y1 - 7 * SS, x1 + 7 * SS, y1 + 7 * SS), fill=(255, 240, 178, 220))
        for ang_deg in range(0, 360, 45):
            rad = math.radians(ang_deg)
            draw.line(
                (x1, y1, x1 + math.cos(rad) * 12 * SS, y1 + math.sin(rad) * 12 * SS),
                fill=(255, 220, 130, 220),
                width=SS,
            )

    # River reflections
    draw.ellipse((dx - 28 * SS, dam_bot + 4 * SS, dx + 28 * SS, h - 2 * SS), fill=(224, 102, 42, 85))
    draw.rectangle((0, 0, w - 1, h - 1), outline=(28, 26, 24, 255), width=2 * SS)
    return canvas.convert("RGB").resize((target_w, target_h), Image.Resampling.LANCZOS)


def render_card_gambia_art(target_w: int, target_h: int) -> Image.Image:
    """3x supersampled art for Pin 3: The Gambia glass-marble ballot drums."""
    w, h = target_w * SS, target_h * SS
    canvas = _vertical_gradient(
        w,
        h,
        [
            (0.0, (244, 226, 188)),
            (0.68, (232, 198, 138)),
            (0.70, (192, 154, 104)),
            (1.0, (164, 126, 82)),
        ],
    ).convert("RGBA")
    draw = ImageDraw.Draw(canvas, "RGBA")

    # Gambian national ribbon stripe along top polling canopy
    stripe_h = 3 * SS
    for idx, col in enumerate(
        [(182, 34, 42), (248, 246, 240), (24, 52, 124), (248, 246, 240), (38, 118, 62)]
    ):
        y_s = idx * stripe_h
        draw.rectangle((0, y_s, w, y_s + stripe_h), fill=col + (235,))

    # 7 candidate metal ballot drums (Gambian marble voting system)
    drum_colors = [
        (46, 86, 126),
        (178, 56, 46),
        (46, 118, 86),
        (196, 132, 36),
        (96, 68, 122),
        (52, 114, 130),
        (142, 74, 52),
    ]
    drum_w = 30 * SS
    gap = 10 * SS
    total_w = len(drum_colors) * drum_w + (len(drum_colors) - 1) * gap
    start_x = (w - total_w) // 2
    base_y = int(h * 0.90)
    top_y = int(h * 0.44)

    for i, col in enumerate(drum_colors):
        x0 = start_x + i * (drum_w + gap)
        x1 = x0 + drum_w
        cx = (x0 + x1) // 2
        # Shadow
        draw.ellipse((x0 - 2 * SS, base_y - 3 * SS, x1 + 4 * SS, base_y + 4 * SS), fill=(90, 68, 44, 110))
        # Metal cylinder body
        draw.rectangle((x0, top_y, x1, base_y), fill=col + (255,), outline=(32, 28, 24, 255), width=SS)
        # Metallic highlight strip
        draw.rectangle((x0 + 4 * SS, top_y + 2 * SS, x0 + 9 * SS, base_y - 2 * SS), fill=(255, 255, 255, 55))
        # Rib rings
        for ry in (top_y + 10 * SS, base_y - 10 * SS):
            draw.line((x0, ry, x1, ry), fill=(25, 22, 20, 140), width=SS)
        # Top rim & funnel pipe
        draw.ellipse((x0, top_y - 4 * SS, x1, top_y + 4 * SS), fill=(214, 208, 196, 255), outline=(32, 28, 24, 255), width=SS)
        draw.rectangle((cx - 4 * SS, top_y - 11 * SS, cx + 4 * SS, top_y), fill=(182, 178, 170, 255), outline=(32, 28, 24, 255), width=SS)
        draw.ellipse((cx - 5 * SS, top_y - 13 * SS, cx + 5 * SS, top_y - 9 * SS), fill=(36, 34, 32, 255))
        # Candidate emblem disc on drum front
        draw.ellipse((cx - 7 * SS, top_y + 13 * SS, cx + 7 * SS, top_y + 27 * SS), fill=(246, 240, 228, 235), outline=(36, 32, 28, 200), width=SS)

    # Voter hand & gleaming glass marble dropping into center drum (#4)
    center_x = w // 2
    marble_y = int(h * 0.25)
    # Stylized dark forearm/fingers entering from upper right
    hand = [
        (int(w * 0.70), int(h * 0.06)),
        (center_x + 20 * SS, int(h * 0.14)),
        (center_x + 7 * SS, marble_y - 2 * SS),
        (center_x + 4 * SS, marble_y + 4 * SS),
        (center_x + 19 * SS, int(h * 0.24)),
        (int(w * 0.76), int(h * 0.18)),
    ]
    draw.polygon(hand, fill=(68, 42, 28, 255), outline=(30, 18, 12, 255))
    # Luminous glass marble with swirl & specular highlight
    mr = 7 * SS
    draw.ellipse((center_x - mr, marble_y - mr, center_x + mr, marble_y + mr), fill=(72, 172, 198, 255), outline=(22, 64, 82, 255), width=SS)
    draw.arc((center_x - mr + 2 * SS, marble_y - mr + 2 * SS, center_x + mr - 2 * SS, marble_y + mr - 2 * SS), 20, 200, fill=(224, 248, 255, 220), width=2 * SS)
    draw.ellipse((center_x - 3 * SS, marble_y - 4 * SS, center_x, marble_y - 1 * SS), fill=(255, 255, 255, 255))
    # Drop motion dashes toward funnel
    draw.line((center_x, marble_y + mr + 2 * SS, center_x, top_y - 14 * SS), fill=(52, 46, 38, 170), width=SS)

    draw.rectangle((0, 0, w - 1, h - 1), outline=(28, 26, 24, 255), width=2 * SS)
    return canvas.convert("RGB").resize((target_w, target_h), Image.Resampling.LANCZOS)


def render_card_fujian_art(target_w: int, target_h: int) -> Image.Image:
    """3x supersampled art for Pin 4: Fujian Jikeng Tunnel highway fire."""
    w, h = target_w * SS, target_h * SS
    canvas = _vertical_gradient(
        w,
        h,
        [
            (0.0, (24, 30, 36)),
            (0.55, (48, 56, 62)),
            (0.75, (58, 60, 62)),
            (1.0, (34, 36, 38)),
        ],
    ).convert("RGBA")
    draw = ImageDraw.Draw(canvas, "RGBA")

    # Steep Fujian forested mountain slope around tunnel portal
    mtn_back = [
        (0, int(h * 0.42)),
        (int(w * 0.22), int(h * 0.14)),
        (int(w * 0.50), int(h * 0.05)),
        (int(w * 0.78), int(h * 0.16)),
        (w, int(h * 0.36)),
        (w, int(h * 0.78)),
        (0, int(h * 0.78)),
    ]
    draw.polygon(mtn_back, fill=(40, 52, 48, 255))

    # Concrete expressway tunnel portal headwall
    px0, px1 = int(w * 0.22), int(w * 0.78)
    py0, py1 = int(h * 0.20), int(h * 0.78)
    draw.polygon(
        [(px0 - 16 * SS, py1), (px0, py0), (px1, py0), (px1 + 16 * SS, py1)],
        fill=(152, 148, 138, 255),
        outline=(36, 34, 32, 255),
    )

    # Dark arched tunnel bore with intense fire glow inside
    ax0, ax1 = int(w * 0.31), int(w * 0.69)
    ay_top, ay_bot = int(h * 0.30), py1
    arch_mid = int(h * 0.56)
    draw.pieslice((ax0, ay_top, ax1, ay_top + 2 * (arch_mid - ay_top)), 180, 360, fill=(22, 18, 18, 255))
    draw.rectangle((ax0, arch_mid, ax1, ay_bot), fill=(22, 18, 18, 255))

    # Deep tunnel fire glow & flames
    cx = w // 2
    draw.ellipse((cx - 44 * SS, int(h * 0.42), cx + 44 * SS, int(h * 0.82)), fill=(214, 72, 24, 150))
    draw.ellipse((cx - 26 * SS, int(h * 0.50), cx + 26 * SS, int(h * 0.78)), fill=(248, 148, 42, 210))
    draw.ellipse((cx - 12 * SS, int(h * 0.58), cx + 12 * SS, int(h * 0.76)), fill=(255, 224, 128, 235))

    # Trapped bus/truck silhouette inside glow
    draw.rounded_rectangle((cx - 28 * SS, int(h * 0.58), cx - 4 * SS, int(h * 0.76)), radius=2 * SS, fill=(28, 22, 20, 255))
    draw.rounded_rectangle((cx + 6 * SS, int(h * 0.60), cx + 26 * SS, int(h * 0.76)), radius=2 * SS, fill=(24, 20, 18, 255))

    # Billowing dark toxic smoke curling out of upper arch
    smoke_blobs = [
        (cx - 18 * SS, int(h * 0.38), 16 * SS),
        (cx + 8 * SS, int(h * 0.34), 19 * SS),
        (cx - 4 * SS, int(h * 0.24), 22 * SS),
        (cx + 24 * SS, int(h * 0.18), 24 * SS),
        (cx + 46 * SS, int(h * 0.11), 22 * SS),
        (cx - 28 * SS, int(h * 0.20), 17 * SS),
    ]
    for sx, sy, sr in smoke_blobs:
        draw.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(32, 34, 38, 175))

    # Expressway asphalt foreground & dashed lane markers
    draw.polygon([(0, h), (int(w * 0.24), py1), (int(w * 0.76), py1), (w, h)], fill=(46, 48, 52, 255))
    draw.line((cx, py1 + 2 * SS, cx, h), fill=(238, 204, 98, 220), width=2 * SS)
    draw.line((int(w * 0.25), py1, int(w * 0.08), h), fill=(215, 215, 215, 190), width=2 * SS)
    draw.line((int(w * 0.75), py1, int(w * 0.92), h), fill=(215, 215, 215, 190), width=2 * SS)

    # Emergency red & blue flashing rescue beacons at portal approach
    draw.ellipse((int(w * 0.16) - 14 * SS, int(h * 0.76) - 10 * SS, int(w * 0.16) + 14 * SS, int(h * 0.76) + 10 * SS), fill=(232, 46, 46, 130))
    draw.ellipse((int(w * 0.16) - 4 * SS, int(h * 0.76) - 4 * SS, int(w * 0.16) + 4 * SS, int(h * 0.76) + 4 * SS), fill=(255, 120, 120, 255))
    draw.ellipse((int(w * 0.84) - 14 * SS, int(h * 0.76) - 10 * SS, int(w * 0.84) + 14 * SS, int(h * 0.76) + 10 * SS), fill=(46, 118, 232, 130))
    draw.ellipse((int(w * 0.84) - 4 * SS, int(h * 0.76) - 4 * SS, int(w * 0.84) + 4 * SS, int(h * 0.76) + 4 * SS), fill=(138, 194, 255, 255))

    draw.rectangle((0, 0, w - 1, h - 1), outline=(28, 26, 24, 255), width=2 * SS)
    return canvas.convert("RGB").resize((target_w, target_h), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------------------
# Vector World Map Data (Multi-vertex Geographic Coastline Polygons)
# ---------------------------------------------------------------------------
WORLD_POLYGONS: list[list[tuple[float, float]]] = [
    # North & Central America
    [
        (-168, 66), (-162, 70), (-142, 70), (-125, 70), (-110, 69), (-95, 68),
        (-84, 65), (-93, 60), (-88, 56), (-79, 53), (-78, 61), (-65, 60),
        (-55, 52), (-61, 45), (-68, 44), (-74, 40), (-76, 35), (-81, 31),
        (-80, 25), (-82, 26), (-84, 30), (-90, 29), (-97, 26), (-96, 19),
        (-90, 21), (-87, 21), (-88, 16), (-83, 14), (-83, 10), (-78, 8),
        (-80, 7), (-85, 10), (-92, 15), (-105, 19), (-110, 24), (-114, 31),
        (-110, 23), (-115, 28), (-118, 34), (-124, 40), (-125, 48), (-132, 54),
        (-140, 60), (-152, 59), (-162, 55), (-166, 60),
    ],
    # Greenland
    [
        (-52, 60), (-42, 60), (-34, 68), (-20, 74), (-18, 76), (-36, 76),
        (-54, 75), (-58, 70), (-53, 65),
    ],
    # Cuba & Hispaniola
    [(-85, 22), (-79, 23), (-74, 20), (-77, 20), (-83, 21)],
    [(-74, 19), (-68, 19), (-69, 18), (-73, 18)],
    # South America
    [
        (-78, 9), (-72, 12), (-62, 10), (-50, 2), (-35, -6), (-35, -10),
        (-39, -15), (-41, -23), (-48, -26), (-53, -34), (-58, -38), (-65, -43),
        (-68, -52), (-71, -55), (-75, -50), (-73, -40), (-71, -30), (-71, -18),
        (-81, -5), (-80, 1), (-77, 5),
    ],
    # Eurasia (Europe + Asia contiguous)
    [
        (-9, 37), (-9, 43), (-2, 44), (-4, 48), (2, 51), (8, 54), (10, 58),
        (5, 61), (10, 65), (18, 69), (28, 71), (32, 69), (42, 67), (58, 70),
        (72, 72), (104, 76), (136, 73), (168, 69), (178, 66), (168, 60),
        (160, 52), (156, 56), (144, 59), (138, 54), (141, 46), (132, 43),
        (129, 35), (126, 37), (124, 40), (118, 39), (122, 36), (120, 34),
        (122, 31), (120, 26), (114, 22), (108, 21), (109, 12), (104, 10),
        (100, 13), (103, 2), (99, 8), (97, 16), (92, 22), (88, 22), (80, 13),
        (77, 8), (73, 19), (68, 23), (62, 25), (56, 26), (51, 30), (49, 28),
        (51, 25), (55, 25), (59, 22), (53, 16), (44, 13), (39, 22), (35, 29),
        (36, 36), (27, 37), (26, 41), (23, 38), (20, 40), (16, 45), (13, 45),
        (18, 40), (15, 38), (12, 42), (8, 44), (3, 43), (0, 39), (-5, 36),
    ],
    # Great Britain & Ireland
    [(-5, 50), (1, 51), (1, 53), (-2, 58), (-5, 58), (-5, 54)],
    [(-10, 52), (-6, 52), (-6, 55), (-9, 55)],
    # Iceland
    [(-24, 64), (-14, 64), (-14, 66), (-23, 66)],
    # Africa
    [
        (-6, 36), (3, 37), (11, 37), (11, 33), (20, 32), (32, 31), (34, 27),
        (38, 21), (43, 12), (51, 11), (48, 5), (41, -2), (40, -11), (35, -18),
        (33, -26), (28, -33), (20, -35), (18, -34), (15, -26), (12, -16),
        (13, -6), (9, 0), (9, 4), (3, 6), (-4, 5), (-8, 5), (-14, 10),
        (-17, 15), (-16, 21), (-13, 28), (-9, 32),
    ],
    # Madagascar
    [(44, -25), (47, -25), (50, -15), (49, -12), (45, -17)],
    # Sri Lanka
    [(80, 6), (82, 7), (81, 10), (79, 8)],
    # Japan (Honshu/Hokkaido combined)
    [(130, 31), (136, 34), (141, 36), (141, 41), (145, 44), (141, 45), (139, 40), (135, 36), (131, 34)],
    # Taiwan & Philippines
    [(120, 22), (122, 23), (122, 25), (120, 24)],
    [(120, 14), (123, 18), (126, 10), (125, 6), (122, 7), (120, 11)],
    # Indonesia (Sumatra, Java, Borneo, Sulawesi)
    [(95, 5), (99, 2), (105, -6), (103, -6), (97, 1)],
    [(106, -6), (114, -8), (114, -9), (106, -7)],
    [(109, 1), (117, 6), (119, 1), (116, -4), (111, -3)],
    [(119, -5), (122, -4), (125, 1), (120, 1)],
    # Papua New Guinea
    [(131, -2), (141, -3), (150, -10), (145, -9), (138, -7), (133, -4)],
    # Australia
    [
        (114, -22), (122, -18), (130, -12), (136, -12), (136, -16), (141, -17),
        (142, -11), (146, -18), (153, -27), (151, -34), (147, -38), (140, -38),
        (135, -34), (129, -32), (122, -34), (115, -34), (113, -26),
    ],
    # Tasmania
    [(145, -41), (148, -41), (147, -43), (145, -43)],
    # New Zealand (North & South Islands)
    [(173, -35), (178, -38), (175, -41), (173, -39)],
    [(171, -41), (174, -42), (168, -46), (166, -45)],
]


@dataclass(frozen=True)
class MapPin:
    pin_id: int
    lon: float
    lat: float
    dx: float  # pixel offset from true geographic anchor (in 1x map coords)
    dy: float
    color: tuple[int, int, int]
    short_label: str


MAP_PINS: list[MapPin] = [
    MapPin(1, 56.5, 26.2, 8.0, 18.0, ACCENT_RED, "Hormuz / Oman (Dec 4–5)"),
    MapPin(2, 31.5, 49.5, 1.0, -3.0, ACCENT_RED, "Ukraine (13 Oblasts)"),
    MapPin(3, -15.5, 13.4, -10.0, 2.0, ACCENT_NAVY, "The Gambia (Election)"),
    MapPin(4, 119.5, 26.7, 4.0, -2.0, ACCENT_RED, "Fujian, China (Dec 4–5)"),
    MapPin(5, -113.0, -23.0, 0.0, 0.0, ACCENT_AMBER, "E. Pacific & BTC"),
    MapPin(6, -48.0, 44.7, 0.0, 0.0, ACCENT_AMBER, "ISS Orbit (250 mi)"),
    MapPin(7, 44.2, 16.5, -6.0, 12.0, ACCENT_RED, "Saudi / Yemen"),
    MapPin(8, 51.5, 25.3, -4.0, -19.0, ACCENT_NAVY, "Doha / UK & France"),
    MapPin(9, 35.2, 31.8, -12.0, -1.0, ACCENT_RED, "Jerusalem & Gaza"),
    MapPin(10, 2.3, 49.5, -2.0, -3.0, ACCENT_NAVY, "London / Paris / NATO"),
    MapPin(11, 62.1, 29.1, 16.0, -7.0, ACCENT_RED, "Balochistan (Dec 4–5)"),
    MapPin(12, 8.9, 9.2, 0.0, 2.0, ACCENT_RED, "Plateau, Nigeria (Dec 3–5)"),
    MapPin(13, 39.7, -4.0, 4.0, 4.0, ACCENT_TEAL, "Mombasa, Kenya"),
    MapPin(14, -97.8, 31.1, 0.0, 0.0, ACCENT_NAVY, "Fort Hood, Texas"),
    MapPin(15, -47.9, -15.8, 0.0, 0.0, ACCENT_NAVY, "Brasília, Brazil"),
    MapPin(16, 159.0, -38.5, 0.0, 0.0, ACCENT_TEAL, "Oceania & Global Sport"),
]


def _geo_to_px(lon: float, lat: float, width: float, height: float) -> tuple[float, float]:
    lon_min, lon_max = -170.0, 188.0
    lat_min, lat_max = -56.0, 76.0
    x = (lon - lon_min) / (lon_max - lon_min) * width
    y = (lat_max - lat) / (lat_max - lat_min) * height
    return x, y


def _iss_lat(lon: float) -> float:
    return 51.6 * math.sin(math.radians(lon + 108.0))


def render_world_map(target_w: int, target_h: int) -> Image.Image:
    """3x supersampled vector world map with 16 non-overlapping pins + ISS orbit."""
    w, h = target_w * SS, target_h * SS

    # Subtle oceanic vertical gradient
    canvas = _vertical_gradient(
        w,
        h,
        [
            (0.0, MAP_OCEAN_TOP),
            (0.55, MAP_OCEAN_BOT),
            (1.0, MAP_OCEAN_TOP),
        ],
    ).convert("RGBA")
    draw = ImageDraw.Draw(canvas, "RGBA")

    # Graticule lines every 30 deg
    for lon in range(-150, 181, 30):
        gx, _ = _geo_to_px(lon, 0.0, w, h)
        draw.line((gx, 0, gx, h), fill=MAP_GRID + (170,), width=SS)
    for lat in (-30, 0, 30, 60):
        _, gy = _geo_to_px(0.0, lat, w, h)
        if lat == 0:
            # Dashed Equator
            for sx in range(0, w, 10 * SS):
                draw.line((sx, gy, min(w, sx + 5 * SS), gy), fill=MAP_EQUATOR + (190,), width=SS)
        else:
            draw.line((0, gy, w, gy), fill=MAP_GRID + (170,), width=SS)

    # Vector continent & island polygons
    for poly in WORLD_POLYGONS:
        pts = [_geo_to_px(lon, lat, w, h) for lon, lat in poly]
        draw.polygon(pts, fill=MAP_LAND + (255,), outline=MAP_LAND_EDGE + (255,))
        draw.line(pts + [pts[0]], fill=MAP_LAND_EDGE + (255,), width=max(2, SS))

    # Subtle continent / ocean watermark labels (kept clear of pins)
    lbl_font = load_font(FONT_SANS_BOLD, 7 * SS)
    watermarks = [
        (-105, 52, "N. AMERICA"),
        (-59, -30, "S. AMERICA"),
        (19, 21, "AFRICA"),
        (95, 56, "ASIA"),
        (134, -25, "AUSTRALIA"),
        (-140, 4, "PACIFIC"),
        (-28, -26, "ATLANTIC"),
        (78, -22, "INDIAN OCEAN"),
    ]
    for wlon, wlat, text in watermarks:
        wx, wy = _geo_to_px(wlon, wlat, w, h)
        tw = draw.textlength(text, font=lbl_font)
        draw.text((wx - tw / 2.0, wy - 4 * SS), text, font=lbl_font, fill=(108, 106, 98, 145))

    # ISS orbital ground track (dashed 51.6 deg inclination sine wave)
    orbit_pts: list[tuple[float, float]] = []
    step_deg = 2.0
    lon_cursor = -170.0
    while lon_cursor <= 188.0:
        orbit_pts.append(_geo_to_px(lon_cursor, _iss_lat(lon_cursor), w, h))
        lon_cursor += step_deg
    for i in range(0, len(orbit_pts) - 1, 2):
        draw.line((orbit_pts[i], orbit_pts[i + 1]), fill=MAP_ORBIT + (225,), width=2 * SS)

    # Small vector ISS icon right next to Pin 6 on the orbit track
    iss_x, iss_y = _geo_to_px(-36.0, _iss_lat(-36.0), w, h)
    draw.line((iss_x - 8 * SS, iss_y, iss_x + 8 * SS, iss_y), fill=(36, 40, 48, 255), width=2 * SS)
    for sx in (-6, -4, 4, 6):
        draw.rectangle(
            (iss_x + sx * SS - SS, iss_y - 5 * SS, iss_x + sx * SS + SS, iss_y + 5 * SS),
            fill=(198, 70, 34, 240),
            outline=(24, 24, 28, 255),
            width=1,
        )
    # Place ISS ORBIT callout cleanly below the orbit curve over open Atlantic
    iss_lbl_font = load_font(FONT_SANS_BOLD, 7 * SS)
    iss_lbl = "ISS ORBIT (250 MI)"
    ilx, ily = _geo_to_px(-44.0, 27.0, w, h)
    ilw = draw.textlength(iss_lbl, font=iss_lbl_font)
    draw.rounded_rectangle(
        (ilx - 3 * SS, ily - 2 * SS, ilx + ilw + 3 * SS, ily + 9 * SS),
        radius=2 * SS,
        fill=(226, 236, 243, 215),
    )
    draw.text((ilx, ily - 1 * SS), iss_lbl, font=iss_lbl_font, fill=MAP_ORBIT + (255,))

    # Compute 1x coordinates & run strict non-overlap + in-bounds assertions
    assert len(MAP_PINS) == 16, f"Expected 16 map pins, found {len(MAP_PINS)}"
    assert {p.pin_id for p in MAP_PINS} == set(range(1, 17)), "Pin IDs must be 1..16"

    placed: list[tuple[MapPin, float, float, float, float, float]] = []
    for pin in MAP_PINS:
        ax, ay = _geo_to_px(pin.lon, pin.lat, target_w, target_h)
        bx, by = ax + pin.dx, ay + pin.dy
        rad = 9.5 if pin.pin_id == 1 else 7.8
        assert rad + 2 <= bx <= target_w - rad - 2, (
            f"Map Pin {pin.pin_id} X out of bounds: bx={bx:.1f} (W={target_w})"
        )
        assert rad + 2 <= by <= target_h - rad - 2, (
            f"Map Pin {pin.pin_id} Y out of bounds: by={by:.1f} (H={target_h})"
        )
        placed.append((pin, ax, ay, bx, by, rad))

    for i in range(len(placed)):
        p1, _, _, x1, y1, r1 = placed[i]
        for j in range(i + 1, len(placed)):
            p2, _, _, x2, y2, r2 = placed[j]
            dist = math.hypot(x1 - x2, y1 - y2)
            min_dist = r1 + r2 + 2.0
            assert dist >= min_dist, (
                f"Map pins {p1.pin_id} and {p2.pin_id} overlap/crowd: "
                f"dist={dist:.1f}px < required {min_dist:.1f}px"
            )

    # First pass: anchor dots and leader lines
    for pin, ax, ay, bx, by, _ in placed:
        offset_len = math.hypot(bx - ax, by - ay)
        if offset_len > 2.0:
            draw.line((ax * SS, ay * SS, bx * SS, by * SS), fill=(26, 26, 24, 235), width=max(2, int(1.3 * SS)))
            dot_r = 2.6 * SS
            draw.ellipse(
                (ax * SS - dot_r, ay * SS - dot_r, ax * SS + dot_r, ay * SS + dot_r),
                fill=pin.color + (255,),
                outline=BADGE_WHITE + (255,),
                width=SS,
            )

    # Second pass: draw pins (draw Pin 1 last with double halo so lead pin stands out)
    ordered = sorted(placed, key=lambda item: (1 if item[0].pin_id == 1 else 0, item[0].pin_id))
    for pin, _, _, bx, by, rad in ordered:
        if pin.pin_id == 1:
            halo_r = (rad + 2.2) * SS
            draw.ellipse(
                (bx * SS - halo_r, by * SS - halo_r, bx * SS + halo_r, by * SS + halo_r),
                outline=ACCENT_RED + (210,),
                width=max(2, int(1.2 * SS)),
            )
        draw_pin_badge(
            draw,
            cx=bx * SS,
            cy=by * SS,
            radius=rad * SS,
            number=pin.pin_id,
            fill=pin.color,
            outline=BADGE_WHITE,
            outline_w=int(1.6 * SS),
            font_size=int((11 if pin.pin_id == 1 else 9) * SS),
        )

    # Map border
    draw.rectangle((0, 0, w - 1, h - 1), outline=RULE_DARK + (255,), width=2 * SS)
    return canvas.convert("RGB").resize((target_w, target_h), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------------------
# Front Page Section Renderers
# ---------------------------------------------------------------------------
def draw_masthead(draw: ImageDraw.ImageDraw) -> None:
    """Band 1 (y = 12..94): Classic authoritative broadsheet masthead."""
    x0, x1 = MARGIN_X, WIDTH - MARGIN_X
    # Top double rules
    draw.rectangle((x0, 12, x1, 15), fill=INK_BLACK)
    draw.line((x0, 18, x1, 18), fill=INK_BLACK, width=1)

    # Top dateline strip
    f_meta = load_font(FONT_SANS_BOLD, 10)
    draw_single_line_checked(
        draw, x0, 21, 300, "SATURDAY, 5 DECEMBER 2026", f_meta, INK_DARK, "masthead_date_left"
    )
    draw_single_line_checked(
        draw, x0, 21, CONTENT_W, "SPECIAL GLOBAL DISPATCH · EDITION NO. 339", f_meta, ACCENT_RED, "masthead_center", align="center"
    )
    draw_single_line_checked(
        draw, x1 - 260, 21, 260, "24-HOUR ARCHIVAL RECORD · UTC", f_meta, INK_DARK, "masthead_date_right", align="right"
    )

    # Main masthead title (huge bold serif for crisp 300px thumbnail legibility)
    f_title = load_font(FONT_SERIF_BLACK, 47)
    title_text = "THE WORLD IN ONE DAY"
    tw = measure_text(draw, title_text, f_title)
    assert tw <= CONTENT_W, f"[masthead_title] Title too wide: {tw:.1f} > {CONTENT_W}"
    draw.text((x0 + (CONTENT_W - tw) / 2.0, 26), title_text, font=f_title, fill=INK_BLACK)

    # Subtitle dark ribbon bar (exact required subtitle text, vertically centered)
    bar_y0, bar_y1 = 78, 96
    draw.rectangle((x0, bar_y0, x1, bar_y1), fill=INK_BLACK)
    f_sub = load_font(FONT_SANS_BOLD, 11)
    sub_text = "5 DEC 2026  ·  16 VERIFIED STORIES  ·  ALL 6 CONTINENTS & ORBIT"
    draw_centered_in_bar(
        draw, x0, bar_y0, x1, bar_y1, sub_text, f_sub, BADGE_WHITE, "masthead_subtitle", align="center"
    )


def draw_lead_story(img: Image.Image, draw: ImageDraw.ImageDraw) -> None:
    """Band 2 (y = 102..258): Pin 1 Hero Lead Story + 3x Supersampled Art."""
    x0 = MARGIN_X
    text_x1 = 600
    text_w = text_x1 - x0  # 580 px

    # Kicker row with Pin 1 badge + UNVERIFIED pill
    draw_pin_badge(draw, x0 + 9, 109, 8.5, 1, ACCENT_RED, outline=PAPER_BG, outline_w=1, font_size=10)
    f_kicker = load_font(FONT_SANS_BLACK, 10)
    kicker_txt = "LEAD STORY · STRAIT OF HORMUZ / OMAN · DEC 4–5"
    kw = draw_single_line_checked(draw, x0 + 23, 103, 360, kicker_txt, f_kicker, ACCENT_RED, "lead_kicker")

    # Explicit UNVERIFIED status badge
    pill_txt = "CRASH CAUSE UNVERIFIED"
    f_pill = load_font(FONT_SANS_BOLD, 9)
    pw = measure_text(draw, pill_txt, f_pill)
    px0 = x0 + 23 + kw + 10
    assert px0 + pw + 12 <= text_x1, "[lead_kicker] UNVERIFIED pill overflows text column"
    draw.rounded_rectangle((px0, 101, px0 + pw + 12, 116), radius=3, fill=ACCENT_AMBER)
    draw_centered_in_bar(draw, px0, 101, px0 + pw + 12, 116, pill_txt, f_pill, BADGE_WHITE, "lead_pill", pad_x=4)

    # Bold 2-line Serif Black Lead Headline (25px for crisp 300px readability)
    f_head = load_font(FONT_SERIF_BLACK, 25)
    h_end = draw_wrapped_block(
        draw,
        (x0, 118, text_x1, 174),
        "U.S. F-16 CRASHES NEAR OMAN; UNMANNED BOAT RESCUES PILOT",
        f_head,
        INK_BLACK,
        line_height=27,
        section_name="lead_headline",
    )

    # Deck line
    f_deck = load_font(FONT_SANS_SEMI, 11)
    deck_end = draw_wrapped_block(
        draw,
        (x0, h_end + 1, text_x1, 191),
        "Pilot ejects over Strait of Hormuz, picked up in under an hour by Saronic Corsair USV and airlifted by U.S. helicopter.",
        f_deck,
        INK_DARK,
        line_height=13,
        section_name="lead_deck",
    )

    # 2 compact newspaper body columns below deck
    col_y0 = deck_end + 3
    col_y1 = 246
    col_gap = 14
    col_w = (text_w - col_gap) // 2  # 283 px each
    f_body = load_font(FONT_SANS_REG, 10)
    f_body_b = load_font(FONT_SANS_BOLD, 10)

    draw_inline_rich_paragraph(
        draw,
        x0,
        col_y0,
        x0 + col_w,
        col_y1,
        [
            ("RESCUE: ", f_body_b, INK_BLACK),
            (
                "A U.S. F-16 went down in the Strait of Hormuz off Oman on Dec 4–5. "
                "The ejected pilot was recovered within an hour by the U.S. unmanned "
                "surface vessel Saronic Corsair; CENTCOM confirmed the pilot is in good condition.",
                f_body,
                INK_DARK,
            ),
        ],
        line_height=12,
        section_name="lead_body_col1",
    )

    col2_x0 = x0 + col_w + col_gap
    draw.line((col2_x0 - col_gap // 2, col_y0 + 1, col2_x0 - col_gap // 2, col_y1 - 2), fill=RULE_LIGHT, width=1)
    draw_inline_rich_paragraph(
        draw,
        col2_x0,
        col_y0,
        text_x1,
        col_y1,
        [
            ("CAUSE (UNVERIFIED): ", f_body_b, ACCENT_AMBER),
            (
                "Crash cause remains under investigation. U.S. officials suspect an "
                "Iranian air-defense missile; Iran first claimed a Khordad-15 shootdown "
                "before reversing to blame U.S. friendly fire (both UNVERIFIED).",
                f_body,
                INK_DARK,
            ),
        ],
        line_height=12,
        section_name="lead_body_col2",
    )

    # Source line
    f_src = load_font(FONT_SANS_ITALIC, 9)
    draw_single_line_checked(
        draw,
        x0,
        246,
        text_w,
        "Sources: CENTCOM · AP · Reuters · Air & Space Forces · The Guardian",
        f_src,
        INK_MUTED,
        "lead_sources",
    )

    # Right 3x supersampled hero illustration
    art_x0, art_y0 = 612, 101
    art_w, art_h = WIDTH - MARGIN_X - art_x0, 155  # 392 x 155
    hero_art = render_lead_hormuz_art(art_w, art_h)
    img.paste(hero_art, (art_x0, art_y0))

    # Section divider rule
    draw.line((MARGIN_X, 261, WIDTH - MARGIN_X, 261), fill=RULE_DARK, width=2)


def draw_feature_cards(img: Image.Image, draw: ImageDraw.ImageDraw) -> None:
    """Band 3 (y = 266..440): 3 Illustrated Feature Cards (Pins 2, 3, 4)."""
    gutter = 12
    card_w = (CONTENT_W - 2 * gutter) // 3  # 320 px
    top_y = 266
    art_h = 64
    bot_y = 440

    cards = [
        (
            2,
            ACCENT_RED,
            "UKRAINE · DEC 5",
            "Russia Hits 13 Oblasts; Kaniv Hydro Dam Damaged",
            "Massive missile & drone barrage kills civilians (2 in Balabyne) and damages Kaniv hydro dam, disrupting traffic. Ukraine downs all 25 Kh-101 cruise missiles, but Patriot shortages leave ballistic threat open; midday Zaporizhzhia Artists' Sq. drone wounds 5 (2 kids).",
            "Kyiv Post · Ukrainska Pravda · Al Jazeera",
            render_card_ukraine_art,
        ),
        (
            3,
            ACCENT_NAVY,
            "THE GAMBIA · DEC 5",
            "Gambia Votes With Glass Marbles in 7-Way Race",
            "1.14M+ registered voters drop glass marbles into metal drums across 1,773 polls. President Adama Barrow seeks a 3rd term vs. Ousainou Darboe, Talib Ahmed Bensouda & 4 others; AU, ECOWAS & Commonwealth observers monitor ahead of Dec 6 results.",
            "IEC Gambia · AA · African Union · Commonwealth",
            render_card_gambia_art,
        ),
        (
            4,
            ACCENT_RED,
            "FUJIAN, CHINA · DEC 4–5",
            "26 Killed in Ningde Jikeng Highway Tunnel Blaze",
            "Semi-truck fire inside Jikeng Tunnel on Shenhai Expy (~23:50 Dec 4, out Dec 5) traps passenger bus in toxic smoke: 26 dead (22 at scene, 4 in hospital), ~10 injured. Five detained as State Council Work Safety Committee Office oversees probe.",
            "Al Jazeera · Straits Times · SCMP · China Daily",
            render_card_fujian_art,
        ),
    ]

    f_kicker = load_font(FONT_SANS_BLACK, 9)
    f_head = load_font(FONT_SERIF_BLACK, 15)
    f_body = load_font(FONT_SANS_REG, 10)
    f_src = load_font(FONT_SANS_ITALIC, 8)

    for idx, (pin_id, accent, kicker, headline, body, sources, art_fn) in enumerate(cards):
        cx0 = MARGIN_X + idx * (card_w + gutter)
        cx1 = cx0 + card_w

        if idx > 0:
            vx = cx0 - gutter // 2
            draw.line((vx, top_y, vx, bot_y), fill=RULE_LIGHT, width=1)

        # 3x supersampled card illustration
        art = art_fn(card_w, art_h)
        img.paste(art, (cx0, top_y))

        # Pin badge on top-left corner of illustration
        draw_pin_badge(
            draw,
            cx0 + 11,
            top_y + 11,
            8.5,
            pin_id,
            accent,
            outline=BADGE_WHITE,
            outline_w=1,
            font_size=10,
        )

        # Kicker
        ky = top_y + art_h + 3
        draw_single_line_checked(draw, cx0, ky, card_w, kicker, f_kicker, accent, f"card_{pin_id}_kicker")

        # Balanced 2-line bold headline (15px Serif Black for crisp 300px readability)
        head_lines = wrap_text(draw, headline, f_head, card_w, f"card_{pin_id}_headline")
        assert len(head_lines) == 2, (
            f"[card_{pin_id}_headline] Expected balanced 2-line headline, got {len(head_lines)}: {head_lines}"
        )
        hy_end = draw_wrapped_block(
            draw,
            (cx0, ky + 11, cx1, ky + 48),
            headline,
            f_head,
            INK_BLACK,
            line_height=17,
            section_name=f"card_{pin_id}_headline",
        )

        # Body text (aligned across all 3 cards at fixed baseline, clear gap above sources)
        body_end = draw_wrapped_block(
            draw,
            (cx0, hy_end + 1, cx1, bot_y - 13),
            body,
            f_body,
            INK_DARK,
            line_height=11,
            section_name=f"card_{pin_id}_body",
        )
        assert body_end <= bot_y - 12, (
            f"[card_{pin_id}_body] Too close to source line: body_end={body_end} > {bot_y - 12}"
        )

        # Source line
        draw_single_line_checked(
            draw, cx0, bot_y - 10, card_w, f"Sources: {sources}", f_src, INK_MUTED, f"card_{pin_id}_src"
        )

    # Divider below cards
    draw.line((MARGIN_X, 444, WIDTH - MARGIN_X, 444), fill=RULE_DARK, width=2)


def draw_map_band(img: Image.Image, draw: ImageDraw.ImageDraw) -> None:
    """Band 4 (y = 448..668): Vector World Map (left) + 16-Pin Key & Legend (right)."""
    hdr_y = 448
    map_y0 = 466
    map_h = 200
    map_y1 = map_y0 + map_h  # 666

    # Section header strip across full width
    f_sec = load_font(FONT_SANS_BLACK, 11)
    f_sub = load_font(FONT_SANS_SEMI, 9)
    draw_single_line_checked(
        draw, MARGIN_X, hdr_y, 520, "GLOBAL DISPATCH MAP · 16 NON-OVERLAPPING PINS & ISS ORBIT", f_sec, INK_BLACK, "map_header_left"
    )
    draw_single_line_checked(
        draw,
        WIDTH - MARGIN_X - 420,
        hdr_y + 1,
        420,
        "EVERY CONTINENT REPRESENTED · ORBITAL TRACK 51.6° INCLINATION",
        f_sub,
        INK_MUTED,
        "map_header_right",
        align="right",
    )

    # Left: 3x supersampled vector world map (624 x 200 px)
    map_x0 = MARGIN_X
    map_w = 624
    world_map = render_world_map(map_w, map_h)
    img.paste(world_map, (map_x0, map_y0))

    # Right: 16-Pin Directory & Category Legend Panel (348 x 200 px)
    panel_x0 = map_x0 + map_w + 12  # 656
    panel_x1 = WIDTH - MARGIN_X     # 1004
    panel_w = panel_x1 - panel_x0   # 348

    draw.rectangle((panel_x0, map_y0, panel_x1, map_y1), fill=PAPER_ALT, outline=RULE_DARK, width=1)
    # Panel top title bar (vertically centered)
    draw.rectangle((panel_x0, map_y0, panel_x1, map_y0 + 18), fill=INK_BLACK)
    f_phead = load_font(FONT_SANS_BOLD, 10)
    draw_centered_in_bar(
        draw, panel_x0, map_y0, panel_x1, map_y0 + 18, "PIN INDEX (1–16) · LOCATIONS", f_phead, BADGE_WHITE, "pin_index_hdr", align="left", pad_x=8
    )

    # 2 columns x 8 rows of pins
    f_item = load_font(FONT_SANS_SEMI, 9)
    col_w = (panel_w - 18) // 2  # 165 px each
    row_h = 18
    list_y0 = map_y0 + 23
    for i, pin in enumerate(MAP_PINS):
        col = 0 if i < 8 else 1
        row = i if i < 8 else i - 8
        ix = panel_x0 + 6 + col * (col_w + 6)
        iy = list_y0 + row * row_h
        draw_pin_badge(draw, ix + 6, iy + 6, 6.2, pin.pin_id, pin.color, outline=PAPER_ALT, outline_w=1, font_size=8)
        draw_single_line_checked(
            draw, ix + 15, iy + 1, col_w - 16, pin.short_label, f_item, INK_DARK, f"pin_index_{pin.pin_id}"
        )

    # Compact category legend at bottom of panel
    leg_y = list_y0 + 8 * row_h + 4
    assert leg_y + 26 <= map_y1, f"[map_legend] Legend vertical overflow: {leg_y + 26} > {map_y1}"
    draw.line((panel_x0 + 6, leg_y - 2, panel_x1 - 6, leg_y - 2), fill=RULE_LIGHT, width=1)

    f_leg = load_font(FONT_SANS_BOLD, 8)
    legend_items = [
        (ACCENT_RED, "Crisis / Conflict"),
        (ACCENT_NAVY, "Diplomacy / Law"),
        (ACCENT_AMBER, "Markets / Orbit"),
        (ACCENT_TEAL, "Energy / Sport"),
    ]
    for idx, (col, label) in enumerate(legend_items):
        lx = panel_x0 + 8 + (idx % 2) * 166
        ly = leg_y + 2 + (idx // 2) * 12
        draw.ellipse((lx, ly + 2, lx + 7, ly + 9), fill=col)
        draw_single_line_checked(draw, lx + 10, ly, 150, label, f_leg, INK_DARK, f"map_legend_{idx}")

    # Divider below map band
    draw.line((MARGIN_X, 671, WIDTH - MARGIN_X, 671), fill=RULE_DARK, width=2)


def draw_world_in_brief(draw: ImageDraw.ImageDraw) -> None:
    """Band 5 (y = 676..976): The World in Brief — 12 stories (Pins 5–16) grouped by region."""
    # Section header bar (vertically centered)
    draw.rectangle((MARGIN_X, 676, WIDTH - MARGIN_X, 695), fill=INK_BLACK)
    f_bar = load_font(FONT_SANS_BLACK, 11)
    f_bar_r = load_font(FONT_SANS_SEMI, 9)
    draw_centered_in_bar(
        draw, MARGIN_X, 676, MARGIN_X + 420, 695, "THE WORLD IN BRIEF · 12 REGIONAL DISPATCHES (PINS 5–16)", f_bar, BADGE_WHITE, "brief_hdr_l", align="left", pad_x=8
    )
    draw_centered_in_bar(
        draw, WIDTH - MARGIN_X - 300, 676, WIDTH - MARGIN_X, 695, "GROUPED BY REGION · SATURDAY, 5 DEC 2026", f_bar_r, (218, 210, 196), "brief_hdr_r", align="right", pad_x=8
    )

    gutter = 12
    col_w = (CONTENT_W - 2 * gutter) // 3  # 320 px
    col_top = 700
    col_bot = 974

    # 3 balanced columns of 4 briefs each, grouped by region
    columns: list[list[tuple[str, list[tuple[int, tuple[int, int, int], str, str, str]]]]] = [
        # Column 1: MIDDLE EAST + EUROPE
        [
            (
                "MIDDLE EAST",
                [
                    (
                        7,
                        ACCENT_RED,
                        "SAUDI / YEMEN:",
                        "Houthi ballistic missile damages offshore pier at Saudi Arabia's Farasan port (no casualties). Saudi air defenses intercept missiles & drones targeting Riyadh; coalition launches retaliatory airstrikes on Sanaa.",
                        "Arab News · AA · MEE · Saudi Gazette",
                    ),
                    (
                        8,
                        ACCENT_NAVY,
                        "DOHA / UK & FRANCE:",
                        "24th Doha Forum opens on \"Redefining Global Trust.\" MI6 chief Blaise Metreweli cites 1.6M+ Russian casualties (600k+ dead), warns of AI-amplified cognitive warfare, and denies alleged Burnham–Macron leak as Russian disinformation.",
                        "Doha Forum · UK Gov · Straits Times · SCMP",
                    ),
                    (
                        9,
                        ACCENT_RED,
                        "JERUSALEM & GAZA:",
                        "Israeli opposition leader Gadi Eisenkot bids to form Israel's 38th govt before Dec 6 mandate deadline. Winter storm floods 20,000+ displaced tents in Gaza, where local authorities cite conflict toll above 74,000.",
                        "Times of Israel · The Guardian · AA",
                    ),
                ],
            ),
            (
                "EUROPE",
                [
                    (
                        10,
                        ACCENT_NAVY,
                        "LONDON, PARIS & BRUSSELS:",
                        "UK & France urge Russia to drop nuclear threats and join talks alongside EU, NATO & U.S. envoys (Steve Witkoff, Jared Kushner); ~40 nations tighten maritime enforcement on Russia's oil \"shadow fleet\" in Paris.",
                        "Kyiv Post · The Guardian · Brussels Times",
                    ),
                ],
            ),
        ],
        # Column 2: SOUTH ASIA & AFRICA + OCEANIA & SPORT
        [
            (
                "SOUTH ASIA & AFRICA",
                [
                    (
                        11,
                        ACCENT_RED,
                        "BALOCHISTAN, PAKISTAN (DEC 4–5):",
                        "BLF militants raid residential camp at Barrick-backed Reko Diq copper-gold mine: at least 5 killed, 14 wounded. Pakistani forces secure 950+ staff; ~24–30 hostages (at least 2 Australians) remain held.",
                        "Al Jazeera · The Guardian · CNN",
                    ),
                    (
                        12,
                        ACCENT_RED,
                        "PLATEAU STATE, NIGERIA (DEC 3–5):",
                        "Coordinated armed attacks across Barkin Ladi & Bokkos villages kill 50+ civilians, torch churches and 1,000+ homes, and displace thousands.",
                        "The Hindu · Vanguard · AA",
                    ),
                    (
                        13,
                        ACCENT_TEAL,
                        "MOMBASA, KENYA:",
                        "First commercial crude convoy completes 1,100 km haul from Turkana's South Lokichar oilfield to Mombasa KPRL storage, marking Kenya's debut as a commercial oil producer.",
                        "The Star · Garowe Online",
                    ),
                ],
            ),
            (
                "OCEANIA & GLOBAL SPORT",
                [
                    (
                        16,
                        ACCENT_TEAL,
                        "NZ, MELBOURNE, F1 & NCAA:",
                        "Recounts confirm NZ Labour holds Wairarapa (+71) & Hamilton East. Chile's Joaquin Niemann shoots 66 to lead Australian Open by 4; Lando Norris tops Abu Dhabi F1 FP3; NCAA titles: Georgia–Texas (SEC), Miami–Wake Forest (ACC).",
                        "Xinhua · 1News · Malay Mail · Formula 1",
                    ),
                ],
            ),
        ],
        # Column 3: AMERICAS + GLOBAL MARKETS & ORBIT
        [
            (
                "AMERICAS",
                [
                    (
                        14,
                        ACCENT_NAVY,
                        "FORT HOOD, TEXAS:",
                        "U.S. military set to execute ex-Army Maj. Nidal Hasan by firing squad at 1 p.m. CST after SCOTUS denied final stay Dec 4 — 1st U.S. military execution since 1961 (1st by firing squad since 1945).",
                        "SCOTUSblog · Texas Tribune · ACLU",
                    ),
                    (
                        15,
                        ACCENT_NAVY,
                        "BRASÍLIA, BRAZIL:",
                        "Five Supreme Federal Court justices vote in Dec 4–15 virtual session to uphold Congress sentencing law that could trim ex-Pres. Jair Bolsonaro's 27-year term (6 votes needed for majority).",
                        "Washington Post · Antigua News",
                    ),
                ],
            ),
            (
                "GLOBAL MARKETS & ORBIT",
                [
                    (
                        5,
                        ACCENT_AMBER,
                        "GLOBAL CRYPTO & EAST PACIFIC:",
                        "Bitcoin breaks below $42,000 (low ~$41,500) as total crypto cap drops to ~$1.65T (<$2T) amid NSA/CISA post-quantum warnings & ETF outflows. M6.1 quake hits Southern East Pacific Rise (05:49 UTC, 10 km depth, no tsunami).",
                        "Share Talk · KuCoin · The Defiant · USGS",
                    ),
                    (
                        6,
                        ACCENT_AMBER,
                        "LOW-EARTH ORBIT / ISS:",
                        "NASA astronaut Anil Menon finishes the 26.2-mile St. Jude Memphis Marathon on the ISS treadmill, 250 miles above Earth — becoming the 3rd person in history to run a marathon in space.",
                        "The Guardian · Marathon Handbook",
                    ),
                ],
            ),
        ],
    ]

    f_reg = load_font(FONT_SANS_BLACK, 9)
    f_lead = load_font(FONT_SANS_BOLD, 10)
    f_body = load_font(FONT_SANS_REG, 10)
    f_src = load_font(FONT_SANS_ITALIC, 8)

    seen_pins: set[int] = set()
    for c_idx, groups in enumerate(columns):
        cx0 = MARGIN_X + c_idx * (col_w + gutter)
        cx1 = cx0 + col_w
        if c_idx > 0:
            vx = cx0 - gutter // 2
            draw.line((vx, col_top, vx, col_bot), fill=RULE_LIGHT, width=1)

        y = col_top
        for g_idx, (region_title, items) in enumerate(groups):
            if g_idx > 0:
                y += 3
            # Region subheader pill/underline
            draw.rectangle((cx0, y, cx1, y + 13), fill=PAPER_ALT)
            draw.line((cx0, y + 13, cx1, y + 13), fill=RULE_DARK, width=1)
            draw_centered_in_bar(
                draw, cx0, y, cx1, y + 13, region_title, f_reg, INK_BLACK, f"brief_region_{region_title}", align="left", pad_x=5
            )
            y += 16

            for pin_id, accent, prefix, body, src in items:
                seen_pins.add(pin_id)
                draw_pin_badge(
                    draw,
                    cx0 + 6.5,
                    y + 5.5,
                    6.3,
                    pin_id,
                    accent,
                    outline=PAPER_BG,
                    outline_w=1,
                    font_size=8,
                )
                y = draw_inline_rich_paragraph(
                    draw,
                    cx0,
                    y,
                    cx1,
                    col_bot - 10,
                    [
                        (prefix, f_lead, INK_BLACK),
                        (body, f_body, INK_DARK),
                    ],
                    line_height=11,
                    section_name=f"brief_pin_{pin_id}",
                    first_line_indent=16,
                )
                draw_single_line_checked(
                    draw, cx0 + 16, y, col_w - 16, f"Src: {src}", f_src, INK_MUTED, f"brief_src_{pin_id}"
                )
                y += 12

        assert y <= col_bot + 2, f"[brief_col_{c_idx}] Column overflow: y={y} > {col_bot}"

    assert seen_pins == set(range(5, 17)), f"Briefs must cover pins 5..16, got {sorted(seen_pins)}"


def draw_footer(draw: ImageDraw.ImageDraw) -> None:
    """Band 6 (y = 979..1016): Date verification note and consolidated sources."""
    x0, x1 = MARGIN_X, WIDTH - MARGIN_X
    draw.rectangle((x0, 978, x1, 980), fill=INK_BLACK)
    draw.line((x0, 982, x1, 982), fill=RULE_DARK, width=1)

    f_note = load_font(FONT_SANS_BOLD, 8)
    f_src = load_font(FONT_SANS_REG, 8)
    note = (
        "DATE CHECK: All 16 stories occurred or culminated on Saturday, 5 December 2026 "
        "(multi-day spans Dec 3–5 & Dec 4–5 explicitly dated). Disputed F-16 crash claims are labeled UNVERIFIED."
    )
    draw_single_line_checked(draw, x0, 985, CONTENT_W, note, f_note, INK_DARK, "footer_date_check")

    sources = (
        "SOURCES: CENTCOM · AP · Reuters · Air & Space Forces · The Guardian · Kyiv Post · "
        "Ukrainska Pravda · Al Jazeera · IEC Gambia · AA · AU · Commonwealth · Straits Times · "
        "SCMP · China Daily · USGS · Share Talk · KuCoin · The Defiant · Arab News · MEE · "
        "Doha Forum · UK Gov · Times of Israel · Brussels Times · CNN · The Hindu · Vanguard · "
        "The Star · SCOTUSblog · Texas Tribune · WaPo · Xinhua · 1News · Formula 1"
    )
    draw_wrapped_block(
        draw,
        (x0, 996, x1, 1018),
        sources,
        f_src,
        INK_MUTED,
        line_height=10,
        section_name="footer_sources",
    )


def build_front_page(output_path: Path) -> None:
    img = Image.new("RGB", (WIDTH, HEIGHT), PAPER_BG)
    draw = ImageDraw.Draw(img)

    # Subtle outer broadsheet hairline border frame
    draw.rectangle((8, 6, WIDTH - 9, HEIGHT - 7), outline=RULE_LIGHT, width=1)

    draw_masthead(draw)
    draw_lead_story(img, draw)
    draw_feature_cards(img, draw)
    draw_map_band(img, draw)
    draw_world_in_brief(draw)
    draw_footer(draw)

    # Save deterministically (no ancillary timestamp chunks, fixed zlib compression)
    img.save(output_path, format="PNG", optimize=True, compress_level=9)

    # Final binary sanity assertions
    data = output_path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "Output is not a valid PNG"
    _, _, w, h = struct.unpack(">I4sII", data[8:24])
    assert (w, h) == (WIDTH, HEIGHT), f"Expected {WIDTH}x{HEIGHT}, got {w}x{h}"
    assert len(data) <= 1024 * 1024, f"PNG exceeds 1 MiB: {len(data)} bytes"
    print(f"Rendered {output_path} ({w}x{h}, {len(data):,} bytes) — all assertions passed.")


def main() -> None:
    out = Path(__file__).resolve().parent / "entry.png"
    build_front_page(out)


if __name__ == "__main__":
    main()
