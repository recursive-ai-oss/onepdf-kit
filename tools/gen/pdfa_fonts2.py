"""Font inputs for the `pdfa` and `convert` suites that the plain builder (pdfa_common) does not make: a bare CFF program in a simple
font, Type 3 fonts, CJK fonts with a predefined CMap, TrueType programs with chosen cmap subtables and embedded CMaps.

Every byte is chosen here; fontTools only writes the font programs (ISO/IEC 14496-22 / OpenType, Technote 5176 for CFF).
"""

from __future__ import annotations

import io
import re

from .pdfa_common import B, DATA, tt_font

GLYPHS = ("H", "e", "l", "o", "space", "a", "r", "c", "h", "i", "v")


def patch(b: B, pat: str, repl, count: int = 1) -> int:
    """Rewrites objects of the document in place; the pattern must match somewhere."""
    hit = 0
    for n, body in list(b.p.objs.items()):
        r = repl.encode("latin-1") if isinstance(repl, str) else repl
        nb, k = re.subn(pat.encode("latin-1"), r, body, count=count)
        if k:
            b.p.objs[n] = nb
            hit += k
    if not hit:
        raise ValueError(f"no object matches {pat!r}")
    return hit


def claim(b: B, part: int = 2, conf: str = "B") -> B:
    b.pdfa_claim(part, conf)
    return b


# -- CFF ---------------------------------------------------------------------------------------------------------

def cff_program(names=GLYPHS, width: int = 600) -> bytes:
    """A bare CFF program (Technote 5176): one box glyph per name, every advance `width`."""
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.t2CharStringPen import T2CharStringPen
    from fontTools.ttLib import TTFont
    fb = FontBuilder(1000, isTTF=False)
    order = [".notdef", *names]
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap({})
    cs = {}
    for n in order:
        pen = T2CharStringPen(width, None)
        if n not in (".notdef", "space"):
            for i, (x, y) in enumerate([(30, 0), (330, 0), (330, 600), (30, 600)]):
                (pen.moveTo if i == 0 else pen.lineTo)((x, y))
            pen.closePath()
        cs[n] = pen.getCharString()
    fb.setupCFF("KitCff", {"FullName": "KitCff"}, cs, {})
    fb.setupHorizontalMetrics({n: (width, 30) for n in order})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "KitCff", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=800, usWinAscent=800, usWinDescent=200)
    fb.setupPost()
    buf = io.BytesIO()
    fb.save(buf)
    buf.seek(0)
    return TTFont(buf).getTableData("CFF ")


def cff_doc(delta: int = 0, charset: str | None = None, subtype: str | None = "Type1C", basefont: str = "KitCff", conf: str = "B") -> B:
    """A simple Type 1 font with a CFF program in /FontFile3 drawing "Hello archive"; `delta` moves every /Widths entry off the program's 600."""
    b = B("none", content="BT /F1 12 Tf 72 700 Td (Hello archive) Tj ET")
    claim(b, 2, conf)
    ff = b.p.stream(f"/Subtype /{subtype}" if subtype else "", cff_program(), flate=True)
    cset = f" /CharSet ({charset})" if charset is not None else ""
    fd = b.p.add(f"<< /Type /FontDescriptor /FontName /{basefont} /Flags 32 /FontBBox [30 0 330 600] /ItalicAngle 0 /Ascent 800 /Descent -200 "
                 f"/CapHeight 600 /StemV 80{cset} /FontFile3 {ff} 0 R >>")
    widths = " ".join([str(600 + delta)] * 95)
    b.font_res["F1"] = (f"{b.p.add(f'<< /Type /Font /Subtype /Type1 /BaseFont /{basefont} /FirstChar 32 /LastChar 126 /Widths [{widths}] /FontDescriptor {fd} 0 R /Encoding /WinAnsiEncoding >>')} 0 R")
    return b


# -- Type 3 ------------------------------------------------------------------------------------------------------

def type3_doc(wdelta: int = 0, glyph: str = "a", d1: bool = False, conf: str = "B") -> B:
    """A page that shows "a" in a Type 3 font whose glyph procedure declares the advance 500; /Widths says 500 + `wdelta` (ISO 32000-1 9.6.5)."""
    b = B("none", content="BT /F2 12 Tf 72 700 Td (a) Tj ET")
    claim(b, 2, conf)
    cp = b.p.stream("", "500 0 0 0 400 700 d1 0 0 400 700 re f" if d1 else "500 0 d0 0 0 400 700 re f")
    f = b.add(f"<< /Type /Font /Subtype /Type3 /FontBBox [0 0 500 700] /FontMatrix [0.001 0 0 0.001 0 0] /CharProcs << /{glyph} {cp} 0 R >> "
              f"/Encoding << /Type /Encoding /Differences [97 /{glyph}] >> /FirstChar 97 /LastChar 97 /Widths [{500 + wdelta}] /Resources << >> >>")
    b.font_res["F2"] = f"{f} 0 R"
    return b


# -- TrueType programs with chosen cmap subtables ----------------------------------------------------------------

