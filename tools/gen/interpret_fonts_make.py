#!/usr/bin/env python3
"""Builds the small fonts the interpretation cases embed (suites/interpret/fonts/). Run it with a Python that has fontTools:

    $KIT_CACHE/venv/bin/python tools/gen/interpret_fonts_make.py

Every glyph is a rectangle or triangle drawn here, so the outlines are known by construction. The files are CC0.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen  # noqa: F401
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

OUT = Path(__file__).resolve().parents[2] / "suites" / "interpret" / "fonts"
# glyph name -> (advance, contour as points); coordinates in a 1000-unit em
from interpret_font_data import GLYPHS, ORDER, UNI  # noqa: E402


def contour(pen, pts):
    if not pts:
        return
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


def ttf(path: Path, cmaps: dict, symbolic: bool = False) -> None:
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(ORDER)
    fb.setupCharacterMap({})
    glyphs = {}
    for n, (adv, pts) in GLYPHS.items():
        pen = TTGlyphPen(None)
        contour(pen, pts)
        glyphs[n] = pen.glyph()
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({n: (adv, 0) for n, (adv, _) in GLYPHS.items()})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "KitSans", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200, fsType=0)
    fb.setupPost()
    # cmap: {(platform, encoding): {code: glyph name}}
    from fontTools.ttLib import newTable
    cm = newTable("cmap")
    cm.tableVersion = 0
    cm.tables = []
    from fontTools.ttLib.tables._c_m_a_p import CmapSubtable
    for (pid, eid), m in cmaps.items():
        t = CmapSubtable.newSubtable(4 if pid == 3 else 0)
        t.platformID, t.platEncID, t.language = pid, eid, 0
        t.cmap = dict(m)
        cm.tables.append(t)
    if cm.tables:
        fb.font["cmap"] = cm
    fb.save(path)


def otf(path: Path) -> None:
    fb = FontBuilder(1000, isTTF=False)
    fb.setupGlyphOrder(ORDER)
    fb.setupCharacterMap({UNI[n]: n for n in UNI})
    cs = {}
    for n, (adv, pts) in GLYPHS.items():
        pen = T2CharStringPen(adv, None)
        contour(pen, pts)
        cs[n] = pen.getCharString()
    fb.setupCFF("KitSansCFF", {"FullName": "KitSansCFF"}, cs, {})
    fb.setupHorizontalMetrics({n: (adv, 0) for n, (adv, _) in GLYPHS.items()})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "KitSansCFF", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200)
    fb.setupPost()
    fb.save(path)


def encrypt(data: bytes, r: int, lead: bytes) -> bytes:
    out = bytearray()
    for b in lead + data:
        c = b ^ (r >> 8)
        r = ((c + r) * 52845 + 22719) & 0xFFFF
        out.append(c)
    return bytes(out)


def num(v: int) -> bytes:
    if -107 <= v <= 107:
        return bytes([v + 139])
    if 108 <= v <= 1131:
        v -= 108
        return bytes([v // 256 + 247, v % 256])
    if -1131 <= v <= -108:
        v = -v - 108
        return bytes([v // 256 + 251, v % 256])
    return b"\xff" + struct.pack(">i", v)


def type1(path: Path) -> None:
    """A Type 1 font program (Adobe Type 1 Font Format, chapters 5 and 6) with the same glyphs, as PFA."""
    procs = {}
    for n, (adv, pts) in GLYPHS.items():
        cs = num(0) + num(adv) + b"\x0d"       # hsbw
        if pts:
            x, y = pts[0]
            cs += num(x) + num(y) + b"\x15"    # rmoveto
            for (px, py), (qx, qy) in zip(pts, pts[1:]):
                cs += num(qx - px) + num(qy - py) + b"\x05"   # rlineto
            cs += b"\x09"                      # closepath
        cs += b"\x0e"                          # endchar
        procs[n] = encrypt(cs, 4330, b"\0\0\0\0")
    private = b"dup /Private 8 dict dup begin\n/RD {string currentfile exch readstring pop} executeonly def\n/ND {noaccess def} executeonly def\n/NP {noaccess put} executeonly def\n/lenIV 4 def\n/password 5839 def\n/BlueValues [] def\n"
    private += b"2 index /CharStrings %d dict dup begin\n" % len(procs)
    for n, p in procs.items():
        private += b"/%s %d RD " % (n.encode(), len(p)) + p + b" ND\n"
    private += b"end\nend\nreadonly put\nnoaccess put\ndup /FontName get exch definefont pop\nmark currentfile closefile\n"
    enc = encrypt(private, 55665, b"\0\0\0\0")
    head = (b"%!PS-AdobeFont-1.0: KitType1 1.0\n11 dict begin\n/FontInfo 1 dict dup begin /FullName (KitType1) def end readonly def\n"
            b"/FontName /KitType1 def\n/PaintType 0 def\n/FontType 1 def\n/FontMatrix [0.001 0 0 0.001 0 0] readonly def\n"
            b"/Encoding StandardEncoding def\n/FontBBox {0 0 800 800} readonly def\ncurrentdict end\ncurrentfile eexec\n")
    tail = b"\n" + b"0" * 64 + b"\ncleartomark\n"
    path.write_bytes(head + enc + tail)
    (path.with_suffix(".lengths")).write_text(f"{len(head)} {len(enc)} {len(tail)}\n")


def tricky(path: Path, family: str, ps_name: str | None = None, full: str | None = None, typographic: str | None = None, program: bytes | None = None, font_programs: bool = True) -> None:
    """A TrueType font with a composite glyph whose second component is placed by the composite's own instructions.

    Glyph 1 `A` and glyph 2 `B` are rectangles; glyph 3 `C` is `A` plus `B`, and `B`'s offset in the glyph record is (0, 0).
    The program moves points 4 to 7 (the points of `B`) up by 400 font units: SVTCA[y], SLOOP 4, the four point numbers, the amount
    in 26.6 pixels (400 * 64) at one pixel per font unit, SHPIX. (OpenType, TrueType instruction set.)
    """
    import os
    os.environ["SOURCE_DATE_EPOCH"] = "1700000000"       # the head table's timestamps, so the file is reproducible
    from fontTools.ttLib.tables import ttProgram
    from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
    order = [".notdef", "A", "B", "C"]
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap({0x41: "A", 0x42: "B", 0x43: "C"})
    glyphs = {}
    for n, pts in ((".notdef", [(50, 0), (450, 0), (450, 700), (50, 700)]), ("A", [(50, 0), (550, 0), (550, 700), (50, 700)]),
                   ("B", [(100, 0), (300, 0), (300, 200), (100, 200)])):
        pen = TTGlyphPen(None)
        contour(pen, pts)
        glyphs[n] = pen.glyph()
    g = Glyph()
    g.numberOfContours = -1
    g.components = []
    for name in ("A", "B"):
        c = GlyphComponent()
        c.glyphName, c.x, c.y, c.flags = name, 0, 0, 0x0002 | 0x0001
        g.components.append(c)
    prog = ttProgram.Program()
    prog.fromBytecode(program if program is not None else bytes([0x00, 0xB0, 4, 0x17, 0xB3, 7, 6, 5, 4, 0xB8, 0x64, 0x00, 0x38]))
    g.program = prog
    glyphs["C"] = g
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({n: (600, 0) for n in order})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": family, "styleName": "Regular"})
    nm = fb.font["name"]
    for nid, val in ((4, full), (6, ps_name), (16, typographic)):
        if val:
            nm.setName(val, nid, 3, 1, 0x409)
    # the font and control value programs real fonts carry: an empty function definition, a no-op prep and a small cvt
    from fontTools.ttLib import newTable
    fp, pp, cv = newTable("fpgm"), newTable("prep"), newTable("cvt ")
    fp.program, pp.program = ttProgram.Program(), ttProgram.Program()
    fp.program.fromBytecode(bytes([0xB0, 0, 0x2C, 0x2D]))        # PUSHB 0, FDEF, ENDF
    pp.program.fromBytecode(bytes([0xB0, 1, 0x21]))              # PUSHB 1, POP
    import array
    cv.values = array.array("h", [0, 100, 200])
    if font_programs:
        fb.font["fpgm"], fb.font["prep"], fb.font["cvt "] = fp, pp, cv
    mp = fb.font["maxp"]
    mp.maxStackElements, mp.maxSizeOfInstructions, mp.maxStorage, mp.maxTwilightPoints, mp.maxFunctionDefs = 32, 32, 8, 8, 4
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200, fsType=0)
    fb.setupPost()
    fb.save(path)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    win = {UNI[n]: n for n in UNI}
    mac = {0x20: "space", 0x41: "A", 0x42: "B", 0x43: "C", 0xA5: "bullet"}
    ttf(OUT / "kit-tt.ttf", {(3, 1): win, (1, 0): mac})
    ttf(OUT / "kit-tt-symbolic.ttf", {(3, 0): {0xF000 + c: n for c, n in {0x20: "space", 0x41: "A", 0x42: "B", 0x43: "C"}.items()}})
    ttf(OUT / "kit-tt-mac.ttf", {(1, 0): mac})
    otf(OUT / "kit-cff.otf")
    type1(OUT / "kit-type1.pfa")
    tricky(OUT / "kit-tricky-mingliu.ttf", "MingLiU")
    tricky(OUT / "kit-tricky-pmingliu-fullname.ttf", "Kit Serif", full="PMingLiU Regular")
    tricky(OUT / "kit-tricky-dfkai-psname.ttf", "Kit Serif", ps_name="DFKaiShu-SB-Estd-BF")
    tricky(OUT / "kit-tricky-dfkai-typographic.ttf", "Kit Serif", typographic="DFKai-SB")
    tricky(OUT / "kit-tricky-control.ttf", "KitSans")
    tricky(OUT / "kit-tricky-no-font-programs.ttf", "MingLiU", font_programs=False)
    tricky(OUT / "kit-tricky-failing-program.ttf", "MingLiU", program=bytes([0x38]))
    print("fonts written")
