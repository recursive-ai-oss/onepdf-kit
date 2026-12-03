#!/usr/bin/env python3
"""Builds the fonts the `create` and `fonts` cases embed (tools/gen/data/fonts/). Run it with a Python that has fontTools:

    $KIT_CACHE/venv/bin/python tools/gen/fonts_make.py

Every glyph is a rectangle or a triangle drawn here, so glyph ids, advances and names are known by construction. The
Latin face covers space, A-Z, a-z, 0-9, a few punctuation marks, `acute` and a composite `eacute` (e plus acute), so
a subset has to keep a composite's components. The files are CC0.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTCollection, TTFont, newTable
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

OUT = Path(__file__).resolve().parent / "data" / "fonts"


def glyph_table():
    names = [".notdef", "space"]
    uni = {"space": 0x20}
    for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789":
        names.append(c if c.isalpha() else {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine"}[c])
        uni[names[-1]] = ord(c)
    for n, u in (("period", 0x2E), ("comma", 0x2C), ("hyphen", 0x2D), ("acute", 0xB4), ("eacute", 0xE9), ("bullet", 0x2022)):
        names.append(n)
        uni[n] = u
    adv = {}
    for i, n in enumerate(names):
        adv[n] = 300 if n == "space" else 500 + (i % 7) * 50
    adv["acute"] = 300
    adv[".notdef"] = 500
    return names, uni, adv


def rect(i, grow=0):
    w = 40 + (i % 5) * 60 + grow
    h = 300 + (i % 9) * 50
    return [(30, 0), (30 + w, 0), (30 + w, h), (30, h)]


def build_ttf(family="KitText", fstype=0, cmaps="unicode", weight_shift=0, names_only=False, grow=0, with_names=True):
    names, uni, adv = glyph_table()
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({})
    glyphs = {}
    for i, n in enumerate(names):
        pen = TTGlyphPen(set(names))
        if n == "space":
            pass
        elif n == "eacute":
            pen.addComponent("e", (1, 0, 0, 1, 0, 0))
            pen.addComponent("acute", (1, 0, 0, 1, 150, 520))
        elif n == "acute":
            pts = [(0, 0), (120, 0), (120, 120), (0, 120)]
            pen.moveTo(pts[0]); [pen.lineTo(p) for p in pts[1:]]; pen.closePath()
        else:
            pts = rect(i, grow)
            pen.moveTo(pts[0]); [pen.lineTo(p) for p in pts[1:]]; pen.closePath()
        glyphs[n] = pen.glyph()
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({n: (adv[n] + weight_shift, 0) for n in names})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": family, "styleName": "Regular", "psName": family})
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200, fsType=fstype)
    fb.setupPost()
    if not with_names:
        fb.font["post"].formatType = 3.0         # no glyph names in the file
    cm = newTable("cmap")
    cm.tableVersion = 0
    cm.tables = []
    if cmaps in ("unicode", "both"):
        for pid, eid, fmt in ((3, 1, 4), (1, 0, 0)):
            t = CmapSubtable.newSubtable(fmt)
            t.platformID, t.platEncID, t.language = pid, eid, 0
            m = {u: n for n, u in uni.items() if (pid == 3 or u < 256)}
            t.cmap = m
            cm.tables.append(t)
    if cmaps == "symbolic":
        t = CmapSubtable.newSubtable(4)
        t.platformID, t.platEncID, t.language = 3, 0, 0
        t.cmap = {0xF000 + u: n for n, u in uni.items() if u < 256}
        cm.tables.append(t)
    if cm.tables:
        fb.font["cmap"] = cm
    elif "cmap" in fb.font:
        del fb.font["cmap"]            # a face with no character map at all, not an empty one
    return fb.font


def build_otf(family="KitTextCFF"):
    names, uni, adv = glyph_table()
    fb = FontBuilder(1000, isTTF=False)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({u: n for n, u in uni.items()})
    cs = {}
    for i, n in enumerate(names):
        pen = T2CharStringPen(adv[n], None)
        if n != "space":
            pts = rect(i) if n not in ("acute",) else [(0, 0), (120, 0), (120, 120), (0, 120)]
            pen.moveTo(pts[0]); [pen.lineTo(p) for p in pts[1:]]; pen.closePath()
        cs[n] = pen.getCharString()
    fb.setupCFF(family, {"FullName": family}, cs, {})
    fb.setupHorizontalMetrics({n: (adv[n], 0) for n in names})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": family, "styleName": "Regular", "psName": family})
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200)
    fb.setupPost()
    return fb.font


def save(font, name):
    font['head'].created = font['head'].modified = 3786825600  # fixed, so the files are reproducible
    buf = io.BytesIO()
    font.save(buf)
    (OUT / name).write_bytes(buf.getvalue())


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    save(build_ttf(), "kit-text.ttf")
    for bits, nm in ((0x0002, "restricted"), (0x0004, "preview"), (0x0008, "editable"), (0x0100, "nosubset"), (0x0200, "bitmaponly"), (0x0006, "restricted-preview-mix")):
        save(build_ttf(family="KitText", fstype=bits), f"kit-text-{nm}.ttf")
    save(build_ttf(family="KitSymbolic", cmaps="symbolic"), "kit-symbolic.ttf")
    save(build_ttf(family="KitNoCmap", cmaps="none"), "kit-nocmap.ttf")
    save(build_ttf(family="KitWide", weight_shift=100), "kit-wide.ttf")
    save(build_ttf(family="KitAnon", cmaps="none", with_names=False), "kit-anon.ttf")    # no character map and no glyph names: nothing says what a glyph is
    save(build_ttf(family="KitAlt", grow=20), "kit-alt.ttf")      # the same advances as KitText, every glyph 20 units wider
    otf = build_otf()
    save(otf, "kit-text.otf")
    cff = otf.getTableData("CFF ")
    (OUT / "kit-text.cff").write_bytes(cff)
    coll = TTCollection()
    coll.fonts = [build_ttf(family="KitFaceZero"), build_ttf(family="KitFaceOne", weight_shift=100)]
    for f in coll.fonts:
        f['head'].created = f['head'].modified = 3786825600
    buf = io.BytesIO()
    coll.save(buf)
    (OUT / "kit-text.ttc").write_bytes(buf.getvalue())
    for p in sorted(OUT.iterdir()):
        print(p.name, p.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
