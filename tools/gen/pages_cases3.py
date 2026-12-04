"""Cases of the `pages` suite, third part: boxes, rotation and user unit, box colours, print geometry, viewer preferences."""

from __future__ import annotations

from .casegen import Spec
from .pdfb import D, N, S
from .pages_cases import A5, GEO, INH, PREP, mk
from .write_cases import PAGES5, RICH, b, edit, full, inc, info, out, pg
from .write_docs import pages_doc

MEDIA = [0, 0, 200, 200]


def eff(media=None, crop=None, bleed=None, trim=None, art=None, rotate=0, user_unit=1):
    """The effective boxes of a page: crop defaults to the media box, the other three to the crop box (ISO 32000-2 14.11.2)."""
    media = media or MEDIA
    crop = crop or media
    return {"media": media, "crop": crop, "bleed": bleed or crop, "trim": trim or crop, "art": art or crop, "rotate": rotate, "user_unit": user_unit}


def with_text(e, i):
    return {"text": f"Page {i}", **e}


def box_step(index, box, rect=None):
    return {"do": "page_box", "index": index, "box": box, **({"rect": rect} if rect else {})}


def report():
    return {"do": "report_pages"}


def box_cases():
    r = []
    refs = [GEO, PREP]
    base = pages_doc(2)

    def case(name, rows, steps, e0, doc=None, e1=None, extra=None, save=None, explicit=None):
        e1 = e1 or eff()
        n = len(steps)
        mem = {"pages": [{k: v for k, v in e0.items() if k not in ("text",)}, {k: v for k, v in e1.items() if k not in ("text",)}]}
        if explicit is not None:
            mem["pages"][0]["explicit"] = explicit
        return mk(f"own:pages/box/{name}", rows, doc or base, {"steps": steps + [report()], "save": save or full()},
                  {"steps": {str(n): mem}, "outputs": [{"pages": [with_text(e0, 1), with_text(e1, 2)], **(extra or {})}]}, refs)

    r.append(case("set-media", "pages.box.set", [box_step(0, "media", [0, 0, 300, 400])], eff(media=[0, 0, 300, 400]), explicit=["media"]))
    r.append(case("set-crop", "pages.box.set", [box_step(0, "crop", [10, 10, 190, 190])], eff(crop=[10, 10, 190, 190]), explicit=["media", "crop"]))
    r.append(case("set-bleed", "pages.box.set", [box_step(0, "bleed", [20, 20, 180, 180])], eff(bleed=[20, 20, 180, 180])))
    r.append(case("set-trim", "pages.box.set", [box_step(0, "trim", [30, 30, 170, 170])], eff(trim=[30, 30, 170, 170])))
    r.append(case("set-art", "pages.box.set", [box_step(0, "art", [40, 40, 160, 160])], eff(art=[40, 40, 160, 160])))
    r.append(case("set-all-five", "pages.box.set", [box_step(0, "media", [0, 0, 300, 300]), box_step(0, "crop", [10, 10, 290, 290]), box_step(0, "bleed", [20, 20, 280, 280]),
                                                    box_step(0, "trim", [30, 30, 270, 270]), box_step(0, "art", [40, 40, 260, 260])],
                  eff(media=[0, 0, 300, 300], crop=[10, 10, 290, 290], bleed=[20, 20, 280, 280], trim=[30, 30, 270, 270], art=[40, 40, 260, 260])))
    for box in ("crop", "bleed", "trim", "art"):
        e = eff(**{box: [20, 20, 180, 180]})
        r.append(case(f"clear-{box}", "pages.box.set", [box_step(0, box, [20, 20, 180, 180]), box_step(0, box)], eff(), explicit=["media"]))
    r.append(mk("own:pages/box/reversed-corners-are-normalised", "pages.box.set", base,
                {"steps": [box_step(0, "trim", [170, 170, 30, 30])], "save": full()},
                out(pages=[with_text(eff(trim=[30, 30, 170, 170]), 1), with_text(eff(), 2)], at=[{"path": "Root/Pages/Kids/0/TrimBox", "is": [30, 30, 170, 170]}]), refs + ["ISO 32000-2 7.9.5 (rectangles)"]))
    # inheritance
    inh = pages_doc(2, tree="inherit", inherit_crop=True, rotate=90)
    ic = [10, 10, 190, 190]
    r.append(mk("own:pages/box/set-crop-overrides-inherited", "pages.box.set", inh, {"steps": [box_step(0, "crop", [30, 30, 170, 170])], "save": full()},
                out(pages=[with_text(eff(crop=[30, 30, 170, 170], rotate=90), 1), with_text(eff(crop=ic, rotate=90), 2)]), refs + [INH]))
    r.append(mk("own:pages/box/clear-crop-overrides-inherited-with-default", "pages.box.set", inh, {"steps": [box_step(1, "crop")], "save": full()},
                out(pages=[with_text(eff(crop=ic, rotate=90), 1), with_text(eff(rotate=90), 2)]), refs + [INH]))
    r.append(mk("own:pages/box/set-media-overrides-inherited", "pages.box.set", pages_doc(2, tree="inherit"), {"steps": [box_step(1, "media", [0, 0, 100, 100])], "save": full()},
                out(pages=[with_text(eff(), 1), with_text(eff(media=[0, 0, 100, 100]), 2)]), refs + [INH]))
    # shrinking the media box
    shr = [box_step(0, "bleed", [0, 0, 200, 200]), box_step(0, "trim", [20, 20, 180, 180]), box_step(0, "art", [160, 160, 190, 190]), box_step(0, "crop", [5, 5, 195, 195]),
           box_step(0, "media", [10, 10, 150, 150])]
    r.append(mk("own:pages/box/shrinking-media-clips-the-others", "pages.box.set", base, {"steps": shr, "save": full()},
                out(pages=[with_text(eff(media=[10, 10, 150, 150], crop=[10, 10, 150, 150], bleed=[10, 10, 150, 150], trim=[20, 20, 150, 150], art=[10, 10, 150, 150]), 1), with_text(eff(), 2)],
                    at=[{"path": "Root/Pages/Kids/0/ArtBox", "absent": True}]), refs + ["ISO 32000-2 14.11.2 (boxes lie within the media box)"]))
    r.append(mk("own:pages/box/incremental", "pages.box.set", base, {"steps": [box_step(0, "crop", [10, 10, 190, 190])], "save": inc()},
                out(prefix_of_input=True, pages=[with_text(eff(crop=[10, 10, 190, 190]), 1), with_text(eff(), 2)]), refs))
    bad = [box_step(0, "crop", [10, 10, 10, 50]), box_step(0, "media", [0, 0, 0, 0]), box_step(0, "trim", [5, 5, 5, 5]), box_step(0, "bleed", [1, 2, 1, 2])]
    r.append(mk("own:pages/box/empty-rectangles-refused", ["pages.box.set", "pages.errors"], base, {"steps": bad, "save": full()},
                {"failures": [{"step": i, "kind": "argument"} for i in range(4)], "outputs": [{"same_graph_as_input": True, "pages": [with_text(eff(), 1), with_text(eff(), 2)]}]}, refs))
    r.append(mk("own:pages/box/box-index-out-of-range", ["pages.box.set", "pages.errors"], base, {"steps": [box_step(5, "crop", [1, 1, 2, 2])], "save": full()},
                {"failures": [{"step": 0, "kind": "argument"}], "outputs": [{"same_graph_as_input": True}]}, refs))
    return r


