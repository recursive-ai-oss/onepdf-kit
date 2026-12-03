"""Documents for the not-yet-covered corners of `pdfua`, `tagging` and `structure`: a Type 0 font, widgets, structure destinations."""

from __future__ import annotations

from .extract_pdf import cmap_to_unicode
from .tagging_pdf import CHARS, _FONT, Name, Raw, Ref, TaggedDoc, lit


def gid_hex(s: str) -> str:
    """The string as two-byte glyph codes of the embedded font (glyph k is CHARS[k - 1])."""
    return "<" + "".join(f"{CHARS.index(c) + 1:04X}" for c in s) + ">"


def type0_doc(to_unicode: bool, text: str = "Harbor report", body: str = "Body text", **kw):
    """A tagged document whose only font is a Type 0 font with Identity-H, with or without a /ToUnicode CMap."""
    d = TaggedDoc(**kw)
    pdf = d.pdf
    ff = pdf.stream({"Length1": len(_FONT)}, _FONT, flate=True)
    fd = pdf.add({"Type": Name("FontDescriptor"), "FontName": Name("KitMono"), "Flags": 4, "FontBBox": [0, -200, 600, 800], "ItalicAngle": 0,
                  "Ascent": 800, "Descent": -200, "CapHeight": 700, "StemV": 80, "FontFile2": Ref(ff)})
    cid = pdf.add({"Type": Name("Font"), "Subtype": Name("CIDFontType2"), "BaseFont": Name("KitMono"),
                   "CIDSystemInfo": {"Registry": Raw(lit("Adobe")), "Ordering": Raw(lit("Identity")), "Supplement": 0},
                   "FontDescriptor": Ref(fd), "DW": 600, "CIDToGIDMap": Name("Identity")})
    full = {"Type": Name("Font"), "Subtype": Name("Type0"), "BaseFont": Name("KitMono"), "Encoding": Name("Identity-H"), "DescendantFonts": [Ref(cid)]}
    if to_unicode:
        entries = {CHARS.index(c) + 1: c for c in CHARS}
        full["ToUnicode"] = Ref(pdf.stream({}, cmap_to_unicode(entries, width=2)))
    d.font_dict_full = full
    p = d.page()
    r = d.root_elem
    p.text_at(72, p.y, "", r.add("H1"), raw_tj=gid_hex(text).encode())
    p.y -= 44
    p.text_at(72, p.y, "", r.add("P"), raw_tj=gid_hex(body).encode())
    return d, p, r
