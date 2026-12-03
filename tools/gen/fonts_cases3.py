"""Cases of the `fonts` suite for the Fonts package and the font provider: substitutes embedded into documents that name a face without embedding it,
the faces the package ships, and the provider contract. The witness for the faces is their upstream release (tools/gen/substitute_data.py reads
the pinned archives); outline boxes are compared in em units, so the subset's own units per em do not matter."""

from __future__ import annotations

import json
from pathlib import Path

from gen import fonts_docs as docs
from gen import fonts_make_data as fd
from gen.create_common import ISO, case
from gen.fonts_cases import TT, doc
from gen.interpret_pdf import Pdf

SPECS: list = []
OP = "fontwork"
D = json.loads((Path(__file__).resolve().parent / "data" / "substitute.json").read_text())
FACES = D["faces"]
R = "docs/fonts.md (Embedding fonts into existing documents)"
RP = "docs/fonts.md (Which face each font gets)"
CHARS = "ABab"


def nb(face, ch):
    g = FACES[face]["chars"][ch]
    return [round(v / g["upem"], 4) for v in g["bounds"]]


def adv(face, ch):
    g = FACES[face]["chars"][ch]
    return round(g["adv"] * 1000 / g["upem"])


def widths(face, extra=0):
    return [adv(face, chr(c)) + extra if chr(c) in CHARS else 0 for c in range(65, 99)]


def boxes_for(face):
    return {str(ord(c)): [nb(face, c)] for c in CHARS}


def lib(rows, specs, text=CHARS):
    """A document whose fonts are not embedded; `specs` are (BaseFont, face, extra width, flags)."""
    return docs.multi([{"base": b, "flags": fl, "widths": widths(f, e), "text": text} for b, f, e, fl in specs], text)


STD = [("Arial", "LiberationSans-Regular", 0, 32), ("Arial-BoldMT", "LiberationSans-Bold", 0, 262176), ("TimesNewRomanPS-ItalicMT", "LiberationSerif-Italic", 0, 98),
       ("CourierNewPSMT", "LiberationMono-Regular", 0, 33), ("Helvetica-BoldOblique", "LiberationSans-BoldItalic", 0, 32)]
PKG = {"provider": "package"}
UA = {"flavour": "ua1"}


def fonts_expect(specs, *, match_widths=True, extra=0, tagged=True):
    items = []
    for base, face, e, _ in specs:
        w = widths(face, extra)
        items.append({"match": f"^(?:[A-Z]{{6}}\\+)?{base}$", "expect": {"subtype": "TrueType", "has_tag": tagged, "name_without_tag": base, "widths": w, "first_char": 65,
                                                                         "descriptor": {"file_key": "FontFile2"}, "program": {"kind": "truetype", "has_name": False, "advances_match_widths": match_widths}},
                      "boxes": boxes_for(face)})
    return {"count": len(specs), "items": items}


def entries(specs, outcome="Embedded"):
    return [{"base_font": b, "outcome": outcome, "substitute": f, "failure": None, "from_caller": False, "missing_codes": []} for b, f, _, _ in specs]


def sub_case(cid, rows, refs, step_opts, pdf, **kw):
    case(SPECS, "substitute/" + cid, "fonts", rows, refs, [{"do": "embed_substitutes", "options": step_opts}], op=OP, create=False, input_pdf=pdf, **kw)


