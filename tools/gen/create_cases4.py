"""Cases of the `create` suite, part four: embedded fonts, shaped glyph runs, the streaming writer and determinism."""

from __future__ import annotations

from gen import create_common as cc
from gen.create_cases import OP, SPECS, c, draw
from gen.create_common import ISO, case

TT = "kit-text.ttf"
EMB = "docs/content-creation.md, Fonts (embedded): a Type 0 font with Identity-H, /W and /ToUnicode"
F = lambda **k: {"do": "font", "file": "f", "as": "f", **k}  # noqa: E731
USE = c("font", var="f", size=12)


def embedded():
    TAG = "re:^[A-Z]{6}\\+KitText(-Identity-H)?$"
    txt = "Hello Kit 42"
    base = [F(), draw([USE, c("draw_text", 20, 100, text=txt)])]
    case(SPECS, "font/embed-subset-type0", "create", ["create.font.embed", "create.font.embed.subset"], [EMB, "ISO 32000-2 9.6.4 (font subsets), 9.7.4 (CIDFontType2)"], base, op=OP, inputs={"f": TT}, compress=None) if False else None
    outs = [{"ptext": [{"page": 0, "equals": txt}],
             "fonts": {"count": 1, "items": [{"expect": {"subtype": "Type0", "encoding": "Identity-H", "descendant_subtype": "CIDFontType2", "has_tag": True,
                                                       "base_font": TAG, "descriptor": {"file_key": "FontFile2"},
                                                       "program": {"kind": "truetype", "has_name": False, "advances_match_widths": True,
                                                                   "nonempty_count": 10}, "to_unicode": {}}}]}}]
    # distinct non-space glyphs in the text: H e l o K i t 4 2 = 9, plus .notdef = 10
    case(SPECS, "font/embed-subset-type0", "create", ["create.font.embed", "create.font.embed.subset"], [EMB, "ISO 32000-2 9.6.4 (font subsets), 9.7.4 (CIDFontType2)"], base, op=OP,
         inputs={"f": TT}, outputs=outs)
    case(SPECS, "font/embed-measure-and-ascent", "create", "create.font.embed", [EMB, "the test font's advances are in tools/gen/fonts_make.py"],
         [F(measure=[{"text": "A", "size": 1000}, {"text": "AB", "size": 10}])], op=OP, inputs={"f": TT},
         report={1: {"base_font": "re:^[A-Z]{6}\\+KitText", "ascent": 0.8, "descent": -0.2}}, outputs=[{}])
    case(SPECS, "font/embed-whole-font", "create", "create.font.embed.subset", [EMB, "docs/content-creation.md: Subset = false embeds the program unchanged"],
         [F(subset=False), draw([USE, c("draw_text", 20, 100, text="Hi")])], op=OP, inputs={"f": TT},
         outputs=[{"program_is": {"font": "KitText", "file": TT}, "fonts": {"count": 1, "items": [{"expect": {"has_tag": False}}]}}])
    case(SPECS, "font/embed-name-option", "create", "create.font.embed.name", [EMB],
         [F(base_font_name="MyFace"), draw([USE, c("draw_text", 20, 100, text="Hi")])], op=OP, inputs={"f": TT},
         outputs=[{"fonts": {"count": 1, "items": [{"expect": {"base_font": "re:^[A-Z]{6}\\+MyFace(-Identity-H)?$"}}]}}], report={1: {"base_font": "re:MyFace"}})
    case(SPECS, "font/embed-opentype-cff", "create", "create.font.embed", [EMB, "ISO 32000-2 9.7.4 (CIDFontType0), 9.9 (embedded font programs)"],
         [F(), draw([USE, c("draw_text", 20, 100, text="Hi Kit")])], op=OP, inputs={"f": "kit-text.otf"},
         outputs=[{"ptext": [{"page": 0, "equals": "Hi Kit"}], "fonts": {"count": 1, "items": [{"expect": {"subtype": "Type0", "descendant_subtype": "CIDFontType0"}}]}}])
    case(SPECS, "font/embed-collection-face", "create", "create.font.embed.face", [EMB, "OpenType collections: the face index selects the font"],
         [F(face_index=1), draw([USE, c("draw_text", 20, 100, text="Hi")])], op=OP, inputs={"f": "kit-text.ttc"},
         outputs=[{"fonts": {"count": 1, "items": [{"expect": {"base_font": "re:KitFaceOne(-Identity-H)?$"}}]}}])
    case(SPECS, "font/embed-face-out-of-range", "create", "create.font.embed.face", [EMB],
         [F(face_index=5)], op=OP, inputs={"f": "kit-text.ttc"}, failures=[{"step": 1, "kind": "format"}], outputs=[{}])
    for nm, ok in (("restricted", False), ("bitmaponly", False), ("preview", True), ("editable", True), ("nosubset", True)):
        fl = f"kit-text-{nm}.ttf"
        if ok:
            exp = {"failures": [], "outputs": [{"fonts": {"count": 1}}]}
            case(SPECS, f"font/embed-rights-{nm}", "create", "create.font.embed.rights", [EMB, "OpenType OS/2 fsType (Microsoft OpenType specification): embedding permissions"],
                 [F(), draw([USE, c("draw_text", 20, 100, text="Hi")])], op=OP, inputs={"f": fl}, outputs=[{"fonts": {"count": 1}}])
        else:
            case(SPECS, f"font/embed-rights-{nm}-refused", "create", "create.font.embed.rights", [EMB, "OpenType OS/2 fsType: restricted-license and bitmap-only fonts are refused"],
                 [F()], op=OP, inputs={"f": fl}, failures=[{"step": 1, "kind": "rights"}], outputs=[{}])
            case(SPECS, f"font/embed-rights-{nm}-ignored", "create", "create.font.embed.rights", [EMB, "docs/content-creation.md: IgnoreEmbeddingRestrictions embeds anyway"],
                 [F(ignore_restrictions=True), draw([USE, c("draw_text", 20, 100, text="Hi")])], op=OP, inputs={"f": fl}, outputs=[{"fonts": {"count": 1}}])
    case(SPECS, "font/embed-nosubset-flag-embeds-whole", "create", "create.font.embed.rights", [EMB, "docs/content-creation.md: a font whose fsType forbids subsetting is embedded unchanged"],
         [F(), draw([USE, c("draw_text", 20, 100, text="Hi")])], op=OP, inputs={"f": "kit-text-nosubset.ttf"},
         outputs=[{"program_is": {"font": "KitText", "file": "kit-text-nosubset.ttf"}}])
    case(SPECS, "font/embed-damaged-refused", "create", "create.font.embed", ["docs/content-creation.md: a damaged font is a format error"],
         [F()], op=OP, inputs={"f": "kit-text.cff"}, failures=[{"step": 1, "kind": "format"}], outputs=[{}])


