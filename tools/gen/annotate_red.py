"""Cases of suite `annotate`, part two: true redaction (docs/suite-annotate.md)."""

from __future__ import annotations

from pathlib import Path

from .annot_common import AnnotDoc, COURIER, line, word_box, word_x
from .edit_common import make_case
from .editpdf import size_of  # noqa: F401
from .forms_common import nums

DOC = "docs/redaction.md"
S1223 = "ISO 32000-2 12.5.6.23 (redaction annotations)"
NOCHECK = "qpdf --check is off for this case: the saved file keeps the input page whose content stream cannot be decoded, so qpdf rejects the input itself (checked: qpdf 12.3.2 exits 2 on input.pdf)"
RULE = "ISO 32000-2 14.8 and 12.5.6.23: content removed by redaction is not recoverable from the file"
DATA = Path(__file__).resolve().parent / "data"
ERR_ARG = {"error": {"type": {"in": ["ArgumentException", "ArgumentOutOfRangeException"]}}}

# The text page: Courier 10 pt (every glyph 6 pt wide), one secret per text-showing operator, each followed by a word that
# no region touches. Positions are exact by construction.
L0 = (20, 360, "Header public line zeta0")
L1 = (20, 330, "alpha ALPHASECRET zeta1")
L2 = (20, 300, "beta BETASECRET zeta2")      # drawn by TJ with kerning numbers
L3 = (20, 270, "GAMMASECRET zeta3")          # drawn by '
L4 = (20, 256, "DELTASECRET zeta4")          # drawn by "
TEXT = "\n".join([
    line(*L0),
    line(*L1),
    "BT /F1 10 Tf 20 300 Td [(beta ) -500 (BETASECRET) -500 ( zeta2)] TJ ET",
    "BT /F1 10 Tf 14 TL 20 284 Td (GAMMASECRET zeta3) ' 0 0 (DELTASECRET zeta4) \" ET",
])
# the TJ line: "beta " ends at 50, -500 moves 5 pt right, BETASECRET runs 55..115, -500 moves 5 pt right again, " zeta2" follows at 120
BETA = [55.5, 299, 114.5, 308]
ZETA_X = {"zeta1": 128.0, "zeta2": 126.0, "zeta3": 92.0, "zeta4": 92.0}


def text_doc(pages: int = 1, **kw) -> AnnotDoc:
    d = AnnotDoc(pages=pages, content=[TEXT] * pages, **kw)
    return d


def region(page: int, rect, **kw) -> dict:
    r = {"page": page, "rect": [round(x, 3) for x in rect]}
    r.update(kw)
    return r


def A(rect_line, word):
    x, y, t = rect_line
    return word_box(x, y, t, word)


def redact(regions, **options) -> dict:
    d = {"do": "redact", "regions": regions}
    if options:
        d["options"] = options
    return d


def apply_redact(**options) -> dict:
    d = {"do": "apply_redact"}
    if options:
        d["options"] = options
    return d


def rgb_image_data() -> bytes:
    return bytes(v for r in range(8) for c in range(8) for v in (c * 32, r * 32, 128))


