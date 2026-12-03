"""A minimal TrueType font (square glyphs) whose `cmap` maps stated characters to glyph ids, for cases that need
a Unicode value to come from an embedded font program (OpenType specification: head, hhea, maxp, hmtx, cmap, loca,
glyf, post, name)."""

from __future__ import annotations

import struct


def _table(tag: bytes, data: bytes):
    return tag, data + b"\0" * (-len(data) % 4)


def build_ttf(chars: list[str], advance: int = 1000) -> bytes:
    """Glyph 0 is .notdef; glyph k (k >= 1) is chars[k-1]. Every glyph is a square; every advance is `advance`."""
    n = len(chars) + 1
    # one contour of four on-curve points: (50,0) (450,0) (450,700) (50,700)
    flags = bytes([1, 1, 1, 1])
    xs = struct.pack(">hhhh", 50, 400, 0, -400)
    ys = struct.pack(">hhhh", 0, 0, 700, 0)
    glyph = struct.pack(">hhhhh", 1, 50, 0, 450, 700) + struct.pack(">H", 3) + struct.pack(">H", 0) + flags + xs + ys
    glyph += b"\0" * (-len(glyph) % 4)
    glyf = glyph * n
    loca = b"".join(struct.pack(">I", i * len(glyph)) for i in range(n + 1))
    head = struct.pack(">IIIIHH", 0x00010000, 0x00010000, 0, 0x5F0F3CF5, 0x000B, 1000) + struct.pack(">qq", 0, 0) + struct.pack(">hhhh", 0, 0, 1000, 800) + struct.pack(">HHhhh", 0, 8, 2, 1, 0)
    hhea = struct.pack(">IhhhHhhhhhhhhhhhH", 0x00010000, 800, -200, 0, advance, 0, 0, 1000, 1, 0, 0, 0, 0, 0, 0, 0, n)
    maxp = struct.pack(">IHHHHHHHHHHHHHH", 0x00010000, n, 4, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0)
    hmtx = b"".join(struct.pack(">Hh", advance, 50) for _ in range(n))
    # cmap format 4, platform 3 encoding 1, one segment per character (BMP only)
    codes = sorted((ord(c), k + 1) for k, c in enumerate(chars))
    segs = len(codes) + 1
    end = b"".join(struct.pack(">H", c) for c, _ in codes) + struct.pack(">H", 0xFFFF)
    start = b"".join(struct.pack(">H", c) for c, _ in codes) + struct.pack(">H", 0xFFFF)
    delta = b"".join(struct.pack(">H", (g - c) & 0xFFFF) for c, g in codes) + struct.pack(">H", 1)
    rng = b"\0\0" * segs
    sr = 2 * (1 << (segs.bit_length() - 1))
    body = struct.pack(">HHHHHHH", 4, 16 + 8 * segs, 0, segs * 2, sr, (segs.bit_length() - 1), segs * 2 - sr)
    sub = body + end + b"\0\0" + start + delta + rng
    sub = struct.pack(">HHH", 4, len(sub), 0) + sub[6:]
    cmap = struct.pack(">HH", 0, 1) + struct.pack(">HHI", 3, 1, 12) + sub
    post = struct.pack(">IIhhIIIII", 0x00030000, 0, -100, 50, 0, 0, 0, 0, 0)
    name = struct.pack(">HHH", 0, 1, 18) + struct.pack(">HHHHHH", 3, 1, 0x409, 6, 8, 0) + "KitTT".encode("utf-16-be")[:8].ljust(8, b"\0")
    tables = [_table(b"cmap", cmap), _table(b"glyf", glyf), _table(b"head", head), _table(b"hhea", hhea), _table(b"hmtx", hmtx),
              _table(b"loca", loca), _table(b"maxp", maxp), _table(b"name", name), _table(b"post", post)]
    num = len(tables)
    sr = 16 * (1 << (num.bit_length() - 1))
    out = bytearray(struct.pack(">IHHHH", 0x00010000, num, sr, num.bit_length() - 1, num * 16 - sr))
    off = 12 + 16 * num
    dirent, blob = b"", b""
    for tag, data in tables:
        dirent += tag + struct.pack(">III", 0, off + len(blob), len(data))
        blob += data
    return bytes(out) + dirent + blob
