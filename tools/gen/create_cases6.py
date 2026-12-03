"""Cases of the `create` suite, part six: drawing images taken from a document, forms built on a document, the standard-14 fonts, text stamp
placement, reproducible output of `PdfDocument.Save` and the streaming writer's own state and diagnostics.

Every expectation is the construction: the reference documents spell out the operators the script asks for, widths are Adobe Core 14 AFM
values, codes are the Annex D encodings of ISO 32000-2, and the files are read back with qpdf and pdftotext."""

from __future__ import annotations

from gen import create_common as cc
from gen import extract_enc as enc
from gen import images_make as im
from gen.create_cases import OP, SPECS, CRES, c, draw
from gen.create_common import ISO, case, drawn_ref
from gen.interpret_pdf import Pdf

CC = "docs/content-creation.md"
RGB = bytes(v for y in range(2) for x in range(3) for v in (x * 80, y * 100, 7))
IMG_DICT = "/Type /XObject /Subtype /Image /Width 3 /Height 2 /ColorSpace /DeviceRGB /BitsPerComponent 8"


def with_image(pdf: Pdf, dict_body: str = IMG_DICT, data: bytes = RGB):
    n = pdf.stream(dict_body, data)
    pdf.resources = f"/XObject << /Im0 {n} 0 R >>"


def source(content: str, **kw) -> bytes:
    pdf = Pdf(content, media="0 0 200 200")
    with_image(pdf, **kw)
    return pdf.finish()


def images():
    IM = f"{ISO} 8.9 (images)"
    own = "q 30 0 0 20 10 10 cm /Im0 Do Q"
    drawn_new = [draw([c("draw_image", 100, 100, 60, 40, var="e")])]
    cap = lambda doc="main": {"do": "capture_image", "page": 0, "as": "e", **({"doc": doc} if doc != "main" else {})}  # noqa: E731
    files, drawn = drawn_ref(own + " q 60 0 0 40 100 100 cm /Im0 Do Q", build=with_image, mask=["image_encoding"])
    case(SPECS, "image/extracted-same-document", "create", "create.content.images",
         [IM + " 8.9.5", f"{CC}: DrawImage(PdfImage, x, y, w, h) draws an image taken from a page, here the document's own"],
         [cap()] + drawn_new, op=OP, create=False, input_pdf=source(own), files=files, drawn=drawn, report={0: {"count": 1, "inline": False}},
         outputs=[{"images": {"count": 1, "items": [dict(width=3, height=2, bpc=8, cs="/DeviceRGB", samples=RGB.hex())]}}])
    blank = Pdf("", media="0 0 200 200").finish()
    files, drawn = drawn_ref("")
    refused = f"{CC}: only an image XObject of the builder's own document that the interpreter reported can be drawn again"
    case(SPECS, "image/extracted-other-document-refused", "create", "create.content.images", [IM, refused],
         [{"do": "open_doc", "file": "src", "as": "src"}, cap("src")] + drawn_new, op=OP, create=False, input_pdf=blank, inputs={"src": "src.pdf"},
         files={**files, "src.pdf": source(own)}, drawn=drawn, report={1: {"count": 1}}, failures=[{"step": 2, "kind": "argument"}], outputs=[{"drawn": drawn}])
    inline = Pdf("q 40 0 0 20 10 10 cm BI /W 2 /H 1 /CS /G /BPC 8 ID \x20\x60 EI Q", media="0 0 200 200").finish()
    files, drawn = drawn_ref("q 40 0 0 20 10 10 cm BI /W 2 /H 1 /CS /G /BPC 8 ID \x20\x60 EI Q")
    case(SPECS, "image/extracted-inline-image-refused", "create", "create.content.images", [IM + " 8.9.7 (inline images)", refused],
         [cap()] + drawn_new, op=OP, create=False, input_pdf=inline, files=files, report={0: {"count": 1, "inline": True}},
         failures=[{"step": 1, "kind": "argument"}], outputs=[{"drawn": drawn}])
    jpg = cc.IMAGES_DIR_READ("rgb.jpg")
    jd = "/Type /XObject /Subtype /Image /Width 16 /Height 8 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode"
    files, drawn = drawn_ref(own + " q 60 0 0 40 100 100 cm /Im0 Do Q", build=lambda p: with_image(p, jd, jpg), mask=["image_encoding"])
    case(SPECS, "image/extracted-jpeg-same-document", "create", "create.content.images",
         [f"{ISO} 7.4.8 (DCTDecode)", f"{CC}: an image drawn again keeps its stored bytes"], [cap()] + drawn_new, op=OP, create=False, input_pdf=source(own, dict_body=jd, data=jpg),
         files={**files, "rgb.jpg": jpg}, drawn=drawn, outputs=[{"images": {"items": [dict(width=16, height=8, filter="/DCTDecode", raw_equals={"kind": "file", "file": "rgb.jpg"})]}}])


