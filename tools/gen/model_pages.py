"""`model` cases: the page tree, inherited attributes, page geometry, the catalog, Info, XMP and page labels."""

from __future__ import annotations

import datetime as dt

from .model_common import *  # noqa: F401,F403
from .model_common import (Skel, case, rect_case, Tp, Tu, Tu8, pdfdate, utc, tz, digest, flate, sha, PAGE, BOXES, MEDIA,
                           N, S, Ref, D, Rl, Dm)

ROW = {"coll": "model.pages.collection", "inh": "model.pages.inherit", "con": "model.pages.contents",
       "box": "model.geometry.boxes", "rect": "model.geometry.rectangle", "rot": "model.geometry.rotate",
       "uu": "model.geometry.userunit", "bc": "model.geometry.boxcolor"}


def _pg(index, obj, **kw) -> dict:
    d = {"index": index, "object": obj, "index_of": index}
    d.update(kw)
    return d


def cases() -> list:
    out = []
    add = out.append
    cases_collection(add)
    cases_inherit(add)
    cases_contents(add)
    cases_boxes(add)
    cases_rotate_unit(add)
    cases_boxcolor(add)
    cases_rect(add)
    return out


# -- page collection --------------------------------------------------------------------------------------

def cases_collection(add):
    ref = [PAGE + ": /Kids is walked depth first, and the leaves in order are the pages"]
    s = Skel(pages=[{"MediaBox": MEDIA} for _ in range(3)])
    add(case("own:model/pages/collection/flat-three", s.build(), "pages",
             {"count": 3, "collection_count": 3, "pages": [_pg(i, 3 + i) for i in range(3)]}, [ROW["coll"]], ref,
             args={"lookup": [3, 4, 5, 1, 2, 99]}))
    # lookup answers: the page's index for a page object, -1 for anything else
    add(case("own:model/pages/collection/lookup-by-object-number", s.build(), "pages",
             {"lookup": {"3": 0, "4": 1, "5": 2, "1": -1, "2": -1, "99": -1}}, [ROW["coll"]],
             ["PdfPageCollection.IndexOfObject: the page index for an object number, -1 when the object is not a page"],
             args={"lookup": [3, 4, 5, 1, 2, 99]}))

    # A nested tree: root(2) -> [A(3) -> [p4, p5], p6, B(7) -> [C(8) -> [p9], p10]]
    nodes = {
        1: Dm({"Type": N("Catalog"), "Pages": Ref(2)}),
        2: Dm({"Type": N("Pages"), "Kids": [Ref(3), Ref(6), Ref(7)], "Count": 5, "MediaBox": MEDIA, "Resources": D()}),
        3: Dm({"Type": N("Pages"), "Parent": Ref(2), "Kids": [Ref(4), Ref(5)], "Count": 2}),
        4: Dm({"Type": N("Page"), "Parent": Ref(3)}), 5: Dm({"Type": N("Page"), "Parent": Ref(3)}),
        6: Dm({"Type": N("Page"), "Parent": Ref(2)}),
        7: Dm({"Type": N("Pages"), "Parent": Ref(2), "Kids": [Ref(8), Ref(10)], "Count": 2}),
        8: Dm({"Type": N("Pages"), "Parent": Ref(7), "Kids": [Ref(9)], "Count": 1}),
        9: Dm({"Type": N("Page"), "Parent": Ref(8)}), 10: Dm({"Type": N("Page"), "Parent": Ref(7)}),
    }
    s = Skel(); s.page_node_objs = nodes
    order = [4, 5, 6, 9, 10]
    add(case("own:model/pages/collection/nested-tree-order", s.build(), "pages",
             {"count": 5, "pages": [_pg(i, n) for i, n in enumerate(order)]}, [ROW["coll"]], ref,
             args={"lookup": [2, 3, 7, 8]}))
    add(case("own:model/pages/collection/nested-tree-lookup", s.build(), "pages",
             {"lookup": {"2": -1, "3": -1, "7": -1, "8": -1, "9": 3}}, [ROW["coll"]],
             ["PdfPageCollection.IndexOfObject: intermediate /Pages nodes are not pages"], args={"lookup": [2, 3, 7, 8, 9]}))

    # /Type missing on a leaf and on a node: a node has /Kids, a leaf does not (7.7.3.2 requires /Type, readers infer it)
    nodes2 = dict(nodes)
    nodes2[4] = Dm({"Parent": Ref(3)})
    nodes2[3] = Dm({"Parent": Ref(2), "Kids": [Ref(4), Ref(5)], "Count": 2})
    s = Skel(); s.page_node_objs = nodes2
    add(case("own:model/pages/collection/type-entries-missing", s.build(), "pages",
             {"count": 5, "pages": [_pg(i, n) for i, n in enumerate(order)]}, [ROW["coll"]],
             [PAGE + ": /Type is required on page tree nodes; a reader that finds it missing still tells a node (it has /Kids) from a leaf"]))

    s = Skel(pages=[])
    add(case("own:model/pages/collection/empty-tree", s.build(), "pages", {"count": 0, "pages": []}, [ROW["coll"]],
             [PAGE + ": a page tree with an empty /Kids array has no pages"]))

    # Page dictionaries reached through indirect /Kids entries written in reverse object order
    nodes3 = {1: Dm({"Type": N("Catalog"), "Pages": Ref(2)}),
              2: Dm({"Type": N("Pages"), "Kids": [Ref(9), Ref(8), Ref(7)], "Count": 3, "MediaBox": MEDIA, "Resources": D()}),
              7: Dm({"Type": N("Page"), "Parent": Ref(2)}), 8: Dm({"Type": N("Page"), "Parent": Ref(2)}),
              9: Dm({"Type": N("Page"), "Parent": Ref(2)})}
    s = Skel(); s.page_node_objs = nodes3
    add(case("own:model/pages/collection/order-is-kids-order", s.build(), "pages",
             {"count": 3, "pages": [_pg(0, 9), _pg(1, 8), _pg(2, 7)]}, [ROW["coll"]],
             [PAGE + ": page order is the order of /Kids, not of object numbers or file positions"]))


