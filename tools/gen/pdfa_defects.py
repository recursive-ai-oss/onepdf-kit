"""Single-defect inputs for the pdfa and convert suites: each function takes a `B` (pdfa_common) and breaks exactly one thing.

The clause that each defect breaks is named by the case, from ISO 19005-2 (part 3 uses the same numbers), and confirmed on the input by veraPDF.
"""

from __future__ import annotations

from . import enc
from .pdfa_common import B, ID, TEXT, icc_rgb


def lzw_stream(b: B) -> None:
    """A form XObject whose content is LZW-coded (ISO 19005-2 6.1.7.2)."""
    data = enc.lzw_encode(b"0.8 g 72 600 50 20 re f")
    n = b.p.stream("/Type /XObject /Subtype /Form /BBox [0 0 612 792] /Filter /LZWDecode", data)
    b.res["XObject"] = f"<< /Fm1 {n} 0 R >>"
    b.content += " /Fm1 Do"


def inline_lzw(b: B) -> None:
    """An inline image with the LZW filter (ISO 19005-2 6.1.10)."""
    data = enc.lzw_encode(bytes([128]))
    b.content += " q 20 0 0 20 72 600 cm BI /W 1 /H 1 /CS /G /BPC 8 /F /LZW ID " + data.decode("latin-1") + " EI Q"


def deep_q(b: B) -> None:
    """Graphics state nested 29 deep (ISO 19005-2 6.1.13: at most 28)."""
    b.content += " " + "q " * 29 + "Q " * 29


def unknown_operator(b: B) -> None:
    b.content += " 1 2 kitop"


def cmyk(b: B) -> None:
    """DeviceCMYK with an RGB output intent (ISO 19005-2 6.2.4.3)."""
    b.content += " 0 0 0 1 k 72 600 100 20 re f"


def transfer(b: B) -> None:
    """An ExtGState with /TR (ISO 19005-2 6.2.5)."""
    g = b.p.add("<< /Type /ExtGState /TR << /FunctionType 2 /Domain [0 1] /N 1 >> >>")
    b.res["ExtGState"] = f"<< /G1 {g} 0 R >>"
    b.content = "/G1 gs " + b.content


def blend(b: B) -> None:
    """A blend mode that is not in the list of ISO 32000-1 11.3.5 (ISO 19005-2 6.2.10)."""
    g = b.p.add("<< /Type /ExtGState /BM /KitBlend >>")
    b.res["ExtGState"] = f"<< /G1 {g} 0 R >>"
    b.content = "/G1 gs " + b.content


def interpolate(b: B) -> None:
    """An image with /Interpolate true (ISO 19005-2 6.2.8)."""
    n = b.p.stream("/Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 /Interpolate true", bytes([128]))
    b.res["XObject"] = f"<< /Im1 {n} 0 R >>"
    b.content += " q 20 0 0 20 72 600 cm /Im1 Do Q"


def hidden_annotation(b: B) -> None:
    """A hidden annotation (ISO 19005-2 6.3.2: Hidden must be clear)."""
    ap = b.p.stream("/Type /XObject /Subtype /Form /BBox [0 0 50 20]", "0.5 g 0 0 50 20 re f")
    b.annot(f"<< /Type /Annot /Subtype /Square /Rect [72 600 122 620] /F 6 /AP << /N {ap} 0 R >> >>")


def no_print_flag(b: B) -> None:
    """A square annotation with an appearance but no Print flag (ISO 19005-2 6.3.2)."""
    ap = b.p.stream("/Type /XObject /Subtype /Form /BBox [0 0 50 20]", "0.5 g 0 0 50 20 re f")
    b.annot(f"<< /Type /Annot /Subtype /Square /Rect [72 600 122 620] /F 0 /AP << /N {ap} 0 R >> >>")


def no_appearance(b: B) -> None:
    """A square annotation with the Print flag and no appearance stream (ISO 19005-2 6.3.3)."""
    b.annot("<< /Type /Annot /Subtype /Square /Rect [72 600 122 620] /F 4 /C [1 0 0] /BS << /W 2 >> >>")