def forms():
    FM = f"{ISO} 8.10 (form XObjects)"
    TG = f"{ISO} 11.6.6 (transparency group XObjects), Table 147"
    paint = [c("fill_rgb", 0, 1, 0), c("rect", 0, 0, 25, 25), c("fill")]
    def form(group=None, bbox=(0, 0, 50, 50), **kw):
        t = {"form": list(bbox)}
        if group is not None:
            t["group"] = group
        return {"do": "draw", "target": t, "as": "f", "calls": paint, **kw}
    def fm_build(group="", extra_res=""):
        def b(pdf):
            n = pdf.stream(f"/Type /XObject /Subtype /Form /BBox [0 0 50 50] {group}", "0 1 0 rg 0 0 25 25 re f")
            pdf.resources = f"/XObject << /Fm0 {n} 0 R >>" + extra_res
        return b
    for name, iso, ko in (("not-isolated-not-knockout", False, False), ("isolated", True, False), ("knockout", False, True), ("isolated-knockout", True, True)):
        files, drawn = drawn_ref("/Fm0 Do", build=fm_build(f"/Group << /S /Transparency /I {str(iso).lower()} /K {str(ko).lower()} >>"), mask=["group_cs"])
        case(SPECS, f"form/group-{name}", "create", "create.content.forms", [FM, TG + ": /I and /K default to false"],
             [form({"isolated": iso, "knockout": ko}), draw([c("draw_form", var="f")])], op=OP, files=files, drawn=drawn)
    files, drawn = drawn_ref("/Fm0 Do", build=fm_build(), mask=["group_cs"])
    case(SPECS, "form/no-group-by-default", "create", "create.content.forms", [FM, f"{CC}: a form built without SetTransparencyGroup is a plain form"],
         [form(), draw([c("draw_form", var="f")])], op=OP, files=files, drawn=drawn, outputs=[{"objects": [{"step": 1, "key": "form", "is": "form", "bbox": [0, 0, 50, 50]}]}])
    case(SPECS, "form/bounding-box-and-reference", "create", "create.content.forms", [FM + " 8.10.1 (/BBox)", f"{CC}: Commit returns a PdfFormXObject with its bounding box, document and reference"],
         [form(bbox=(5, 10, 60, 70)), draw([c("draw_form", var="f")])], op=OP,
         report={1: {"bbox": [5, 10, 60, 70], "form_document_is_main": True}},
         outputs=[{"objects": [{"step": 1, "key": "form", "is": "form", "bbox": [5, 10, 60, 70]}]}])
    # one form on two pages, and forms nested
    d2 = [{"do": "blank_page", "index": 1, "width": 200, "height": 200}, form(), draw([c("draw_form", var="f")], {"page": 0}), draw([c("translate", 20, 20), c("draw_form", var="f")], {"page": 1})]
    case(SPECS, "form/one-form-on-two-pages", "create", "create.content.forms", [FM, f"{CC}: a form is drawn any number of times, on any pages"], d2, op=OP,
         expect={"form_xobjects": 1}, outputs=[{"drawn": [{"page": 0, "file": "p0.txt"}, {"page": 1, "file": "p1.txt"}]}],
         files={"p0.txt": cc.ref_text("/Fm0 Do", build=fm_build()).encode(), "p1.txt": cc.ref_text("1 0 0 1 20 20 cm /Fm0 Do", build=fm_build()).encode()})
    inner = {"do": "draw", "target": {"form": [0, 0, 20, 20]}, "as": "in", "calls": [c("fill_rgb", 0, 0, 1), c("rect", 0, 0, 10, 10), c("fill")]}
    outer = {"do": "draw", "target": {"form": [0, 0, 50, 50]}, "as": "f", "calls": [c("draw_form", var="in"), c("fill_rgb", 1, 0, 0), c("rect", 25, 25, 10, 10), c("fill")]}
    def nested(pdf):
        i = pdf.stream("/Type /XObject /Subtype /Form /BBox [0 0 20 20]", "0 0 1 rg 0 0 10 10 re f")
        o = pdf.stream(f"/Type /XObject /Subtype /Form /BBox [0 0 50 50] /Resources << /XObject << /Fi {i} 0 R >> >>", "/Fi Do 1 0 0 rg 25 25 10 10 re f")
        pdf.resources = f"/XObject << /Fm0 {o} 0 R >>"
    files, drawn = drawn_ref("/Fm0 Do", build=nested)
    case(SPECS, "form/nested", "create", "create.content.forms", [FM, f"{CC}: a form may draw another form"], [inner, outer, draw([c("draw_form", var="f")])], op=OP,
         files=files, drawn=drawn, expect={"form_xobjects": 2})
    other = {"do": "new_doc", "as": "d2"}
    foreign = {"do": "draw", "target": {"form": [0, 0, 50, 50], "doc": "d2"}, "as": "g", "calls": paint}
    case(SPECS, "form/of-another-document-refused", "create", "create.content.forms", [FM, f"{CC}: a form belongs to one document"],
         [other, foreign, draw([c("draw_form", var="g")])], op=OP, failures=[{"step": 3, "kind": "argument"}], outputs=[{}])