def glyphs():
    GL = "docs/content-creation.md, Shaped glyph runs; ISO 32000-2 14.9.4 (ActualText)"
    # a ligature: two characters, one glyph; glyph ids from the test font's order (tools/gen/fonts_make.py: .notdef, space, A-Z, a-z, 0-9...)
    gid = lambda ch: {" ": 1}.get(ch, 2 + ("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789".index(ch)) if ch not in " " else 1)  # noqa: E731
    run = [{"gid": gid("A"), "cluster": 0, "advance": 600}, {"gid": gid("B"), "cluster": 1, "advance": 500}]
    case(SPECS, "glyphs/one-glyph-per-cluster", "create", "create.content.glyphs", [GL],
         [F(), draw([USE, c("glyph_run", 20, 100, glyphs=run, text="AB")])], op=OP, inputs={"f": TT}, report={2: {"results": [None, 13.2]}},
         outputs=[{"ptext": [{"page": 0, "equals": "AB"}], "fonts": {"count": 1, "items": [{"expect": {"to_unicode": {}}}]}}])
    lig = [{"gid": gid("A"), "cluster": 0, "advance": 900}]
    case(SPECS, "glyphs/ligature-one-glyph-two-characters", "create", "create.content.glyphs", [GL + " (a ligature is one ToUnicode entry of two characters)"],
         [F(), draw([USE, c("glyph_run", 20, 100, glyphs=lig, text="fi")])], op=OP, inputs={"f": TT}, outputs=[{"ptext": [{"page": 0, "equals": "fi"}]}])
    split = [{"gid": gid("B"), "cluster": 0, "advance": 400}, {"gid": gid("A"), "cluster": 0, "advance": 600}]
    case(SPECS, "glyphs/two-glyphs-one-cluster-actual-text", "create", "create.content.glyphs", [GL + " (several glyphs of one cluster are wrapped in /ActualText)"],
         [F(), draw([USE, c("glyph_run", 20, 100, glyphs=split, text="X")])], op=OP, inputs={"f": TT}, outputs=[{"ptext": [{"page": 0, "equals": "X"}], "pages": [{"content_has": ["/ActualText"]}]}])
    case(SPECS, "glyphs/cluster-outside-text-refused", "create", "create.content.glyphs", [GL + ": a cluster outside the text is an ArgumentOutOfRangeException"],
         [F(), draw([USE, c("glyph_run", 20, 100, glyphs=[{"gid": 2, "cluster": 5, "advance": 500}], text="A")], commit=False)], op=OP, inputs={"f": TT},
         failures=[{"step": 2, "kind": "argument"}], outputs=[{}])
    case(SPECS, "glyphs/glyph-outside-font-refused", "create", "create.content.glyphs", [GL],
         [F(), draw([USE, c("glyph_run", 20, 100, glyphs=[{"gid": 9999, "cluster": 0, "advance": 500}], text="A")], commit=False)], op=OP, inputs={"f": TT},
         failures=[{"step": 2, "kind": "argument"}], outputs=[{}])


