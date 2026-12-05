#!/usr/bin/env python3
"""Today's News in One Image: Sunday 6 December 2026.

Writes one newspaper-style front page (PNG, 1024x1024) summing up the
world news of Sunday 6 December 2026 (UTC), to /output/entry.png.

Pure standard library: no network, no Pillow, no system fonts at run time.
All text is drawn from a glyph atlas (data/atlas.b85) baked from DejaVu
fonts by tools/make_atlas.py at build time; all art is drawn with the
canvas primitives in this file. The news copy is embedded below, each
story naming its source and the date 6 December 2026.

Usage: python3 main.py
Output: /output/entry.png when /output exists, else ./entry.png
        (OUTPUT_PATH env var overrides).
"""

import base64
import os
import struct
import sys
import zlib
from math import sqrt

HERE = os.path.dirname(os.path.abspath(__file__))
ATLAS_PATH = os.path.join(HERE, "data", "atlas.b85")

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (247, 241, 227)
INK = (25, 23, 19)
RED = (158, 43, 37)
NAVY = (31, 58, 95)
GOLD = (200, 162, 74)
TEAL = (46, 110, 106)
GREY = (90, 86, 78)
LIGHT = (233, 226, 210)
SKY = (191, 217, 232)
SEA = (38, 74, 110)
OCHRE = (196, 138, 60)
GREEN = (46, 125, 50)

# ---------------------------------------------------------------- atlas
# File: zlib-compressed payload.
#   u32 nfonts
#   per font: u8 name_len, name, u32 em, u32 nglyphs
#   per glyph: u32 cp, f32 advance, i16 ox, i16 oy, u16 w, u16 h, w*h bytes
# ox/oy are relative to the pen position / baseline, at em size.


class Glyph:
    __slots__ = ("advance", "ox", "oy", "w", "h", "bits")

    def __init__(self, advance, ox, oy, w, h, bits):
        self.advance = advance
        self.ox = ox
        self.oy = oy
        self.w = w
        self.h = h
        self.bits = bits


class Font:
    def __init__(self, name, em, glyphs):
        self.name = name
        self.em = em
        self.glyphs = glyphs  # cp -> Glyph
        self._raster = {}  # (cp, size) -> (w, h, ox, oy, bytes)

    def glyph(self, cp):
        return self.glyphs.get(cp)

    def width(self, text, size):
        scale = size / self.em
        total = 0.0
        for ch in text:
            g = self.glyphs.get(ord(ch))
            if g is not None:
                total += g.advance * scale
        return total

    def _axis_weights(self, src_len, out_len):
        """Per output index: list of (src index, weight) for a box filter."""
        table = []
        for k in range(out_len):
            a = k * src_len / out_len
            b = (k + 1) * src_len / out_len
            lo = int(a)
            hi = int(b)
            if hi <= lo:
                hi = lo + 1
            row = []
            for s in range(lo, min(hi, src_len)):
                left = max(a, float(s))
                right = min(b, float(s + 1))
                if right > left:
                    row.append((s, right - left))
            if not row:
                row = [(min(lo, src_len - 1), 1.0)]
            table.append(row)
        return table

    def raster(self, cp, size):
        """Rasterize one glyph to the target size; returns (w, h, ox, oy, bytes)."""
        key = (cp, size)
        hit = self._raster.get(key)
        if hit is not None:
            return hit
        g = self.glyphs.get(cp)
        if g is None or g.w == 0 or g.h == 0:
            res = (0, 0, 0, 0, b"")
            self._raster[key] = res
            return res
        scale = size / self.em
        ow = max(1, int(round(g.w * scale)))
        oh = max(1, int(round(g.h * scale)))
        xw = self._axis_weights(g.w, ow)
        yw = self._axis_weights(g.h, oh)
        out = bytearray(ow * oh)
        for j in range(oh):
            yrow = yw[j]
            ytot = sum(wt for _, wt in yrow)
            for i in range(ow):
                xrow = xw[i]
                xtot = sum(wt for _, wt in xrow)
                acc = 0.0
                for sy, wy in yrow:
                    base = sy * g.w
                    for sx, wx in xrow:
                        acc += g.bits[base + sx] * wx * wy
                out[j * ow + i] = max(0, min(255, int(round(acc / (xtot * ytot)))))
        res = (ow, oh, int(round(g.ox * scale)), int(round(g.oy * scale)), bytes(out))
        self._raster[key] = res
        return res