def std_fonts():
    AFM = "Adobe Core 14 AFM"
    SF = f"{CC}, Fonts (standard 14)"
    t9 = f"{ISO} 9.6.2.2 (standard Type 1 fonts)"
    def fonts(cid, rows, refs, names, **kw):
        steps = [{"do": "std_font", "name": n, "as": f"f{i}", "measure": [{"text": ch, "size": 1000}]} for i, (n, ch, *_r) in enumerate(names)]
        rep = {i + 1: {"base_font": e[2], "measured": [e[3]]} for i, e in enumerate(names)}
        case(SPECS, f"text/{cid}", "create", rows, refs, steps, op=OP, report=rep, **kw)
    # the usual aliases draw and measure as the standard font they stand for (AFM widths of "A", 1000 units)
    fonts("standard-aliases-arial", "create.font.standard", [SF, t9 + " (Arial is metric-compatible with Helvetica)", AFM],
          [("Arial", "A", "Helvetica", 667), ("ArialMT", "A", "Helvetica", 667), ("Arial-BoldMT", "A", "Helvetica-Bold", 722), ("Arial,Bold", "A", "Helvetica-Bold", 722),
           ("Arial-ItalicMT", "A", "Helvetica-Oblique", 667), ("Arial-BoldItalicMT", "A", "Helvetica-BoldOblique", 722)])
    fonts("standard-aliases-times", "create.font.standard", [SF, t9 + " (Times New Roman is metric-compatible with Times)", AFM],
          [("TimesNewRoman", "A", "Times-Roman", 722), ("TimesNewRomanPSMT", "A", "Times-Roman", 722), ("TimesNewRomanPS-BoldMT", "A", "Times-Bold", 722),
           ("TimesNewRoman,Italic", "A", "Times-Italic", 611), ("TimesNewRomanPS-BoldItalicMT", "A", "Times-BoldItalic", 667)])
    fonts("standard-aliases-courier", "create.font.standard", [SF, t9, AFM],
          [("CourierNew", "A", "Courier", 600), ("CourierNewPSMT", "A", "Courier", 600), ("CourierNewPS-BoldMT", "A", "Courier-Bold", 600),
           ("CourierNew,Italic", "A", "Courier-Oblique", 600), ("CourierNewPS-BoldItalicMT", "A", "Courier-BoldOblique", 600)])
    fonts("standard-names-all-fourteen", "create.font.standard", [SF, t9, AFM],
          [("Courier", "A", "Courier", 600), ("Courier-Bold", "A", "Courier-Bold", 600), ("Courier-Oblique", "A", "Courier-Oblique", 600), ("Courier-BoldOblique", "A", "Courier-BoldOblique", 600),
           ("Helvetica", "A", "Helvetica", 667), ("Helvetica-Bold", "A", "Helvetica-Bold", 722), ("Helvetica-Oblique", "A", "Helvetica-Oblique", 667), ("Helvetica-BoldOblique", "A", "Helvetica-BoldOblique", 722),
           ("Times-Roman", "A", "Times-Roman", 722), ("Times-Bold", "A", "Times-Bold", 722), ("Times-Italic", "A", "Times-Italic", 611), ("Times-BoldItalic", "A", "Times-BoldItalic", 667),
           ("Symbol", "\u0391", "Symbol", 722), ("ZapfDingbats", "\u2701", "ZapfDingbats", 974)])
    case(SPECS, "text/standard-name-unknown-refused", "create", "create.font.standard", [SF, f"{CC}: a name that is not a standard font or an alias is refused"],
         [{"do": "std_font", "name": "NoSuchFont", "as": "f"}], op=OP, failures=[{"step": 1, "kind": "argument"}], outputs=[{}])

    # WinAnsi text: the codes of ISO 32000-2 D.2 for the characters, one string per call
    sample = "\u00e9\u20ac\u201c\u2019\u00fc"
    codes = [0xE9, 0x80, 0x93, 0x92, 0xFC]
    show = lambda text: draw([c("font", var="f", size=10), c("draw_text", 10, 100, text=text)])  # noqa: E731
    std = {"do": "std_font", "name": "Courier", "as": "f"}
    case(SPECS, "text/winansi-codes", "create", "create.font.standard", [SF, f"{ISO} D.2 (WinAnsiEncoding)"], [std, show(sample)], op=OP,
         outputs=[{"shown": {"page": [codes]}}])
    # the bullet has one code in the table (octal 225) and the footnote lets every unused code stand for it: judge what a reader sees
    case(SPECS, "text/winansi-bullet", "create", "create.font.standard", [SF, f"{ISO} D.2 (WinAnsiEncoding): bullet, and note 4: unused codes above 40 octal show the bullet"], [std, show("a\u2022b")], op=OP,
         outputs=[{"ptext": [{"page": 0, "contains": "a\u2022b"}]}])
    # a character outside the encoding is drawn as ? and noted in the document's diagnostics
    case(SPECS, "text/outside-encoding-is-question-mark", "create", "create.font.standard", [SF, f"{CC}: a character outside the encoding is drawn as ? and recorded in the document's diagnostics"],
         [std, show("a\u0101b\u65e5c"), {"do": "diagnostics"}], op=OP, outputs=[{"shown": {"page": [[0x61, 0x3F, 0x62, 0x3F, 0x63]]}, "ptext": [{"page": 0, "contains": "a?b?c"}]}],
         report={3: {"diagnostics": [{"message": "re:U\\+0101"}, {"message": "re:U\\+65E5"}]}})
    case(SPECS, "text/encodable-text-leaves-no-diagnostic", "create", "create.font.standard", [SF],
         [std, show("abc" + sample), {"do": "diagnostics"}], op=OP, report={3: {"diagnostics": []}}, outputs=[{}])
    # Symbol and ZapfDingbats use their own built-in encodings (Annex D.5, D.6): the Unicode text of the printed table maps to the table's code
    sy, zd = enc.symbol_table(), enc.zapf_table()
    scodes = [0x61, 0x62, 0x22, 0xA5, 0xB1]
    zcodes = [0x21, 0x22, 0x33, 0x6E]
    for name, table, cs, width in (("Symbol", sy, scodes, 631), ("ZapfDingbats", zd, zcodes, 974)):
        text = "".join(table[x] for x in cs)
        case(SPECS, f"text/{name.lower()}-built-in-encoding", "create", "create.font.standard", [SF, f"{ISO} D.5 and D.6 (built-in encodings of Symbol and ZapfDingbats)"],
             [{"do": "std_font", "name": name, "as": "f", "measure": [{"text": table[cs[0]], "size": 1000}]}, show(text), {"do": "diagnostics"}], op=OP,
             report={1: {"base_font": name, "measured": [width]}, 3: {"diagnostics": []}},
             outputs=[{"shown": {"page": [cs]}, "ptext": [{"page": 0, "contains": text}]}])
    # a character a symbolic font cannot show is drawn as ? too
    case(SPECS, "text/symbol-outside-encoding", "create", "create.font.standard", [SF],
         [{"do": "std_font", "name": "Symbol", "as": "f"}, show("\u65e5"), {"do": "diagnostics"}], op=OP, outputs=[{"shown": {"page": [[0x3F]]}}], report={3: {"diagnostics": [{"message": "re:U\\+65E5"}]}})