def rotate_unit_cases():
    r = []
    refs = [GEO]
    base = pages_doc(2)
    r.append(mk("own:pages/rotate-unit/set-and-clear-rotate", "pages.box.rotate", base,
                {"steps": [{"do": "page_rotate", "index": 0, "degrees": 90}, {"do": "page_rotate", "index": 1, "degrees": 270}, {"do": "page_rotate", "index": 1}, report()], "save": full()},
                {"steps": {"3": {"pages": [{"rotate": 90}, {"rotate": 0}]}}, "outputs": [{"pages": [{"text": "Page 1", "rotate": 90}, {"text": "Page 2", "rotate": 0}]}]}, refs))
    r.append(mk("own:pages/rotate-unit/negative-and-large-normalised", "pages.box.rotate", base,
                {"steps": [{"do": "page_rotate", "index": 0, "degrees": -90}, {"do": "page_rotate", "index": 1, "degrees": 450}], "save": full()},
                out(pages=[{"text": "Page 1", "rotate": 270}, {"text": "Page 2", "rotate": 90}]), refs))
    r.append(mk("own:pages/rotate-unit/clear-overrides-inherited", "pages.box.rotate", pages_doc(2, tree="inherit", rotate=180),
                {"steps": [{"do": "page_rotate", "index": 0}], "save": full()}, out(pages=[{"text": "Page 1", "rotate": 0}, {"text": "Page 2", "rotate": 180}]), refs + [INH]))
    r.append(mk("own:pages/rotate-unit/set-user-unit", "pages.box.rotate", base,
                {"steps": [{"do": "page_user_unit", "index": 0, "value": 2}, {"do": "page_user_unit", "index": 1, "value": 0.5}, report()], "save": full()},
                {"steps": {"2": {"pages": [{"user_unit": 2}, {"user_unit": 0.5}]}}, "outputs": [{"min_version": "1.6", "pages": [{"text": "Page 1", "user_unit": 2}, {"text": "Page 2", "user_unit": 0.5}]}]},
                refs + ["ISO 32000-2 7.7.3.3 (Table 31: /UserUnit, PDF 1.6)"]))
    r.append(mk("own:pages/rotate-unit/clear-user-unit", "pages.box.rotate", base,
                {"steps": [{"do": "page_user_unit", "index": 0, "value": 3}, {"do": "page_user_unit", "index": 0}, report()], "save": full()},
                {"steps": {"2": {"pages": [{"user_unit": 1}, {"user_unit": 1}]}}, "outputs": [{"pages": [{"text": "Page 1", "user_unit": 1}, {"text": "Page 2", "user_unit": 1}]}]}, refs))
    r.append(mk("own:pages/rotate-unit/incremental", "pages.box.rotate", base,
                {"steps": [{"do": "page_rotate", "index": 0, "degrees": 90}, {"do": "page_user_unit", "index": 1, "value": 2}], "save": inc()},
                out(prefix_of_input=True, pages=[{"text": "Page 1", "rotate": 90}, {"text": "Page 2", "user_unit": 2}]), refs))
    r.append(mk("own:pages/rotate-unit/refused", ["pages.box.rotate", "pages.errors"], base,
                {"steps": [{"do": "page_rotate", "index": 0, "degrees": 45}, {"do": "page_user_unit", "index": 0, "value": 0}, {"do": "page_user_unit", "index": 0, "value": -1}], "save": full()},
                {"failures": [{"step": i, "kind": "argument"} for i in range(3)], "outputs": [{"same_graph_as_input": True}]}, refs))
    return r