def javascript(b: B) -> None:
    """A link annotation with a JavaScript action (ISO 19005-2 6.5.1)."""
    b.annot("<< /Type /Annot /Subtype /Link /Rect [72 600 122 620] /F 4 /Border [0 0 0] /A << /S /JavaScript /JS (app.alert\\(1\\)) >> >>")


def launch(b: B) -> None:
    b.annot("<< /Type /Annot /Subtype /Link /Rect [72 600 122 620] /F 4 /Border [0 0 0] /A << /S /Launch /F (calc.exe) >> >>")


def embedded_file(b: B) -> None:
    """An embedded file in the name tree (ISO 19005-2 6.8: allowed only if it is itself PDF/A, and part 2 files are not checked by the library)."""
    f = b.p.stream("/Type /EmbeddedFile /Subtype /text#2Fplain", "kit")
    fs = b.add(f"<< /Type /Filespec /F (a.txt) /UF (a.txt) /EF << /F {f} 0 R >> >>")
    b.cat["Names"] = f"<< /EmbeddedFiles << /Names [(a.txt) {fs} 0 R] >> >>"


def oc_as(b: B) -> None:
    """An optional-content configuration with /AS (ISO 19005-2 6.9)."""
    g = b.add("<< /Type /OCG /Name (Layer) >>")
    b.cat["OCProperties"] = f"<< /OCGs [{g} 0 R] /D << /Name (Default) /AS [<< /Event /View /OCGs [{g} 0 R] /Category [/View] >>] >> >>"


def need_appearances(b: B) -> None:
    b.cat["AcroForm"] = "<< /Fields [] /NeedAppearances true >>"


def no_id(b: B) -> None:
    b.id_hex = None


def bad_xobject_alternates(b: B) -> None:
    ap = b.p.stream("/Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 /Alternates []", bytes([128]))
    b.res["XObject"] = f"<< /Im1 {ap} 0 R >>"
    b.content += " q 20 0 0 20 72 600 cm /Im1 Do Q"


def rendering_intent(b: B) -> None:
    b.content = "/KitIntent ri " + b.content


def halftone(b: B) -> None:
    g = b.p.add("<< /Type /ExtGState /HTP /KitHalftone >>")
    b.res["ExtGState"] = f"<< /G1 {g} 0 R >>"
    b.content = "/G1 gs " + b.content


def type3_font(b: B) -> None:
    """A Type 3 font is allowed in PDF/A (its glyphs are drawn by content); it is here to show the check does not refuse it."""
    cp = b.p.stream("", "500 0 d0 0 0 400 700 re f")
    f = b.add(f"<< /Type /Font /Subtype /Type3 /FontBBox [0 0 500 700] /FontMatrix [0.001 0 0 0.001 0 0] /CharProcs << /a {cp} 0 R >> "
              f"/Encoding << /Type /Encoding /Differences [97 /a] >> /FirstChar 97 /LastChar 97 /Widths [500] /Resources << >> >>")
    b.font_res["F2"] = f"{f} 0 R"
    b.content += " BT /F2 12 Tf 72 650 Td (a) Tj ET"


# defect name -> (builder, ISO 19005-2 clause that the defect breaks)
DEFECTS = {
    "lzw-stream": (lzw_stream, "6.1.7.2"),
    "inline-lzw": (inline_lzw, "6.1.10"),
    "q-nesting": (deep_q, "6.1.13"),
    "unknown-operator": (unknown_operator, "6.2.2"),
    "cmyk-without-intent": (cmyk, "6.2.4.3"),
    "transfer-function": (transfer, "6.2.5"),
    "blend-mode": (blend, "6.2.10"),
    "interpolate": (interpolate, "6.2.8"),
    "hidden-annotation": (hidden_annotation, "6.3.2"),
    "javascript": (javascript, "6.5.1"),
    "launch": (launch, "6.5.1"),
    "embedded-file": (embedded_file, "6.8"),
    "oc-as": (oc_as, "6.9"),
    "rendering-intent": (rendering_intent, "6.2.6"),
    "halftone": (halftone, "6.2.5"),
}
