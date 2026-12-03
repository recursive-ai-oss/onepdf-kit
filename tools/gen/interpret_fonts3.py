"""Interpretation cases: glyph selection in embedded TrueType programs, one case per cmap form (ISO 32000-2 9.6.6.4).

Each font file (suites/interpret/fonts, made by tools/gen/interpret_fonts_make2.py) holds the same seven glyphs and differs only in
its cmap subtables, so the glyph a code selects shows which subtable and which rule a library used. Every case carries a ToUnicode
CMap, which comes first in the Unicode chain, so the Unicode value of each glyph does not depend on the selection rule being tested.
"""

from __future__ import annotations

from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
FONTS = KIT / "suites" / "interpret" / "fonts"
S32 = "ISO 32000-2"
R = f"{S32} 9.6.6.4 (encodings for TrueType fonts)"
TU = {0x20: 0x20, 0x41: 0x41, 0x42: 0x42, 0x43: 0x43, 0xE9: 0xE9, 0x95: 0x2022, 0x8E: 0xE9, 0xA5: 0x2022}


def tounicode(pdf, codes) -> int:
    pairs = "".join(f"<{c:02X}> <{TU[c]:04X}>\n" for c in codes)
    cmap = ("/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /Kit def /CMapType 2 def "
            f"1 begincodespacerange <00> <FF> endcodespacerange {len(codes)} beginbfchar\n{pairs}endbfchar endcmap end end")
    return pdf.stream("", cmap)


