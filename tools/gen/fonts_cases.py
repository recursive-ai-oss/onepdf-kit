"""Cases of the `fonts` suite: font programs, embedding into existing fonts, `/ToUnicode` and the Fonts package.

Inputs are small documents written here whose fonts are not embedded; the expectation is read from the saved file with qpdf and
fontTools (tools/onepdf_kit/ops/create_judge.py): the program's glyphs and advances, the `/Widths` that must not change and the
`/ToUnicode` map."""

from __future__ import annotations

from gen import create_common as cc
from gen.create_common import ISO, case
from gen.interpret_pdf import Pdf
from gen import fonts_make_data as fd

SPECS: list = []
OP = "fontwork"
TT = "kit-text.ttf"
R = "docs/fonts.md (Embedding fonts into existing documents)"


def doc(base="KitText", widths=None, first=65, text="ABC", enc="/Encoding /WinAnsiEncoding"):
    w = widths or [fd.adv(chr(c)) for c in range(first, first + len(text))]
    p = Pdf(f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET")
    n = p.add(f"<< /Type /Font /Subtype /TrueType /BaseFont /{base} {enc} /FirstChar {first} /LastChar {first + len(w) - 1} /Widths [{' '.join(str(x) for x in w)}] >>")
    p.resources = f"/Font << /F1 {n} 0 R >>"
    return p.finish()


def F1():
    return {"page": 0, "name": "F1"}


def embed(cid, rows, refs, options=None, pdf=None, **kw):
    options = {k: v for k, v in {"codes": [65, 66, 67], **(options or {})}.items() if v is not None}
    if kw.get("failures") is not None and "outputs" in kw:
        kw["outputs"] = [{}]
    steps = [{"do": "embed_program", "font": F1(), "file": "f", "options": options or {}}]
    case(SPECS, cid, "fonts", rows, refs, steps, op=OP, create=False, input_pdf=pdf or doc(), inputs={"f": TT}, **kw)


def build():
    sub = {"has_tag": True, "name_without_tag": "KitText", "subtype": "TrueType", "descriptor": {"file_key": "FontFile2"},
           "program": {"kind": "truetype", "has_name": False, "advances_match_widths": True}}
    embed("embed/program-subset-keeps-widths", ["fonts.embed.program", "fonts.embed.subset", "fonts.embed.widths"], [R, f"{ISO} 9.6.4, ISO 14289-1 7.21.5 (advance widths in the program match /Widths)"],
          outputs=[{"fonts": {"count": 1, "items": [{"expect": {**sub, "widths": [fd.adv("A"), fd.adv("B"), fd.adv("C")], "program": {**sub["program"], "nonempty_count": 4}}}]},
                    "ptext": [{"page": 0, "equals": "ABC"}]}],
          report={0: {"embedded_codes": [65, 66, 67]}})
    embed("embed/program-whole", "fonts.embed.subset", [R, "docs/fonts.md: Subset = false keeps every glyph of the program"], {"subset": False, "widths": "keep_program", "codes": None}, outputs=[{"fonts": {"count": 1, "items": [{"expect": {"program": {"glyph_count": len(fd.ORDER), "nonempty_count": len(fd.ORDER) - 1}}}]}}])
    embed("embed/codes-limit-subset", "fonts.embed.codes", [R, "docs/fonts.md: Codes limits the embedded subset to those codes"], {"codes": [65]},
          outputs=[{"fonts": {"count": 1, "items": [{"expect": {"program": {"nonempty_count": 2}}}]}}], report={0: {"embedded_codes": [65]}})
    wide = doc(widths=[fd.adv("A") + 50, fd.adv("B"), fd.adv("C")])
    embed("embed/widths-adjust-program", "fonts.embed.widths", [R, "docs/fonts.md, Widths: the subset's advances are set to the PDF's widths"], {"widths": "adjust_program"}, pdf=wide,
          outputs=[{"fonts": {"count": 1, "items": [{"expect": {"program": {"advances_match_widths": True}, "widths": [fd.adv("A") + 50, fd.adv("B"), fd.adv("C")]}}]}}],
          report={0: {"width_changes": [{"code": 65, "pdf_width": fd.adv("A") + 50, "program_width": fd.adv("A")}]}})
    embed("embed/widths-keep-program", "fonts.embed.widths", [R, "docs/fonts.md: KeepProgram leaves the program's advances and reports the differences"], {"widths": "keep_program"}, pdf=wide,
          outputs=[{"fonts": {"count": 1, "items": [{"expect": {"program": {"advances_match_widths": False}}}]}}],
          report={0: {"width_changes": [{"code": 65, "pdf_width": fd.adv("A") + 50, "program_width": fd.adv("A")}]}})
    embed("embed/widths-refuse", "fonts.embed.widths", [R, "docs/fonts.md: Refuse throws WidthMismatch beyond MaxWidthDifference"], {"widths": "refuse", "max_width_difference": 1}, pdf=wide,
          failures=[{"step": 0, "kind": "embed:WidthMismatch"}], outputs=[{}])
    nog = doc(text="AÿC", first=65, widths=[fd.adv("A"), 500, fd.adv("C")]) if False else None
    embed("embed/missing-glyph-uses-notdef", "fonts.embed.missing", [R, "docs/fonts.md: UseNotdef draws .notdef and lists the codes"], {"missing": "use_notdef", "codes": [65, 255]},
          pdf=doc(first=65, text="A\xffC", widths=[fd.adv("A"), 500, fd.adv("C")]), report={0: {"missing_codes": [255]}})
    embed("embed/missing-glyph-refused", "fonts.embed.missing", [R], {"missing": "refuse", "codes": [65, 255]}, pdf=doc(first=65, text="A\xffC", widths=[fd.adv("A"), 500, fd.adv("C")]),
          failures=[{"step": 0, "kind": "embed:NoGlyphForCode"}], failure_codes={0: "255"}, outputs=[])
    embed("embed/rights-restricted-refused", ["fonts.embed.rights", "fonts.embed.errors"], [R, "OpenType OS/2 fsType"], pdf=doc(), failures=[{"step": 0, "kind": "embed:ProgramForbidsEmbedding"}], outputs=[]) if False else None
    case(SPECS, "embed/rights-restricted-refused", "fonts", ["fonts.embed.rights", "fonts.embed.errors"], [R, "OpenType OS/2 fsType: restricted-license programs are refused"],
         [{"do": "embed_program", "font": F1(), "file": "f"}], op=OP, create=False, input_pdf=doc(), inputs={"f": "kit-text-restricted.ttf"},
         failures=[{"step": 0, "kind": "embed:ProgramForbidsEmbedding"}], outputs=[{}])
    case(SPECS, "embed/rights-ignored", "fonts", "fonts.embed.rights", [R],
         [{"do": "embed_program", "font": F1(), "file": "f", "options": {"ignore_restrictions": True, "codes": [65]}}], op=OP, create=False, input_pdf=doc(), inputs={"f": "kit-text-restricted.ttf"},
         outputs=[{"fonts": {"count": 1, "items": [{"expect": {"descriptor": {"file_key": "FontFile2"}}}]}}])
    case(SPECS, "embed/already-embedded-refused", "fonts", "fonts.embed.errors", [R],
         [{"do": "embed_program", "font": F1(), "file": "f"}, {"do": "embed_program", "font": F1(), "file": "f"}], op=OP, create=False, input_pdf=doc(), inputs={"f": TT},
         failures=[{"step": 1, "kind": "embed:AlreadyEmbedded"}], outputs=[{}])
    case(SPECS, "embed/cff-program-unsupported", "fonts", "fonts.embed.errors", [R, "docs/fonts.md: EmbedFontProgram supports TrueType programs only"],
         [{"do": "embed_program", "font": F1(), "file": "f"}], op=OP, create=False, input_pdf=doc(), inputs={"f": "kit-text.otf"},
         failures=[{"step": 0, "kind": "embed:UnsupportedProgram"}], outputs=[{}])
    case(SPECS, "tounicode/set", "fonts", "fonts.tounicode.set", [R, "ISO 32000-2 9.10.3 (ToUnicode CMaps)"],
         [{"do": "set_to_unicode", "font": F1(), "entries": {"65": "x", "66": "yz"}, "code_length": 1}], op=OP, create=False,
         input_pdf=doc(enc="/Encoding << /Type /Encoding /Differences [65 /a1 /a2] >>"), report={0: {"changed": True}},
         outputs=[{"fonts": {"count": 1, "items": [{"expect": {"to_unicode": {"65": "x", "66": "yz"}}}]}}])
    case(SPECS, "file/open-lookups", "fonts", ["fonts.file.open", "fonts.file.lookup", "fonts.file.rights"], [R, "OpenType cmap and OS/2 tables"],
         [{"do": "font_file", "file": "f", "unicode": [65, 0xE9, 0x10000], "names": ["A", "eacute", "nothing"], "glyph_names": [0, 2], "advances": [2, 3]}], op=OP, create=False, inputs={"f": TT}, input_pdf=doc(),
         report={0: {"kind": "TrueType", "units_per_em": 1000, "fs_type": 0, "rights": "Installable", "allows_embedding": True, "allows_subsetting": True,
                     "has_unicode_cmap": True, "has_glyph_names": True, "glyph_names": [".notdef", "A"], "unicode_glyphs": [2, 68, 0], "name_glyphs": [2, 68, 0], "advances": [fd.adv("A"), fd.adv("B")]}},
         outputs=[{}])


def cases():
    SPECS.clear()
    build()
    return list(SPECS)
