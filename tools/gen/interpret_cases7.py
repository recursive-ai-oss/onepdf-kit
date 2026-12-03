"""Interpretation cases, seventh part: Type 1 and CFF font programs written byte by byte (gen/interpret_fonts2.py).

The expected outline of every glyph is computed by the reference charstring interpreters of that module from the same token
lists that were assembled into the font, so it follows the operator semantics of the font formats, never a library.
"""

from __future__ import annotations

from gen import interpret_fonts2 as F

S32 = "ISO 32000-2"
T1 = "Adobe Type 1 Font Format"
CFF = "Adobe Technical Note 5176 (CFF), Technical Note 5177 (Type 2 charstrings)"


def em(contours):
    out = []
    for c in contours:
        c = [(x, y) for x, y in c]
        if len(c) > 1 and c[-1] == c[0]:
            c = c[:-1]
        out.append([[x / 1000.0, y / 1000.0] for x, y in c])
    return out


def descriptor(pdf, name, flags, ff_key, ff, extra=""):
    return pdf.add(f"<< /Type /FontDescriptor /FontName /{name} /Flags {flags} /FontBBox [0 0 1300 900] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 /{ff_key} {ff} 0 R {extra} >>")


def t1_glyphs():
    g = {
        ".notdef": [0, 500, "hsbw", "endchar"],
        "A": [0, 600, "hsbw", 50, 500, "hstem", 50, 100, 200, 100, 350, 100, "vstem3", "dotsection", 50, 0, "rmoveto", 500, "hlineto", 700, "vlineto", -500, "hlineto", "closepath", "endchar"],
        "acute": [100, 300, "hsbw", 0, 0, "rmoveto", 100, "hlineto", 100, "vlineto", -100, "hlineto", "closepath", "endchar"],
        "Aacute": [0, 600, "hsbw", 100, 250, 600, 65, 194, "seac"],
        "F": [0, 700, "hsbw", 100, 100, "rmoveto", 400, "hlineto", 1, "callsubr", 0, 200, "rmoveto", 2, "callsubr", 20, -150, "rmoveto", 2, "callsubr",
              10, 60, "rmoveto", 2, "callsubr", -20, 90, "rmoveto", 2, "callsubr", 20, 90, "rmoveto", 2, "callsubr", -10, 60, "rmoveto", 2, "callsubr",
              -20, 50, "rmoveto", 2, "callsubr", 50, 500, 500, 0, "callsubr", -400, "hlineto", "closepath", "endchar"],
        "S": [0, 500, "hsbw", 100, 0, "rmoveto", 6, "callsubr", -300, "hlineto", "closepath", "endchar"],
        "H": [0, 600, "hsbw", 0, 50, "hstem", 50, 50, "rmoveto", 200, "hlineto", 4, 1, 3, "callothersubr", "pop", "callsubr", 200, "vlineto", -200, "hlineto", "closepath", "endchar"],
        "W": [0, 1300, "hsbw", 0, 0, "rmoveto", 1200, "hlineto", 300, "vlineto", -1200, "hlineto", "closepath", "endchar"],
        "D": [0, 600, "hsbw", 100, 100, "rmoveto", 800, 2, "div", "hlineto", 900, 3, "div", "vlineto", -400, "hlineto", "closepath", "endchar"],
        "Y": [50, 20, 700, 0, "sbw", 100, 100, "rmoveto", 300, "hlineto", 300, "vlineto", -300, "hlineto", "closepath", "endchar"],
        "O": [0, 700, "hsbw", 350, 0, "rmoveto", 150, 100, 100, 100, "hvcurveto", 100, -100, 100, -150, "vhcurveto", -150, -100, -100, -100, "hvcurveto",
              -100, 100, -100, 150, "vhcurveto", "closepath", "endchar"],
        "Q": [0, 700, "hsbw", 100, 0, "rmoveto", 200, 0, 100, 100, 0, 200, "rrcurveto", -300, "hlineto", "closepath", "endchar"],
    }
    subrs = {0: [3, 0, "callothersubr", "pop", "pop", "setcurrentpoint", "return"], 1: [0, 1, "callothersubr", "return"], 2: [0, 2, "callothersubr", "return"],
             3: ["return"], 4: [100, 50, "vstem", "return"], 6: [300, "hlineto", 7, "callsubr", "return"], 7: [400, "vlineto", "return"]}
    return g, subrs