# -- inheritance ------------------------------------------------------------------------------------------

def cases_inherit(add):
    ref = [PAGE + ".4 (inheritance of page attributes): Resources, MediaBox, CropBox and Rotate come from the nearest ancestor"]
    RES1 = Dm({"Font": D(F1=Ref(20))})
    RES2 = Dm({"ProcSet": [N("PDF")]})

    def tree(root_extra, mid_extra, page_extra):
        if not any("Resources" in x for x in (root_extra, mid_extra, page_extra)):
            root_extra = {**root_extra, "Resources": D()}
        nodes = {1: Dm({"Type": N("Catalog"), "Pages": Ref(2)}),
                 2: Dm({"Type": N("Pages"), "Kids": [Ref(3)], "Count": 1, **root_extra}),
                 3: Dm({"Type": N("Pages"), "Parent": Ref(2), "Kids": [Ref(4)], "Count": 1, **mid_extra}),
                 4: Dm({"Type": N("Page"), "Parent": Ref(3), **page_extra})}
        s = Skel(); s.page_node_objs = nodes
        s.put(20, D(Type=N("Font"), Subtype=N("Type1"), BaseFont=N("Helvetica")))
        return s.build()

    def one(name, root, mid, page, **want):
        base = {"explicit": {"crop": False}}
        base.update(want)
        add(case(f"own:model/pages/inherit/{name}", tree(root, mid, page), "pages",
                 {"count": 1, "pages": [dict(index=0, object=4, **base)]}, [ROW["inh"]], ref))

    one("media-from-root", {"MediaBox": [0, 0, 300, 400]}, {}, {}, media=[0, 0, 300, 400], crop=[0, 0, 300, 400])
    one("media-from-intermediate", {"MediaBox": [0, 0, 300, 400]}, {"MediaBox": [0, 0, 100, 120]}, {},
        media=[0, 0, 100, 120], crop=[0, 0, 100, 120])
    one("media-on-page-wins", {"MediaBox": [0, 0, 300, 400]}, {"MediaBox": [0, 0, 100, 120]}, {"MediaBox": [0, 0, 50, 60]},
        media=[0, 0, 50, 60], crop=[0, 0, 50, 60])
    one("crop-from-root", {"MediaBox": [0, 0, 300, 400], "CropBox": [10, 20, 290, 380]}, {}, {},
        media=[0, 0, 300, 400], crop=[10, 20, 290, 380], explicit={"crop": True})
    one("crop-from-intermediate", {"MediaBox": [0, 0, 300, 400]}, {"CropBox": [5, 5, 100, 100]}, {},
        media=[0, 0, 300, 400], crop=[5, 5, 100, 100], explicit={"crop": True})
    one("crop-on-page-wins", {"MediaBox": [0, 0, 300, 400], "CropBox": [10, 20, 290, 380]}, {}, {"CropBox": [0, 0, 50, 50]},
        media=[0, 0, 300, 400], crop=[0, 0, 50, 50], explicit={"crop": True})
    one("rotate-from-root", {"MediaBox": MEDIA, "Rotate": 90}, {}, {}, rotate=90)
    one("rotate-from-intermediate", {"MediaBox": MEDIA, "Rotate": 90}, {"Rotate": 270}, {}, rotate=270)
    one("rotate-on-page-wins", {"MediaBox": MEDIA, "Rotate": 90}, {"Rotate": 270}, {"Rotate": 180}, rotate=180)
    one("rotate-zero-on-page-overrides-parent", {"MediaBox": MEDIA, "Rotate": 90}, {}, {"Rotate": 0}, rotate=0)
    one("rotate-absent", {"MediaBox": MEDIA}, {}, {}, rotate=0)
    one("resources-from-root", {"MediaBox": MEDIA, "Resources": RES1}, {}, {}, resources={"Font": {"dict": {"F1": {"ref": [20, 0]}}}})
    one("resources-from-intermediate", {"MediaBox": MEDIA, "Resources": RES1}, {"Resources": RES2}, {},
        resources={"ProcSet": [{"name": "PDF"}]})
    one("resources-on-page-wins", {"MediaBox": MEDIA, "Resources": RES1}, {"Resources": RES2},
        {"Resources": Dm({"ExtGState": D()})}, resources={"ExtGState": {"dict": {}}})
    # Resources are replaced, not merged, by a nearer ancestor
    one("resources-not-merged", {"MediaBox": MEDIA, "Resources": RES1}, {}, {"Resources": RES2},
        resources={"ProcSet": [{"name": "PDF"}]})
    # all four from different levels at once
    one("all-four-from-different-levels", {"MediaBox": [0, 0, 300, 400], "Rotate": 90},
        {"CropBox": [10, 10, 200, 200], "Resources": RES1}, {},
        media=[0, 0, 300, 400], crop=[10, 10, 200, 200], rotate=90, explicit={"crop": True},
        resources={"Font": {"dict": {"F1": {"ref": [20, 0]}}}})

    # Two pages sharing one inherited box
    s = Skel(pages=[{}, {"MediaBox": [0, 0, 10, 10]}], root_pages={"MediaBox": [0, 0, 300, 400]})
    add(case("own:model/pages/inherit/siblings-differ", s.build(), "pages",
             {"pages": [{"media": [0, 0, 300, 400]}, {"media": [0, 0, 10, 10]}]}, [ROW["inh"]], ref))
    # An inherited indirect value
    s = Skel(pages=[{}], root_pages={"MediaBox": Ref(30), "Rotate": Ref(31)})
    s.put(30, [0, 0, 120, 130]); s.put(31, 90)
    add(case("own:model/pages/inherit/indirect-values", s.build(), "pages",
             {"pages": [{"media": [0, 0, 120, 130], "rotate": 90}]}, [ROW["inh"]],
             [PAGE + ".4: an inherited attribute may itself be an indirect reference"]))


