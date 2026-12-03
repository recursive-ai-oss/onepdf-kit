"""Cases of the `create` suite, part three: page content, forms, stamps, embedded fonts, glyph runs and the streaming writer."""

from __future__ import annotations

from gen import create_common as cc
from gen.create_cases import OP, SPECS, G, c, draw, CRES, R83, R9
from gen.create_common import ISO, case, drawn_ref
from gen.interpret_pdf import Pdf

FONT = "kit-text.ttf"
EMB = "docs/content-creation.md, Fonts (embedded)"


def page_pdf(content="0 0 1 rg 10 10 50 50 re f"):
    return Pdf(content, media="0 0 200 200").finish()


def begin():
    orig = "0 0 1 rg 10 10 50 50 re f"
    new = [c("fill_rgb", 1, 0, 0), c("rect", 20, 20, 50, 50), c("fill")]
    nref = "1 0 0 rg 20 20 50 50 re f"
    for place, ref in (("overlay", orig + " " + nref), ("underlay", nref + " " + orig)):
        files, drawn = drawn_ref(ref)
        case(SPECS, f"content/begin/{place}", "create", "create.content.begin",
             ["docs/content-creation.md, Builders: overlay content is drawn after the page's own, underlay before it"],
             [draw(new, {"page": 0, "placement": place})], op=OP, create=False, input_pdf=page_pdf(orig), files=files, drawn=drawn,
             outputs=[{"pages": [{"content_has": [orig]}]}])
    files, drawn = drawn_ref(orig)
    case(SPECS, "content/begin/nothing-before-commit", "create", "create.content.begin", ["docs/content-creation.md: nothing is written to the page before Commit"],
         [draw(new, commit=False)], op=OP, create=False, input_pdf=page_pdf(orig), files=files, drawn=drawn)
    files, drawn = drawn_ref("q 0 1 0 rg 5 w 1 0 0 1 50 50 cm q 10 10 20 20 re f Q Q 0 0 1 rg 100 100 20 20 re f")
    case(SPECS, "content/begin/shields-unbalanced-content", "create", "create.content.begin",
         ["docs/content-creation.md: the page's own content is wrapped in q ... Q with one extra Q per q it leaves open, so a stray state cannot reach new content"],
         [draw([c("fill_rgb", 0, 0, 1), c("rect", 100, 100, 20, 20), c("fill")])], op=OP, create=False, input_pdf=page_pdf("0 1 0 rg 5 w 1 0 0 1 50 50 cm q 10 10 20 20 re f"),
         files=files, drawn=drawn)


def forms():
    FM = f"{ISO} 8.10 (form XObjects)"
    def build(group=""):
        def b(pdf):
            n = pdf.stream(f"/Type /XObject /Subtype /Form /BBox [0 0 50 50] {group}", "0 1 0 rg 0 0 25 25 re f")
            pdf.resources = f"/XObject << /Fm0 {n} 0 R >>"
        return b
    form = {"do": "draw", "target": {"form": [0, 0, 50, 50]}, "as": "f", "calls": [c("fill_rgb", 0, 1, 0), c("rect", 0, 0, 25, 25), c("fill")]}
    G("form/draw-twice", "create.content.forms", [FM + " 8.10.1", "docs/content-creation.md: a form is drawn any number of times, positioned by the transform stack"],
      [c("draw_form", var="f"), c("translate", 100, 100), c("draw_form", var="f")], "q /Fm0 Do Q q 1 0 0 1 100 100 cm /Fm0 Do Q" if False else "/Fm0 Do 1 0 0 1 100 100 cm /Fm0 Do",
      build=build(), steps_before=[form])
    form_g = dict(form, target={"form": [0, 0, 50, 50], "group": {"isolated": True, "knockout": False}})
    G("form/transparency-group", "create.content.forms", [FM, f"{ISO} 11.6.6 (transparency group XObjects)"],
      [c("fill_opacity", 0.5), c("draw_form", var="f")], "/G0 gs /Fm0 Do", res="/ExtGState << /G0 << /ca 0.5 >> >>", mask=["group_cs"],
      build=lambda pdf: (build("/Group << /S /Transparency /I true /K false >>")(pdf), setattr(pdf, "resources", pdf.resources + " /ExtGState << /G0 << /ca 0.5 >> >>")), steps_before=[form_g])
    ex = Pdf("/Fm0 Do", "/XObject << /Fm0 5 0 R >>", media="0 0 200 200")
    ex.stream("/Type /XObject /Subtype /Form /BBox [0 0 50 50]", "1 0 0 rg 0 0 40 40 re f", number=5)
    files, drawn = drawn_ref("/Fm0 Do /Fm0 Do 0 0 1 rg 100 100 20 20 re f", "/XObject << /Fm0 5 0 R >>", build=lambda p: p.stream("/Type /XObject /Subtype /Form /BBox [0 0 50 50]", "1 0 0 rg 0 0 40 40 re f", number=5))
    case(SPECS, "form/draw-existing-stream", "create", "create.content.forms", [FM, "docs/content-creation.md: DrawForm(PdfStream) draws a Form XObject already in the document"],
         [draw([{"op": "draw_form", "existing": {"page": 0, "name": "Fm0"}}, c("fill_rgb", 0, 0, 1), c("rect", 100, 100, 20, 20), c("fill")])], op=OP, create=False, input_pdf=ex.finish(), files=files, drawn=drawn,
         outputs=[{}])