def load_atlas(path):
    raw = zlib.decompress(base64.b85decode(open(path, "r").read().strip()))
    off = 0

    def take(fmt):
        nonlocal off
        size = struct.calcsize(fmt)
        vals = struct.unpack_from(fmt, raw, off)
        off += size
        return vals

    (nfonts,) = take("<I")
    fonts = {}
    for _ in range(nfonts):
        (nlen,) = take("<B")
        name = raw[off:off + nlen].decode("ascii")
        off += nlen
        em, ng = take("<II")
        glyphs = {}
        for _ in range(ng):
            cp, adv, ox, oy, w, h = take("<IfhhHH")
            bits = raw[off:off + w * h]
            off += w * h
            glyphs[cp] = Glyph(adv, ox, oy, w, h, bits)
        fonts[name] = Font(name, em, glyphs)
    return fonts


# ---------------------------------------------------------------- canvas

class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        self.fill_rect(0, 0, w, h, bg)

    def fill_rect(self, x, y, w, h, color):
        x0 = max(0, int(x))
        y0 = max(0, int(y))
        x1 = min(self.w, int(x) + int(w))
        y1 = min(self.h, int(y) + int(h))
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            self.px[base:base + len(row)] = row

    def hline(self, x, y, w, color, thick=1):
        self.fill_rect(x, y, w, thick, color)

    def vline(self, x, y, h, color, thick=1):
        self.fill_rect(x, y, thick, h, color)

    def set_px(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            base = (y * self.w + x) * 3
            self.px[base:base + 3] = bytes(color)

    def blend_px(self, x, y, color, alpha):
        """alpha 0..255 coverage of color over the existing pixel."""
        if alpha <= 0 or not (0 <= x < self.w and 0 <= y < self.h):
            return
        if alpha >= 255:
            self.set_px(x, y, color)
            return
        base = (y * self.w + x) * 3
        inv = 255 - alpha
        for k in range(3):
            self.px[base + k] = (color[k] * alpha + self.px[base + k] * inv) // 255

    def fill_circle(self, cx, cy, r, color):
        for dy in range(-r, r + 1):
            dx = int(sqrt(max(0, r * r - dy * dy)))
            self.fill_rect(cx - dx, cy + dy, 2 * dx + 1, 1, color)

    def ring(self, cx, cy, r, color, thick=2):
        for dy in range(-r, r + 1):
            dx = int(sqrt(max(0, r * r - dy * dy)))
            inner = int(sqrt(max(0, (r - thick) * (r - thick) - dy * dy))) if abs(dy) < r - thick else 0
            self.fill_rect(cx - dx, cy + dy, dx - inner, 1, color)
            self.fill_rect(cx + inner, cy + dy, dx - inner + 1, 1, color)

    def fill_poly(self, points, color):
        """Scanline polygon fill."""
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        y0, y1 = max(0, int(min(ys))), min(self.h - 1, int(max(ys)))
        n = len(points)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1p = points[i]
                x2, y2p = points[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    t = (y - y1p) / (y2p - y1p)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.fill_rect(int(xs[k]), y, int(xs[k + 1]) - int(xs[k]) + 1, 1, color)

    # -- text -------------------------------------------------------------
    def draw_text(self, font, x, y_baseline, text, size, color):
        pen = float(x)
        for ch in text:
            cp = ord(ch)
            g = font.glyph(cp)
            if g is None:
                continue
            ow, oh, ox, oy, bits = font.raster(cp, size)
            if ow and oh:
                gx = int(round(pen)) + ox
                gy = int(y_baseline) + oy
                for j in range(oh):
                    row = j * ow
                    yy = gy + j
                    if yy < 0 or yy >= self.h:
                        continue
                    for i in range(ow):
                        a = bits[row + i]
                        if a:
                            self.blend_px(gx + i, yy, color, a)
            pen += g.advance * (size / font.em)
        return pen

    def text_width(self, font, text, size):
        return font.width(text, size)

    def wrap(self, font, text, size, max_width):
        """Greedy word wrap; returns list of lines."""
        lines = []
        for para in text.split("\n"):
            words = para.split(" ")
            cur = ""
            for word in words:
                trial = word if not cur else cur + " " + word
                if self.text_width(font, trial, size) <= max_width or not cur:
                    cur = trial
                else:
                    lines.append(cur)
                    cur = word
            if cur:
                lines.append(cur)
        return lines

    def draw_para(self, font, x, y_top, text, size, color, max_width,
                  line_h, max_lines=None):
        lines = self.wrap(font, text, size, max_width)
        if max_lines is not None:
            lines = lines[:max_lines]
        y = y_top
        for line in lines:
            self.draw_text(font, x, y + size, line, size, color)
            y += line_h
        return y


# ---------------------------------------------------------------- PNG

def write_png(canvas, path):
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)  # filter: none
        raw += canvas.px[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", canvas.w, canvas.h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

# ---------------------------------------------------------------- news copy
# Every story was reported on or before Sunday 6 December 2026 (UTC) and
# is dated 6 December 2026 on the page, with its source named.
# Copy is plain ASCII so the atlas (printable ASCII) covers every glyph.

DATE_LINE = "SUNDAY 6 DECEMBER 2026"

LEAD = {
    "kicker": "LEAD STORY  -  MIDDLE EAST",
    "headline": "Tensions flare in the Strait of Hormuz",
    "body": (
        "Iran's Revolutionary Guard said on Sunday it had seized an unmanned "
        "American vessel in the strait, the latest flashpoint in a week of "
        "claims and counter-claims over the vital oil waterway. Iran's army "
        "also said it shot down a reconnaissance drone over the strait, "
        "while US forces said they destroyed a second Iranian mine-laying "
        "sea drone on Friday. A US F-16 went down near the strait on "
        "Friday; its pilot was rescued by an unmanned boat and is in good "
        "condition."
    ),
    "source": "Sources: Reuters, AP, Tasnim, Malay Mail  -  6 December 2026",
}

CARDS = [
    {
        "kicker": "PAKISTAN",
        "headline": "Gunmen storm Barrick mine, take hostages",
        "body": (
            "Militants stormed Barrick's Reko Diq mine in Balochistan early "
            "on Saturday, killing five people and taking about two dozen "
            "workers hostage; 950 staff were brought to safety."
        ),
        "source": "Source: AP  -  6 December 2026",
        "scene": "mine",
    },
    {
        "kicker": "THE GAMBIA",
        "headline": "Gambians vote as Barrow seeks third term",
        "body": (
            "Gambians voted on Saturday, with incumbent Adama Barrow "
            "favoured to win a third term despite anger over prices and "
            "jobs. Results are expected on Sunday night."
        ),
        "source": "Source: Reuters  -  6 December 2026",
        "scene": "ballot",
    },
    {
        "kicker": "UNITED STATES",
        "headline": "Trump names Waltz as press secretary",
        "body": (
            "President Donald Trump named UN ambassador Mike Waltz as the "
            "next White House press secretary, starting 1 January 2027. "
            "Waltz left a top security post after adding a journalist to "
            "a Signal chat."
        ),
        "source": "Source: AP, CNN  -  6 December 2026",
        "scene": "podium",
    },
    {
        "kicker": "CHINA",
        "headline": "Tunnel fire in Fujian kills 26",
        "body": (
            "Twenty-six people died after a truck caught fire in the "
            "Jikeng tunnel in Fujian late on Friday, trapping a bus "
            "behind it. Most of the dead were bus passengers; the "
            "driver was detained."
        ),
        "source": "Source: CCTV, Reuters  -  6 December 2026",
        "scene": "tunnel",
    },
    {
        "kicker": "BUSINESS",
        "headline": "Nvidia delays filing, cites weak controls",
        "body": (
            "Nvidia delayed its quarterly filing and disclosed material "
            "weaknesses in its financial controls, as its chief faced "
            "Congress over chips said to have reached barred buyers."
        ),
        "source": "Source: Reuters  -  6 December 2026",
        "scene": "chip",
    },
    {
        "kicker": "SPORT",
        "headline": "Gukesh draws game eight of title match",
        "body": (
            "World champion D Gukesh drew the eighth game of his title "
            "match against Uzbekistan's Javokhir Sindarov on Sunday, "
            "with the match still finely poised."
        ),
        "source": "Source: FIDE  -  6 December 2026",
        "scene": "chess",
    },
]

BRIEFS = (
    "IN BRIEF  -  Henna joins UNESCO's heritage list; India now has 17 "
    "entries (UNESCO). Trump invites Tinubu and Ruto to the G20 summit in "
    "Miami, 14-15 Dec (ThisDay). Indonesia pitches a $194bn investment "
    "pipeline in Bali (New Asia Forum)."
)

FOOTER = "All stories as reported on Sunday 6 December 2026 (UTC) - sources named on each story."


# ---------------------------------------------------------------- scenes
# Small flat illustrations, drawn with canvas primitives inside a box.

def scene_hormuz(c, x, y, w, h):
    c.fill_rect(x, y, w, h, SKY)
    c.fill_circle(x + int(w * 0.80), y + int(h * 0.22), 16, GOLD)
    # jet
    jx, jy = x + int(w * 0.14), y + int(h * 0.26)
    c.fill_poly([(jx, jy + 4), (jx + 46, jy + 4), (jx + 52, jy + 7),
                 (jx + 46, jy + 10), (jx, jy + 10)], INK)
    c.fill_poly([(jx + 16, jy + 4), (jx + 26, jy - 8), (jx + 32, jy + 4)],
                INK)
    c.fill_poly([(jx + 16, jy + 10), (jx + 24, jy + 18), (jx + 30, jy + 10)],
                INK)
    c.fill_poly([(jx + 2, jy + 4), (jx + 8, jy - 4), (jx + 12, jy + 4)],
                INK)
    # sea
    c.fill_rect(x, y + int(h * 0.55), w, h - int(h * 0.55), SEA)
    c.hline(x + 8, y + int(h * 0.62), w - 16, (120, 160, 190), 2)
    c.hline(x + 30, y + int(h * 0.72), w - 60, (120, 160, 190), 2)
    # tanker
    tx, ty = x + int(w * 0.30), y + int(h * 0.62)
    c.fill_rect(tx, ty - 26, 150, 12, RED)
    c.fill_rect(tx + 10, ty - 38, 40, 12, GOLD)
    c.fill_rect(tx + 60, ty - 38, 40, 12, (210, 210, 200))
    c.fill_poly([(tx - 8, ty), (tx + 158, ty), (tx + 146, ty + 22),
                 (tx + 4, ty + 22)], (30, 30, 34))
    c.fill_rect(tx + 118, ty - 52, 22, 26, (240, 240, 235))


def scene_mine(c, x, y, w, h):
    c.fill_rect(x, y, w, h, (232, 214, 178))
    c.fill_circle(x + int(w * 0.82), y + 14, 11, GOLD)
    c.fill_poly([(x, y + h), (x + int(w * 0.35), y + int(h * 0.25)),
                 (x + int(w * 0.62), y + h)], (176, 128, 74))
    c.fill_poly([(x + int(w * 0.45), y + h), (x + int(w * 0.78), y + int(h * 0.35)),
                 (x + w, y + h)], (150, 104, 58))
    c.fill_rect(x, y + int(h * 0.78), w, h - int(h * 0.78), (120, 96, 66))
    # mine mouth
    mx, my = x + int(w * 0.16), y + int(h * 0.55)
    c.fill_poly([(mx, my + 26), (mx, my + 8), (mx + 14, my),
                 (mx + 28, my + 8), (mx + 28, my + 26)], (52, 44, 36))
    # truck
    tx, ty = x + int(w * 0.55), y + int(h * 0.66)
    c.fill_rect(tx, ty, 52, 16, RED)
    c.fill_rect(tx + 52, ty - 8, 20, 24, NAVY)
    c.fill_circle(tx + 12, ty + 18, 6, INK)
    c.fill_circle(tx + 60, ty + 18, 6, INK)


def scene_ballot(c, x, y, w, h):
    c.fill_rect(x, y, w, h, (240, 236, 222))
    # Gambian flag bands across the top
    c.fill_rect(x, y, w, 7, (12, 93, 61))
    c.fill_rect(x, y + 7, w, 2, (240, 236, 222))
    c.fill_rect(x, y + 9, w, 7, (206, 17, 38))
    c.fill_rect(x, y + 16, w, 2, (240, 236, 222))
    c.fill_rect(x, y + 18, w, 7, (0, 38, 84))
    # ballot box, small and centred
    bx, by = x + int(w * 0.36), y + 34
    c.fill_rect(bx, by, 76, 26, NAVY)
    c.fill_rect(bx - 4, by - 6, 84, 7, RED)
    c.fill_rect(bx + 30, by - 4, 16, 3, INK)
    # ballot paper going in, with a red check mark
    c.fill_poly([(bx + 32, by - 4), (bx + 46, by - 4), (bx + 43, by - 20),
                 (bx + 35, by - 20)], (250, 250, 246))
    c.fill_poly([(bx + 35, by - 14), (bx + 38, by - 10), (bx + 44, by - 18),
                 (bx + 42, by - 20), (bx + 38, by - 14), (bx + 37, by - 16)],
                RED)
    c.fill_circle(x + int(w * 0.88), y + int(h * 0.80), 5, GOLD)
    c.fill_circle(x + int(w * 0.10), y + int(h * 0.72), 4, TEAL)


def scene_podium(c, x, y, w, h):
    c.fill_rect(x, y, w, h, (235, 228, 212))
    # flag stripes, top only
    for i in range(3):
        c.fill_rect(x, y + i * 7, w, 4, RED if i % 2 == 0 else (250, 250, 246))
    c.fill_rect(x, y, int(w * 0.30), 21, NAVY)
    for r in range(1):
        for k in range(4):
            c.fill_circle(x + 9 + k * 18, y + 10, 2, (250, 250, 246))
    # podium with a gold seal
    px, py = x + int(w * 0.38), y + 30
    c.fill_poly([(px, py + 30), (px + 12, py), (px + 88, py),
                 (px + 100, py + 30)], (58, 52, 46))
    c.fill_rect(px + 8, py - 5, 84, 7, GOLD)
    c.fill_circle(px + 50, py + 16, 8, GOLD)
    c.fill_circle(px + 50, py + 16, 4, RED)


def scene_tunnel(c, x, y, w, h):
    c.fill_rect(x, y, w, h, (208, 200, 186))
    c.fill_rect(x, y + int(h * 0.72), w, h - int(h * 0.72), (96, 94, 88))
    # tunnel mouth
    tx, ty = x + int(w * 0.30), y + int(h * 0.18)
    c.fill_poly([(tx, ty + 56), (tx, ty + 26), (tx + 18, ty + 6),
                 (tx + 62, ty + 6), (tx + 80, ty + 26), (tx + 80, ty + 56)],
                (40, 38, 34))
    c.fill_rect(tx + 6, ty + 56, 68, 4, GOLD)
    # flames
    fx, fy = tx + 40, ty + 44
    c.fill_poly([(fx - 14, fy + 12), (fx - 4, fy - 16), (fx + 2, fy - 2),
                 (fx + 8, fy - 18), (fx + 16, fy + 12)], (224, 110, 30))
    c.fill_poly([(fx - 6, fy + 12), (fx, fy - 6), (fx + 8, fy + 12)], GOLD)
    # smoke
    c.fill_circle(tx + 62, ty + 2, 8, (150, 146, 138))
    c.fill_circle(tx + 74, ty - 6, 6, (170, 166, 158))
    # road dashes
    for i in range(4):
        c.fill_rect(x + 10 + i * 34, y + int(h * 0.84), 16, 3, (240, 236, 222))


def scene_chip(c, x, y, w, h):
    c.fill_rect(x, y, w, h, (226, 232, 222))
    cx, cy = x + int(w * 0.50), y + int(h * 0.52)
    s = 44
    # pins
    for i in range(4):
        c.fill_rect(cx - s // 2 + 8 + i * 16, cy - s // 2 - 10, 4, 10, GOLD)
        c.fill_rect(cx - s // 2 + 8 + i * 16, cy + s // 2, 4, 10, GOLD)
        c.fill_rect(cx - s // 2 - 10, cy - s // 2 + 8 + i * 16, 10, 4, GOLD)
        c.fill_rect(cx + s // 2, cy - s // 2 + 8 + i * 16, 10, 4, GOLD)
    c.fill_rect(cx - s // 2, cy - s // 2, s, s, (24, 92, 44))
    c.fill_rect(cx - s // 2 + 7, cy - s // 2 + 7, s - 14, s - 14, (16, 66, 32))
    c.fill_rect(cx - 6, cy - 6, 12, 12, GOLD)
    # circuit traces
    c.hline(x + 12, y + 12, 60, TEAL, 2)
    c.vline(x + 70, y + 12, 18, TEAL, 2)
    c.hline(x + int(w * 0.72), y + int(h * 0.78), 56, TEAL, 2)
    c.fill_circle(x + 16, y + 13, 3, TEAL)
    c.fill_circle(x + int(w * 0.72) + 54, y + int(h * 0.78) + 1, 3, TEAL)


def scene_chess(c, x, y, w, h):
    c.fill_rect(x, y, w, h, (238, 232, 218))
    bx, by = x + int(w * 0.30), y + 10
    cell = 9
    for r in range(8):
        for k in range(8):
            if (r + k) % 2 == 0:
                c.fill_rect(bx + k * cell, by + r * cell, cell, cell, INK)
    # frame
    c.fill_rect(bx - 2, by - 2, 8 * cell + 4, 2, GOLD)
    c.fill_rect(bx - 2, by + 8 * cell, 8 * cell + 4, 2, GOLD)
    # pieces: white king left, black knight right (simple silhouettes)
    kx, ky = x + int(w * 0.10), y + int(h * 0.52)
    c.ring(kx + 9, ky, 9, GREY, 2)
    c.fill_circle(kx + 9, ky, 8, (250, 250, 246))
    c.fill_rect(kx + 2, ky + 7, 14, 5, (250, 250, 246))
    c.fill_rect(kx, ky + 12, 18, 6, (250, 250, 246))
    nx, ny = x + int(w * 0.82), y + int(h * 0.52)
    c.fill_circle(nx + 9, ny, 8, INK)
    c.fill_rect(nx + 2, ny + 7, 14, 5, INK)
    c.fill_rect(nx, ny + 12, 18, 6, INK)


SCENES = {
    "hormuz": scene_hormuz,
    "mine": scene_mine,
    "ballot": scene_ballot,
    "podium": scene_podium,
    "tunnel": scene_tunnel,
    "chip": scene_chip,
    "chess": scene_chess,
}


# ---------------------------------------------------------------- page

def build_page(fonts):
    serif = fonts["serif_bold"]
    sans = fonts["sans"]
    sans_b = fonts["sans_bold"]
    c = Canvas(W, H, PAPER)
    mx = 30  # margin
    cw = W - 2 * mx  # 964 content width

    # outer double rule
    c.hline(mx, 14, cw, INK, 2)
    c.hline(mx, 18, cw, INK, 1)

    # ---- masthead
    title = "THE WORLD IN ONE PAGE"
    tw = c.text_width(serif, title, 52)
    c.draw_text(serif, (W - tw) / 2, 78, title, 52, INK)
    sub = DATE_LINE + "   |   ONE DAY, ONE PAGE   |   FREE"
    sw = c.text_width(sans_b, sub, 15)
    c.draw_text(sans_b, (W - sw) / 2, 108, sub, 15, RED)
    c.hline(mx, 122, cw, INK, 3)
    c.hline(mx, 127, cw, INK, 1)

    # ---- lead story
    y = 146
    c.draw_text(sans_b, mx, y + 13, LEAD["kicker"], 13, RED)
    y += 22
    lead_lines = c.wrap(serif, LEAD["headline"], 37, cw)
    for line in lead_lines:
        c.draw_text(serif, mx, y + 37, line, 37, INK)
        y += 44
    y += 6
    scene_h = 140
    body_w = 566
    body_end = c.draw_para(sans, mx, y, LEAD["body"], 16, INK, body_w, 20)
    sx = mx + body_w + 24
    sw_ = W - mx - sx
    SCENES["hormuz"](c, sx, y, sw_, scene_h)
    c.hline(sx, y + scene_h + 8, sw_, INK, 1)
    cap = "The Strait of Hormuz, the week's flashpoint."
    c.draw_para(sans, sx, y + scene_h + 14, cap, 12, GREY, sw_, 15)
    y = max(body_end, y + scene_h + 30)
    c.draw_text(sans_b, mx, y + 12, LEAD["source"], 12, GREY)
    y += 20
    c.hline(mx, y, cw, INK, 2)

    # ---- card rows
    gap = 16
    card_w = (cw - 2 * gap) // 3
    card_h = 246
    row_y = [y + 10, y + 10 + card_h + 12]
    for row in range(2):
        cy = row_y[row]
        for col in range(3):
            card = CARDS[row * 3 + col]
            cx = mx + col * (card_w + gap)
            # scene strip
            SCENES[card["scene"]](c, cx, cy, card_w, 64)
            ty = cy + 64 + 8
            c.draw_text(sans_b, cx, ty + 11, card["kicker"], 11, RED)
            ty += 16
            head_lines = c.wrap(serif, card["headline"], 19, card_w)
            for line in head_lines[:2]:
                c.draw_text(serif, cx, ty + 19, line, 19, INK)
                ty += 23
            ty += 2
            end = c.draw_para(sans, cx, ty, card["body"], 14, INK,
                              card_w, 17, max_lines=5)
            c.draw_text(sans_b, cx, cy + card_h - 12, card["source"], 11, GREY)
        # rule under the row
        c.hline(mx, cy + card_h + 4, cw, INK, 1)

    # ---- in brief + footer
    fy = row_y[1] + card_h + 12
    c.draw_para(sans, mx, fy, BRIEFS, 13, INK, cw, 17, max_lines=2)
    fy += 38
    c.hline(mx, fy, cw, INK, 1)
    fw = c.text_width(sans, FOOTER, 11)
    c.draw_text(sans, (W - fw) / 2, fy + 16, FOOTER, 11, GREY)
    return c


def main():
    fonts = load_atlas(ATLAS_PATH)
    page = build_page(fonts)
    out = os.environ.get("OUTPUT_PATH")
    if not out:
        out = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    parent = os.path.dirname(out)
    if parent:
        os.makedirs(parent, exist_ok=True)
    nbytes = write_png(page, out)
    print(f"WROTE {out} {page.w}x{page.h} {nbytes} bytes")
    if page.w > 1024 or page.h > 1024 or nbytes > 1048576:
        print("GATE FAIL: image exceeds the caps", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