# -- contents ---------------------------------------------------------------------------------------------

def cases_contents(add):
    ref = [PAGE + "; ISO 32000-2 7.8.2 (/Contents is a stream or an array of streams, read as one in order)"]
    a, b = b"0 0 1 rg 0 0 10 10 re f\n", b"q 1 0 0 1 5 5 cm Q\n"
    s = Skel(pages=[{"MediaBox": MEDIA}])
    add(case("own:model/pages/contents/absent", s.build(), "pages", {"pages": [{"contents": []}]}, [ROW["con"]],
             ref + ["a page without /Contents is blank: an empty list"]))
    s = Skel(pages=[{"MediaBox": MEDIA, "Contents": Ref(10)}]); s.stream(10, {}, a)
    add(case("own:model/pages/contents/single-stream", s.build(), "pages", {"pages": [{"contents": [digest(a)]}]}, [ROW["con"]], ref))
    s = Skel(pages=[{"MediaBox": MEDIA, "Contents": [Ref(10), Ref(11)]}]); s.stream(10, {}, a); s.stream(11, {}, b)
    add(case("own:model/pages/contents/array-in-order", s.build(), "pages", {"pages": [{"contents": [digest(a), digest(b)]}]}, [ROW["con"]], ref))
    s = Skel(pages=[{"MediaBox": MEDIA, "Contents": [Ref(11), Ref(10)]}]); s.stream(10, {}, a); s.stream(11, {}, b)
    add(case("own:model/pages/contents/array-order-is-array-not-numbers", s.build(), "pages",
             {"pages": [{"contents": [digest(b), digest(a)]}]}, [ROW["con"]], ref))
    s = Skel(pages=[{"MediaBox": MEDIA, "Contents": Ref(10)}]); s.stream(10, {"Filter": N("FlateDecode")}, flate(a), a, ["FlateDecode"])
    add(case("own:model/pages/contents/decoded-bytes", s.build(), "pages", {"pages": [{"contents": [digest(a)]}]}, [ROW["con"]],
             ref + ["each entry is the decoded stream: length and SHA-256 of the bytes after the filters"]))
    s = Skel(pages=[{"MediaBox": MEDIA, "Contents": Ref(12)}]); s.put(12, [Ref(10), Ref(11)]); s.stream(10, {}, a); s.stream(11, {}, b)
    add(case("own:model/pages/contents/indirect-array", s.build(), "pages", {"pages": [{"contents": [digest(a), digest(b)]}]}, [ROW["con"]], ref))
    s = Skel(pages=[{"MediaBox": MEDIA, "Contents": [Ref(10), Ref(10)]}]); s.stream(10, {}, a)
    add(case("own:model/pages/contents/same-stream-twice", s.build(), "pages", {"pages": [{"contents": [digest(a), digest(a)]}]}, [ROW["con"]], ref))
    s = Skel(pages=[{"MediaBox": MEDIA, "Contents": Ref(10)}]); s.stream(10, {}, b"")
    add(case("own:model/pages/contents/empty-stream", s.build(), "pages", {"pages": [{"contents": [digest(b"")]}]}, [ROW["con"]], ref))


