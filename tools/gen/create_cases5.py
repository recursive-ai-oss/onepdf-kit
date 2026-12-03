"""Cases of the `create` suite, part five: the streaming writer's info, print pages, outline, structure tree, fonts and images, reserved forms, limits
and diagnostics, and `LeaveOpen`. Each case is read back with qpdf; the expectations are the construction (what the script asked the writer to write)."""

from __future__ import annotations

from gen.create_cases import c
from gen.create_common import ISO, case

SPECS: list = []
OP = "compose"
W = "docs/content-creation.md, Streaming creation"


def page(w=200, h=100):
    return [{"do": "begin_page", "width": w, "height": h}, {"do": "draw", "target": {"writer_page": True}, "calls": [c("rect", 10, 10, 50, 30), c("fill")]}]


def wc(cid, rows, opts, steps, outputs=None, refs=None, **kw):
    case(SPECS, f"writer/{cid}", "create", rows, [W, f"{ISO} 7.5 (file structure)"] + (refs or []), steps, op=OP, create=False, writer=opts, outputs=outputs if outputs is not None else [{}], **kw)


def build():
    info = [("Title", "Report"), ("Author", "Kit"), ("Subject", "Subject line"), ("Keywords", "a, b"), ("Creator", "Maker")]
    wc("info-keys", "create.writer.info", {}, [{"do": "set_info", "key": k, "value": v} for k, v in info] + page(),
       refs=[f"{ISO} 14.3.3 (document information dictionary)"], outputs=[{"at": [{"path": f"Info/{k}", "text_prefix": v} for k, v in info]}])
    wc("leave-open-changes-the-stream", "create.writer.leaveopen", {"leave_open": True}, page() + [{"do": "left_open"}], report={2: {"stream_open": True}}, outputs=[{"page_count": 1}],
       refs=["docs/content-creation.md: LeaveOpen true leaves the caller's stream open and usable after Finish; false closes it"])
    wc("leave-open-default-closes-the-stream", "create.writer.leaveopen", {}, page() + [{"do": "left_open"}], report={2: {"stream_open": False}}, outputs=[{"page_count": 1}])
    # print pages: trim 100 x 60 with 5 bleed and 20 slug; crop and registration marks live in the slug
    marks = {"do": "begin_print_page", "trim_width": 100, "trim_height": 60, "bleed": 5, "slug": 20, "marks": {"crop": True, "registration": True}}
    draw0 = {"do": "draw", "target": {"writer_page": True}, "calls": []}
    wc("print-slug-and-marks", "create.writer.print", {}, [marks, draw0], refs=[f"{ISO} 14.11.2 (page boundaries: media, bleed, trim boxes)"],
       outputs=[{"pages": [{"media": [0, 0, 150, 110], "bleed": [20, 20, 130, 90], "trim": [25, 25, 125, 85], "marks_in_slug": True, "separation_all": True}]}])
    wc("print-crop-marks-only", "create.writer.print", {}, [{**marks, "marks": {"crop": True, "registration": False}}, draw0],
       outputs=[{"pages": [{"media": [0, 0, 150, 110], "marks_in_slug": True, "separation_all": True}]}])
    wc("print-margins-per-side", "create.writer.print", {}, [{"do": "begin_print_page", "trim_width": 100, "trim_height": 60, "bleed_margins": [1, 2, 3, 4], "slug_margins": [10, 0, 0, 5]}, draw0],
       refs=["docs/content-creation.md: PdfPrintMargins left, bottom, right, top"],
       outputs=[{"pages": [{"media": [0, 0, 100 + 1 + 3 + 10 + 0, 60 + 2 + 4 + 0 + 5 + 0 if False else 60 + 2 + 4 + 0 + 5], "trim": [11, 2, 111, 62]}]}])
    # outline
    two = page() + page()
    marks_ = [{"do": "bookmark", "title": "One", "level": 0, "page": 0, "top": 90}, {"do": "bookmark", "title": "Two", "level": 1, "page": 1, "top": 50}, {"do": "bookmark", "title": "Three", "level": 0, "page": 1}]
    wc("outline-levels-and-destinations", "create.writer.outline", {}, two + marks_ + [{"do": "named_dest", "name": "d1", "page": 1, "top": 40}, {"do": "label_range", "page": 0, "style": "lower_roman"},
                                                                                  {"do": "label_range", "page": 1, "style": "arabic", "prefix": "A-", "start": 5}, {"do": "writer_state"}],
       refs=[f"{ISO} 12.3.3 (document outline), 12.3.2.3 (named destinations), 12.4.2 (page labels)"], report={len(two) + 6: {"bookmark_count": 3, "page_count": 2}},
       outputs=[{"outlines": [{"title": "One", "page": 1, "kids": [{"title": "Two", "page": 2, "kids": []}]}, {"title": "Three", "page": 2, "kids": []}], "named_dests": {"d1": 2}, "labels": ["i", "A-5"]}])
    wc("outline-level-skipping-is-refused", "create.writer.outline", {}, page() + [{"do": "bookmark", "title": "Deep", "level": 3, "page": 0}], failures=[{"step": 2, "kind": "argument"}], outputs=[{}],
       refs=["docs/content-creation.md: a bookmark level may be at most one deeper than the previous"])
    wc("outline-page-out-of-range-is-refused", "create.writer.outline", {}, page() + [{"do": "bookmark", "title": "Gone", "level": 0, "page": 7}], failures=[{"step": 2, "kind": "argument"}], outputs=[{}])
    # structure tree
    tagged = [{"do": "begin_page", "width": 200, "height": 100}, {"do": "begin_struct", "type": "Document", "as": "doc"}, {"do": "begin_struct", "type": "Sect", "as": "sect", "parent": "doc"},
              {"do": "begin_struct", "type": "P", "as": "p", "parent": "sect", "options": {"lang": "en-US", "alt": "alt text", "actual_text": "actual", "title": "T", "id": "p1", "expansion": "ex"}},
              {"do": "tagged_content", "element": "p"}, {"do": "draw", "target": {"writer_page": True}, "calls": [c("rect", 10, 10, 50, 30), c("fill")]}, {"do": "current_struct"}]
    wc("structure-elements-nest-and-carry-options", "create.writer.structure", {"language": "en-US"}, tagged + [{"do": "end_struct"}, {"do": "end_struct"}, {"do": "end_struct"}], report={6: {"type": "P"}},
       refs=[f"{ISO} 14.7.2 (structure hierarchy), 14.7.4 (structure attributes), 14.8.4 (tagged PDF structure types)"],
       outputs=[{"struct": {"types": ["Document", "P", "Sect"], "pages": [0]} if False else {"types": ["Document", "P", "Sect"], "pages": [1]},
                 "at": [{"path": "Root/StructTreeRoot/K", "optional": True}, {"path": "Root/MarkInfo/Marked", "is": True}]}])
    wc("structure-role-map", "create.writer.structure", {}, [{"do": "map_role", "custom": "Para", "standard": "P"}, {"do": "begin_page", "width": 200, "height": 100}, {"do": "begin_struct", "type": "Para", "as": "e"}, {"do": "tagged_content", "element": "e"}, {"do": "draw", "target": {"writer_page": True}, "calls": [c("rect", 10, 10, 50, 30), c("fill")]}, {"do": "end_struct"}], refs=[f"{ISO} 14.7.4.2 (role mapping)"],
       outputs=[{"at": [{"path": "Root/StructTreeRoot/RoleMap/Para", "is": {"name": "P"}}]}])
    tbl = [{"do": "begin_page", "width": 200, "height": 100}, {"do": "begin_struct", "type": "Table", "as": "t", "options": {"attributes": {"kind": "table", "col_span": 1}}},
           {"do": "begin_struct", "type": "TR", "as": "tr", "parent": "t"}, {"do": "begin_struct", "type": "TH", "as": "th", "parent": "tr", "options": {"attributes": {"kind": "table_header", "scope": "Column", "col_span": 2}}},
           {"do": "end_struct", "element": "th"}, {"do": "end_struct", "element": "tr"}, {"do": "end_struct", "element": "t"}, {"do": "draw", "target": {"writer_page": True}, "calls": []}]
    wc("structure-attributes-and-explicit-end", "create.writer.structure", {}, tbl, refs=[f"{ISO} 14.8.5.7 (table attributes)"], outputs=[{"struct": {"types": ["TH", "TR", "Table"], "pages": []}}])
    wc("structure-end-without-begin-is-refused", "create.writer.structure", {}, page() + [{"do": "end_struct"}], failures=[{"step": 2, "kind": "state"}], outputs=[{}])
    wc("structure-bookmark-and-destination-elements", "create.writer.structure", {}, [{"do": "begin_page", "width": 200, "height": 100}, {"do": "begin_struct", "type": "Document", "as": "d"},
       {"do": "begin_struct", "type": "H1", "as": "h", "parent": "d"}, {"do": "end_struct", "element": "h"}, {"do": "end_struct", "element": "d"}, {"do": "draw", "target": {"writer_page": True}, "calls": []},
       {"do": "bookmark", "title": "Heading", "level": 0, "page": 0}, {"do": "named_dest", "name": "top", "page": 0}, {"do": "set_bookmark_element", "index": 0, "element": "h"}, {"do": "set_dest_element", "name": "top", "element": "h"}],
       outputs=[{"struct": {"types": ["Document", "H1"], "pages": []}, "outlines": [{"title": "Heading", "page": 1, "kids": []}], "named_dests": {"top": 1}}])
    # fonts and images added to the writer
    wc("fonts-and-images-on-the-writer", "create.writer.fonts", {}, [{"do": "std_font", "name": "Courier", "as": "f"}, {"do": "raw_image", "width": 2, "height": 1, "color": "rgb", "samples": "ff000000ff00", "as": "i"},
       {"do": "begin_page", "width": 200, "height": 100}, {"do": "draw", "target": {"writer_page": True}, "calls": [c("font", var="f", size=12), c("draw_text", 10, 50, text="Hi"), c("draw_image", 100, 20, 40, 20, var="i")]}],
       report={0: {"base_font": "Courier"}, 1: {"width": 2, "height": 1, "has_alpha": False}},
       outputs=[{"pages": [{"text": "Hi"}], "images": {"count": 1, "items": [{"width": 2, "height": 1, "bpc": 8}]}}])
    # reserved forms
    wc("reserved-form-filled-after-its-pages", "create.writer.forms", {}, [{"do": "reserve_form", "bbox": [0, 0, 40, 20], "as": "rf"}, {"do": "begin_page", "width": 200, "height": 100},
       {"do": "draw", "target": {"writer_page": True}, "calls": [c("draw_form", var="rf")]}, {"do": "draw", "target": {"writer_form": "rf"}, "calls": [c("rect", 0, 0, 40, 20), c("fill")]}],
       refs=[f"{ISO} 8.10 (form XObjects)"], expect={"form_xobjects": 1}, outputs=[{"pages": [{"content_has": ["Do"]}]}])
    wc("form-built-before-use", "create.writer.forms", {}, [{"do": "draw", "target": {"writer_form": [0, 0, 20, 20]}, "calls": [c("rect", 0, 0, 20, 20), c("fill")]}, {"do": "begin_page", "width": 200, "height": 100}, {"do": "draw", "target": {"writer_page": True}, "calls": []}],
       outputs=[{}], expect={"form_xobjects": 1})
    # limits and diagnostics
    wc("limits-bound-the-object-count", "create.writer.limits", {"limits": {"max_objects": 12}}, page() * 5, failures=[{"step": 8, "kind": "limit"}, {"step": 9, "kind": "state"}, {"step": 10, "kind": "limit"}], outputs=[],
       refs=["docs/content-creation.md: PdfLimits bound the writer"], )
    wc("diagnostics-start-empty", "create.writer.diagnostics", {}, page() + [{"do": "writer_state"}], report={2: {"diagnostics": []}}, outputs=[{}])


def cases():
    SPECS.clear()
    build()
    return list(SPECS)