def standard_faces():
    sort = lambda sp: sorted(sp, key=lambda t: t[0])  # noqa: E731
    doc_ = lib(None, STD)
    ent = sorted(entries(STD), key=lambda e: e["base_font"])
    # the report lists fonts in object order: the order they are written, which is the order of STD
    sub_case("standard-faces-keep-widths-and-names", ["fonts.substitute.embed", "fonts.package.faces"], [R, RP, "ISO 14289-1 7.21.4.1, 7.21.5, 7.21.4.2 (font name)"], PKG, doc_,
             report={0: {"provider_missing": False, "embedded_count": 5, "entries": entries(STD)}},
             outputs=[{"fonts": fonts_expect(STD), "verapdf": {**UA, "absent": ["7.21.4.1", "7.21.5"]}}], expect={"input_verapdf": {**UA, "present": ["7.21.4.1"]}})
    for e, nm in ((40, "pdf-widths-win-over-the-faces-advances"),):
        sub_case(nm, ["fonts.substitute.embed", "fonts.substitute.widths"], [R, "docs/fonts.md, Widths: the subset's hmtx advances are set to the PDF's widths and /Widths is never rewritten"],
                 {**PKG, "widths": "adjust_program"}, lib(None, [("Arial", "LiberationSans-Regular", e, 32)]),
                 report={0: {"entries": [{"outcome": "Embedded", "width_changes": [{"code": ord(c), "pdf_width": adv("LiberationSans-Regular", c) + e, "program_width": FACES["LiberationSans-Regular"]["chars"][c]["adv"] * 1000 / 2048}
                                                                                for c in "ABab"]}]}},
                 outputs=[{"fonts": fonts_expect([("Arial", "LiberationSans-Regular", e, 32)], extra=e), "verapdf": {**UA, "absent": ["7.21.5"]}}])
    sub_case("widths-keep-program-leaves-advances", ["fonts.substitute.widths"], [R + " (KeepProgram leaves the program's own advances and reports the differences)", "ISO 14289-1 7.21.5"],
             {**PKG, "widths": "keep_program"}, lib(None, [("Arial", "LiberationSans-Regular", 40, 32)]),
             report={0: {"entries": [{"outcome": "Embedded", "width_changes": [{"code": 65}, {"code": 66}, {"code": 97}, {"code": 98}]}]}},
             outputs=[{"fonts": fonts_expect([("Arial", "LiberationSans-Regular", 40, 32)], match_widths=False, extra=40), "verapdf": {**UA, "present": ["7.21.5"]}}])
    sub_case("widths-refuse-leaves-font-unembedded", ["fonts.substitute.widths"], [R + " (Refuse: a difference beyond MaxWidthDifference refuses the font)"],
             {**PKG, "widths": "refuse"}, lib(None, [("Arial", "LiberationSans-Regular", 40, 32)]),
             report={0: {"embedded_count": 0, "entries": [{"outcome": "Refused", "failure": "WidthMismatch"}]}},
             outputs=[{"fonts": {"count": 1, "items": [{"expect": {"has_tag": False, "descriptor": {"file_key": None}}}]}, "verapdf": {**UA, "present": ["7.21.4.1"]}}])
    sub_case("subset-on-keeps-the-shown-glyphs", ["fonts.substitute.subset"], [R + " (Subset true keeps only the glyphs of the codes shown)"], {**PKG, "subset": True}, lib(None, STD[:1]),
             outputs=[{"fonts": {"count": 1, "items": [{"expect": {"has_tag": True, "program": {"glyph_count": 5, "has_name": False}}}]}}])
    sub_case("subset-off-embeds-the-whole-face", ["fonts.substitute.subset"], [R + " (Subset false embeds every glyph of the face, ids kept)"], {**PKG, "subset": False}, lib(None, STD[:1]),
             outputs=[{"fonts": {"count": 1, "items": [{"expect": {"has_tag": False, "name_without_tag": "Arial", "program": {"glyph_count": FACES["LiberationSans-Regular"]["glyph_count"], "has_name": False, "advances_match_widths": True}},
                                "boxes": boxes_for("LiberationSans-Regular")}]}}])