# -- boxes ------------------------------------------------------------------------------------------------

def cases_boxes(add):
    ref = [BOXES + "; ISO 32000-2 7.7.3.3 (Table 31): CropBox defaults to MediaBox; BleedBox, TrimBox and ArtBox default to CropBox",
           "onepdf-csharp docs/page-geometry.md (effective boxes, clipping to the media box)"]

    def box_case(name, page, want, row=ROW["box"], extra_refs=(), **kw):
        s = Skel(pages=[dict(page)])
        add(case(f"own:model/geometry/boxes/{name}", s.build(), "pages", {"pages": [want]}, [row], list(ref) + list(extra_refs), **kw))

    m = [0, 0, 612, 792]
    allm = {k: m for k in ("media", "crop", "bleed", "trim", "art")}
    allm["explicit"] = {"crop": False, "bleed": False, "trim": False, "art": False, "media": True}
    box_case("media-only", {"MediaBox": m}, allm)
    box_case("get-box-equals-property", {"MediaBox": m, "TrimBox": [10, 10, 600, 780]},
             {"get_media": m, "get_crop": m, "get_bleed": m, "get_trim": [10, 10, 600, 780], "get_art": m})
    c = [10, 20, 600, 780]
    box_case("crop-defaults-the-rest", {"MediaBox": m, "CropBox": c},
             {"media": m, "crop": c, "bleed": c, "trim": c, "art": c,
              "explicit": {"crop": True, "bleed": False, "trim": False, "art": False}})
    bl, tr, ar = [5, 5, 607, 787], [20, 30, 590, 770], [40, 50, 570, 750]
    box_case("all-five-explicit", {"MediaBox": m, "CropBox": c, "BleedBox": bl, "TrimBox": tr, "ArtBox": ar},
             {"media": m, "crop": c, "bleed": bl, "trim": tr, "art": ar,
              "explicit": {"media": True, "crop": True, "bleed": True, "trim": True, "art": True}})
    box_case("only-trim-explicit", {"MediaBox": m, "CropBox": c, "TrimBox": tr},
             {"crop": c, "bleed": c, "trim": tr, "art": c, "explicit": {"bleed": False, "trim": True, "art": False}})
    box_case("only-art-explicit", {"MediaBox": m, "ArtBox": ar},
             {"crop": m, "bleed": m, "trim": m, "art": ar, "explicit": {"crop": False, "art": True}})
    box_case("only-bleed-explicit", {"MediaBox": m, "BleedBox": bl},
             {"crop": m, "bleed": bl, "trim": m, "art": m, "explicit": {"bleed": True, "trim": False}})
    # reversed corners (7.9.5: any two diagonally opposite corners)
    box_case("media-reversed-corners", {"MediaBox": [612, 792, 0, 0]}, {"media": m, "crop": m},
             extra_refs=["ISO 32000-2 7.9.5: a rectangle is any two diagonally opposite corners; readers normalise"], row=ROW["rect"])
    box_case("media-reversed-x-only", {"MediaBox": [612, 0, 0, 792]}, {"media": m}, row=ROW["rect"])
    box_case("crop-reversed-corners", {"MediaBox": m, "CropBox": [600, 780, 10, 20]}, {"crop": c, "bleed": c}, row=ROW["rect"])
    box_case("trim-reversed-corners", {"MediaBox": m, "TrimBox": [590, 770, 20, 30]}, {"trim": tr}, row=ROW["rect"])
    # numbers: reals, negative, large origin
    box_case("real-numbers", {"MediaBox": [Rl(0.5), 0, Rl(300.25), Rl(400.75)]}, {"media": [0.5, 0, 300.25, 400.75]})
    box_case("negative-origin", {"MediaBox": [-100, -200, 100, 200]}, {"media": [-100, -200, 100, 200], "crop": [-100, -200, 100, 200]})
    box_case("non-zero-origin", {"MediaBox": [100, 100, 400, 500], "CropBox": [150, 150, 350, 450]},
             {"media": [100, 100, 400, 500], "crop": [150, 150, 350, 450]})
    # indirect box and indirect numbers
    s = Skel(pages=[{"MediaBox": Ref(30), "CropBox": [Ref(31), 5, 100, 100]}])
    s.put(30, [0, 0, 200, 300]); s.put(31, 7)
    add(case("own:model/geometry/boxes/indirect-box-and-numbers", s.build(), "pages",
             {"pages": [{"media": [0, 0, 200, 300], "crop": [7, 5, 100, 100]}]}, [ROW["box"]],
             ref + ["ISO 32000-2 7.3.10: any object, including a rectangle and its numbers, may be indirect"]))
    # clipping to the media box
    box_case("crop-larger-than-media-is-clipped", {"MediaBox": [0, 0, 200, 200], "CropBox": [-50, -50, 300, 300]},
             {"media": [0, 0, 200, 200], "crop": [0, 0, 200, 200], "explicit": {"crop": True}})
    box_case("crop-partly-outside-is-clipped", {"MediaBox": [0, 0, 200, 200], "CropBox": [100, 100, 300, 300]},
             {"crop": [100, 100, 200, 200]})
    box_case("trim-larger-than-media-is-clipped", {"MediaBox": [0, 0, 200, 200], "TrimBox": [-10, 10, 250, 190]},
             {"trim": [0, 10, 200, 190], "crop": [0, 0, 200, 200]})
    box_case("crop-misses-media-reads-as-default", {"MediaBox": [0, 0, 200, 200], "CropBox": [300, 300, 400, 400]},
             {"crop": [0, 0, 200, 200], "bleed": [0, 0, 200, 200]})
    box_case("art-misses-media-reads-as-default", {"MediaBox": [0, 0, 200, 200], "CropBox": [10, 10, 150, 150], "ArtBox": [500, 500, 600, 600]},
             {"art": [10, 10, 150, 150]})
    # malformed entries read as the default
    box_case("crop-wrong-length-reads-as-default", {"MediaBox": [0, 0, 200, 200], "CropBox": [10, 10, 100]},
             {"crop": [0, 0, 200, 200], "explicit": {"crop": False}},
             extra_refs=["onepdf-csharp docs/page-geometry.md: a malformed entry reads as its default"])
    box_case("trim-not-an-array-reads-as-default", {"MediaBox": [0, 0, 200, 200], "TrimBox": N("Oops")},
             {"trim": [0, 0, 200, 200], "explicit": {"trim": False}})
    box_case("bleed-with-non-numbers-reads-as-default", {"MediaBox": [0, 0, 200, 200], "BleedBox": [N("a"), 0, 100, 100]},
             {"bleed": [0, 0, 200, 200], "explicit": {"bleed": False}})
    # a box that is exactly the media box, explicit
    box_case("crop-equal-to-media-is-explicit", {"MediaBox": m, "CropBox": m}, {"crop": m, "explicit": {"crop": True}})