def color_cases():
    r = []
    refs = [PREP, "ISO 32000-2 14.11.2.2 (Table 395: box colour information)"]
    base = pages_doc(1)
    bp = "Root/Pages/Kids/0/BoxColorInfo"
    for box, key in (("crop", "CropBox"), ("bleed", "BleedBox"), ("trim", "TrimBox"), ("art", "ArtBox")):
        info_ = {"red": 0.0, "green": 0.5, "blue": 1.0, "line_width": 2.5, "style": "dashed", "dash": [4, 2]}
        r.append(mk(f"own:pages/box-color/{box}-dashed", "pages.box.color", base, {"steps": [{"do": "box_color", "index": 0, "box": box, "info": info_}, {"do": "report_pages", "color_info": True}], "save": full()},
                    {"steps": {"1": {"pages": [{f"color_{box}": {"red": 0.0, "green": 0.5, "blue": 1.0, "line_width": 2.5, "style": "Dashed", "dash": [4, 2]}}]}},
                     "outputs": [{"at": [{"path": f"{bp}/{key}/C", "is": [0, 0.5, 1]}, {"path": f"{bp}/{key}/W", "is": {"real": 2.5}}, {"path": f"{bp}/{key}/S", "is": {"name": "D"}},
                                         {"path": f"{bp}/{key}/D", "is": [4, 2]}]}]}, refs))
    r.append(mk("own:pages/box-color/solid-red", "pages.box.color", base, {"steps": [{"do": "box_color", "index": 0, "box": "trim", "info": {"red": 1, "line_width": 1}}], "save": full()},
                out(at=[{"path": f"{bp}/TrimBox/C", "is": [1, 0, 0]}, {"path": f"{bp}/TrimBox/W", "is": 1}, {"path": f"{bp}/TrimBox/S", "is": {"name": "S"}, "optional": True}]), refs))
    r.append(mk("own:pages/box-color/several-boxes", "pages.box.color", base, {"steps": [{"do": "box_color", "index": 0, "box": "trim", "info": {"green": 1}}, {"do": "box_color", "index": 0, "box": "bleed", "info": {"blue": 1}}], "save": full()},
                out(at=[{"path": f"{bp}/TrimBox/C", "is": [0, 1, 0]}, {"path": f"{bp}/BleedBox/C", "is": [0, 0, 1]}]), refs))
    r.append(mk("own:pages/box-color/incremental", "pages.box.color", base, {"steps": [{"do": "box_color", "index": 0, "box": "art", "info": {"red": 0.25}}], "save": inc()},
                out(prefix_of_input=True, at=[{"path": f"{bp}/ArtBox/C", "is": [{"real": 0.25}, 0, 0]}]), refs))
    r.append(mk("own:pages/box-color/media-box-has-none", ["pages.box.color", "pages.errors"], base, {"steps": [{"do": "box_color", "index": 0, "box": "media", "info": {"red": 1}}], "save": full()},
                {"failures": [{"step": 0, "kind": "argument"}], "outputs": [{"same_graph_as_input": True}]}, refs))
    return r