def outcomes():
    ttf = docs.cc.font("kit-text.ttf")
    p = Pdf("")
    n1 = docs.simple_font(p, "Arial", widths=widths("LiberationSans-Regular"))
    ff = p.stream("/Length1 %d" % len(ttf), ttf)
    n2 = docs.simple_font(p, "KitText", widths=[fd.adv("A"), fd.adv("B")], descr=f"/FontFile2 {ff} 0 R")
    n3 = docs.simple_font(p, "Verdana", widths=widths("LiberationSans-Regular"))
    p.content = b"BT /F1 10 Tf 10 180 Td (ABab) Tj /F2 10 Tf (AB) Tj /F3 10 Tf (ABab) Tj ET"
    p.resources = f"/Font << /F1 {n1} 0 R /F2 {n2} 0 R /F3 {n3} 0 R >>"
    mixed = p.finish()
    sub_case("entry-outcomes-embedded-already-none", ["fonts.substitute.embed"], [R + " (a PdfSubstituteEntry says per font whether it was Embedded, AlreadyEmbedded or had NoSubstitute, for example Verdana)"], PKG, mixed,
             report={0: {"provider_missing": False, "embedded_count": 1, "entries": [{"base_font": "Arial", "outcome": "Embedded", "substitute": "LiberationSans-Regular"},
                                                                                      {"base_font": "KitText", "outcome": "AlreadyEmbedded"},
                                                                                      {"base_font": "Verdana", "outcome": "NoSubstitute", "substitute": None}]}},
             outputs=[{"fonts": {"count": 3, "items": [{"match": "Arial", "expect": {"has_tag": True, "descriptor": {"file_key": "FontFile2"}}},
                                                       {"match": "Verdana", "expect": {"has_tag": False, "descriptor": {"file_key": None}}}]}}])
    sub_case("type0-without-tounicode-is-not-done", ["fonts.substitute.embed"], [R + " (A Type 0 font is only done when it has a /ToUnicode to map its codes to glyphs)"], PKG,
             docs.type0("00020003", "2 [650] 3 [700]", base="Arial"), report={0: {"embedded_count": 0, "entries": [{"base_font": "Arial", "outcome": "re:^(Refused|NoSubstitute)$"}]}},
             outputs=[{"fonts": {"count": 1, "items": [{"expect": {"descriptor": {"file_key": None}}}]}}])
    # no provider anywhere: nothing is embedded, and the report says why
    sub_case("no-provider-is-reported", ["fonts.substitute.provider"], [R + " (with no provider, each font that names a standard face gets NoFontProvider and the report names the package and the call)"], {}, lib(None, STD[:1]),
             isolate=True, report={0: {"provider_missing": True, "embedded_count": 0, "provider_message": "re:OnePdf.Fonts", "entries": [{"base_font": "Arial", "outcome": "NoFontProvider", "message": "re:OnePdf.Fonts"}]}},
             outputs=[{"fonts": {"count": 1, "items": [{"expect": {"descriptor": {"file_key": None}}}]}}])
    # a provider of the caller's own
    prov = {"do": "provider_setup", "faces": {"Helvetica": {"file": "p"}}}      # Arial is an alias: the library asks for the standard face
    case(SPECS, "substitute/provider-of-the-caller-supplies-the-face", "fonts", ["fonts.substitute.provider", "fonts.provider"], [R, "docs/pdf-fonts.md (font providers)"],
         [prov, {"do": "embed_substitutes", "options": {"provider": "script", "widths": "adjust_program"}}], op=OP, create=False, input_pdf=lib(None, STD[:1]), inputs={"p": TT},
         report={1: {"provider_missing": False, "embedded_count": 1, "entries": [{"base_font": "Arial", "outcome": "Embedded", "substitute": "Helvetica"}],
                     "seen": [{"font_name": "Helvetica", "family": "Helvetica", "standard": "Helvetica", "bold": False, "italic": False, "serif": False, "fixed": False, "symbolic": False, "vertical": False}]}},
         outputs=[{"fonts": {"count": 1, "items": [{"expect": {"has_tag": True, "program": {"has_name": False, "advances_match_widths": True}}, "boxes": {"65": [[round(v / 1000, 4) for v in fd.bounds("A")]], "66": [[round(v / 1000, 4) for v in fd.bounds("B")]]}}]}}])
    case(SPECS, "substitute/provider-set-on-the-document", "fonts", ["fonts.substitute.provider", "fonts.provider.registry"], [R + " (doc.FontProvider is the second way to name a provider)"],
         [{**prov, "on_document": True}, {"do": "embed_substitutes", "options": {}}], op=OP, create=False, input_pdf=lib(None, STD[:1]), inputs={"p": TT}, isolate=True,
         report={1: {"provider_missing": False, "embedded_count": 1, "entries": [{"outcome": "Embedded", "substitute": "Helvetica"}]}}, outputs=[{}])
    # FaceForFont: asked only for fonts the provider has no face for
    case(SPECS, "substitute/caller-face-for-a-font-with-no-substitute", "fonts", ["fonts.substitute.face", "fonts.substitute.embed"], [R + " (A face of your own for fonts with no substitute)"],
         [{"do": "embed_substitutes", "options": {**PKG, "face_for_font": {"Verdana": "c"}}}], op=OP, create=False, input_pdf=mixed, inputs={"c": TT},
         report={0: {"embedded_count": 2, "entries": [{"base_font": "Arial", "outcome": "Embedded", "from_caller": False}, {"base_font": "KitText", "outcome": "AlreadyEmbedded"},
                                                      {"base_font": "Verdana", "outcome": "Embedded", "substitute": "re:KitText", "from_caller": True}],
                     "caller_requests": [{"font_name": "Verdana", "base_font": "Verdana", "bold": False, "italic": False, "serif": False, "fixed": False, "symbolic": False, "composite": False}]}},
         outputs=[{"fonts": {"count": 3, "items": [{"match": "Verdana", "expect": {"has_tag": True, "program": {"has_name": False, "advances_match_widths": True}}}]}}])
    case(SPECS, "substitute/caller-face-with-cff-outlines-is-refused", "fonts", ["fonts.substitute.face"], [R + " (The program must have TrueType outlines, otherwise Refused / UnsupportedProgram)"],
         [{"do": "embed_substitutes", "options": {**PKG, "face_for_font": {"Verdana": "c"}}}], op=OP, create=False, input_pdf=mixed, inputs={"c": "kit-text.otf"},
         report={0: {"entries": [{"base_font": "Arial", "outcome": "Embedded"}, {"base_font": "KitText", "outcome": "AlreadyEmbedded"}, {"base_font": "Verdana", "outcome": "Refused", "failure": "UnsupportedProgram", "from_caller": True}]}},
         outputs=[{}])
    case(SPECS, "substitute/caller-face-restricted-font-is-refused", "fonts", ["fonts.substitute.face"], [R + " (Licensing is the caller's: fsType is checked, nothing else)"],
         [{"do": "embed_substitutes", "options": {**PKG, "face_for_font": {"Verdana": "c"}}}], op=OP, create=False, input_pdf=mixed, inputs={"c": "kit-text-restricted.ttf"},
         report={0: {"entries": [{"base_font": "Arial", "outcome": "Embedded"}, {"base_font": "KitText", "outcome": "AlreadyEmbedded"}, {"base_font": "Verdana", "outcome": "Refused", "failure": "ProgramForbidsEmbedding"}]}},
         outputs=[{}])