T1_ADV = {"A": 600, "Aacute": 600, "F": 700, "S": 500, "H": 600, "W": 1300, "D": 600, "Y": 700, "O": 700, "Q": 700, "acute": 300}
T1_ENC = {1: "A", 2: "Aacute", 3: "F", 4: "S", 5: "H", 6: "W", 7: "D", 8: "Y", 9: "O", 10: "Q", 11: "acute"}


def build(m) -> None:
    Pdf, add = m.Pdf, m.add
    g, subrs = t1_glyphs()
    interp = F.T1Interp(g, subrs)
    outs = {n: em(interp.run(n)) for n in g}
    codes = sorted(T1_ENC)
    widths = [T1_ADV[T1_ENC[c]] for c in codes]
    show = bytes(codes).hex()

    def t1case(cid, rows, refs, name, **kw):
        font, (l1, l2, l3) = F.type1_font(name, g, subrs, **kw.pop("fkw"))
        pdf = Pdf()
        ff = pdf.stream(f"Length1 {l1} /Length2 {l2} /Length3 {l3}", font)
        fd = descriptor(pdf, name, 4, "FontFile", ff)
        enc = kw.pop("pdf_encoding", "")
        f1 = pdf.add(f"<< /Type /Font /Subtype /Type1 /BaseFont /{name} /FirstChar 1 /LastChar 11 /Widths [{' '.join(str(w) for w in widths)}] /FontDescriptor {fd} 0 R {enc} >>")
        pdf.content = f"BT /F1 20 Tf 10 150 Td <{show}> Tj ET\n".encode()
        pdf.resources = f"/Font << /F1 {f1} 0 R >>"
        exp = [{"code": c, "contours": outs[T1_ENC[c]]} for c in codes]
        add(cid, rows, refs, pdf, mask=["glyph_ids"] + (["unicode"] if not enc else []), args={"outlines": True}, expect_extra={"outlines": exp, "outlines_unordered": True})

    diffs = "/Encoding << /Type /Encoding /Differences [1 " + " ".join(f"/{T1_ENC[c]}" for c in codes) + "] >>"
    t1case("font/type1-pfb-seac-flex-hints", "interpret.font.type1",
           [f"{T1} 6.4 (seac), 8.3 (flex through OtherSubrs 0, 1 and 2), 8.4 (hint replacement, OtherSubr 3), 6.2 (hsbw, sbw, div, curve operators, Subrs),  PFB segment headers",
            f"{S32} 9.9 (embedded font programs)"], "KitType1B", fkw={"encoding": T1_ENC, "pfb": True}, pdf_encoding=diffs)
    t1case("font/type1-builtin-encoding-hex-eexec", "interpret.font.type1",
           [f"{T1} 7.2 (the /Encoding array of the program), 7.3 (eexec in hexadecimal form), 6.2 (lenIV 0: charstrings without random bytes)",
            f"{S32} 9.6.5 (a simple font without /Encoding uses the program's built-in encoding)"], "KitType1C",
           fkw={"encoding": T1_ENC, "hexeexec": True, "lenIV": 0})
    cff_cases(m)


# ------------------------------------------------------------------ CFF