def cases() -> list:
    C = []

    def add(cid, d, steps, steps_expect, out, rows, refs, **kw):
        pdf = d.finish() if isinstance(d, AnnotDoc) else d
        C.append(make_case("annotate", "annot_edit", cid, pdf, steps, steps_expect, out, rows, refs, **kw))

    def pos(*words):
        return [{"page": 0, "text": w, "same_as_original": True} for w in words]

    # -- glyphs, every text-showing operator ---------------------------------------------------------------------
    for cid, line_, word, secret, n, zeta in (
            ("tj", L1, "ALPHASECRET", "ALPHASECRET", 11, "zeta1"), ("tj-array-with-kerning", None, None, "BETASECRET", 10, "zeta2"),
            ("quote-operator", L3, "GAMMASECRET", "GAMMASECRET", 11, "zeta3"), ("double-quote-operator", L4, "DELTASECRET", "DELTASECRET", 11, "zeta4")):
        r = BETA if line_ is None else A(line_, word)
        others = [s for s in ("ALPHASECRET", "BETASECRET", "GAMMASECRET", "DELTASECRET") if s != secret]
        add(f"regions/glyphs/{cid}", text_doc(), [redact([region(0, r)])], [{"result": {"glyphs_removed": n, "pages_processed": 1}}],
            {"text": {"contains": [[0, "Header public line zeta0"], [0, zeta]] + [[0, o] for o in others], "absent": [[0, secret]]},
             "bytes_absent": [secret], "positions": pos(zeta), "pages": [{"content": {"q_balanced": True}}]},
            ["annotate.redact.regions"], [RULE, DOC + " (Tj, TJ, ' and \" become a TJ whose numbers move the remaining glyphs back to where they were)"])
    add("regions/glyphs/several-regions-one-call", text_doc(), [redact([region(0, A(L1, "ALPHASECRET")), region(0, A(L3, "GAMMASECRET")), region(0, BETA)])],
        [{"result": {"glyphs_removed": 32}}],
        {"text": {"contains": [[0, "zeta1"], [0, "zeta2"], [0, "zeta3"], [0, "DELTASECRET"]], "absent": [[0, "ALPHASECRET"], [0, "BETASECRET"], [0, "GAMMASECRET"]]},
         "bytes_absent": ["ALPHASECRET", "BETASECRET", "GAMMASECRET"], "positions": pos("zeta1", "zeta2", "zeta3")},
        ["annotate.redact.regions"], [RULE, DOC])
    add("regions/glyphs/region-over-nothing-removes-nothing", text_doc(), [redact([region(0, [200, 100, 280, 150])])], [{"result": {"glyphs_removed": 0, "paths_removed": 0, "images_blanked": 0}}],
        {"text": {"contains": [[0, "ALPHASECRET"], [0, "BETASECRET"]]}}, ["annotate.redact.regions"], [DOC])
    add("regions/glyphs/only-the-areas-page-changes", text_doc(2), [redact([region(0, A(L1, "ALPHASECRET"))])], [{"result": {"glyphs_removed": 11, "pages_processed": 1}}],
        {"text": {"absent": [[0, "ALPHASECRET"]], "contains": [[1, "ALPHASECRET"]]}}, ["annotate.redact.regions"],
        [DOC + " (a page with no area keeps its content)"])
    add("regions/glyphs/pages-processed-counts-pages-with-areas", text_doc(3), [redact([region(0, A(L1, "ALPHASECRET")), region(2, A(L3, "GAMMASECRET"))])],
        [{"result": {"glyphs_removed": 22, "pages_processed": 2}}],
        {"text": {"absent": [[0, "ALPHASECRET"], [2, "GAMMASECRET"]], "contains": [[1, "ALPHASECRET"], [1, "GAMMASECRET"], [0, "GAMMASECRET"], [2, "ALPHASECRET"]]}},
        ["annotate.redact.regions"], [DOC + " (PagesProcessed: pages whose content was examined)"])
    add("regions/glyphs/rotated-page-uses-unrotated-space", text_doc(rotate=90), [redact([region(0, A(L1, "ALPHASECRET"))])], [{"result": {"glyphs_removed": 11}}],
        {"text": {"absent": [[0, "ALPHASECRET"]], "contains": [[0, "zeta1"], [0, "BETASECRET"]]}, "bytes_absent": ["ALPHASECRET"]}, ["annotate.redact.regions"],
        ["ISO 32000-2 8.3.2.3 (the default user space is before /Rotate)", DOC + " (areas are in the page's default user space, before /Rotate)"])
    form_doc = AnnotDoc(pages=2)
    fm = form_doc.form([0, 0, 120, 20], "BT /F1 10 Tf 0 0 Td (FORMSECRET zetaF) Tj ET")
    for i in range(2):
        form_doc.content[i] = line(20, 360, "Page with a form") + f"\nq 1 0 0 1 20 200 cm /Fm0 Do Q"
        form_doc.res_extra[i] = f"/XObject << /Fm0 {fm} 0 R >>"
    add("regions/glyphs/form-xobject-is-copied", form_doc, [redact([region(0, [20.5, 199, 79.5, 208])])], [{"result": {"glyphs_removed": 10}}],
        {"text": {"absent": [[0, "FORMSECRET"]], "contains": [[0, "zetaF"], [1, "FORMSECRET"], [1, "zetaF"]]}, "bytes_present": ["FORMSECRET"]}, ["annotate.redact.regions"],
        [DOC + " (form XObjects are copied before they are changed; other uses keep the original)"])
    comment = AnnotDoc(content=["% a comment that says COMMENTSECRET\n" + TEXT])
    add("regions/glyphs/comments-in-rewritten-content-are-dropped", comment, [redact([region(0, A(L1, "ALPHASECRET"))])], None,
        {"bytes_absent": ["COMMENTSECRET", "ALPHASECRET"], "text": {"contains": [[0, "zeta1"]]}}, ["annotate.redact.regions"],
        [DOC + " (comments in rewritten content streams are dropped, because a comment can hold text from the page)"])
    # the box rule: partial overlap, and the 0.01 pt rule
    x0 = word_x(20, L1[2], "ALPHASECRET")
    partial = [x0 + 13, 327, x0 + 51, 340]
    add("contained/default-removes-any-overlap", text_doc(), [redact([region(0, partial)])], [{"result": {"glyphs_removed": 7}}],
        {"text": {"absent": [[0, "HASEC"], [0, "ALP"]], "contains": [[0, "AL"], [0, "zeta1"]]}, "positions": pos("zeta1")}, ["annotate.redact.contained", "annotate.redact.regions"],
        [DOC + " (a glyph is removed when its box meets an area; the box runs 0.2 em below the baseline to 0.9 em above)"])
    add("contained/fully-contained-only-keeps-glyphs-that-stick-out", text_doc(), [redact([region(0, partial)], fully_contained=True)], [{"result": {"glyphs_removed": 5}}],
        {"text": {"absent": [[0, "HASEC"]], "contains": [[0, "ALP"], [0, "RET"], [0, "zeta1"]]}, "positions": pos("zeta1")}, ["annotate.redact.contained"],
        [DOC + " (FullyContainedOnly removes only glyphs wholly inside)"])
    add("contained/fully-contained-whole-word", text_doc(), [redact([region(0, [x0 - 0.2, 327, x0 + 66.2, 340])], fully_contained=True)], [{"result": {"glyphs_removed": 11}}],
        {"text": {"absent": [[0, "ALPHASECRET"]], "contains": [[0, "zeta1"]]}, "bytes_absent": ["ALPHASECRET"]}, ["annotate.redact.contained"], [DOC])
    add("contained/touching-by-less-than-a-hundredth-does-not-count", text_doc(), [redact([region(0, [x0 + 66 - 0.005, 327, x0 + 71.9, 340])])],
        [{"result": {"glyphs_removed": 1}}], {"text": {"contains": [[0, "ALPHASECRET"]]}}, ["annotate.redact.contained", "annotate.redact.regions"],
        [DOC + " (a glyph that overlaps by no more than 0.01 pt does not count)"], note="the region reaches 0.005 pt into the last glyph of ALPHASECRET and covers the space that follows it: only the space is removed")

    # -- vectors ---------------------------------------------------------------------------------------------------
    def vec_doc() -> AnnotDoc:
        return AnnotDoc(content=["1 0 0 rg 20 200 40 40 re f\n0 0.6 0 rg 100 200 40 40 re f\n0 0 1 rg 200 200 40 40 re f\n" + line(20, 360, "Vector page")])
    r_a = region(0, [40, 190, 80, 250])
    vec_text = {"contains": [[0, "Vector page"]]}
    add("vectors/remove-paths-drops-the-whole-path", vec_doc(), [redact([r_a])], [{"result": {"paths_removed": 1, "glyphs_removed": 0}}],
        {"pixels": [{"page": 0, "at": [25, 220], "colour": "white"}, {"page": 0, "at": [50, 220], "colour": "white"}, {"page": 0, "at": [120, 220], "colour": [0, 153, 0]},
                    {"page": 0, "at": [220, 220], "colour": [0, 0, 255]}], "text": vec_text}, ["annotate.redact.vectors"],
        [DOC + " (RemovePaths, the default, drops a fill, stroke or both when the path's bounds meet an area)"])
    add("vectors/clip-out-keeps-the-rest-of-the-path", vec_doc(), [redact([r_a], vector_mode="clip_out")], [{"result": {"paths_removed": 1}}],
        {"pixels": [{"page": 0, "at": [25, 220], "colour": [255, 0, 0]}, {"page": 0, "at": [50, 220], "colour": "white"}, {"page": 0, "at": [120, 220], "colour": [0, 153, 0]}],
         "text": vec_text}, ["annotate.redact.vectors"], [DOC + " (ClipOut keeps the path inside a clip that excludes the areas)"])
    add("vectors/default-is-remove-paths", vec_doc(), [redact([r_a])], None, {"pixels": [{"page": 0, "at": [25, 220], "colour": "white"}]}, ["annotate.redact.vectors"],
        [DOC + " (VectorMode defaults to RemovePaths)"])
    stroke = AnnotDoc(content=["0 0 1 RG 6 w 100 200 40 40 re S\n" + line(20, 360, "Stroke page")])
    add("vectors/stroke-width-widens-the-bounds", stroke, [redact([region(0, [90, 190, 98, 250])])], [{"result": {"paths_removed": 1}}],
        {"pixels": [{"page": 0, "at": [120, 240], "colour": "white"}]}, ["annotate.redact.vectors"],
        [DOC + " (the bounds are widened by half the line width for strokes: the 6 pt line reaches 3 pt beyond x = 100)"])
    add("vectors/shading-is-dropped", AnnotDoc(content=["q 20 200 60 40 re W n /Sh0 sh Q\n" + line(20, 360, "Shading page")]),
        [redact([region(0, [30, 190, 60, 250])])], [{"result": {"paths_removed": 1}}],
        {"pixels": [{"page": 0, "at": [40, 220], "colour": "white"}, {"page": 0, "at": [70, 220], "colour": "white"}], "text": {"contains": [[0, "Shading page"]]}},
        ["annotate.redact.vectors"], [DOC + " (shadings whose clipped extent meets an area are dropped)"], note="the shading dictionary is added below")
    # patch the shading resource into that case
    sh = C[-1]
    d = AnnotDoc(content=["q 20 200 60 40 re W n /Sh0 sh Q\n" + line(20, 360, "Shading page")])
    fn = d.p.add("<< /FunctionType 2 /Domain [0 1] /C0 [1 0 0] /C1 [0 0 1] /N 1 >>")
    shd = d.p.add(f"<< /ShadingType 2 /ColorSpace /DeviceRGB /Coords [20 0 80 0] /Function {fn} 0 R /Extend [true true] >>")
    d.res_extra[0] = f"/Shading << /Sh0 {shd} 0 R >>"
    sh.files["input.pdf"] = d.finish()

    # -- images ----------------------------------------------------------------------------------------------------
    def img_doc(extra_obj=None) -> AnnotDoc:
        d = AnnotDoc(content=["q 80 0 0 80 20 200 cm /Im0 Do Q\n" + line(20, 360, "Image page")])
        im = d.p.stream("/Type /XObject /Subtype /Image /Width 8 /Height 8 /ColorSpace /DeviceRGB /BitsPerComponent 8", rgb_image_data(), flate=True)
        d.res_extra[0] = f"/XObject << /Im0 {im} 0 R >>"
        return d
    cells = [[c, r] for r in range(3) for c in range(3)]
    reg = region(0, [20, 250, 50, 280])
    add("images/flate-samples-are-blanked", img_doc(), [redact([reg])], [{"result": {"images_blanked": 1, "images_removed": 0}}],
        {"images": [{"page": 0, "of": [8, 8, 3], "blank_cells": cells, "filter": "FlateDecode"}], "text": {"contains": [[0, "Image page"]]}},
        ["annotate.redact.regions"], [RULE, DOC + " (samples inside an area are blanked in the image's stored sample domain, and the image is written again as Flate)"])
    add("images/area-outside-the-image-changes-nothing", img_doc(), [redact([region(0, [150, 250, 200, 280])])], [{"result": {"images_blanked": 0, "images_removed": 0}}],
        {"images": [{"page": 0, "of": [8, 8, 3]}]}, ["annotate.redact.regions"], [DOC])
    d2 = img_doc()
    d2.content = [d2.content[0]]
    gray = AnnotDoc(content=["q 80 0 0 80 20 200 cm /Im0 Do Q"])
    im = gray.p.stream("/Type /XObject /Subtype /Image /Width 8 /Height 8 /ColorSpace /DeviceGray /BitsPerComponent 8", bytes((r * 8 + c) * 3 + 20 for r in range(8) for c in range(8)), flate=True)
    gray.res_extra[0] = f"/XObject << /Im0 {im} 0 R >>"
    add("images/gray-samples-are-blanked", gray, [redact([region(0, [60, 200, 100, 240])])], None,
        {"images": [{"page": 0, "of": [8, 8, 1], "blank_cells": [[c, r] for r in range(4, 8) for c in range(4, 8)], "filter": "FlateDecode"}]}, ["annotate.redact.regions"],
        [DOC])
    mask = AnnotDoc(content=["0 0 1 rg q 80 0 0 80 20 200 cm /Im0 Do Q"])
    mim = mask.p.stream("/Type /XObject /Subtype /Image /Width 8 /Height 8 /ImageMask true /BitsPerComponent 1", bytes([0xAA, 0x55] * 4), flate=True)
    mask.res_extra[0] = f"/XObject << /Im0 {mim} 0 R >>"
    add("images/stencil-mask-bits-become-unpainted", mask, [redact([region(0, [20, 250, 50, 280])])], None,
        {"images": [{"page": 0, "of": [8, 8, 1], "bpc": 1, "blank_cells": cells, "blank": 1, "filter": "FlateDecode"}]}, ["annotate.redact.regions"],
        [DOC + " (the unpainted value for a mask)", "ISO 32000-2 8.9.6.2 (stencil masking: a sample of 1 with the default /Decode leaves the page unchanged)"])
    smask = AnnotDoc(content=["q 80 0 0 80 20 200 cm /Im0 Do Q"])
    sm = smask.p.stream("/Type /XObject /Subtype /Image /Width 8 /Height 8 /ColorSpace /DeviceGray /BitsPerComponent 8", bytes([255] * 64), flate=True)
    sim = smask.p.stream(f"/Type /XObject /Subtype /Image /Width 8 /Height 8 /ColorSpace /DeviceRGB /BitsPerComponent 8 /SMask {sm} 0 R", rgb_image_data(), flate=True)
    smask.res_extra[0] = f"/XObject << /Im0 {sim} 0 R >>"
    add("images/soft-masked-image-keeps-no-colour-under-the-area", smask, [redact([reg])], None,
        {"images": [{"page": 0, "of": [8, 8, 3], "blank_cells": cells, "filter": "FlateDecode"}]}, ["annotate.redact.regions"],
        [RULE, DOC + " (blanked in the stored sample domain, or transparent through the soft mask)"],
        note="the colour samples under the area must be gone from the file whatever happens to the mask")
    shared = AnnotDoc(pages=2)
    sim2 = shared.p.stream("/Type /XObject /Subtype /Image /Width 8 /Height 8 /ColorSpace /DeviceRGB /BitsPerComponent 8", rgb_image_data(), flate=True)
    for i in range(2):
        shared.content[i] = "q 80 0 0 80 20 200 cm /Im0 Do Q"
        shared.res_extra[i] = f"/XObject << /Im0 {sim2} 0 R >>"
    add("images/shared-image-is-copied", shared, [redact([reg])], None,
        {"images": [{"page": 0, "of": [8, 8, 3], "blank_cells": cells}, {"page": 1, "of": [8, 8, 3]}]}, ["annotate.redact.regions"],
        [DOC + " (images are copied before they change, so other pages that share one keep the original)"])
    # codecs through the registry
    def dct_doc() -> AnnotDoc:
        d = AnnotDoc(content=["q 80 0 0 80 20 200 cm /Im0 Do Q\n" + line(20, 360, "Codec page")])
        raw = bytes([8, 8, 1]) + (b"SECRETSEC" * 8)[:64]
        im = d.p.stream("/Type /XObject /Subtype /Image /Width 8 /Height 8 /ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /DCTDecode", raw)
        d.res_extra[0] = f"/XObject << /Im0 {im} 0 R >>"
        return d
    add("images/decoders/registered-codec-is-decoded-blanked-and-stored-as-flate", dct_doc(), [redact([reg], decoders="kit_raw")], [{"result": {"images_blanked": 1, "images_removed": 0}}],
        {"images": [{"page": 0, "of": [8, 8, 1], "blank_cells": cells, "filter": "FlateDecode", "base_hex": ((b"SECRETSEC" * 8)[:64]).hex()}]},
        ["annotate.redact.decoders"], [DOC + " (DCT, JPX and JBIG2 are decoded with the decoder registry; the image is written again as Flate)"],
        requires=["annot_edit", "annot_edit:decoder"], note="the adapter registers a decoder for DCTDecode that reads three header bytes (width, height, components) and then raw 8-bit samples; the case's image is in that format")
    add("images/decoders/no-decoder-removes-the-image-whole", dct_doc(), [redact([reg])], [{"result": {"images_blanked": 0, "images_removed": 1}}],
        {"images": [{"page": 0, "gone": True}], "bytes_absent": ["SECRETSEC"], "text": {"contains": [[0, "Codec page"]]}},
        ["annotate.redact.decoders", "annotate.redact.regions"], [DOC + " (an image whose codec has no decoder is removed whole)"])
    inline = AnnotDoc(content=["q 80 0 0 80 20 200 cm BI /W 8 /H 8 /CS /G /BPC 8 ID " + ("SECRTSECRT" * 7)[:64] + " EI Q\n" + line(20, 360, "Inline page")])
    add("images/inline-image-is-removed-whole", inline, [redact([reg])], [{"result": {"images_removed": 1}}],
        {"bytes_absent": ["SECRTSECRT"], "pages": [{"content": {"absent": ["BI "]}}], "text": {"contains": [[0, "Inline page"]]}}, ["annotate.redact.regions"],
        [DOC + " (inline images that meet an area are removed whole)"])

    # -- overlays -------------------------------------------------------------------------------------------------
    alpha = A(L1, "ALPHASECRET")
    big = [alpha[0] - 0.5, 320, alpha[2] + 0.5, 345]
    mid = [(big[0] + big[2]) / 2, 332]
    over_refs = [DOC + " (the overlay is drawn over each area after the content is gone)", "ISO 32000-2 12.5.6.23 (/IC is the interior colour the redaction is drawn in)"]
    add("overlay/region-fill-colour", text_doc(), [redact([region(0, big, fill_color=[1, 0, 0])])], None,
        {"pixels": [{"page": 0, "at": mid, "colour": [255, 0, 0]}], "text": {"absent": [[0, "ALPHASECRET"]]}, "bytes_absent": ["ALPHASECRET"]},
        ["annotate.redact.overlay.color"], over_refs)
    add("overlay/default-overlay-is-black", text_doc(), [redact([region(0, big)], overlay={})], None,
        {"pixels": [{"page": 0, "at": mid, "colour": "dark"}], "text": {"absent": [[0, "ALPHASECRET"]]}}, ["annotate.redact.overlay.color"], over_refs + [DOC + " (Overlay colour defaults to black)"])
    add("overlay/option-colour-rgb", text_doc(), [redact([region(0, big)], overlay={"color": [0, 0, 1]})], None,
        {"pixels": [{"page": 0, "at": mid, "colour": [0, 0, 255]}]}, ["annotate.redact.overlay.color"], over_refs)
    add("overlay/option-colour-gray", text_doc(), [redact([region(0, big)], overlay={"color": [0.5]})], None,
        {"pixels": [{"page": 0, "at": mid, "colour": [128, 128, 128]}]}, ["annotate.redact.overlay.color"], over_refs)
    add("overlay/option-colour-cmyk-black", text_doc(), [redact([region(0, big)], overlay={"color": [0, 0, 0, 1]})], None,
        {"pixels": [{"page": 0, "at": mid, "colour": "dark"}]}, ["annotate.redact.overlay.color"], over_refs)
    add("overlay/region-colour-wins-over-the-option", text_doc(), [redact([region(0, big, fill_color=[0, 1, 0])], overlay={"color": [0, 0, 1]})], None,
        {"pixels": [{"page": 0, "at": mid, "colour": [0, 255, 0]}]}, ["annotate.redact.overlay.color"], over_refs + [DOC + " (a region's own fill replaces the options' overlay)"])
    add("overlay/none-leaves-the-area-blank", text_doc(), [redact([region(0, big)])], None,
        {"pixels": [{"page": 0, "at": mid, "colour": "white"}], "text": {"absent": [[0, "ALPHASECRET"]]}}, ["annotate.redact.overlay.color"],
        [DOC + " (Overlay null draws nothing unless the region carries its own fill)"])
    add("overlay/text-is-drawn-over-the-box", text_doc(), [redact([region(0, big, overlay_text="REDACTED")], overlay={"color": [0, 0, 0]})], None,
        {"text": {"contains": [[0, "REDACTED"], [0, "zeta1"]], "absent": [[0, "ALPHASECRET"]]}, "pixels": [{"page": 0, "at": [big[0] + 1, 322], "colour": "dark"}]},
        ["annotate.redact.overlay.text"], [DOC + " (OverlayText is drawn in the area after the content under it is gone)"])
    add("overlay/text-colour", text_doc(), [redact([region(0, big, overlay_text="REDACTED")], overlay={"color": [0, 0, 0], "text_color": [0, 1, 0]})], None,
        {"pages": [{"content": {"regex": [r"(?<![\d.])0 1(\.0+)? 0 rg\b"]}}], "text": {"contains": [[0, "REDACTED"]]}}, ["annotate.redact.overlay.text"],
        [DOC + " (PdfRedactionOverlay.TextColor, default white)"])
    add("overlay/text-colour-default-is-white", text_doc(), [redact([region(0, big, overlay_text="REDACTED")], overlay={"color": [0, 0, 0]})], None,
        {"pages": [{"content": {"regex": [r"(1(\.0+)? 1(\.0+)? 1(\.0+)? rg|(?<![\d.])1(\.0+)? g)\b"]}}]}, ["annotate.redact.overlay.text"], [DOC])
    add("overlay/text-size", text_doc(), [redact([region(0, big, overlay_text="REDACTED")], overlay={"color": [0, 0, 0], "text_size": 9})], None,
        {"pages": [{"content": {"regex": [r"(?<![\d.])9 Tf\b"]}}], "text": {"contains": [[0, "REDACTED"]]}}, ["annotate.redact.overlay.size"],
        [DOC + " (TextSize is the size of overlay text in points)"])
    add("overlay/text-size-automatic-fits-the-area", text_doc(), [redact([region(0, big, overlay_text="REDACTED")], overlay={"color": [0, 0, 0]})], None,
        {"pages": [{"content": {"tf_at_most": 12}}], "text": {"contains": [[0, "REDACTED"]]}}, ["annotate.redact.overlay.size"],
        [DOC + " (TextSize 0 picks a size that fits the area, at most 12)"])

    # -- annotations, fields, alternate texts under an area ----------------------------------------------------------
    def ann_doc() -> AnnotDoc:
        d = AnnotDoc(content=[line(20, 360, "Annotation page")])
        ap = d.form([0, 0, 40, 20], "BT /F1 8 Tf 1 6 Td (ANNOTSECRET) Tj ET")
        pop = d.p.reserve()
        n1 = d.annot(f"<< /Type /Annot /Subtype /Text /Rect [30 100 70 120] /Contents (ANNOTSECRET note) /T (Ann) /P {d.pg()} /F 4 /AP << /N {ap} 0 R >> /Popup {pop} 0 R >>")
        d.p.set(pop, f"<< /Type /Annot /Subtype /Popup /Rect [100 100 200 160] /Parent {n1} 0 R /Open false /P {d.pg()} >>")
        d.annots[0].append(pop)
        d.annot(f"<< /Type /Annot /Subtype /Text /Rect [200 100 220 120] /Contents (KEEPNOTE) /P {d.pg()} /F 4 >>")
        return d
    ann_reg = region(0, [25, 95, 75, 125])
    add("annots/removed-with-their-popups", ann_doc(), [redact([ann_reg])], [{"result": {"annotations_removed": {"min": 1}}}],
        {"pages": [{"annot_count": 1, "annots": [{"subtype": "Text", "contents": "KEEPNOTE"}]}], "bytes_absent": ["ANNOTSECRET"]}, ["annotate.redact.annots"],
        [DOC + " (annotations that meet an area are removed with their pop-ups)"])
    add("annots/keep-redacted-clears-contents-and-appearance", ann_doc(), [redact([ann_reg], annotations="keep")], None,
        {"pages": [{"annot_count": 3, "annots": [{"subtype": "Text", "contents": {"in": [None, ""]}}, {"subtype": "Popup"}, {"subtype": "Text", "contents": "KEEPNOTE"}]}],
         "bytes_absent": ["ANNOTSECRET"]}, ["annotate.redact.annots"],
        [DOC + " (KeepRedacted keeps the annotation with its appearance redacted and /Contents, /RC and values cleared)"])
    add("annots/default-mode-is-remove", ann_doc(), [redact([ann_reg])], None, {"pages": [{"annot_count": 1}]}, ["annotate.redact.annots"], [DOC + " (Annotations defaults to Remove)"])

    def field_doc() -> AnnotDoc:
        d = AnnotDoc(content=[line(20, 360, "Form page")])
        ap1 = d.form([0, 0, 160, 20], "BT /F1 10 Tf 2 6 Td (FIELDSECRET) Tj ET")
        ap2 = d.form([0, 0, 160, 20], "BT /F1 10 Tf 2 6 Td (KEEPFIELD) Tj ET")
        a = d.annot(f"<< /Type /Annot /Subtype /Widget /FT /Tx /T (secret) /V (FIELDSECRET) /DV (FIELDSECRET) /Rect [20 200 180 220] /P {d.pg()} /F 4 /AP << /N {ap1} 0 R >> >>")
        b = d.annot(f"<< /Type /Annot /Subtype /Widget /FT /Tx /T (keep) /V (KEEPFIELD) /Rect [20 150 180 170] /P {d.pg()} /F 4 /AP << /N {ap2} 0 R >> >>")
        d.catalog_extra = f"/AcroForm << /Fields [{a} 0 R {b} 0 R] /DA (/F1 10 Tf 0 g) /DR << /Font << /F1 {d.courier} 0 R >> >> >>"
        return d
    add("annots/form-field-value-is-cleared", field_doc(), [redact([region(0, [25, 195, 175, 225])])], [{"result": {"fields_cleared": 1}}],
        {"bytes_absent": ["FIELDSECRET"], "fields": {"keep": {"value": "KEEPFIELD"}}}, ["annotate.redact.annots"],
        [DOC + " (form fields whose widget meets an area lose their value)", RULE])

    def alt_doc() -> AnnotDoc:
        d = AnnotDoc(content=["/P <</MCID 0 /ActualText (ALTSECRET)>> BDC BT /F1 10 Tf 20 330 Td (alpha ALPHASECRET zeta1) Tj ET EMC\n/Span <</ActualText (INLINEALT)>> BDC " + line(20, 300, "beta BETASECRET zeta2") + " EMC"])
        elem = d.p.reserve()
        root = d.p.reserve()
        d.p.set(elem, f"<< /Type /StructElem /S /P /P {root} 0 R /Pg {d.pg()} /K 0 /ActualText (STRUCTSECRET) /Alt (STRUCTALT) >>")
        d.p.set(root, f"<< /Type /StructTreeRoot /K [{elem} 0 R] /ParentTree << /Nums [0 [{elem} 0 R]] >> >>")
        d.extra[0] = "/StructParents 0"
        d.catalog_extra = f"/MarkInfo << /Marked true >> /StructTreeRoot {root} 0 R"
        return d
    add("annots/alternate-texts-are-removed", alt_doc(), [redact([region(0, A(L1, "ALPHASECRET")), region(0, A(L2, "BETASECRET"))])], [{"result": {"alternate_texts_removed": {"min": 1}, "glyphs_removed": 21}}],
        {"bytes_absent": ["ALTSECRET", "STRUCTSECRET", "STRUCTALT", "INLINEALT", "ALPHASECRET", "BETASECRET"], "text": {"contains": [[0, "zeta1"], [0, "zeta2"]]}}, ["annotate.redact.annots"],
        [DOC + " (/ActualText, /Alt and /E of the marked-content sequences and structure elements that cover removed content are removed)", RULE])

    # -- metadata and document parts -------------------------------------------------------------------------------
    xmp = ("<?xpacket begin='' id='W5M0MpCehiHzreSzNTczkc9d'?><x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'>"
           "<rdf:Description rdf:about='' xmlns:dc='http://purl.org/dc/elements/1.1/' xmlns:pdf='http://ns.adobe.com/pdf/1.3/' pdf:Producer='Jane Doe Tools'>"
           "<dc:creator><rdf:Seq><rdf:li>Jane Doe</rdf:li></rdf:Seq></dc:creator><dc:subject><rdf:Bag><rdf:li>Quarterly</rdf:li></rdf:Bag></dc:subject>"
           "</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end='w'?>")

    def meta_doc() -> AnnotDoc:
        d = text_doc()
        info = d.p.add("<< /Author (Jane Doe) /Title (Report by jane doe) /Subject (Quarterly) /Producer (kit) >>")
        d.info = info
        m = d.p.stream("/Type /Metadata /Subtype /XML", xmp.encode("utf-8"))
        o1, o2, ol = d.p.reserve(), d.p.reserve(), d.p.reserve()
        d.p.set(o1, f"<< /Title (Jane Doe's notes) /Parent {ol} 0 R /Next {o2} 0 R /Dest [{d.page_nums[0]} 0 R /Fit] >>")
        d.p.set(o2, f"<< /Title (Appendix) /Parent {ol} 0 R /Prev {o1} 0 R /Dest [{d.page_nums[0]} 0 R /Fit] >>")
        d.p.set(ol, f"<< /Type /Outlines /First {o1} 0 R /Last {o2} 0 R /Count 2 >>")
        d.catalog_extra = f"/Metadata {m} 0 R /Outlines {ol} 0 R"
        return d
    mreg = [redact([region(0, A(L0, "Header"))], metadata_terms=["Jane Doe"])]
    add("metadata/terms-are-cleared-from-info-xmp-and-outlines", meta_doc(), mreg, [{"result": {"metadata_cleared": {"min": 3}}}],
        {"info": {"Author": None, "Title": None, "Subject": "Quarterly"}, "bytes_absent": ["Jane Doe", "jane doe", "Jane", "Doe's"], "bytes_present": ["Quarterly", "Appendix"],
         "text": {"absent": [[0, "Header"]], "contains": [[0, "zeta0"]]}},
        ["annotate.redact.metadata"], [DOC + " (MetadataTerms clears matching Info entries, XMP elements and attributes, and outline titles; case-insensitive substring match)"])
    add("metadata/no-terms-leaves-metadata-alone", meta_doc(), [redact([region(0, A(L0, "Header"))])], [{"result": {"metadata_cleared": 0}}],
        {"info": {"Author": "Jane Doe", "Title": "Report by jane doe"}, "bytes_present": ["Jane Doe"]}, ["annotate.redact.metadata"], [DOC + " (MetadataTerms default: none)"])
    add("metadata/match-is-case-insensitive", meta_doc(), [redact([region(0, A(L0, "Header"))], metadata_terms=["JANE DOE"])], None,
        {"info": {"Author": None, "Title": None, "Subject": "Quarterly"}, "bytes_absent": ["Jane Doe", "jane doe"]}, ["annotate.redact.metadata"], [DOC + " (case-insensitive)"])

    def parts_doc() -> AnnotDoc:
        d = text_doc(2)
        ef = d.p.stream("/Type /EmbeddedFile", b"EMBEDDEDSECRET payload")
        fs = d.p.add(f"<< /Type /Filespec /F (secret.txt) /UF (secret.txt) /EF << /F {ef} 0 R >> /AFRelationship /Data >>")
        d.annot(f"<< /Type /Annot /Subtype /FileAttachment /Rect [250 340 270 360] /FS {fs} 0 R /Name /PushPin /P {d.pg()} /F 4 >>")
        js = [d.p.add(f"<< /S /JavaScript /JS (var a = 'JSSECRET{i}';) >>") for i in range(1, 6)]
        d.annot(f"<< /Type /Annot /Subtype /Link /Rect [250 300 280 320] /Border [0 0 0] /A {js[4]} 0 R /P {d.pg()} >>")
        wf = d.annot(f"<< /Type /Annot /Subtype /Widget /FT /Tx /T (calc) /Rect [20 100 100 120] /P {d.pg()} /F 4 /AA << /K {js[3]} 0 R >> >>")
        d.extra[0] = f"/AA << /O {js[2]} 0 R >>"
        d.catalog_extra = (f"/Names << /EmbeddedFiles << /Names [(secret.txt) {fs} 0 R] >> /JavaScript << /Names [(init) {js[0]} 0 R] >> >> /AF [{fs} 0 R] "
                           f"/OpenAction {js[1]} 0 R /AcroForm << /Fields [{wf} 0 R] >>")
        return d
    # thumbnails need recognisable bytes that survive in an uncompressed stream
    def thumb_doc() -> AnnotDoc:
        d = text_doc(2)
        t0 = d.p.stream("/Subtype /Image /Width 6 /Height 2 /ColorSpace /DeviceGray /BitsPerComponent 8", b"THUMB0SECRT")
        t1 = d.p.stream("/Subtype /Image /Width 6 /Height 2 /ColorSpace /DeviceGray /BitsPerComponent 8", b"THUMB1SECRT")
        d.extra[0] = f"/Thumb {t0} 0 R"
        d.extra[1] = f"/Thumb {t1} 0 R"
        return d
    rg = [redact([region(0, A(L0, "Header"))])]
    add("embedded/removed-on-request", parts_doc(), [redact([region(0, A(L0, "Header"))], remove_embedded_files=True)], None,
        {"bytes_absent": ["EMBEDDEDSECRET"], "objects": [{"path": "Root/Names/EmbeddedFiles", "absent": True}, {"path": "Root/AF", "absent": True}],
         "pages": [{"annot_subtypes": ["Link", "Widget"]}]}, ["annotate.redact.embedded"],
        [DOC + " (RemoveEmbeddedFiles removes the embedded-file name tree, /AF lists and file-attachment annotations)"])
    add("embedded/kept-by-default", parts_doc(), rg, None,
        {"bytes_present": ["EMBEDDEDSECRET"], "objects": [{"path": "Root/Names/EmbeddedFiles", "length": 1}], "pages": [{"annot_subtypes": ["FileAttachment", "Link", "Widget"]}]},
        ["annotate.redact.embedded"], [DOC + " (RemoveEmbeddedFiles defaults to false)"])
    add("javascript/removed-on-request", parts_doc(), [redact([region(0, A(L0, "Header"))], remove_javascript=True)], None,
        {"bytes_absent": ["JSSECRET"], "objects": [{"path": "Root/OpenAction", "absent": True}, {"path": "Root/Names/JavaScript", "absent": True}]}, ["annotate.redact.javascript"],
        [DOC + " (RemoveJavaScript removes document-level and page, annotation and field JavaScript and actions)"])
    add("javascript/kept-by-default", parts_doc(), rg, None, {"bytes_present": ["JSSECRET1", "JSSECRET2", "JSSECRET3", "JSSECRET4", "JSSECRET5"],
                                                            "objects": [{"path": "Root/OpenAction/S", "equals": "/JavaScript"}]}, ["annotate.redact.javascript"],
        [DOC + " (RemoveJavaScript defaults to false)"])
    add("thumbnails/of-redacted-pages-always-go", thumb_doc(), rg, None, {"bytes_absent": ["THUMB0SECRT"], "bytes_present": ["THUMB1SECRT"]}, ["annotate.redact.thumbnails"],
        [DOC + " (thumbnails of redacted pages always go)"])
    add("thumbnails/all-removed-on-request", thumb_doc(), [redact([region(0, A(L0, "Header"))], remove_thumbnails=True)], None,
        {"bytes_absent": ["THUMB0SECRT", "THUMB1SECRT"]}, ["annotate.redact.thumbnails"], [DOC + " (RemoveThumbnails removes the thumbnail images of every page)"])

    # -- signatures, state, refusals -----------------------------------------------------------------------------------
    signed = (DATA / "signed-base.pdf").read_bytes()
    add("signatures/redaction-says-signatures-are-invalid", signed, [redact([region(0, word_box(20, 360, "Signed page text", "Signed"))])],
        [{"result": {"signatures_invalidated": True, "warnings": {"nonempty": True}}}], {"text": {"absent": [[0, "Signed"]], "contains": [[0, "page text"]]}},
        ["annotate.redact.signatures"], [DOC + " (signatures are invalid once the document is saved; SignaturesInvalidated and a warning say so)", "ISO 32000-2 12.8.1"])
    add("signatures/unsigned-document-reports-none", text_doc(), [redact([region(0, A(L1, "ALPHASECRET"))])], [{"result": {"signatures_invalidated": False}}], None,
        ["annotate.redact.signatures"], [DOC])
    add("state/is-redacted-after-redaction", text_doc(), [redact([region(0, A(L1, "ALPHASECRET"))])], None, None, ["annotate.redact.signatures", "model.language"],
        ["docs/api (PdfDocument.IsRedacted is true once Redact or ApplyRedactAnnotations has changed the document)"], expect_extra={"is_redacted": True})
    add("state/is-not-redacted-before-or-without-redaction", text_doc(), [{"do": "add_markup", "page": 0, "kind": "highlight", "quads": [{"rect": [20, 358, 110, 372]}]}], None, None,
        ["annotate.redact.signatures", "model.language"], ["docs/api (IsRedacted is false until a redaction changes the document)"], expect_extra={"is_redacted": False})
    add("state/incremental-save-after-redaction-is-refused", text_doc(), [redact([region(0, A(L1, "ALPHASECRET"))])], None, None, ["annotate.redact.signatures"],
        [DOC + " (only a full Save is supported afterwards: an incremental save would keep the removed bytes in the file)"], save={"mode": "incremental"}, expect_extra={"save_error": {"error": {}}})
    add("state/full-save-is-byte-identical-for-identical-calls", text_doc(), [redact([region(0, A(L1, "ALPHASECRET")), region(0, BETA)])], None,
        {"deterministic": True, "bytes_absent": ["ALPHASECRET"]}, ["annotate.redact.regions"], ["docs/writing.md (identical input and a fixed document ID give identical bytes)"],
        save={"mode": "full", "document_id": "00112233445566778899aabbccddeeff"})
    add("failclosed/unreadable-page-stops-the-call-and-changes-nothing", None, [redact([region(0, A(L1, "ALPHASECRET")), region(1, [0, 0, 100, 100])])],
        [{"error": {"type": "PdfRedactionException", "page": 1}}], {"text": {"contains": [[0, "ALPHASECRET"], [0, "BETASECRET"]]}, "bytes_present": ["ALPHASECRET"], "check": False},
        ["annotate.redact.failclosed"], [DOC + " (a page whose content cannot be read completely stops the call with the page index; the document is unchanged)", NOCHECK], expect_extra={"is_redacted": False})
    # the broken page: a Flate stream whose data is not Flate
    bad = AnnotDoc(pages=2, content=[TEXT, None])
    bad.shared_content[1] = bad.p.stream("/Filter /FlateDecode", b"this is not flate data at all")
    C[-1].files["input.pdf"] = bad.finish()
    loop = AnnotDoc(content=["/Fm0 Do\n" + TEXT])
    fm2 = loop.p.reserve()
    loop.p.set(fm2, "x")
    loop.p.stream(f"/Type /XObject /Subtype /Form /BBox [0 0 100 100] /Resources << /XObject << /Fm0 {fm2} 0 R >> >>", "/Fm0 Do", n=fm2)
    loop.res_extra[0] = f"/XObject << /Fm0 {fm2} 0 R >>"
    add("failclosed/form-that-uses-itself", loop, [redact([region(0, A(L1, "ALPHASECRET"))])], [{"error": {"type": "PdfRedactionException", "page": 0}}],
        {"text": {"contains": [[0, "ALPHASECRET"]]}}, ["annotate.redact.failclosed"], [DOC + " (a form XObject that uses itself fails the call)"], expect_extra={"is_redacted": False})
    add("failclosed/later-call-still-works", C[-2].files["input.pdf"], [redact([region(0, A(L1, "ALPHASECRET")), region(1, [0, 0, 100, 100])]), redact([region(0, A(L1, "ALPHASECRET"))])],
        [{"error": {"type": "PdfRedactionException", "page": 1}}, {"result": {"glyphs_removed": 11}}], {"text": {"absent": [[0, "ALPHASECRET"]], "contains": [[0, "BETASECRET"]]}, "check": False},
        ["annotate.redact.failclosed"], [DOC + " (the document is unchanged after a failure, so the next call works on it)", NOCHECK])
    add("errors/empty-rectangle-is-refused", text_doc(), [redact([region(0, [10, 10, 10, 50])])], [ERR_ARG], None, ["annotate.redact.regions"],
        [DOC.replace("redaction", "redaction") + " (an empty or non-finite rectangle is refused)"])
    add("errors/not-editable", text_doc(), [redact([region(0, A(L1, "ALPHASECRET"))])], [{"error": {"type": "InvalidOperationException"}}], {"text": {"contains": [[0, "ALPHASECRET"]]}},
        ["annotate.redact.regions"], [DOC], open_={"allow_editing": False})
    add("errors/no-regions-changes-nothing", text_doc(), [redact([])], [{"result": {"glyphs_removed": 0, "pages_processed": 0}}], {"text": {"contains": [[0, "ALPHASECRET"]]}},
        ["annotate.redact.regions"], [DOC])

    # -- /Redact annotations ---------------------------------------------------------------------------------------------
    def red_annots(keep_second_ic: bool = True) -> AnnotDoc:
        d = text_doc()
        a = alpha
        d.annot(f"<< /Type /Annot /Subtype /Redact /Rect [{a[0] - 2:g} 325 {a[2] + 60:g} 345] /QuadPoints [{a[0]:g} {a[3]:g} {a[2]:g} {a[3]:g} {a[0]:g} {a[1]:g} {a[2]:g} {a[1]:g}] "
                f"/IC [0 0 1] /OverlayText (GONE) /P {d.pg()} /F 4 >>")
        b = BETA
        d.annot(f"<< /Type /Annot /Subtype /Redact /Rect [{b[0]:g} {b[1]:g} {b[2]:g} {b[3]:g}] /P {d.pg()} /F 4 >>")
        return d
    zeta1 = ZETA_X["zeta1"]
    add("apply/redact-annotations-are-applied-and-removed", red_annots(), [apply_redact()], [{"result": {"redact_annotations_applied": 2, "glyphs_removed": 21}}],
        {"pages": [{"annot_count": 0}], "text": {"absent": [[0, "ALPHASECRET"], [0, "BETASECRET"]], "contains": [[0, "zeta1"], [0, "zeta2"], [0, "GONE"]]}, "bytes_absent": ["ALPHASECRET", "BETASECRET"],
         "positions": pos("zeta1", "zeta2"), "pixels": [{"page": 0, "at": [(alpha[0] + alpha[2]) / 2, 335], "colour": [0, 0, 255]}, {"page": 0, "at": [(BETA[0] + BETA[2]) / 2, 304], "colour": "white"}]},
        ["annotate.redact.annotations"], [S1223, DOC + " (ApplyRedactAnnotations clears each annotation's quad points or /Rect, draws /IC and /OverlayText, and removes the annotation)"])
    add("apply/quad-points-limit-the-area-not-the-rect", red_annots(), [apply_redact()], None, {"text": {"contains": [[0, "zeta1"]]}, "positions": pos("zeta1")},
        ["annotate.redact.annotations"], [S1223 + " (/QuadPoints take precedence over /Rect: the region is the quadrilaterals)", DOC])
    def red_with_note() -> AnnotDoc:
        d = red_annots()
        ap = d.form([0, 0, 40, 20], "BT /F1 8 Tf 1 6 Td (NOTESECRET) Tj ET")
        d.annot(f"<< /Type /Annot /Subtype /Text /Rect [{alpha[0] + 10:g} 330 {alpha[0] + 30:g} 345] /Contents (NOTESECRET) /P {d.pg()} /F 4 /AP << /N {ap} 0 R >> >>")
        return d
    add("apply/other-annotations-under-an-area-follow-the-annotations-option", red_with_note(), [apply_redact()], [{"result": {"redact_annotations_applied": 2}}],
        {"pages": [{"annot_count": 0}], "bytes_absent": ["NOTESECRET", "ALPHASECRET"]}, ["annotate.redact.annotations"],
        [S1223, DOC + " (annotations that meet an area are removed, the default)"])
    add("apply/keep-redacted-keeps-other-annotations-cleared", red_with_note(), [apply_redact(annotations="keep")], [{"result": {"redact_annotations_applied": 2}}],
        {"pages": [{"annot_count": 1, "annots": [{"subtype": "Text", "contents": {"in": [None, ""]}}]}], "bytes_absent": ["NOTESECRET", "ALPHASECRET"],
         "text": {"absent": [[0, "ALPHASECRET"]]}}, ["annotate.redact.annotations"],
        [S1223, DOC + " (KeepRedacted keeps an annotation with its appearance redacted and /Contents cleared; the /Redact annotations themselves are always removed)"])
    add("apply/nothing-to-apply", text_doc(), [apply_redact()], [{"result": {"redact_annotations_applied": 0, "glyphs_removed": 0}}], {"text": {"contains": [[0, "ALPHASECRET"]]}},
        ["annotate.redact.annotations"], [DOC + " (nothing happens when there are none)"], expect_extra={"is_redacted": False})
    add("apply/options-overlay-colours-annotations-without-ic", red_annots(), [apply_redact(overlay={"color": [0, 1, 0]})], None,
        {"pixels": [{"page": 0, "at": [(BETA[0] + BETA[2]) / 2, 304], "colour": [0, 255, 0]}, {"page": 0, "at": [(alpha[0] + alpha[2]) / 2, 335], "colour": [0, 0, 255]}]},
        ["annotate.redact.annotations", "annotate.redact.overlay.color"], [DOC + " (drawn over with its /IC colour, or the options' overlay)"])
    return C