# -- rotation, user unit, display size --------------------------------------------------------------------

def cases_rotate_unit(add):
    ref = ["ISO 32000-2 7.7.3.3 (Table 31): /Rotate is a multiple of 90, clockwise on display"]

    def rot(name, value, want):
        s = Skel(pages=[{"MediaBox": MEDIA, "Rotate": value}])
        add(case(f"own:model/geometry/rotate/{name}", s.build(), "pages", {"pages": [{"rotate": want}]}, [ROW["rot"]], ref +
                 (["onepdf-csharp docs/page-geometry.md: negative values and values over 360 are normalised to 0, 90, 180 or 270"]
                  if want != value else [])))

    for v in (0, 90, 180, 270):
        rot(f"plain-{v}", v, v)
    rot("360-is-0", 360, 0)
    rot("450-is-90", 450, 90)
    rot("720-is-0", 720, 0)
    rot("minus-90-is-270", -90, 270)
    rot("minus-180-is-180", -180, 180)
    rot("minus-270-is-90", -270, 90)
    rot("minus-360-is-0", -360, 0)
    rot("minus-450-is-270", -450, 270)
    rot("810-is-90", 810, 90)
    s = Skel(pages=[{"MediaBox": MEDIA, "Rotate": Rl(90.0)}])
    add(case("own:model/geometry/rotate/real-90", s.build(), "pages", {"pages": [{"rotate": 90}]}, [ROW["rot"]],
             ref + ["a real number that is a whole multiple of 90 reads as that integer"]))

    # user unit and display size
    def uu(name, page, want, extra=(), **args):
        s = Skel(pages=[dict(page)], version="1.6")
        add(case(f"own:model/geometry/userunit/{name}", s.build(), "pages", {"pages": [want]}, [ROW["uu"]],
                 ["ISO 32000-2 7.7.3.3 (Table 31): /UserUnit is the size of one default user space unit in 1/72 inch"] + list(extra),
                 args={"display": True}))

    def disp(w_pt, h_pt, rotate, unit, box="media"):
        """The display size of one box under each applyRotate/applyUserUnit choice."""
        d = {}
        for r in (False, True):
            for u in (False, True):
                w, h = w_pt, h_pt
                if r and rotate % 180 == 90:
                    w, h = h, w
                k = unit if u else 1
                w, h = w * k, h * k
                d[f"{box}/{'rotate' if r else 'plain'}/{'unit' if u else 'plain'}"] = {
                    "width": w, "height": h, "width_in": w / 72, "height_in": h / 72,
                    "width_mm": w / 72 * 25.4, "height_mm": h / 72 * 25.4}
        return d

    uu("default-is-one", {"MediaBox": [0, 0, 612, 792]}, {"user_unit": 1, "display": disp(612, 792, 0, 1)})
    uu("two", {"MediaBox": [0, 0, 612, 792], "UserUnit": 2}, {"user_unit": 2, "display": disp(612, 792, 0, 2)})
    uu("fraction", {"MediaBox": [0, 0, 612, 792], "UserUnit": Rl(0.5)}, {"user_unit": 0.5, "display": disp(612, 792, 0, 0.5)})
    uu("with-rotate-90", {"MediaBox": [0, 0, 612, 792], "UserUnit": 3, "Rotate": 90},
       {"user_unit": 3, "rotate": 90, "display": disp(612, 792, 90, 3)})
    uu("rotate-270-swaps-too", {"MediaBox": [0, 0, 300, 100], "Rotate": 270}, {"display": disp(300, 100, 270, 1)})
    uu("rotate-180-keeps-order", {"MediaBox": [0, 0, 300, 100], "Rotate": 180}, {"display": disp(300, 100, 180, 1)})
    uu("a4-in-millimetres", {"MediaBox": [0, 0, 595.2756, 841.8898]}, {"display": disp(595.2756, 841.8898, 0, 1)})
    uu("non-zero-origin-size-is-extent", {"MediaBox": [100, 200, 400, 700]}, {"display": disp(300, 500, 0, 1)})
    # every box has its own display size
    c, t = [10, 10, 110, 160], [20, 20, 100, 150]
    s = Skel(pages=[{"MediaBox": [0, 0, 200, 300], "CropBox": c, "TrimBox": t, "Rotate": 90}], version="1.6")
    d = {}
    for box, (w, h) in {"crop": (100, 150), "media": (200, 300), "bleed": (100, 150), "trim": (80, 130), "art": (100, 150)}.items():
        d.update(disp(w, h, 90, 1, box))
    add(case("own:model/geometry/userunit/display-size-per-box", s.build(), "pages", {"pages": [{"display": d}]}, [ROW["uu"]],
             ["onepdf-csharp docs/page-geometry.md: GetDisplaySize(box, applyRotate, applyUserUnit) reports the chosen box"],
             args={"display": True}))


