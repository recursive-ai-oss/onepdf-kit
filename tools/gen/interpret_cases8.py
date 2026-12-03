"""Interpretation cases, eighth part: TrueType fonts whose composite glyph is placed by the glyph's own program.

The fonts are built by interpret_fonts_make.py (tricky): glyph `C` is `A` plus `B` with `B` at offset (0, 0) in the glyph record, and
the composite's program moves the points of `B` up by 400 font units (TrueType instruction set: SVTCA[y], SLOOP, SHPIX). A
library that recognises such a font by its names runs the program at one pixel per font unit and so draws `B` 400 units
higher; any other font is read without running font code and draws `B` at the recorded offset.
"""

from __future__ import annotations

from pathlib import Path

FONTS = Path(__file__).resolve().parents[2] / "suites" / "interpret" / "fonts"
A = [(50, 0), (550, 0), (550, 700), (50, 700)]
B = [(100, 0), (300, 0), (300, 200), (100, 200)]


def em(pts):
    return [[x / 1000.0, y / 1000.0] for x, y in pts]


def build(m) -> None:
    limits(m)
    Pdf, add = m.Pdf, m.add
    doc = ("library docs (pdf-fonts, Tricky TrueType fonts): fonts whose composite glyphs are placed by their own instructions are recognised by the "
           "name table (family, full or PostScript name starting with mingliu, pmingliu, dfkaisb or dfkaishu, case and punctuation ignored) and run at one "
           "pixel per font unit; every other font is read without running font code; a failing program falls back to the plain outline")
    spec = "TrueType instruction set (OpenType specification): SVTCA, SLOOP, SHPIX; composite glyph records (glyf table)"
    for cid, fname, moved, why in [
        ("tricky/family-name", "kit-tricky-mingliu.ttf", True, "name ID 1 is MingLiU"),
        ("tricky/full-name", "kit-tricky-pmingliu-fullname.ttf", True, "name ID 4 is PMingLiU Regular"),
        ("tricky/postscript-name", "kit-tricky-dfkai-psname.ttf", True, "name ID 6 is DFKaiShu-SB-Estd-BF"),
        ("tricky/typographic-family", "kit-tricky-dfkai-typographic.ttf", True, "name ID 16 is DFKai-SB"),
        ("tricky/no-font-programs", "kit-tricky-no-font-programs.ttf", True, "recognised by name alone: the font has no fpgm, prep or cvt table, only the glyph's own program"),
        ("tricky/not-recognised", "kit-tricky-control.ttf", False, "the same program in a font named KitSans is never run"),
        ("tricky/failing-program", "kit-tricky-failing-program.ttf", False, "a program that fails (SHPIX on an empty stack) falls back to the plain outline"),
    ]:
        pdf = Pdf()
        ff = pdf.stream("", (FONTS / fname).read_bytes())
        fd = pdf.add(f"<< /Type /FontDescriptor /FontName /KitMing /Flags 32 /FontBBox [0 0 600 800] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 /FontFile2 {ff} 0 R >>")
        f1 = pdf.add(f"<< /Type /Font /Subtype /TrueType /BaseFont /KitMing /FirstChar 65 /LastChar 67 /Widths [600 600 600] /FontDescriptor {fd} 0 R /Encoding /WinAnsiEncoding >>")
        pdf.content = b"BT /F1 20 Tf 10 150 Td (CAC) Tj ET\n"
        pdf.resources = f"/Font << /F1 {f1} 0 R >>"
        b = [(x, y + 400) for x, y in B] if moved else B
        comp = {"code": 67, "gid": 3, "contours": [em(A), em(b)]}
        exp = [comp, {"code": 65, "gid": 1, "contours": [em(A)]}, comp]
        add(cid, "interpret.font.tricky", [doc + f" ({why})", spec], pdf, args={"outlines": True},
            expect_extra={"outlines": exp, "outlines_unordered": True, **({"warnings": {"min": 1}} if cid.endswith("failing-program") else {})})


LIMIT_OPS = 1 << 24


def limits(m) -> None:
    """The operator limit: 2^24 content operators on a page, written as `n` operators (end the path, paint nothing) in four streams
    that stay under the decoded-size checks, followed by a path that is painted only if the operators past the limit still run."""
    Pdf, add = m.Pdf, m.add

    ref = ["library docs: PdfLimits.MaxOperatorsPerPage (2^24 by default) bounds the content operators of one page; past it the page is refused with a limit "
           "error or, leniently, the rest is skipped with a diagnostic"]
    pdf = Pdf()
    pdf.contents = []
    per = (LIMIT_OPS - 2) // 4
    for c in (per, per, per, LIMIT_OPS - 2 - 3 * per):
        pdf.contents.append(pdf.stream("", b"n\n" * c, flate=True))
    pdf.contents.append(pdf.stream("", b"0 0 1 rg 10 10 50 50 re f\n"))
    add("limits/operator-count-over", "interpret.limits", ref, pdf, expect_extra={"also_error": "limit", "warnings": {"min": 0}})
    pdf = Pdf()
    pdf.contents = []
    per = (LIMIT_OPS - 3) // 4
    for c in (per, per, per, LIMIT_OPS - 3 - 3 * per):
        pdf.contents.append(pdf.stream("", b"n\n" * c, flate=True))
    pdf.contents.append(pdf.stream("", b"0 0 1 rg 10 10 50 50 re f\n"))
    add("limits/operator-count-at-limit", "interpret.limits", ref[:1] + ["a page with exactly 2^24 operators is within the limit"], pdf)