def stamps():
    ST = f"{CC}, Builders (Stamps)"
    red = {"do": "draw", "target": {"page": 0}, "calls": [c("fill_rgb", 1, 0, 0), c("rect", 0, 0, 200, 100), c("fill")]}
    std = {"do": "std_font", "name": "Courier", "as": "f"}
    for place, kinds in (("overlay", ["fill", "text"]), ("underlay", ["text", "fill"])):
        case(SPECS, f"stamp/text-placement-{place}", "create", "create.stamp.placement",
             [ST, f"{CC}: over or under the page's content", f"{ISO} 8.2 (graphics objects are painted in the order of the content)"],
             [red, std, {"do": "text_stamp", "text": "DRAFT", "font": "f", "size": 20, "options": {"placement": place}}], op=OP, page=(200, 100),
             outputs=[{"order": {"page": 0, "kinds": kinds}, "ptext": [{"page": 0, "contains": "DRAFT"}],
                       "words": [{"page": 0, "text": "DRAFT", "x_min": 70, "x_max": 130, "y_min": 42, "y_max": 58, "tol": 9}]}])
    case(SPECS, "stamp/text-placement-default-is-overlay", "create", "create.stamp.placement", [ST, f"{CC}: the default placement is over the content"],
         [red, std, {"do": "text_stamp", "text": "DRAFT", "font": "f", "size": 20}], op=OP, page=(200, 100), outputs=[{"order": {"page": 0, "kinds": ["fill", "text"]}}])