# -- box colour information -------------------------------------------------------------------------------

def cases_boxcolor(add):
    ref = ["ISO 32000-2 14.11.2.2 (Table 395, box colour information): /C default [0 0 0], /W default 1, /S default /S, /D default [3]"]

    def bc(name, entries, want):
        s = Skel(pages=[{"MediaBox": [0, 0, 200, 200], "CropBox": [5, 5, 195, 195], "BleedBox": [4, 4, 196, 196],
                         "TrimBox": [10, 10, 190, 190], "ArtBox": [20, 20, 180, 180], "BoxColorInfo": entries}])
        add(case(f"own:model/geometry/boxcolor/{name}", s.build(), "pages", {"pages": [{"box_color": want}]}, [ROW["bc"]], ref,
                 args={"boxcolor": True}))

    absent = {"crop": None, "bleed": None, "trim": None, "art": None}
    s = Skel(pages=[{"MediaBox": MEDIA}])
    add(case("own:model/geometry/boxcolor/absent", s.build(), "pages", {"pages": [{"box_color": absent}]}, [ROW["bc"]], ref,
             args={"boxcolor": True}))
    bc("defaults-for-empty-entry", D(CropBox=D(), TrimBox=D()),
       {"crop": {"color": [0, 0, 0], "line_width": 1, "style": "solid"}, "trim": {"color": [0, 0, 0], "line_width": 1, "style": "solid"},
        "bleed": None, "art": None})
    bc("colour-and-width", D(BleedBox=D(C=[Rl(1), Rl(0), Rl(0.5)], W=Rl(2.5))),
       {"bleed": {"color": [1, 0, 0.5], "line_width": 2.5, "style": "solid"}, "crop": None})
    bc("dashed-with-pattern", D(ArtBox=D(S=N("D"), D=[4, 2], C=[0, Rl(0.5), 1], W=2)),
       {"art": {"color": [0, 0.5, 1], "line_width": 2, "style": "dashed", "dash": [4, 2]}})
    bc("dashed-default-pattern", D(TrimBox=D(S=N("D"))), {"trim": {"style": "dashed", "dash": [3]}})
    bc("solid-explicit", D(CropBox=D(S=N("S"), W=3)), {"crop": {"style": "solid", "line_width": 3}})
    bc("all-four-boxes", D(CropBox=D(W=1), BleedBox=D(W=2), TrimBox=D(W=3), ArtBox=D(W=4)),
       {"crop": {"line_width": 1}, "bleed": {"line_width": 2}, "trim": {"line_width": 3}, "art": {"line_width": 4}})
    bc("dash-with-gap-only-pair", D(CropBox=D(S=N("D"), D=[6, 3, 1, 3])), {"crop": {"style": "dashed", "dash": [6, 3, 1, 3]}})