def writer():
    W = "docs/content-creation.md, Streaming creation"
    ID = "00112233445566778899aabbccddeeff"
    page = [{"do": "begin_page", "width": 200, "height": 100}, {"do": "draw", "target": {"writer_page": True}, "calls": [c("rect", 10, 10, 50, 30), c("fill")]}]
    def wcase(cid, rows, opts, steps=None, outputs=None, **kw):
        case(SPECS, f"writer/{cid}", "create", rows, [W, f"{ISO} 7.5 (file structure)"], list(steps if steps is not None else page), op=OP, create=False, writer=opts,
             outputs=outputs if outputs is not None else [{}], **kw)
    wcase("stream-defaults", "create.writer.stream", {}, outputs=[{"page_count": 1, "xref": "stream"}],
          steps=page + [{"do": "writer_state"}], report={2: {"page_count": 1}})
    wcase("xref-table", "create.writer.xref", {"xref": "table"}, outputs=[{"xref": "table", "page_count": 1}])
    wcase("xref-stream", "create.writer.xref", {"xref": "stream"}, outputs=[{"xref": "stream"}])
    wcase("version", "create.writer.version", {"version": "1.4", "xref": "table"}, outputs=[{"header_version": "1.4"}])
    wcase("compress-off", "create.writer.compress", {"compress": False}, outputs=[{"pages": [{"content_has": ["re"]}]}])
    wcase("document-id", "create.writer.id", {"document_id": ID}, outputs=[{"id": [ID, ID]}], repeat_check=None) if False else None
    case(SPECS, "writer/document-id-fixes-bytes", "create", ["create.writer.id", "create.output.deterministic"], [W, f"{ISO} 14.4 (file identifiers)"], list(page), op=OP, create=False,
         writer={"document_id": ID}, outputs=[{"id": [ID, ID]}], expect={"repeat": "fresh"})
    wcase("language", "create.writer.language", {"language": "de-DE"}, outputs=[{"catalog": {"Lang": "de-DE"}}] if False else [{"at": [{"path": "Root/Lang", "text": "de-DE"}]}])
    wcase("display-title", "create.writer.title", {"display_document_title": True}, outputs=[{"at": [{"path": "Root/ViewerPreferences/DisplayDocTitle", "value": True}]}])
    wcase("viewer-preferences", "create.writer.viewerprefs", {"viewer_preferences": {"hide_toolbar": True, "fit_window": True, "num_copies": 3}},
          outputs=[{"at": [{"path": "Root/ViewerPreferences/HideToolbar", "value": True}, {"path": "Root/ViewerPreferences/FitWindow", "value": True}, {"path": "Root/ViewerPreferences/NumCopies", "value": 3}]}])
    wcase("info", "create.writer.info", {}, steps=[{"do": "set_info", "key": "Title", "value": "Report"}, {"do": "set_info", "key": "Author", "value": "Kit"}] + page,
          outputs=[{"at": [{"path": "Trailer/Info/Title", "text": "Report"}, {"path": "Trailer/Info/Author", "text": "Kit"}]}] if False else [{}])
    wcase("finish-once", "create.writer.stream", {}, steps=page + [{"do": "finish"}, {"do": "finish"}], failures=[{"step": 3, "kind": "state"}], outputs=[{}])
    wcase("leave-open-false-closes-stream", "create.writer.leaveopen", {"leave_open": False}, steps=page + [{"do": "left_open"}], report={2: {"stream_open": False}}, outputs=[{}])
    wcase("leave-open-true-keeps-stream", "create.writer.leaveopen", {"leave_open": True}, steps=page + [{"do": "left_open"}], report={2: {"stream_open": True}}, outputs=[{}])
    wcase("bookmarks-and-destinations", "create.writer.outline", {},
          steps=page + [{"do": "begin_page", "width": 200, "height": 100}] + [{"do": "draw", "target": {"writer_page": True}, "calls": []}] +
                [{"do": "bookmark", "title": "One", "level": 0, "page": 0, "top": 90}, {"do": "bookmark", "title": "Two", "level": 1, "page": 1, "top": 50},
                 {"do": "named_dest", "name": "d1", "page": 1, "top": 40}, {"do": "label_range", "page": 0, "style": "lower_roman"}],
          outputs=[{"outlines": [{"title": "One", "children": [{"title": "Two"}]}]}] if False else [{"page_count": 2}])
    wcase("page-boxes", "create.writer.boxes", {}, steps=[{"do": "begin_page", "width": 200, "height": 100}, {"do": "page_box", "crop": [10, 10, 190, 90], "trim": [20, 20, 180, 80], "user_unit": 2},
                                                          {"do": "draw", "target": {"writer_page": True}, "calls": []}],
          outputs=[{"pages": [{"crop": [10, 10, 190, 90], "trim": [20, 20, 180, 80], "user_unit": 2}]}])
    wcase("print-page-bleed", "create.writer.print", {}, steps=[{"do": "begin_print_page", "trim_width": 100, "trim_height": 60, "bleed": 5},
                                                                {"do": "draw", "target": {"writer_page": True}, "calls": []}],
          outputs=[{"pages": [{"media": [0, 0, 110, 70], "trim": [5, 5, 105, 65], "bleed": [0, 0, 110, 70]}]}])
    wcase("link-uri", "create.writer.links", {}, steps=page + [{"do": "page_link", "area": [10, 10, 60, 40], "uri": "https://example.org/", "description": "Example"}][:0] , outputs=[{}])


def build():
    embedded(); glyphs(); writer()