def reproducible():
    ID = "00112233445566778899aabbccddeeff"
    O = "docs/content-creation.md, Reproducible output"
    steps = [{"do": "std_font", "name": "Helvetica", "as": "h"}, {"do": "font", "file": "fnt", "as": "e", "subset": True}, {"do": "png", "file": "png", "as": "i"},
             draw([c("font", var="h", size=12), c("draw_text", 10, 150, text="Plain text"), c("font", var="e", size=12), c("draw_text", 10, 120, text="Embedded"),
                   c("draw_image", 100, 20, 50, 40, var="i"), c("rect", 10, 10, 60, 40), c("stroke"), c("transform", 1, 0.2, 0, 1, 0, 0), c("rect", 20, 20, 30, 30), c("fill")]),
             {"do": "text_stamp", "text": "COPY", "font": "h", "size": 30, "options": {"opacity": 0.5, "rotation": 30}},
             {"do": "image_stamp", "image": "i", "width": 20, "height": 20, "options": {"center_x": 30, "center_y": 30}}]
    files = {"fnt": "kit-text.ttf", "png": "rgb8.png"}
    def rep(cid, mode, opts, **kw):
        case(SPECS, f"writer/save-reproducible-{cid}", "create", ["create.output.deterministic", "create.writer.id"], [O, f"{ISO} 14.4 (file identifiers)"], steps, op=OP,
             inputs={"fnt": "kit-text.ttf", "png": "rgb8.png"}, save={"mode": "full", "times": 2, "options": {"document_id": ID, **opts}},
             expect={"repeat": mode, "outputs_equal": True}, outputs=[{"id": [ID, ID], "pages": [{"text": "Plain text"}]}] * 2, **kw)
    rep("again-in-the-process", "process", {"compress": True})
    rep("fresh-process-table", "fresh", {"compress": False, "xref": "table"})
    rep("fresh-process-object-streams", "fresh", {"compress": True, "object_streams": True, "xref": "stream"})
    # an existing document keeps the /ID it has; saving it again changes nothing
    pdf = Pdf("0 g 10 10 50 50 re f", media="0 0 200 200").finish().replace(b"/Root 1 0 R >>", b"/Root 1 0 R /ID [<0123456789abcdef0123456789abcdef> <fedcba9876543210fedcba9876543210>] >>")
    case(SPECS, "writer/save-keeps-existing-id", "create", "create.output.deterministic", [O, f"{ISO} 14.4: the identifier is created when the file is first written and kept when it is rewritten"],
         [draw([c("rect", 100, 100, 20, 20), c("fill")])], op=OP, create=False, input_pdf=pdf, save={"mode": "full", "times": 2, "options": {"compress": True}},
         expect={"repeat": "fresh", "outputs_equal": True},
         outputs=[{"id": ["0123456789abcdef0123456789abcdef", "fedcba9876543210fedcba9876543210"]}] * 2)
    case(SPECS, "writer/save-new-document-gets-an-id", "create", "create.output.deterministic", [O, f"{ISO} 14.4: a new document gets an identifier unless the caller supplies one"],
         [draw([c("rect", 100, 100, 20, 20), c("fill")])], op=OP, outputs=[{"id": "derived"}])