# -- rectangles -------------------------------------------------------------------------------------------

def cases_rect(add):
    ref = ["ISO 32000-2 7.9.5: a rectangle is given by two diagonally opposite corners, any of the four pairs"]
    rects = [[0, 0, 10, 20], [10, 20, 0, 0], [10, 0, 0, 20], [0, 20, 10, 0], [-5, -5, 5, 5], [3, 3, 3, 9], [2, 2, 2, 2], [0.5, 1.5, 2.5, 4.5]]
    exp = []
    for r in rects:
        l, b, rr, t = min(r[0], r[2]), min(r[1], r[3]), max(r[0], r[2]), max(r[1], r[3])
        exp.append({"rect": [l, b, rr, t], "width": rr - l, "height": t - b, "empty": rr == l or t == b, "bounds": [l, b, rr, t], "finite": True,
                    "inflated": [l - 2.5, b - 2.5, rr + 2.5, t + 2.5]})
    add(rect_case("own:model/geometry/rectangle/normalise-and-measure", {"rects": exp, "unbounded_is_finite": False}, [ROW["rect"]],
                  ref + ["a rectangle with zero width or height is empty"], {"rects": rects, "pairs": [], "inflate": 2.5}))
    rs = [[0, 0, 10, 10], [5, 5, 15, 15], [20, 20, 30, 30], [2, 2, 4, 4], [10, 0, 0, 10], [-5, 8, 12, 30]]
    pairs = [[0, 1], [0, 2], [0, 3], [1, 0], [3, 0], [4, 1], [0, 5], [2, 5]]
    res = []
    for i, j in pairs:
        a = [min(rs[i][0], rs[i][2]), min(rs[i][1], rs[i][3]), max(rs[i][0], rs[i][2]), max(rs[i][1], rs[i][3])]
        b = [min(rs[j][0], rs[j][2]), min(rs[j][1], rs[j][3]), max(rs[j][0], rs[j][2]), max(rs[j][1], rs[j][3])]
        inter = [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]
        ok = inter[0] < inter[2] and inter[1] < inter[3]
        res.append({"intersection": inter if ok else None, "intersects": ok,
                    "union": [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]})
    add(rect_case("own:model/geometry/rectangle/intersect-union", {"pairs": res}, [ROW["rect"]],
                  ["intersection of two rectangles of positive area: the overlap, or none when they are disjoint; union is the bounding rectangle"],
                  {"rects": rs, "pairs": pairs}))