def tt_with_cmaps(kinds: list[tuple[int, int]]) -> bytes:
    """kit-text.ttf with exactly these (platform, encoding) cmap subtables, each mapping the same characters
    (the (3,0) one at 0xF000 + code, as symbolic fonts do; OpenType cmap)."""
    from fontTools.ttLib import TTFont, newTable
    from fontTools.ttLib.tables._c_m_a_p import CmapSubtable
    f = TTFont(str(DATA / "fonts" / "kit-text.ttf"), recalcTimestamp=False)  # keep head.modified: the same bytes on every run
    base = dict(f.getBestCmap())
    cm = newTable("cmap")
    cm.tableVersion = 0
    cm.tables = []
    for plat, enc in kinds:
        t = CmapSubtable.newSubtable(4 if (plat, enc) != (1, 0) else 0)
        t.platformID, t.platEncID, t.language = plat, enc, 0
        if (plat, enc) == (1, 0):
            t.cmap = {c: g for c, g in base.items() if c < 256}
        elif (plat, enc) == (3, 0):
            t.cmap = {0xF000 + c: g for c, g in base.items() if c < 256}
        else:
            t.cmap = dict(base)
        cm.tables.append(t)
    f["cmap"] = cm
    buf = io.BytesIO()
    f.save(buf)
    return buf.getvalue()


def tt_simple_doc(kinds: list[tuple[int, int]], symbolic: bool, encoding: bool, text: str = "Hello archive", conf: str = "B") -> B:
    """A simple TrueType font over `tt_with_cmaps(kinds)`; symbolic fonts show codes through the cmap, non-symbolic ones name an encoding (ISO 32000-1 9.6.6.4)."""
    data = tt_with_cmaps(kinds)
    _d, widths, bbox, asc, desc = tt_font()
    b = B("none", content=f"BT /F1 12 Tf 72 700 Td ({text}) Tj ET")
    claim(b, 2, conf)
    ff = b.p.stream(f"/Length1 {len(data)}", data, flate=True)
    fd = b.p.add(f"<< /Type /FontDescriptor /FontName /KitText /Flags {4 if symbolic else 32} /FontBBox [{' '.join(map(str, bbox))}] /ItalicAngle 0 "
                 f"/Ascent {asc} /Descent {desc} /CapHeight 700 /StemV 80 /FontFile2 {ff} 0 R >>")
    enc = " /Encoding /WinAnsiEncoding" if encoding else ""
    b.font_res["F1"] = (f"{b.p.add(f'<< /Type /Font /Subtype /TrueType /BaseFont /KitText /FirstChar 32 /LastChar 126 /Widths [{chr(32).join(map(str, widths))}] /FontDescriptor {fd} 0 R{enc} >>')} 0 R")
    return b


# -- composite fonts ---------------------------------------------------------------------------------------------

def embedded_cmap_doc(program_wmode: int, dict_wmode: int, offset: int = 0, conf: str = "B") -> B:
    """The Identity composite font from the plain builder with its predefined encoding replaced by an embedded CMap stream whose /WMode
    (stream dictionary) is `dict_wmode` and whose program says `program_wmode`; `offset` adds to every CID (ISO 32000-1 9.7.5.3)."""
    b = B("cid")
    claim(b, 2, conf)
    prog = (f"/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> def "
            f"/CMapName /KitCMap def /CMapType 1 def /WMode {program_wmode} def 1 begincodespacerange <0000> <FFFF> endcodespacerange "
            f"1 begincidrange <0000> <FFFF> {offset} endcidrange endcmap CMapName currentdict /CMap defineresource pop end end").encode()
    cm = b.p.stream(f"/Type /CMap /CMapName /KitCMap /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /WMode {dict_wmode}", prog)
    patch(b, r"/Encoding /Identity-H", f"/Encoding {cm} 0 R")
    return b


def cjk_doc(cmap: str = "UniJIS-UCS2-H", ordering: str = "Japan1", supplement: int = 0, conf: str = "U", text: str = "HELLO") -> B:
    """A Type 0 font with a predefined Unicode CMap of an Adobe CJK collection over the kit TrueType program, drawing ASCII text.
    With an Identity CMap the codes are the CIDs themselves. In the Unicode CMaps the ASCII range maps to CIDs 1..95 (Adobe cmap-resources, Technote 5014 Appendix), so CID = code - 31 and the program's
    glyph with that index is shown; `/W` gives each CID the width of that glyph. There is no /ToUnicode: level U exempts these collections
    (ISO 19005-2 6.2.11.7.2)."""
    from fontTools.ttLib import TTFont
    data, _w, bbox, asc, desc = tt_font()
    f = TTFont(str(DATA / "fonts" / "kit-text.ttf"))
    order = f.getGlyphOrder()
    cids = sorted({ord(c) - 31 for c in text})
    w = " ".join(f"{c} [{round(f['hmtx'][order[c]][0] * 1000 / f['head'].unitsPerEm)}]" for c in cids)
    b = B("none", content="BT /F1 12 Tf 72 700 Td <" + "".join(f"{ord(c) - 31 if cmap.startswith('Identity') else ord(c):04X}" for c in text) + "> Tj ET")
    claim(b, 2, conf)
    ff = b.p.stream(f"/Length1 {len(data)}", data, flate=True)
    fd = b.p.add(f"<< /Type /FontDescriptor /FontName /KitText /Flags 4 /FontBBox [{' '.join(map(str, bbox))}] /ItalicAngle 0 "
                 f"/Ascent {asc} /Descent {desc} /CapHeight 700 /StemV 80 /FontFile2 {ff} 0 R >>")
    cid = b.p.add(f"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /KitText /CIDSystemInfo << /Registry (Adobe) /Ordering ({ordering}) /Supplement {supplement} >> "
                  f"/FontDescriptor {fd} 0 R /CIDToGIDMap /Identity /DW 500 /W [{w}] >>")
    b.font_res["F1"] = f"{b.p.add(f'<< /Type /Font /Subtype /Type0 /BaseFont /KitText /Encoding /{cmap} /DescendantFonts [{cid} 0 R] >>')} 0 R"
    return b
