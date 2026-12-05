#!/usr/bin/env python3
"""Build-time tool: render a glyph atlas from system TrueType fonts.

This script runs ONCE on the author's machine (it needs PIL + font files).
It is NOT run by the entry. The entry (main.py) only reads data/atlas.bin,
which this script writes, using the Python standard library alone.

Output format (whole file is zlib-compressed):
  u32  number of fonts
  per font:
    u8   name length, name bytes (ascii)
    u32  em size in pixels
    u32  number of glyphs
    per glyph:
      u32  codepoint
      f32  advance (pixels at em size)
      i16  offset x (bitmap left edge, relative to pen x)
      i16  offset y (bitmap top edge, relative to the baseline)
      u16  bitmap width
      u16  bitmap height
      w*h bytes, 8-bit grayscale coverage
"""

import base64
import struct
import sys
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

EM = 96
CHARS = list(range(32, 127))  # printable ASCII

FONTS = [
    ("serif_bold", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"),
    ("sans", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ("sans_bold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
]


def build_font(name, path):
    font = ImageFont.truetype(path, EM)
    ascent, _descent = font.getmetrics()
    glyphs = []
    for cp in CHARS:
        ch = chr(cp)
        advance = font.getlength(ch)
        canvas = Image.new("L", (400, 400), 0)
        draw = ImageDraw.Draw(canvas)
        draw.text((100, 100), ch, font=font, fill=255, anchor="la")
        bbox = canvas.getbbox()
        if bbox is None:
            glyphs.append((cp, advance, 0, 0, 0, 0, b""))
            continue
        x0, y0, x1, y1 = bbox
        w, h = x1 - x0, y1 - y0
        ox = x0 - 100
        oy = (y0 - 100) - ascent  # top edge relative to baseline
        bits = canvas.crop(bbox).tobytes()
        glyphs.append((cp, advance, ox, oy, w, h, bits))
    return name, EM, glyphs


def main():
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/atlas.bin")
    payload = bytearray()
    payload += struct.pack("<I", len(FONTS))
    for name, path in FONTS:
        fname, em, glyphs = build_font(name, path)
        nb = fname.encode("ascii")
        payload += struct.pack("<B", len(nb)) + nb
        payload += struct.pack("<II", em, len(glyphs))
        for cp, adv, ox, oy, w, h, bits in glyphs:
            payload += struct.pack("<IfhhHH", cp, adv, ox, oy, w, h)
            payload += bits
        print(f"{fname}: {len(glyphs)} glyphs")
    data = zlib.compress(bytes(payload), 9)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    print(f"wrote {out_path}: {len(data)} bytes (raw {len(payload)})")
    # ASCII85 text twin, so the entry stays 100% UTF-8 text (the GitHub
    # push route cannot carry binary blobs). main.py reads this file.
    text_path = out_path.with_suffix(".b85")
    text_path.write_text(base64.b85encode(data).decode("ascii"))
    print(f"wrote {text_path}: {len(base64.b85encode(data))} bytes")


if __name__ == "__main__":
    main()
