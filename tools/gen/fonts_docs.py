"""Small documents the `fonts` cases start from: fonts that name a face without embedding it, composite fonts, an embedded CFF, fonts that show
`.notdef`. Every object is spelled out, so the widths, codes and names each case expects are what is written here."""

from __future__ import annotations

from gen import create_common as cc
from gen import fonts_make_data as fd
from gen.interpret_pdf import Pdf

DESCR = "/FontBBox [-100 -250 1100 900] /ItalicAngle 0 /Ascent 900 /Descent -250 /CapHeight 700 /StemV 80"


def simple_font(p: Pdf, base: str, *, subtype="TrueType", flags=32, widths=None, first=65, enc="/Encoding /WinAnsiEncoding", descr="", extra="") -> int:
    fdn = p.add(f"<< /Type /FontDescriptor /FontName /{base} /Flags {flags} {DESCR} {descr} >>")
    w = f" /FirstChar {first} /LastChar {first + len(widths) - 1} /Widths [{' '.join(str(x) for x in widths)}]" if widths else ""
    return p.add(f"<< /Type /Font /Subtype /{subtype} /BaseFont /{base} /FontDescriptor {fdn} 0 R {enc}{w} {extra} >>")


def page_of(fonts: list[int], shows: list[str]) -> Pdf:
    """A page showing `shows[i]` (a PDF string body, already escaped) in font i, one line each."""
    p = Pdf("")
    return p


def multi(specs: list[dict], text="ABab") -> bytes:
    """One page, one line of `text` per font. A spec: base, subtype, flags, widths (list or None), first, enc, descr, extra."""
    p = Pdf("")
    res, lines = [], []
    for k, s in enumerate(specs):
        n = simple_font(p, s["base"], subtype=s.get("subtype", "TrueType"), flags=s.get("flags", 32), widths=s.get("widths"), first=s.get("first", 65),
                        enc=s.get("enc", "/Encoding /WinAnsiEncoding"), descr=s.get("descr", ""), extra=s.get("extra", ""))
        res.append(f"/F{k + 1} {n} 0 R")
        lines.append(f"BT /F{k + 1} 10 Tf 10 {190 - k * 7} Td ({s.get('text', text)}) Tj ET")
    p.content = "\n".join(lines).encode("latin-1")
    p.resources = "/Font << " + " ".join(res) + " >>"
    return p.finish()


def widths_for(face: dict, chars="ABab", first=65, last=98, fill=0) -> list[int]:
    """/Widths from a face's advances (1/1000 em, rounded) over the codes first..last; codes not in `chars` get `fill`."""
    out = []
    for c in range(first, last + 1):
        ch = chr(c)
        g = face["chars"].get(ch)
        out.append(round(g["adv"] * 1000 / face["upem"]) if (ch in chars and g) else fill)
    return out


def type0(cids: str, w: str, *, tu: str | None = None, sub="CIDFontType2", base="KitText", extra_descr="", embedded: bytes | None = None, c2g=None) -> bytes:
    """A composite font with Identity-H; `cids` the hex string shown, `w` the /W array body."""
    p = Pdf(f"BT /F1 12 Tf 20 100 Td <{cids}> Tj ET")
    ff = ""
    if embedded is not None:
        s = p.stream("/Length1 %d" % len(embedded), embedded)
        ff = f" /FontFile2 {s} 0 R"
    fdn = p.add(f"<< /Type /FontDescriptor /FontName /{base} /Flags 4 {DESCR}{ff} >>")
    cm = f" /CIDToGIDMap {c2g}" if c2g else ""
    cid = p.add(f"<< /Type /Font /Subtype /{sub} /BaseFont /{base} /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor {fdn} 0 R /DW 1000 /W [{w}]{cm} >>")
    t = f" /ToUnicode {p.stream('', tu)} 0 R" if tu else ""
    n = p.add(f"<< /Type /Font /Subtype /Type0 /BaseFont /{base} /Encoding /Identity-H /DescendantFonts [{cid} 0 R]{t} >>")
    p.resources = f"/Font << /F1 {n} 0 R >>"
    return p.finish()


def cff_doc(widths: list[int], *, program="kit-text.cff", text="ABC") -> bytes:
    """A simple font with an embedded bare CFF program (`/FontFile3 /Type1C`) whose /Widths are the case's."""
    cff = cc.font(program)
    p = Pdf(f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET")
    ff = p.stream("/Subtype /Type1C", cff)
    n = simple_font(p, "KitTextCFF", subtype="Type1", widths=widths, descr=f"/FontFile3 {ff} 0 R")
    p.resources = f"/Font << /F1 {n} 0 R >>"
    return p.finish()


def ttf_doc(widths: list[int], *, program="kit-text.ttf", text="ABC", enc="/Encoding /WinAnsiEncoding", flags=32, base="KitText") -> bytes:
    """A simple font with an embedded TrueType program."""
    ttf = cc.font(program)
    p = Pdf(f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET")
    ff = p.stream("/Length1 %d" % len(ttf), ttf)
    n = simple_font(p, base, widths=widths, enc=enc, flags=flags, descr=f"/FontFile2 {ff} 0 R")
    p.resources = f"/Font << /F1 {n} 0 R >>"
    return p.finish()


def notdef_doc() -> bytes:
    """An embedded TrueType font (the whole test font) shown in the page, a form, an annotation appearance, invisibly (render mode 3) and in an
    optional content group that is off. Code 255 has no glyph in the program, so every showing of it draws .notdef."""
    ttf = cc.font("kit-text.ttf")
    p = Pdf("")
    ff = p.stream("/Length1 %d" % len(ttf), ttf)
    w = [fd.adv("A"), fd.adv("B"), fd.adv("C")] + [500] * (255 - 67)
    n = simple_font(p, "KitText", widths=w, descr=f"/FontFile2 {ff} 0 R")
    fres = f"/Font << /F1 {n} 0 R >>"
    form = p.stream(f"/Type /XObject /Subtype /Form /BBox [0 0 200 200] /Resources << {fres} >>", "BT /F1 12 Tf 20 60 Td (A\\377) Tj ET")
    ap = p.stream(f"/Type /XObject /Subtype /Form /BBox [0 0 100 20] /Resources << {fres} >>", "BT /F1 12 Tf 2 4 Td (B\\377) Tj ET")
    ocg = p.add("<< /Type /OCG /Name (Hidden) >>")
    annot = p.add(f"<< /Type /Annot /Subtype /FreeText /Rect [10 10 110 30] /AP << /N {ap} 0 R >> /Contents (x) /DA (/F1 12 Tf) >>")
    p.content = ("BT /F1 12 Tf 20 180 Td (A\\377C) Tj ET\nBT /F1 12 Tf 3 Tr 20 160 Td (\\377B) Tj ET\n"
                 "/OC /MC0 BDC BT /F1 12 Tf 0 Tr 20 140 Td (C\\377) Tj ET EMC\n/Fm0 Do").encode("latin-1")
    p.resources = f"{fres} /XObject << /Fm0 {form} 0 R >> /Properties << /MC0 {ocg} 0 R >>"
    p.page_extra = f"/Annots [{annot} 0 R]"
    p.catalog_extra = f"/OCProperties << /OCGs [{ocg} 0 R] /D << /OFF [{ocg} 0 R] >> >>"
    return p.finish()
