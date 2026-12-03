#!/usr/bin/env python3
"""Builds the layout suite's test fonts. (The Noto subsets in suites/layout/fonts/noto are copied files, see SOURCE.md.)

    $KIT_CACHE/venv/bin/python tools/record/layout_fonts.py [--write | --check]

The Kit fonts are tiny TrueType fonts whose every metric is a round number, so a line of text has a width and a
height the case can state by arithmetic: 1000 units per em, ascent 800, descent 200, no line gap, and one advance
per face (listed below). Glyphs are plain rectangles; what is judged is where the library puts them. They are
written with fontTools (a black-box tool here: it only writes the tables) with fixed dates, so the output is
byte-identical on every run. The fonts are CC0.

  kit-mono-regular   advance 600   Latin, punctuation, A0, bullet and dashes
  kit-mono-bold      advance 700   weight 700
  kit-mono-italic    advance 500   italic
  kit-mono-bolditalic advance 800  weight 700, italic
  kit-serif          advance 500   'fi' ligature (700 wide), 'AV' kerning (-200), sups/subs forms of '2' (300 wide)
  kit-sym            advance 400   Greek, Cyrillic and Hebrew letters (Hebrew is strongly right to left)
  kit-collection.ttc  faces 0 and 1: kit-mono-regular and kit-mono-bold in one collection
  kit-color          COLR version 0: 'A' is two layers; CPAL palette 0 (red, green), palette 1 for dark backgrounds (blue, yellow)
  kit-weights-300/500/900   advance 400/550/900   one family, three weights, for face selection
  kit-hb-mark        advance 600   Latin; U+0301 combining acute (advance 0) attached to the base by GPOS mark positioning
"""

from __future__ import annotations

import argparse
import sys
from io import BytesIO
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
OUT = KIT / "suites" / "layout" / "fonts"

UPM, ASC, DESC = 1000, 800, -200
FIXED_TIME = 3786825600  # 2020-01-01T00:00:00Z in seconds since 1904-01-01


def latin() -> list[int]:
    cps = list(range(0x20, 0x7F)) + [0xA0, 0xE9, 0xFC, 0x2010, 0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2026]
    return cps


def gname(cp: int) -> str:
    return f"u{cp:04X}"


def build(family: str, style: str, weight: int, italic: bool, advance_of, codepoints, features: str = "",
          extra_glyphs: dict | None = None) -> bytes:
    from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    names = [".notdef"] + [gname(c) for c in codepoints] + list(extra_glyphs or {})
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({c: gname(c) for c in codepoints})
    glyphs, metrics = {}, {}

    def rect(adv: int, top: int = 700):
        pen = TTGlyphPen(None)
        if adv > 0:
            pen.moveTo((40, 0)); pen.lineTo((40, top)); pen.lineTo((adv - 60, top)); pen.lineTo((adv - 60, 0)); pen.closePath()
        return pen.glyph()

    glyphs[".notdef"] = rect(advance_of(None) or 500)
    metrics[".notdef"] = (advance_of(None) or 500, 40)
    for c in codepoints:
        adv = advance_of(c)
        blank = c in (0x20, 0xA0)
        glyphs[gname(c)] = TTGlyphPen(None).glyph() if blank else rect(adv)
        metrics[gname(c)] = (adv, 0 if blank else 40)
    for n, adv in (extra_glyphs or {}).items():
        glyphs[n] = rect(adv)
        metrics[n] = (adv, 40)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ASC, descent=DESC, lineGap=0)
    full = f"{family} {style}".strip()
    fb.setupNameTable({"familyName": family, "styleName": style, "uniqueFontIdentifier": f"{full} 1.0",
                       "fullName": full, "psName": full.replace(" ", "-"), "version": "Version 1.000",
                       "copyright": "Recursive AI, LLC. CC0-1.0.", "licenseDescription": "CC0 1.0 Universal"})
    fb.setupOS2(sTypoAscender=ASC, sTypoDescender=DESC, sTypoLineGap=0, usWinAscent=ASC, usWinDescent=-DESC,
                usWeightClass=weight, fsType=0, sxHeight=500, sCapHeight=700, yStrikeoutPosition=300, yStrikeoutSize=50,
                ySuperscriptYOffset=400, ySubscriptYOffset=150, ySuperscriptYSize=650, ySubscriptYSize=650, fsSelection=(0x01 if italic else 0) | (0x20 if weight >= 700 else 0) | (0x40 if not italic and weight < 700 else 0),
                achVendID="KIT ")
    fb.setupPost(underlinePosition=-100, underlineThickness=50, italicAngle=-12.0 if italic else 0.0)
    fb.setupHead(unitsPerEm=UPM, created=FIXED_TIME, modified=FIXED_TIME, macStyle=(1 if weight >= 700 else 0) | (2 if italic else 0))
    if features:
        addOpenTypeFeaturesFromString(fb.font, features)
    fb.font["head"].created = fb.font["head"].modified = FIXED_TIME
    buf = BytesIO()
    fb.font.save(buf, reorderTables=True)
    return buf.getvalue()