def symbol_zapf():
    S, Z = D["symbol"], D["zapf"]

    def sdoc(kind, codes):
        bf = "Symbol" if kind == "symbol" else "ZapfDingbats"
        p = Pdf("")
        fdn = p.add(f"<< /Type /FontDescriptor /FontName /{bf} /Flags 4 {docs.DESCR} >>")
        lo, hi = min(codes), max(codes)
        n = p.add(f"<< /Type /Font /Subtype /Type1 /BaseFont /{bf} /FontDescriptor {fdn} 0 R /FirstChar {lo} /LastChar {hi} /Widths [{' '.join(['600'] * (hi - lo + 1))}] >>")
        p.content = ("BT /F1 12 Tf 10 100 Td <" + "".join("%02X" % c for c in codes) + "> Tj ET").encode()
        p.resources = f"/Font << /F1 {n} 0 R >>"
        return p.finish()

    def symbol_candidates(face_boxes):
        """The box of the character in each face the chain may embed: Noto Sans Math, then Liberation Serif. One subset comes from one face, so
        a character that face has no outline for (space, or a letter only the other face has) is drawn as no outline: `null` is a candidate
        whenever some face of the chain lacks it, and the only one for a character no face has."""
        cands = []
        for v in face_boxes.values():
            if v not in cands:
                cands.append(v)
        return cands

    def one_font(base, boxes, **ex):
        return {"fonts": {"count": 1, "items": [{"match": base, "expect": {"has_tag": True, "name_without_tag": base, "program": {"has_name": False, "advances_match_widths": True}, **ex}, "boxes": boxes}]}}
    greek = [97, 98, 100]                              # alpha beta delta: Noto Sans Math has them
    rows = ["fonts.substitute.embed", "fonts.package.faces"]
    sub_case("symbol-greek-uses-noto-sans-math", rows, [RP, f"{ISO} Annex D.5 (Symbol set and encoding)"], PKG, sdoc("symbol", greek),
             report={0: {"entries": [{"base_font": "Symbol", "outcome": "Embedded", "substitute": "NotoSansMath-Regular", "missing_codes": []}]}},
             outputs=[one_font("Symbol", {str(c): [S[str(c)]["boxes"]["NotoSansMath-Regular"]] for c in greek}, to_unicode={"97": "\u03b1", "98": "\u03b2", "100": "\u03b4"})])
    both = [97, 160]                                   # Euro is not in Noto Sans Math: the first face with every shown character is Liberation Serif
    sub_case("symbol-first-face-with-every-shown-character", rows, [RP + " (for Symbol the first face that has every shown character is used)"], PKG, sdoc("symbol", both),
             report={0: {"entries": [{"base_font": "Symbol", "outcome": "Embedded", "substitute": "LiberationSerif-Regular", "missing_codes": []}]}},
             outputs=[one_font("Symbol", {str(c): [v for v in S[str(c)]["boxes"].values() if v] for c in both})])
    allsym = sorted(int(c) for c in S)
    sub_case("symbol-every-annex-d-code-draws-its-own-character", rows, [RP, f"{ISO} Annex D.5: each code of the Symbol set draws the character the table names"], PKG, sdoc("symbol", allsym),
             outputs=[one_font("Symbol", {c: symbol_candidates(S[c]["boxes"]) for c in S})])
    zshown = [33, 66, 97]                              # in Noto Sans Symbols 2
    sub_case("zapfdingbats-uses-noto-sans-symbols-2", rows, [RP, f"{ISO} Annex D.6 (ZapfDingbats set and encoding)"], PKG, sdoc("zapf", zshown),
             report={0: {"entries": [{"base_font": "ZapfDingbats", "outcome": "Embedded", "substitute": "NotoSansSymbols2-Regular", "missing_codes": []}]}},
             outputs=[one_font("ZapfDingbats", {str(c): [Z[str(c)]["boxes"]["NotoSansSymbols2-Regular"]] for c in zshown})])
    onlyz = [c for c in sorted(int(x) for x in Z) if Z[str(c)]["boxes"]["NotoSansSymbols2-Regular"] is None and Z[str(c)]["boxes"]["NotoSansSymbols-Regular"]][:3]
    sub_case("zapfdingbats-face-with-every-shown-character", rows, [RP + " (the first face that has every shown character: Noto Sans Symbols when Symbols 2 lacks one)"], PKG, sdoc("zapf", onlyz),
             report={0: {"entries": [{"base_font": "ZapfDingbats", "outcome": "Embedded", "missing_codes": []}]}},
             outputs=[one_font("ZapfDingbats", {str(c): [v for v in Z[str(c)]["boxes"].values() if v] for c in onlyz})])
    allz = sorted(int(c) for c in Z)
    miss = [c for c in allz if Z[str(c)]["boxes"]["NotoSansSymbols2-Regular"] is None]
    sub_case("zapfdingbats-codes-no-face-covers-are-reported-missing", rows, [RP, "docs/fonts.md: MissingCodes are the codes the pages show that the substitute has no glyph for, which draw .notdef"], PKG, sdoc("zapf", allz),
             report={0: {"entries": [{"base_font": "ZapfDingbats", "outcome": "Embedded", "substitute": "NotoSansSymbols2-Regular", "missing_codes": miss}]}},
             outputs=[one_font("ZapfDingbats", {str(c): [Z[str(c)]["boxes"]["NotoSansSymbols2-Regular"]] for c in allz if c not in miss})])