def cff_cases(m) -> None:
    Pdf, add = m.Pdf, m.add
    # ---- simple CFF fonts: charset formats, encodings and supplements, every path operator
    glyphs = {
        ".notdef": ["endchar"],
        "A": [50, 500, "hstemhm", 100, 100, "vstemhm", "hintmask", b"\xc0", 50, 0, "rmoveto", 500, "hlineto", 700, "vlineto", -500, "hlineto", "endchar"],
        "acute": [100, 0, "rmoveto", 100, "hlineto", 100, "vlineto", -100, "hlineto", "endchar"],
        "Aacute": [150, 600, 65, 194, "endchar"],
        "R": [100, 0, "rmoveto", 200, 0, 100, 100, 0, 200, 100, 50, "rcurveline", "endchar"],
        "H": [100, 100, "rmoveto", 30, 100, 40, 50, 60, "hhcurveto", 20, 10, 30, 40, 50, 60, 70, 80, "hhcurveto", -400, "hlineto", "endchar"],
        "V": [100, 100, "rmoveto", 10, 100, 40, 50, 60, "vvcurveto", 400, 0, "rlineto", "endchar"],
        "Z": [100, 0, "rmoveto", 100, 100, 100, 100, "hvcurveto", 100, -100, 100, -100, 50, "vhcurveto", "endchar"],
        "X": [100, 0, "rmoveto", 300, "hlineto", 100, 50, 60, 70, 80, 90, 10, 20, "rlinecurve", "endchar"],
        "L": [100, 100, "rmoveto", 5, 500, 40, 50, 60, 70, 80, 90, 10, 20, 30, 40, 50, "flex", 50, "hlineto", "endchar"],
        "T": [100, 100, "rmoveto", 40, 50, 60, 70, 80, 90, 100, "hflex", 100, "vlineto", "endchar"],
        "U": [0, 0, "rmoveto", -107, "callsubr", -107, "callgsubr", 100, "hlineto", "endchar"],
        "W": [0, 0, "rmoveto", 300, 0, "rlineto", 0, 400, "rlineto", "endchar"],
    }
    lsubrs = [[200, "hlineto", "return"]] + [["return"]] * 3
    lsubrs[0] = [200, "hlineto", "return"]
    gsub = [[300, "vlineto", "return"]]
    # subrs: call index = subr number - bias (107 for fewer than 1240 subrs); "-107 callsubr" is subr 0
    adv = {n: w for n, w in zip(glyphs, [500, 600, 300, 600, 700, 700, 700, 700, 700, 700, 700, 500, 800])}
    # the interpreter runs the same tokens
    for variant, (cfmt, efmt, sup) in {"charset0-encoding0-supplement": (0, 0, {200: "acute"}), "charset1-encoding1": (1, 1, None), "charset2-encoding0": (2, 0, None)}.items():
        names = list(glyphs)
        encoding = {1: "A", 2: "Aacute", 3: "R", 4: "H", 5: "V", 6: "Z", 7: "X", 8: "L", 9: "T", 10: "U", 11: "W"}
        if variant.endswith("encoding1"):
            encoding = {1: "A", 2: "acute", 3: "Aacute", 4: "R", 5: "H", 6: "V", 7: "Z", 8: "X", 9: "L", 10: "T", 11: "U", 12: "W"}
        data = F.cff_font("KitCFF", glyphs, adv, encoding=encoding, enc_format=efmt, supplement=sup, charset_format=cfmt, gsubrs=gsub,
                          local_subrs={"default": 500, "nominal": 600, "subrs": lsubrs})
        interp = F.T2Interp(glyphs, gsub, lambda n: lsubrs)
        pdf = Pdf()
        ff = pdf.stream("Subtype /Type1C", data)
        fd = descriptor(pdf, "KitCFF", 4, "FontFile3", ff)
        codes = sorted(encoding) + ([200] if sup else [])
        widths = " ".join(str(adv[encoding[c]]) if c in encoding else "300" for c in range(1, max(codes) + 1))
        f1 = pdf.add(f"<< /Type /Font /Subtype /Type1 /BaseFont /KitCFF /FirstChar 1 /LastChar {max(codes)} /Widths [{widths}] /FontDescriptor {fd} 0 R >>")
        pdf.content = f"BT /F1 20 Tf 10 150 Td <{bytes(codes).hex()}> Tj ET\n".encode()
        pdf.resources = f"/Font << /F1 {f1} 0 R >>"
        exp = []
        for c in codes:
            n = encoding.get(c) or sup[c]
            e = {"code": c, "contours": em(interp.run(n))}
            if n in names:
                e["gid"] = names.index(n)
            exp.append(e)
        add(f"font/cff-simple-{variant}", "interpret.font.cff",
            [f"{CFF}: charset formats 0, 1 and 2, encoding formats 0 and 1 with supplements (the program's built-in encoding is used when the font has no /Encoding), "
             "Type 2 path operators, hintmask, flex and hflex, local and global subroutines with bias, the four-argument endchar",
             f"{S32} 9.6.5, 9.9"], pdf, mask=["glyph_ids", "unicode"], args={"outlines": True}, expect_extra={"outlines": exp, "outlines_unordered": True})
    # ---- CID-keyed CFF: charset gives CIDs, FDSelect picks the private dictionary (and so the local subroutines and widths)
    cglyphs = {
        ".notdef": ["endchar"],
        "g1": [100, 0, "rmoveto", -107, "callsubr", "endchar"],
        "g2": [100, 0, "rmoveto", -107, "callsubr", "endchar"],
        "g3": [100, 0, "rmoveto", -107, "callsubr", 50, "hlineto", "endchar"],
        "g4": [100, 0, "rmoveto", -106, "callsubr", "endchar"],
        "g5": [0, 0, "rmoveto", -107, "callgsubr", "endchar"],
    }
    cadv = {"g1": 600, "g2": 700, "g3": 800, "g4": 500, "g5": 500}
    cadv[".notdef"] = 500
    fds = [{"default": 600, "nominal": 500, "subrs": [[200, "hlineto", 300, "vlineto", -200, "hlineto", "return"], ["return"]]},
           {"default": 500, "nominal": 400, "subrs": [[100, "hlineto", 100, 100, "rlineto", -200, 0, "rlineto", "return"], [250, "vlineto", 100, "hlineto", "return"]]}]
    gsub = [[400, "hlineto", 400, "vlineto", -400, "hlineto", "return"]]
    cids = {"g1": 5, "g2": 6, "g3": 100, "g4": 101, "g5": 7}
    fdof = {".notdef": 0, "g1": 0, "g2": 0, "g3": 1, "g4": 1, "g5": 1}
    for variant, (cfmt, sel) in {"fdselect3-charset2": (2, 3), "fdselect0-charset0": (0, 0), "fdselect3-charset1": (1, 3)}.items():
        data = F.cff_font("KitCID", cglyphs, cadv, cid=("Adobe", "Identity", 0), cids=cids, charset_format=cfmt, fdselect_format=sel, gsubrs=gsub, fds=fds, fd_of=fdof)
        interp_of = {n: F.T2Interp(cglyphs, gsub, lambda nn, fo=fdof: fds[fo[nn]]["subrs"]) for n in cglyphs}
        pdf = Pdf()
        ff = pdf.stream("Subtype /CIDFontType0C", data)
        fd = descriptor(pdf, "KitCID", 4, "FontFile3", ff)
        order = [5, 6, 7, 100, 101, 9]
        w = "/W [5 [600 700 500] 100 [800 500]]"
        f1 = pdf.add(f"<< /Type /Font /Subtype /Type0 /BaseFont /KitCID /Encoding /Identity-H /DescendantFonts [<< /Type /Font /Subtype /CIDFontType0 /BaseFont /KitCID "
                     f"/CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor {fd} 0 R /DW 400 {w} >>] >>")
        pdf.content = f"BT /F1 20 Tf 10 150 Td <{''.join(f'{c:04x}' for c in order)}> Tj ET\n".encode()
        pdf.resources = f"/Font << /F1 {f1} 0 R >>"
        gname = {v: k for k, v in cids.items()}
        names = list(cglyphs)
        exp = []
        for c in order:
            if c in gname:
                n = gname[c]
                exp.append({"code": c, "gid": names.index(n), "contours": em(interp_of[n].run(n))})
            else:
                exp.append({"code": c, "contours": None})        # a CID the charset does not list draws .notdef
        add(f"font/cff-cid-{variant}", "interpret.font.cff",
            [f"{CFF}: CID-keyed fonts (ROS, CIDCount, FDArray, FDSelect formats 0 and 3, charset formats 0, 1 and 2 giving CIDs), the private dictionary of the glyph's "
             "font dictionary supplies its local subroutines",
             f"{S32} 9.7.4.2 (the CID of a CIDFontType0 font with a CID-keyed CFF program is looked up in the charset)"], pdf, mask=["glyph_ids", "unicode"],
            args={"outlines": True}, expect_extra={"outlines": exp})