def fonts() -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    for name, style, weight, italic, adv in (("kit-mono-regular", "Regular", 400, False, 600), ("kit-mono-bold", "Bold", 700, False, 700),
                                             ("kit-mono-italic", "Italic", 400, True, 500), ("kit-mono-bolditalic", "Bold Italic", 700, True, 800)):
        out[name + ".ttf"] = build("Kit Mono", style, weight, italic, lambda c, a=adv: a if c != 0x20 and c != 0xA0 else a, latin())
    serif_feat = """
languagesystem DFLT dflt;
languagesystem latn dflt;
feature liga { sub u0066 u0069 by f_i; } liga;
feature sups { sub u0032 by two.sups; } sups;
feature subs { sub u0032 by two.subs; } subs;
feature kern { pos u0041 u0056 -200; } kern;
feature salt { sub u0061 from [a.alt1 a.alt2]; } salt;
feature dlig { sub u0074 u0074 by t_t; } dlig;
"""
    out["kit-serif.ttf"] = build("Kit Serif", "Regular", 400, False, lambda c: 500, latin(), serif_feat,
                                 {"f_i": 700, "two.sups": 300, "two.subs": 300, "a.alt1": 400, "a.alt2": 300, "t_t": 800})
    sym = [0x20, 0xA0] + list(range(0x3B1, 0x3CA)) + list(range(0x430, 0x450)) + list(range(0x5D0, 0x5EB)) + [0x2010]
    out["kit-sym.ttf"] = build("Kit Sym", "Regular", 400, False, lambda c: 400, sym)
    for w, adv in ((300, 400), (500, 550), (900, 900)):
        out[f"kit-weights-{w}.ttf"] = build("Kit Weights", {300: "Light", 500: "Medium", 900: "Black"}[w], w, False, lambda c, a=adv: a, latin())
    mark_feat = """
languagesystem DFLT dflt;
languagesystem latn dflt;
markClass u0301 <anchor 0 800> @TOP;
feature mark { pos base [u0065 u0061 u006F] <anchor 300 700> mark @TOP; } mark;
"""
    out["kit-hb-mark.ttf"] = build("Kit Mark", "Regular", 400, False, lambda c: 0 if c == 0x301 else 600, latin() + [0x301], mark_feat)
    locl_feat = """
languagesystem DFLT dflt;
languagesystem latn dflt;
languagesystem latn DEU;
feature locl {
    script latn;
    language DEU;
    sub u0073 by s.de;
} locl;
"""
    out["kit-locl.ttf"] = build("Kit Locl", "Regular", 400, False, lambda c: 500, latin(), locl_feat, {"s.de": 300})
    out["kit-collection.ttc"] = collection([out["kit-mono-regular.ttf"], out["kit-mono-bold.ttf"]])
    out["kit-color.ttf"] = color_font()
    out["red-8x8.png"] = png(8, 8, (255, 0, 0))
    out["blue-16x8.png"] = png(16, 8, (0, 0, 255))
    return out


def png(width: int, height: int, rgb: tuple) -> bytes:
    """A solid-colour 8-bit RGB PNG (stdlib only), for the cases that place a picture."""
    import struct
    import zlib

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def collection(faces: list[bytes]) -> bytes:
    from fontTools.ttLib import TTFont
    from fontTools.ttLib.ttCollection import TTCollection
    ttc = TTCollection()
    ttc.fonts = [TTFont(BytesIO(f), recalcTimestamp=False) for f in faces]
    buf = BytesIO()
    ttc.save(buf)
    return buf.getvalue()


def color_font() -> bytes:
    """'A' (U+0041) draws as two layers, a square and a bar, in palette entries 0 and 1; 'B' is a plain glyph."""
    from fontTools.colorLib.builder import buildCOLR, buildCPAL
    from fontTools.ttLib import TTFont
    base = build("Kit Color", "Regular", 400, False, lambda c: 600, [0x20, 0x41, 0x42], "", {"A.l1": 600, "A.l2": 600})
    font = TTFont(BytesIO(base), recalcTimestamp=False)
    font["COLR"] = buildCOLR({"u0041": [("A.l1", 0), ("A.l2", 1)]}, version=0)
    # Palette 0 for any background, palette 1 tagged for dark backgrounds (CPAL version 1, paletteTypes 0x0002).
    font["CPAL"] = buildCPAL([[(1.0, 0.0, 0.0, 1.0), (0.0, 1.0, 0.0, 1.0)], [(0.0, 0.0, 1.0, 1.0), (1.0, 1.0, 0.0, 1.0)]], paletteTypes=[0, 2])
    font["head"].created = font["head"].modified = FIXED_TIME
    buf = BytesIO()
    font.save(buf, reorderTables=True)
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    want = fonts()
    if a.write:
        for old in [*OUT.glob("*.ttf"), *OUT.glob("*.ttc"), *OUT.glob("*.png")]:
            old.unlink()
        for n, data in want.items():
            p = OUT / n
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        print(f"wrote {len(want)} files")
        return 0
    differ = 0
    for n, data in want.items():
        p = OUT / n
        if not p.is_file() or p.read_bytes() != data:
            differ += 1
            print(f"differs: {p.relative_to(KIT)}")
    have = {p.name for p in [*OUT.glob("*.ttf"), *OUT.glob("*.ttc"), *OUT.glob("*.png")]} if OUT.is_dir() else set()
    for n in sorted(have - set(want)):
        differ += 1
        print(f"stray: suites/layout/fonts/{n}")
    print(f"{len(want)} font files, {differ} differ")
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
