#!/usr/bin/env python3
"""Builds the images the `create` cases draw (tools/gen/data/images/). Run it with the witness venv's Python (Pillow):

    $KIT_CACHE/venv/bin/python tools/gen/images_make.py

JPEGs are written by Pillow from pixel arrays defined here; PNGs are written by the small encoder below so that every
chunk, filter byte and interlace pass is known. The pixel arrays are the truth the cases compare with (the module is also
imported by the case generator for them). The files are CC0.
"""

from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent / "data" / "images"
W, H = 5, 4


def rgb(x, y):
    return ((x * 50) % 256, (y * 60 + 10) % 256, (x * 20 + y * 30 + 5) % 256)


def gray(x, y):
    return (x * 40 + y * 10 + 3) % 256


def alpha(x, y):
    return (255 - x * 40 - y * 20) % 256


def chunk(kind: bytes, data: bytes) -> bytes:
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def png(width, height, ctype, depth, rows_fn, *, plte=None, trns=None, interlace=False, split_idat=False) -> bytes:
    """`rows_fn(x0, y0, dx, dy, w, h)` returns the packed unfiltered scanlines of one pass, each a bytes object."""
    ihdr = struct.pack(">IIBBBBB", width, height, depth, ctype, 0, 0, 1 if interlace else 0)
    raw = b""
    passes = [(0, 0, 1, 1)]
    if interlace:
        passes = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
    for x0, y0, dx, dy in passes:
        pw = (width - x0 + dx - 1) // dx if width > x0 else 0
        ph = (height - y0 + dy - 1) // dy if height > y0 else 0
        if pw == 0 or ph == 0:
            continue
        for line in rows_fn(x0, y0, dx, dy, pw, ph):
            raw += b"\x00" + line          # filter type None: the predictor bytes are then trivially right
    z = zlib.compress(raw, 9)
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
    if plte:
        out += chunk(b"PLTE", plte)
    if trns:
        out += chunk(b"tRNS", trns)
    if split_idat:
        h = len(z) // 2
        out += chunk(b"IDAT", z[:h]) + chunk(b"IDAT", z[h:])
    else:
        out += chunk(b"IDAT", z)
    return out + chunk(b"IEND", b"")


def rows(fn, bytes_per_pixel):
    def make(x0, y0, dx, dy, pw, ph):
        return [b"".join(fn(x0 + i * dx, y0 + j * dy) for i in range(pw)) for j in range(ph)]
    return make


def rgb8(x, y):
    return bytes(rgb(x, y))


def pack_bits(fn, depth):
    def make(x0, y0, dx, dy, pw, ph):
        out = []
        for j in range(ph):
            bits = "".join(format(fn(x0 + i * dx, y0 + j * dy), f"0{depth}b") for i in range(pw))
            bits += "0" * (-len(bits) % 8)
            out.append(int(bits, 2).to_bytes(len(bits) // 8, "big"))
        return out
    return make


def pal(x, y):
    return (x + y) % 4


PALETTE = bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 200, 200, 10])


def images() -> dict[str, bytes]:
    d = {}
    d["rgb8.png"] = png(W, H, 2, 8, rows(rgb8, 3))
    d["rgb8-split-idat.png"] = png(W, H, 2, 8, rows(rgb8, 3), split_idat=True)
    d["gray8.png"] = png(W, H, 0, 8, rows(lambda x, y: bytes([gray(x, y)]), 1))
    d["gray4.png"] = png(W, H, 0, 4, pack_bits(lambda x, y: gray(x, y) >> 4, 4))
    d["gray1.png"] = png(W, H, 0, 1, pack_bits(lambda x, y: (x + y) & 1, 1))
    d["rgb16.png"] = png(W, H, 2, 16, rows(lambda x, y: b"".join(struct.pack(">H", v * 257) for v in rgb(x, y)), 6))
    d["palette2.png"] = png(W, H, 3, 2, pack_bits(pal, 2), plte=PALETTE)
    d["palette8.png"] = png(W, H, 3, 8, rows(lambda x, y: bytes([pal(x, y)]), 1), plte=PALETTE)
    d["rgba8.png"] = png(W, H, 6, 8, rows(lambda x, y: bytes(rgb(x, y)) + bytes([alpha(x, y)]), 4))
    d["gray-alpha8.png"] = png(W, H, 4, 8, rows(lambda x, y: bytes([gray(x, y), alpha(x, y)]), 2))
    d["rgb8-interlaced.png"] = png(W, H, 2, 8, rows(rgb8, 3), interlace=True)
    d["rgb8-trns.png"] = png(W, H, 2, 8, rows(rgb8, 3), trns=struct.pack(">HHH", *rgb(1, 1)))
    d["gray8-trns.png"] = png(W, H, 0, 8, rows(lambda x, y: bytes([gray(x, y)]), 1), trns=struct.pack(">H", gray(2, 2)))
    d["palette8-trns-run.png"] = png(W, H, 3, 8, rows(lambda x, y: bytes([pal(x, y)]), 1), plte=PALETTE, trns=bytes([0, 0]))
    d["palette8-trns-partial.png"] = png(W, H, 3, 8, rows(lambda x, y: bytes([pal(x, y)]), 1), plte=PALETTE, trns=bytes([128, 255, 30]))
    bad = bytearray(d["rgb8.png"])
    bad[29] ^= 0xFF                       # the IHDR CRC
    d["bad-ihdr-crc.png"] = bytes(bad)
    t = bytearray(d["rgb8-trns.png"])
    t[t.index(b"tRNS") + 4 + 6] ^= 0xFF   # the CRC of the tRNS chunk: an ancillary chunk, so the image is still readable
    d["bad-trns-crc.png"] = bytes(t)
    return d


def jpegs() -> dict[str, bytes]:
    import io
    from PIL import Image
    out = {}
    for name, mode, fn in (("rgb.jpg", "RGB", lambda x, y: rgb(x * 3, y * 3)), ("gray.jpg", "L", lambda x, y: gray(x * 3, y * 3)),
                           ("cmyk.jpg", "CMYK", lambda x, y: (rgb(x, y) + (30,)))):
        im = Image.new(mode, (16, 8))
        im.putdata([fn(x, y) for y in range(8) for x in range(16)])
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=90)
        out[name] = buf.getvalue()
        if mode == "RGB":
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=90, progressive=True)
            out["rgb-progressive.jpg"] = buf.getvalue()
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in {**images(), **jpegs()}.items():
        (OUT / name).write_bytes(data)
        print(name, len(data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