def stamps():
    ST = "docs/content-creation.md, Builders (Stamps)"
    for pages, cid in (([0], "one-page"), (None, "all-pages")):
        steps = [{"do": "blank_page", "width": 200, "height": 100}, {"do": "blank_page", "width": 200, "height": 100}, {"do": "std_font", "name": "Courier", "as": "f"},
                 {"do": "text_stamp", "text": "DRAFT", "font": "f", "size": 20, **({"pages": pages} if pages else {})}]
        case(SPECS, f"stamp/text-pages-{cid}", "create", "create.stamp.text", [ST, "docs/content-creation.md: default all pages, centred on the CropBox"], steps, op=OP, page=(200, 100),
             outputs=[{"ptext": [{"page": 0, "contains": "DRAFT"}] + ([{"page": 1, "contains": "DRAFT"}] if not pages else [{"page": 1, "equals": ""}]),
                       "words": [{"page": 0, "text": "DRAFT", "x_min": 70, "x_max": 130, "tol": 2}]}])
    base = [{"do": "std_font", "name": "Courier", "as": "f"}]
    def tstamp(cid, rows, opts, **out):
        case(SPECS, f"stamp/text-{cid}", "create", rows, [ST], base + [{"do": "text_stamp", "text": "DRAFT", "font": "f", "size": 20, "options": opts}], op=OP,
             outputs=[{"records": [dict(kind="text", **out)]}])
    tstamp("opacity", "create.stamp.opacity", {"opacity": 0.25}, gs_contains=["fa=0.25"])
    tstamp("color", "create.stamp.color", {"color": [1, 0.5, 0]}, gs_contains=["fill=rgb(1 0.5 0)"])
    tstamp("blend", "create.stamp.blend", {"blend": "multiply"}, gs_contains=["bm=Multiply"])
    tstamp("rotation", "create.stamp.rotation", {"rotation": 45}, angle=45)
    tstamp("rotation-negative", "create.stamp.rotation", {"rotation": -30}, angle=-30)
    case(SPECS, "stamp/text-center", "create", "create.stamp.center", [ST], base + [{"do": "text_stamp", "text": "DRAFT", "font": "f", "size": 20, "options": {"center_x": 50, "center_y": 30}}],
         op=OP, outputs=[{"words": [{"page": 0, "text": "DRAFT", "x_min": 20, "x_max": 80, "tol": 2}]}])
    # image stamps: the image's unit square is placed around the centre, so the display list is exact
    img = {"do": "raw_image", "width": 2, "height": 1, "color": "gray", "samples": "2060", "as": "i"}
    cases = {"centre": ({}, "q 1 0 0 1 100 100 cm 1 0 0 1 -20 -10 cm /Fm0 Do Q"),
             "centre-explicit": ({"center_x": 50, "center_y": 30}, "q 1 0 0 1 50 30 cm 1 0 0 1 -20 -10 cm /Fm0 Do Q"),
             "rotation": ({"rotation": 90}, "q 0 1 -1 0 100 100 cm 1 0 0 1 -20 -10 cm /Fm0 Do Q")}
    def build(pdf):
        n = pdf.stream("/Type /XObject /Subtype /Image /Width 2 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8", bytes([0x20, 0x60]))
        f = pdf.stream(f"/Type /XObject /Subtype /Form /BBox [0 0 40 20] /Resources << /XObject << /Im0 {n} 0 R >> >>", "40 0 0 20 0 0 cm /Im0 Do")
        pdf.resources = f"/XObject << /Fm0 {f} 0 R >>"
    for name, (opts, ref) in cases.items():
        files, drawn = drawn_ref(ref, build=build, mask=["image_encoding"])
        case(SPECS, f"stamp/image-{name}", "create", "create.stamp.image" if name == "centre" else ["create.stamp.image", "create.stamp.center" if "explicit" in name else "create.stamp.rotation"], [ST, f"{ISO} 8.3.4"],
             [img, {"do": "image_stamp", "image": "i", "width": 40, "height": 20, "options": opts}], op=OP, page=(200, 200), files=files, drawn=drawn)
    files, drawn = drawn_ref("/Im0 Do", build=lambda pdf: None, mask=["image_encoding"])
    # page rotation: a stamp on a page shown turned by /Rotate reads upright (docs/content-creation.md, Coordinates and numbers)
    case(SPECS, "stamp/image-compensates-page-rotation", "create", "create.stamp.image", [ST, f"{ISO} 7.7.3.3 (/Rotate is clockwise)"],
         [{"do": "blank_page", "index": 0, "width": 200, "height": 100, "rotate": 90}, img, {"do": "image_stamp", "image": "i", "width": 40, "height": 20}], op=OP, create=True, page=None,
         outputs=[{"records": [{"kind": "image", "gs_contains": ["ctm=[40 0 0 -20 30 110]"]}]}])
    pl = {"over": "overlay", "under": "underlay"}
    for k, v in pl.items():
        case(SPECS, f"stamp/image-placement-{k}", "create", "create.stamp.placement", [ST, "docs/content-creation.md: over or under the page's content"],
             [{"do": "draw", "target": {"page": 0}, "calls": [c("fill_rgb", 1, 0, 0), c("rect", 0, 0, 200, 200), c("fill")]}, img,
              {"do": "image_stamp", "image": "i", "width": 40, "height": 20, "options": {"placement": v}}], op=OP,
             outputs=[{"drawn": [{"page": 0, "file": "expected.txt", "mask": ["image_encoding"]}]}],
             files={"expected.txt": cc.ref_text(("0 0 0 rg" if False else "") + ("q 1 0 0 rg 0 0 200 200 re f Q q 1 0 0 1 80 90 cm /Fm0 Do Q" if k == "over" else "q 1 0 0 1 80 90 cm /Fm0 Do Q q 1 0 0 rg 0 0 200 200 re f Q"), build=build).encode()})
    # a text stamp (and an image stamp) share one form: one Form XObject drawn on each page
    case(SPECS, "stamp/shared-form", "create", "create.stamp.text", [ST, "docs/content-creation.md: stamps draw into one shared form and place it on each chosen page"],
         [{"do": "blank_page", "width": 200, "height": 100}, {"do": "blank_page", "width": 200, "height": 100}, {"do": "blank_page", "width": 200, "height": 100}] + base +
         [{"do": "text_stamp", "text": "COPY", "font": "f", "size": 12}], op=OP, page=(200, 100), expect={"form_xobjects": 1})


def build():
    begin(); forms(); stamps()