def provider_and_package():
    r = "docs/pdf-fonts.md (font providers), docs/fonts.md (Fonts package)"
    ask = lambda *qs: list(qs)  # noqa: E731
    pk = {"do": "provider_find", "provider": "package"}
    case(SPECS, "package/provider-answers-by-name-and-style", "fonts", ["fonts.provider", "fonts.package.register"], [r], [{**pk, "ask": ask(
        {"font_name": "Arial"}, {"standard": "Helvetica-Bold"}, {"font_name": "TimesNewRomanPS-ItalicMT", "family": "TimesNewRoman", "italic": True}, {"font_name": "CourierNewPSMT", "fixed": True}, {"font_name": "Verdana"})}],
         op=OP, create=False, input_pdf=doc(),
         report={0: {"answers": [{"name": "LiberationSans-Regular", "face_index": 0, "length": FACES["LiberationSans-Regular"]["length"], "cache_key": "OnePdf.Fonts/LiberationSans-Regular", "fallbacks": 0, "has_code_point_map": False},
                                 {"name": "LiberationSans-Bold", "length": FACES["LiberationSans-Bold"]["length"]},
                                 {"name": "LiberationSerif-Italic"}, {"name": "LiberationMono-Regular"}, None]}}, outputs=[{}])
    case(SPECS, "package/provider-symbol-answer-carries-fallbacks-and-code-point-map", "fonts", ["fonts.provider", "fonts.package.lookup"], [r, RP],
         [{**pk, "ask": ask({"font_name": "Symbol", "symbolic": True}, {"font_name": "ZapfDingbats", "symbolic": True})}], op=OP, create=False, input_pdf=doc(),
         report={0: {"answers": [{"name": "NotoSansMath-Regular", "fallbacks": 1, "has_code_point_map": True, "mapped": [0x41, 0x61, 0x391, 0x3B1, 0x2022]},
                                 {"name": "NotoSansSymbols2-Regular", "fallbacks": 2}]}}, outputs=[{}])
    case(SPECS, "provider/caller-provider-sees-the-request", "fonts", ["fonts.provider"], [r + " (a request describes name, family, flags and ordering)"],
         [{"do": "provider_setup", "faces": {"Gothic": {"file": "p"}}}, {"do": "provider_find", "provider": "script", "ask": [
             {"font_name": "Gothic-BoldItalic", "family": "Gothic", "bold": True, "italic": True, "serif": True, "fixed": False, "symbolic": False, "vertical": True, "ordering": "Japan1"}, {"font_name": "Missing"}]}],
         op=OP, create=False, input_pdf=doc(), inputs={"p": TT}, report={1: {"answers": [{"name": "Gothic", "cache_key": "kit:Gothic"}, None], "seen": [
             {"font_name": "Gothic-BoldItalic", "family": "Gothic", "ordering": "Japan1", "bold": True, "italic": True, "serif": True, "fixed": False, "symbolic": False, "vertical": True}, {"font_name": "Missing"}]}}, outputs=[{}])
    case(SPECS, "provider/caller-provider-answers-with-face-and-cache-key", "fonts", ["fonts.provider"], [r + " (PdfSubstituteFont: bytes, name, cache key, face index)"],
         [{"do": "provider_setup", "faces": {"Gothic": {"file": "p"}}}, {"do": "provider_find", "provider": "script", "ask": [{"font_name": "Gothic"}, {"family": "Gothic"}]}], op=OP, create=False, input_pdf=doc(), inputs={"p": TT},
         report={1: {"answers": [{"name": "Gothic", "cache_key": "kit:Gothic", "face_index": 0, "length": 3172, "fallbacks": 0, "has_code_point_map": False}, {"name": "Gothic", "cache_key": "kit:Gothic"}]}}, outputs=[{}])
    # registry (the process-wide chain): isolated, system fonts off so the answers do not depend on the machine
    off = {"do": "provider_state", "set_system_fonts": False}
    case(SPECS, "provider/registry-system-fonts-switch", "fonts", ["fonts.provider.registry"], [r + " (UseSystemFonts defaults to true; false makes the chain independent of the machine's fonts)"],
         [{"do": "provider_state"}, {**off, "ask": [{"font_name": "Arial"}]}], op=OP, create=False, input_pdf=doc(), isolate=True,
         report={0: {"use_system_fonts": True, "default_is_null": False, "document_provider_null": True}, 1: {"use_system_fonts_after": False, "answers": [None]}}, outputs=[{}])
    case(SPECS, "provider/registry-register-adds-a-provider-behind-system-fonts", "fonts", ["fonts.provider.registry", "fonts.package.register"], [r + " (Register adds a provider to the process-wide chain; twice has no effect)"],
         [{**off, "register_package": True, "ask": [{"font_name": "Arial"}, {"font_name": "Verdana"}]}, {"do": "provider_state", "register_package": True, "ask": [{"font_name": "Arial"}]}],
         op=OP, create=False, input_pdf=doc(), isolate=True,
         report={0: {"answers": [{"name": "LiberationSans-Regular"}, None]}, 1: {"answers": [{"name": "LiberationSans-Regular", "cache_key": "OnePdf.Fonts/LiberationSans-Regular"}]}}, outputs=[{}])
    case(SPECS, "provider/registered-provider-serves-embedding", "fonts", ["fonts.provider.registry", "fonts.substitute.provider"], [R + " (a registered provider is found by EmbedSubstituteFonts without naming it)"],
         [{**off, "register_package": True}, {"do": "embed_substitutes", "options": {}}], op=OP, create=False, input_pdf=lib(None, STD[:1]), isolate=True,
         report={1: {"provider_missing": False, "embedded_count": 1, "entries": [{"base_font": "Arial", "outcome": "Embedded", "substitute": "LiberationSans-Regular"}]}}, outputs=[{"fonts": fonts_expect(STD[:1])}])
    names = [f"Liberation{fam}-{st}" for fam in ("Sans", "Serif", "Mono") for st in ("Regular", "Bold", "Italic", "BoldItalic")] + ["NotoSansMath-Regular", "NotoSansSymbols2-Regular", "NotoSansSymbols-Regular"]
    fam = lambda n: {"Sans": "Liberation Sans", "Serif": "Liberation Serif", "Mono": "Liberation Mono"}.get(n.split("-")[0][10:], {"NotoSansMath": "Noto Sans Math", "NotoSansSymbols2": "Noto Sans Symbols 2", "NotoSansSymbols": "Noto Sans Symbols"}.get(n.split("-")[0]))  # noqa: E731
    faces = [{"name": n, "family": fam(n), "bold": "Bold" in n, "italic": "Italic" in n, "length": FACES[n]["length"], "stream_length": FACES[n]["length"], "magic": "00010000", "sha256": FACES[n]["sha256"], "rights": "Installable"} for n in names]
    case(SPECS, "package/faces-are-the-upstream-releases-byte-for-byte", "fonts", ["fonts.package.faces", "fonts.package.register"], [RP + " (the fonts ship byte-for-byte; each OFL notice with them)",
         "Liberation Fonts 2.1.5, Noto Sans Math 3.000, Noto Sans Symbols 2 2.008, Noto Sans Symbols 2.003 (unhinted TrueType builds)"], [{"do": "package"}], op=OP, create=False, input_pdf=doc(),
         report={0: {"name": "OnePdf.Fonts", "faces": faces, "standard_names": ["Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique", "Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique",
                                                                              "Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic", "Symbol", "ZapfDingbats"]}}, outputs=[{}])
    find = ["Helvetica", "Helvetica-BoldOblique", "Arial", "ArialMT", "Arial-BoldMT", "Arial,Bold", "Arial-ItalicMT", "Arial-BoldItalicMT", "Times-Roman", "TimesNewRoman", "TimesNewRomanPS-BoldMT", "Courier",
            "Courier-Oblique", "CourierNew", "CourierNewPSMT", "Symbol", "ZapfDingbats", "ABCDEF+Arial", "arial", "Verdana", "Arial-Black"]
    face = {"Helvetica": "LiberationSans-Regular", "Helvetica-BoldOblique": "LiberationSans-BoldItalic", "Arial": "LiberationSans-Regular", "ArialMT": "LiberationSans-Regular", "Arial-BoldMT": "LiberationSans-Bold", "Arial,Bold": "LiberationSans-Bold",
            "Arial-ItalicMT": "LiberationSans-Italic", "Arial-BoldItalicMT": "LiberationSans-BoldItalic", "Times-Roman": "LiberationSerif-Regular", "TimesNewRoman": "LiberationSerif-Regular", "TimesNewRomanPS-BoldMT": "LiberationSerif-Bold",
            "Courier": "LiberationMono-Regular", "Courier-Oblique": "LiberationMono-Italic", "CourierNew": "LiberationMono-Regular", "CourierNewPSMT": "LiberationMono-Regular", "Symbol": "NotoSansMath-Regular", "ZapfDingbats": "NotoSansSymbols2-Regular",
            "ABCDEF+Arial": "LiberationSans-Regular", "arial": "LiberationSans-Regular"}
    chains = {"Symbol": ["NotoSansMath-Regular", "LiberationSerif-Regular"], "ZapfDingbats": ["NotoSansSymbols2-Regular", "NotoSansMath-Regular", "NotoSansSymbols-Regular"]}
    found = [{"name": n, "found": n in face, "face": face.get(n), "chain": chains.get(n, [face[n]] if n in face else [])} for n in find]
    remap_in = [0x41, 0x3B1, 0x2022, 0xF8E6, 0xF8E7, 0xF8EB, 0xF8FE, 0xF6DA, 0xF8E8]
    # Adobe's private-use code points for the Symbol pieces name characters Unicode places in Miscellaneous Technical (U+239B..U+23AE, U+23D0) and the sans/serif registered signs
    remap_out = [0x41, 0x3B1, 0x2022, 0x23D0, 0x23AF, 0x239B, 0x23AD, 0xAE, 0xAE]
    case(SPECS, "package/lookup-by-base-font-name-and-symbol-remap", "fonts", ["fonts.package.lookup"], [RP, f"{ISO} Annex D.5; Unicode charts, Miscellaneous Technical (U+2300 block)"],
         [{"do": "package", "find": find, "remap": remap_in}], op=OP, create=False, input_pdf=doc(), report={0: {"found": found, "remapped": remap_out}}, outputs=[{}])


def build():
    standard_faces()
    outcomes()
    symbol_zapf()
    provider_and_package()


def cases():
    SPECS.clear()
    build()
    return list(SPECS)