def stream_state():
    W = f"{CC}, Streaming creation"
    pg = lambda w=200, h=100: {"do": "begin_page", "width": w, "height": h}  # noqa: E731
    paint = {"do": "draw", "target": {"writer_page": True}, "calls": [c("rect", 10, 10, 50, 30), c("fill")]}
    steps = [pg(200, 100), {"do": "page_state"}, paint, {"do": "page_state"}, {"do": "writer_state"}, pg(300, 150), {"do": "page_state"}, paint, {"do": "writer_state"},
             {"do": "finish"}, {"do": "writer_state"}]
    case(SPECS, "writer/page-and-bytes-state", "create", "create.writer.stream", [W, f"{ISO} 7.5 (file structure)", f"{CC}: pages are written as they are committed; BytesWritten counts what has been written"],
         steps, op=OP, create=False, writer={}, report={
             0: {"index": 0}, 1: {"width": 200, "height": 100, "page_index": 0, "is_committed": False},
             3: {"width": 200, "height": 100, "page_index": 0, "is_committed": True}, 4: {"page_count": 1},
             5: {"index": 1}, 6: {"width": 300, "height": 150, "page_index": 1, "is_committed": False}, 8: {"page_count": 2}, 10: {"page_count": 2}},
         expect={"compare": [{"a": "4/bytes_written", "op": ">", "b": 0}, {"a": "4/bytes_written", "op": "<", "b": "8/bytes_written"},
                             {"a": "8/bytes_written", "op": "<", "b": "10/bytes_written"}, {"a": "10/bytes_written", "op": "==", "b": "10/stream_length"}]},
         outputs=[{"page_count": 2, "pages": [{"media": [0, 0, 200, 100]}, {"media": [0, 0, 300, 150]}],
                   "objects": [{"step": 3, "key": "reference", "is": "page", "page": 0}, {"step": 6, "key": "reference", "is": "page", "page": 1}]}])
    case(SPECS, "writer/page-reference-after-commit", "create", "create.writer.stream", [W, f"{CC}: Reference is the reference the page is written under, valid before and after Commit"],
         [pg(), {"do": "page_state"}, paint, {"do": "page_state"}], op=OP, create=False, writer={},
         expect={"compare": [{"a": "1/reference", "op": "==", "b": "3/reference"}]},
         outputs=[{"objects": [{"step": 1, "key": "reference", "is": "page", "page": 0}]}])