def build(m) -> None:
    Pdf, add = m.Pdf, m.add

    def tt(cid, refs, font, flags, enc, codes, extra_refs=()):
        pdf = Pdf()
        data = (FONTS / font).read_bytes()
        ff = pdf.stream(f"Length1 {len(data)}", data)
        fd = pdf.add(f"<< /Type /FontDescriptor /FontName /KIT+KitSans /Flags {flags} /FontBBox [0 0 800 800] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 /FontFile2 {ff} 0 R >>")
        tu = tounicode(pdf, [c for c in codes if c in TU])
        widths = " ".join(["600"] * 224)
        fo = pdf.add(f"<< /Type /Font /Subtype /TrueType /BaseFont /KIT+KitSans /FirstChar 32 /LastChar 255 /Widths [{widths}] /FontDescriptor {fd} 0 R {enc} /ToUnicode {tu} 0 R >>")
        hexs = "".join(f"{c:02x}" for c in codes)
        pdf.content = f"BT /F1 24 Tf 10 120 Td <{hexs}> Tj ET\n".encode()
        pdf.resources = f"/Font << /F1 {fo} 0 R >>"
        add(f"font/truetype-cmap-{cid}", "interpret.font.truetype", [R] + list(refs), pdf, outlines={})

    ABC = [0x41, 0x42, 0x20, 0x43]
    SYM = "no Encoding entry, or the Symbolic flag set: a (3,0) subtable, with the high byte of its range prepended to each code, else a (1,0) subtable used directly"
    tt("symbolic-30-range-0000", [f"{R}: {SYM} (range 0x0000-0x00FF)"], "kit-tt-sym-00.ttf", 4, "", ABC)
    tt("symbolic-30-range-f100", [f"{R}: {SYM} (range 0xF100-0xF1FF)"], "kit-tt-sym-f1.ttf", 4, "", ABC)
    tt("symbolic-30-range-f200", [f"{R}: {SYM} (range 0xF200-0xF2FF)"], "kit-tt-sym-f2.ttf", 4, "", ABC)
    tt("symbolic-30-before-10", [f"{R}: {SYM} (both subtables present: the (3,0) one decides)"], "kit-tt-sym-30-and-10.ttf", 4, "", [0x41, 0x42])
    tt("symbolic-30-before-31", [f"{R}: {SYM} (a (3,1) subtable is not consulted)"], "kit-tt-31-and-30.ttf", 4, "", [0x41, 0x42])
    tt("symbolic-10-only-high-code", [f"{R}: {SYM}"], "kit-tt-10-only.ttf", 4, "", [0x41, 0xA5, 0x42])
    tt("symbolic-no-encoding-flag-unset", [f"{R}: the font has no Encoding entry: the (3,0) rule applies"], "kit-tt-31-and-30.ttf", 0, "", [0x41, 0x42])
    NS = "a named MacRomanEncoding or WinAnsiEncoding, or the Nonsymbolic flag: the code gives a glyph name"
    tt("nonsymbolic-winansi-31-only", [f"{R}: {NS}; a (3,1) subtable: name to Unicode through the Adobe Glyph List, then the subtable"], "kit-tt-31-only.ttf", 32,
       "/Encoding /WinAnsiEncoding", [0x41, 0x42, 0xE9, 0x95, 0x20])
    tt("nonsymbolic-winansi-10-only", [f"{R}: {NS}; no (3,1) but a (1,0): the name maps back to a Mac OS Roman code"], "kit-tt-10-only.ttf", 32,
       "/Encoding /WinAnsiEncoding", [0x41, 0x42, 0xE9, 0x95])
    tt("nonsymbolic-macroman-10-only", [f"{R}: {NS}; no (3,1) but a (1,0): the name maps back to a Mac OS Roman code"], "kit-tt-10-only.ttf", 32,
       "/Encoding /MacRomanEncoding", [0x41, 0x42, 0x8E, 0xA5])
    tt("nonsymbolic-macroman-31-only", [f"{R}: {NS}; a (3,1) subtable"], "kit-tt-31-only.ttf", 32, "/Encoding /MacRomanEncoding", [0x41, 0x8E, 0xA5])
    tt("nonsymbolic-31-before-30", [f"{R}: {NS}; a (3,1) subtable is preferred to a (3,0) one"], "kit-tt-31-and-30.ttf", 32, "/Encoding /WinAnsiEncoding", [0x41, 0x42])
    tt("nonsymbolic-name-missing-from-cmap-uses-post", [f"{R}: when a name cannot be mapped through the cmap, the post table is searched"], "kit-tt-31-no-bullet.ttf", 32,
       "/Encoding /WinAnsiEncoding", [0x41, 0xE9, 0x95])
    tt("nonsymbolic-no-cmap-uses-post", [f"{R}: with no usable cmap subtable the glyph name is looked up in the post table"], "kit-tt-no-cmap.ttf", 32,
       "/Encoding /WinAnsiEncoding", [0x41, 0x42, 0xE9, 0x95])
    tt("differences-uni-name", [f"{R}: Differences names; a name of the form uniXXXX is the Unicode value XXXX (Adobe Glyph List specification)"], "kit-tt-31-only.ttf", 32,
       "/Encoding << /Type /Encoding /BaseEncoding /WinAnsiEncoding /Differences [65 /uni0042 /uni2022] >>", [0x41, 0x42, 0x43])
    tt("differences-on-10-only", [f"{R}: Differences names map back to Mac OS Roman codes in a (1,0) subtable"], "kit-tt-10-only.ttf", 32,
       "/Encoding << /Type /Encoding /BaseEncoding /WinAnsiEncoding /Differences [65 /eacute /bullet] >>", [0x41, 0x42, 0x43])
    tt("differences-without-base-uses-standard", [f"{R}: entries a Differences array leaves undefined are filled from StandardEncoding"], "kit-tt-31-only.ttf", 32,
       "/Encoding << /Type /Encoding /Differences [233 /eacute] >>", [0x41, 0x42, 0xE9, 0x20])
    tt("differences-with-post-names", [f"{R}: names the cmap lacks are found in the post table"], "kit-tt-no-cmap.ttf", 32,
       "/Encoding << /Type /Encoding /BaseEncoding /WinAnsiEncoding /Differences [65 /C /bullet /eacute] >>", [0x41, 0x42, 0x43])