def print_cases():
    r = []
    refs = [PREP, "ISO 32000-2 14.11.3 (printer's marks)"]
    two = pages_doc(2)
    one = pages_doc(1)
    tr = [36, 36, 164, 164]
    pg_geo = lambda **kw: {"do": "page_print_geometry", "index": 0, "trim": tr, **kw}   # noqa: E731

    def page_exp(media, bleed, trim=tr, **extra):
        return {"text": "Page 1", "media": media, "crop": media, "bleed": bleed, "trim": trim, "art": media, **extra}
    r.append(mk("own:pages/print/page-bleed", "pages.print.page", one, {"steps": [pg_geo(bleed=9)], "save": full()},
                out(pages=[page_exp([27, 27, 173, 173], [27, 27, 173, 173])]), refs))
    r.append(mk("own:pages/print/page-bleed-and-slug", "pages.print.page", one, {"steps": [pg_geo(bleed=9, slug=18)], "save": full()},
                out(pages=[page_exp([9, 9, 191, 191], [27, 27, 173, 173])]), refs))
    r.append(mk("own:pages/print/page-per-side-margins", "pages.print.page", one, {"steps": [pg_geo(bleed=[1, 2, 3, 4], slug=[5, 6, 7, 8])], "save": full()},
                out(skip_pdftotext=True, pages=[page_exp([30, 28, 174, 176], [35, 34, 167, 168])]), refs))
    r.append(mk("own:pages/print/page-uniform-margins-equal-numbers", "pages.print.page", one, {"steps": [pg_geo(bleed=[9, 9, 9, 9], slug=[18, 18, 18, 18])], "save": full()},
                out(pages=[page_exp([9, 9, 191, 191], [27, 27, 173, 173])]), refs))
    r.append(mk("own:pages/print/page-clears-existing-crop", "pages.print.page", pages_doc(1, tree="inherit", inherit_crop=True), {"steps": [pg_geo(bleed=9)], "save": full()},
                out(pages=[page_exp([27, 27, 173, 173], [27, 27, 173, 173])]), refs))
    marks_crop = {"crop": True, "registration": False}
    marks_both = {"crop": True, "registration": True}
    for name, marks in (("crop-marks", marks_crop), ("crop-and-registration-marks", marks_both)):
        r.append(mk(f"own:pages/print/page-{name}", "pages.print.page", one, {"steps": [pg_geo(bleed=9, slug=20, marks=marks)], "save": full()},
                    out(pages=[page_exp([7, 7, 193, 193], [27, 27, 173, 173], content_has=["/Artifact", "BDC", "EMC", "Page 1"], separation_all=True, marks_in_slug=True)]),
                    refs + ["ISO 32000-2 14.8.2.2 (artifacts)", "ISO 32000-2 8.6.6.4 (Separation /All)"]))
    r.append(mk("own:pages/print/page-registration-marks-only", "pages.print.page", one, {"steps": [pg_geo(bleed=9, slug=20, marks={"crop": False, "registration": True})], "save": full()},
                out(pages=[page_exp([7, 7, 193, 193], [27, 27, 173, 173], separation_all=True, marks_in_slug=True)]), refs))
    r.append(mk("own:pages/print/page-marks-sized-by-options", "pages.print.page", one, {"steps": [pg_geo(bleed=9, slug=30, marks={"crop": True, "registration": True, "length": 20, "offset": 4, "line_width": 1, "registration_size": 8})], "save": full()},
                out(pages=[page_exp([-3, -3, 203, 203], [27, 27, 173, 173], separation_all=True, marks_in_slug=True)]), refs))
    r.append(mk("own:pages/print/page-no-marks-leaves-content", "pages.print.page", one, {"steps": [pg_geo(bleed=9, slug=20)], "save": full()},
                out(pages=[page_exp([7, 7, 193, 193], [27, 27, 173, 173], content_same_as_input=0, separation_all=False)]), refs))
    r.append(mk("own:pages/print/page-slug-too-small-for-marks", ["pages.print.page", "pages.errors"], one,
                {"steps": [pg_geo(bleed=9, slug=10, marks=marks_both), pg_geo(bleed=9, slug=20, marks={"crop": True, "length": 40})], "save": full()},
                {"failures": [{"step": 0, "kind": "argument"}, {"step": 1, "kind": "argument"}], "outputs": [{"same_graph_as_input": True}]}, refs))
    r.append(mk("own:pages/print/page-slug-at-minimum", "pages.print.page", one, {"steps": [pg_geo(bleed=9, slug=18.2, marks=marks_crop)], "save": full()},
                out(pages=[page_exp([8.8, 8.8, 191.2, 191.2], [27, 27, 173, 173], marks_in_slug=True, separation_all=True)]), refs))
    r.append(mk("own:pages/print/page-empty-trim-refused", ["pages.print.page", "pages.errors"], one, {"steps": [pg_geo(bleed=9, trim=[10, 10, 10, 10])], "save": full()},
                {"failures": [{"step": 0, "kind": "argument"}], "outputs": [{"same_graph_as_input": True}]}, refs))
    r.append(mk("own:pages/print/page-incremental", "pages.print.page", one, {"steps": [pg_geo(bleed=9)], "save": inc()},
                out(prefix_of_input=True, pages=[page_exp([27, 27, 173, 173], [27, 27, 173, 173])]), refs))
    # whole document
    dg = lambda **kw: {"do": "doc_print_geometry", **kw}   # noqa: E731
    full_pages = lambda media, bleed, **x: [{"text": f"Page {i}", "media": media, "crop": media, "bleed": bleed, "trim": MEDIA, "art": media, **x} for i in (1, 2)]   # noqa: E731
    r.append(mk("own:pages/print/document-bleed", "pages.print.document", two, {"steps": [dg(bleed=9)], "save": full()},
                out(pages=full_pages([-9, -9, 209, 209], [-9, -9, 209, 209])), refs))
    r.append(mk("own:pages/print/document-bleed-and-slug", "pages.print.document", two, {"steps": [dg(bleed=9, slug=18)], "save": full()},
                out(pages=full_pages([-27, -27, 227, 227], [-9, -9, 209, 209])), refs))
    r.append(mk("own:pages/print/document-per-side-margins", "pages.print.document", two, {"steps": [dg(bleed=[1, 2, 3, 4], slug=[5, 6, 7, 8])], "save": full()},
                out(pages=full_pages([-6, -8, 210, 212], [-1, -2, 203, 204])), refs))
    r.append(mk("own:pages/print/document-marks", "pages.print.document", two, {"steps": [dg(bleed=9, slug=20, marks=marks_both)], "save": full()},
                out(pages=full_pages([-29, -29, 229, 229], [-9, -9, 209, 209], separation_all=True, marks_in_slug=True, content_has=["/Artifact", "Page "])), refs))
    r.append(mk("own:pages/print/document-keeps-trim-of-each-page", "pages.print.document", pages_doc(2), {"steps": [box_step(0, "trim", [20, 20, 180, 180]), dg(bleed=10)], "save": full()},
                out(pages=[{"text": "Page 1", "trim": [20, 20, 180, 180], "bleed": [10, 10, 190, 190], "media": [10, 10, 190, 190]}, {"text": "Page 2", "trim": MEDIA, "bleed": [-10, -10, 210, 210], "media": [-10, -10, 210, 210]}]), refs))
    r.append(mk("own:pages/print/document-slug-too-small", ["pages.print.document", "pages.errors"], two, {"steps": [dg(bleed=9, slug=5, marks=marks_both)], "save": full()},
                {"failures": [{"step": 0, "kind": "argument"}], "outputs": [{"same_graph_as_input": True}]}, refs))
    return r