def writer_diagnostics():
    W = f"{CC}, Streaming creation"
    pg = {"do": "begin_page", "width": 200, "height": 100}
    def wd(cid, refs, steps, **kw):
        case(SPECS, f"writer/diagnostics-{cid}", "create", "create.writer.diagnostics", [W] + refs, steps, op=OP, create=False, writer={}, **kw)
    wd("character-outside-the-encoding", [f"{CC}: a character outside a standard font's encoding is drawn as ? and noted in Diagnostics"],
       [{"do": "std_font", "name": "Courier", "as": "f"}, pg, {"do": "draw", "target": {"writer_page": True}, "calls": [c("font", var="f", size=10), c("draw_text", 10, 50, text="a\u0101b")]}, {"do": "writer_state"}],
       report={3: {"diagnostics": [{"message": "re:U\\+0101"}]}}, outputs=[{"shown": {"page": [[0x61, 0x3F, 0x62]]}}])
    wd("glyph-missing-from-embedded-font", [f"{CC}: a character with no glyph is drawn as .notdef and recorded"],
       [{"do": "font", "file": "fnt", "as": "e"}, pg, {"do": "draw", "target": {"writer_page": True}, "calls": [c("font", var="e", size=10), c("draw_text", 10, 50, text="a\u65e5")]}, {"do": "writer_state"}],
       inputs={"fnt": "kit-text.ttf"}, report={3: {"diagnostics": [{"message": "re:U\\+65E5"}]}}, outputs=[{}])
    wd("damaged-png-chunk-is-dropped", [f"{CC}, PNG images: a CRC mismatch in tRNS drops the chunk with a warning", "W3C PNG specification 5.4 (an ancillary chunk may be ignored)"],
       [{"do": "png", "file": "png", "as": "i"}, pg, {"do": "draw", "target": {"writer_page": True}, "calls": [c("draw_image", 10, 10, 50, 40, var="i")]}, {"do": "writer_state"}],
       inputs={"png": "bad-trns-crc.png"}, report={3: {"diagnostics": [{"message": "re:tRNS"}]}},
       outputs=[{"images": {"count": 1, "items": [dict(width=im.W, height=im.H, bpc=8, cs="/DeviceRGB", samples=cc_rgb_hex())]}}])
    wd("several-notes-keep-their-order", [f"{CC}: Diagnostics lists the messages in the order they arose"],
       [{"do": "std_font", "name": "Courier", "as": "f"}, pg, {"do": "draw", "target": {"writer_page": True}, "calls": [c("font", var="f", size=10), c("draw_text", 10, 50, text="\u0101"), c("draw_text", 10, 30, text="\u0102")]}, {"do": "writer_state"}],
       report={3: {"diagnostics": [{"message": "re:U\\+0101"}, {"message": "re:U\\+0102"}]}}, outputs=[{}])
    wd("clean-document-has-none", [W], [{"do": "std_font", "name": "Courier", "as": "f"}, pg, {"do": "draw", "target": {"writer_page": True}, "calls": [c("font", var="f", size=10), c("draw_text", 10, 50, text="plain")]}, {"do": "writer_state"}],
       report={3: {"diagnostics": []}}, outputs=[{}])


def cc_rgb_hex():
    return "".join(bytes(im.rgb(x, y)).hex() for y in range(im.H) for x in range(im.W))


def build():
    images()
    forms()
    std_fonts()
    stamps()
    reproducible()
    stream_state()
    writer_diagnostics()


def cases():
    SPECS.clear()
    build()
    return list(SPECS)