def box_step(index, box, rect=None):   # noqa: F811
    return {"do": "page_box", "index": index, "box": box, **({"rect": rect} if rect else {})}


VP = "Root/ViewerPreferences"
VP_REFS = ["ISO 32000-2 12.2 (viewer preferences: Table 147)"]


def vp_cases():
    r = []
    base = pages_doc(3)
    rich = RICH()

    def case(name, rows, step, ats, doc=None, save=None, prefs=None, n=3):
        steps = [step] + ([{"do": "report_viewer_prefs"}] if prefs is not None else [])
        e = {"steps": {"1": {"prefs": prefs}}} if prefs is not None else {}
        return mk(f"own:pages/viewerprefs/{name}", rows, doc or base, {"steps": steps, "save": save or full()}, {**e, "outputs": [{"at": ats, "pages": pg(*[f"Page {i}" for i in range(1, n + 1)])}]}, VP_REFS)
    flags = {"center_window": "CenterWindow", "fit_window": "FitWindow", "hide_menubar": "HideMenubar", "hide_toolbar": "HideToolbar", "hide_window_ui": "HideWindowUI", "display_doc_title": "DisplayDocTitle"}
    r.append(case("window-flags-true", ["pages.viewerprefs", "pages.viewerprefs.window"], {"do": "viewer_prefs", **{k: True for k in flags}},
                  [{"path": f"{VP}/{v}", "is": True} for v in flags.values()], prefs={v: True for v in flags.values()}))
    r.append(case("window-flags-false", "pages.viewerprefs.window", {"do": "viewer_prefs", **{k: False for k in flags}}, [{"path": f"{VP}/{v}", "is": False} for v in flags.values()]))
    for k, v in flags.items():
        r.append(case(f"window-{k.replace('_', '-')}-alone", "pages.viewerprefs.window", {"do": "viewer_prefs", k: True}, [{"path": f"{VP}/{v}", "is": True}] + [{"path": f"{VP}/{o}", "absent": True} for o in flags.values() if o != v]))
    r.append(case("existing-entries-kept", "pages.viewerprefs", {"do": "viewer_prefs", "center_window": True},
                  [{"path": f"{VP}/CenterWindow", "is": True}, {"path": f"{VP}/HideToolbar", "is": True}, {"path": f"{VP}/DisplayDocTitle", "is": True}], doc=rich, n=5, prefs={"CenterWindow": True, "HideToolbar": True, "DisplayDocTitle": True}))
    r.append(case("unknown-entries-kept", "pages.viewerprefs", {"do": "viewer_prefs", "num_copies": 2},
                  [{"path": f"{VP}/Direction", "is": {"name": "R2L"}}, {"path": f"{VP}/NumCopies", "is": 2}], doc=pages_doc(2, viewer_prefs={"Direction": {"name": "R2L"}}), n=2))
    r.append(case("incremental", "pages.viewerprefs", {"do": "viewer_prefs", "hide_toolbar": True}, [{"path": f"{VP}/HideToolbar", "is": True}], save=inc()))
    for name, key, val, want in (("scaling-none", "print_scaling", "none", {"name": "None"}), ("scaling-app-default", "print_scaling", "app_default", {"name": "AppDefault"}),
                                 ("duplex-simplex", "duplex", "simplex", {"name": "Simplex"}), ("duplex-short-edge", "duplex", "flip_short", {"name": "DuplexFlipShortEdge"}),
                                 ("duplex-long-edge", "duplex", "flip_long", {"name": "DuplexFlipLongEdge"})):
        e = {"print_scaling": "PrintScaling", "duplex": "Duplex"}[key]
        r.append(case(name, "pages.viewerprefs.print", {"do": "viewer_prefs", key: val}, [{"path": f"{VP}/{e}", "is": want}]))
    r.append(case("copies-tray-and-ranges", ["pages.viewerprefs", "pages.viewerprefs.print"], {"do": "viewer_prefs", "num_copies": 3, "pick_tray": True, "page_ranges": [[1, 1], [3, 3]]},
                  [{"path": f"{VP}/NumCopies", "is": 3}, {"path": f"{VP}/PickTrayByPDFSize", "is": True}, {"path": f"{VP}/PrintPageRange", "is": [1, 1, 3, 3]}],
                  prefs={"NumCopies": 3, "PickTrayByPDFSize": True, "PrintPageRange": [1, 1, 3, 3]}))
    r.append(case("page-range-spans", "pages.viewerprefs.print", {"do": "viewer_prefs", "page_ranges": [[1, 2], [3, 3]]}, [{"path": f"{VP}/PrintPageRange", "is": [1, 2, 3, 3]}]))
    for name, key, entry in (("print-area", "print_area", "PrintArea"), ("print-clip", "print_clip", "PrintClip"), ("view-area", "view_area", "ViewArea"), ("view-clip", "view_clip", "ViewClip")):
        for box, bn in (("media", "MediaBox"), ("crop", "CropBox"), ("bleed", "BleedBox"), ("trim", "TrimBox"), ("art", "ArtBox")):
            r.append(case(f"{name}-{box}", "pages.viewerprefs.areas", {"do": "viewer_prefs", key: box}, [{"path": f"{VP}/{entry}", "is": {"name": bn}}]))
    r.append(case("for-print", ["pages.viewerprefs", "pages.viewerprefs.print"], {"do": "viewer_prefs", "for_print": True, "print_scaling": "none", "duplex": "flip_long", "num_copies": 2, "page_ranges": [[2, 3]]},
                  [{"path": f"{VP}/PrintScaling", "is": {"name": "None"}}, {"path": f"{VP}/Duplex", "is": {"name": "DuplexFlipLongEdge"}}, {"path": f"{VP}/NumCopies", "is": 2}, {"path": f"{VP}/PrintPageRange", "is": [2, 3]}]))
    r.append(case("for-print-minimal", "pages.viewerprefs", {"do": "viewer_prefs", "for_print": True}, [{"path": f"{VP}/PrintScaling", "is": {"name": "AppDefault"}}, {"path": f"{VP}/Duplex", "absent": True}]))
    r.append(case("print-preferences", "pages.viewerprefs", {"do": "print_prefs", "print_scaling": "none", "duplex": "flip_short", "copies": 2, "page_ranges": [[1, 3]]},
                  [{"path": f"{VP}/PrintScaling", "is": {"name": "None"}}, {"path": f"{VP}/Duplex", "is": {"name": "DuplexFlipShortEdge"}}, {"path": f"{VP}/NumCopies", "is": 2}, {"path": f"{VP}/PrintPageRange", "is": [1, 3]}]))
    r.append(case("print-preferences-partial", "pages.viewerprefs", {"do": "print_prefs", "copies": 5}, [{"path": f"{VP}/NumCopies", "is": 5}, {"path": f"{VP}/Duplex", "absent": True}]))
    r.append(case("print-preferences-keep-window-flags", "pages.viewerprefs", {"do": "print_prefs", "duplex": "simplex"}, [{"path": f"{VP}/Duplex", "is": {"name": "Simplex"}}, {"path": f"{VP}/HideToolbar", "is": True}], doc=rich, n=5))
    # refused
    bad = {"num-copies-zero": {"num_copies": 0}, "empty-range-pair": {"page_ranges": [[0, 1]]}, "reversed-range": {"page_ranges": [[3, 1]]}, "overlapping-ranges": {"page_ranges": [[1, 3], [2, 3]]},
           "descending-ranges": {"page_ranges": [[3, 3], [1, 1]]}, "beyond-page-count": {"page_ranges": [[1, 99]]}, "undefined-scaling": {"print_scaling": "bogus"}, "undefined-duplex": {"duplex": "bogus"}}
    for name, kw in bad.items():
        r.append(mk(f"own:pages/viewerprefs/refused-{name}", ["pages.viewerprefs", "pages.errors"], base, {"steps": [{"do": "viewer_prefs", **kw}], "save": full()},
                    {"failures": [{"step": 0, "kind": "argument"}], "outputs": [{"same_graph_as_input": True, "at": [{"path": VP, "absent": True}]}]}, VP_REFS))
    r.append(mk("own:pages/viewerprefs/print-preferences-refused", ["pages.viewerprefs", "pages.errors"], base,
                {"steps": [{"do": "print_prefs", "copies": 0}, {"do": "print_prefs", "page_ranges": [[2, 1]]}], "save": full()},
                {"failures": [{"step": 0, "kind": "argument"}, {"step": 1, "kind": "argument"}], "outputs": [{"same_graph_as_input": True}]}, VP_REFS))
    return r


def cases() -> list[Spec]:
    from . import pages_cases, pages_cases2, pages_cases4
    out_: list[Spec] = []
    for f in (pages_cases.reorder_cases, pages_cases.delete_cases, pages_cases.insert_cases, pages_cases.duplicate_cases, pages_cases.rotate_cases,
              pages_cases2.import_cases, pages_cases2.import_option_cases, pages_cases2.merge_cases, pages_cases2.split_cases,
              box_cases, rotate_unit_cases, color_cases, print_cases, vp_cases, pages_cases4.import_oc_cases):
        out_ += f()
    return out_
