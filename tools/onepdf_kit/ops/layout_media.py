"""Operation `layout_media`: the `layout` document of docs/suite-layout.md for dynamic content, images, SVG and barcodes.

The request and the standing invariants are the `layout` operation's. The judge handles the checks below itself and gives
every other check to the `layout` judge, so a case may mix both. Checks (docs/suite-layout.md, "Dynamic content and media"):

  outline         the document outline read back: `entries` [[title, level, page], ...] in order, level 0 at the top
  link_to         link annotations by `rect`, `uri` or `dest_page`, and where a destination points (`dest_y` is the distance
                  from the page's top edge, `dest_x` from its left edge)
  images          the image objects of the file in order of first use: size, filter, colour space, decoded samples
                  (as RGB triples), soft mask samples, raw bytes by SHA-256; `distinct` counts every image object
  figures         the `Figure` structure elements: their `/Alt` strings; `artifact_images` counts images painted as artifacts
  error_category  with `status: error`, the category the library must answer
  barcode         a barcode read back from the page (tools/onepdf_kit/ops/layout_barcode.py)
  toc             a table of contents read back from the page text: each entry's title, leader and page label
  struct_count    structure elements by type, counted by `/S` in the file (also those without children)
"""

from __future__ import annotations

import base64
import copy
import hashlib
import re

from ..cases import CaseError
from . import layout, layout_pdf
from .layout_barcode import check_barcode

MINE = ("outline", "link_to", "images", "figures", "barcode", "toc", "struct_count", "dest_names")


def request(case):
    shim = copy.copy(case)
    shim.op = "layout"
    return layout.request(shim)


def check(case):
    shim = copy.copy(case)
    shim.op = "layout"
    request(case)
    if case.expect.get("status", "ok") == "ok" and "checks" not in case.expect:
        raise CaseError(f"{case.where}: expect.checks is missing")


def judge(case, resp):
    exp = case.expect
    if exp.get("status") == "error":
        if resp["status"] != "error":
            return "expected the library to refuse this document, it laid it out"
        want = exp.get("error_category")
        if want and resp["error"].get("category") != want:
            return f"the library refused with category {resp['error'].get('category')!r}, expected {want!r}: {resp['error'].get('message', '')[:200]}"
        return None
    if resp["status"] == "error":
        return f"the library refused the document: {resp['error'].get('message', '')[:300]}"
    pdf = base64.b64decode(resp["pdf"])
    if pdf != base64.b64decode(resp["pdf_again"]):
        return "two layouts of the same description are not byte-identical"
    layout_pdf.Recorder.inherit_marked_content = True
    layout_pdf.Recorder.max_poly_points = 1_000_000
    try:
        doc = layout_pdf.read(pdf)
    except (ValueError, KeyError, TypeError, IndexError, RecursionError) as e:
        return f"the output PDF cannot be read: {type(e).__name__}: {e}"
    finally:
        layout_pdf.Recorder.inherit_marked_content = False
        layout_pdf.Recorder.max_poly_points = 4000
    diagnostics = resp.get("diagnostics", [])
    own = [c for c in exp.get("checks", []) if next(iter(c)) in MINE]
    rest = [c for c in exp.get("checks", []) if next(iter(c)) not in MINE]
    shim = copy.copy(case)
    shim.op = "layout"
    shim.expect = dict(exp, checks=rest)
    why = layout.evaluate(shim, doc, diagnostics)
    if why:
        return why
    for c in own:
        kind = next(iter(c))
        a = c[kind] if isinstance(c[kind], dict) else {}
        try:
            why = _CHECKS[kind](case, doc, a, pdf)
        except (IndexError, KeyError, TypeError, ValueError, ZeroDivisionError) as e:
            why = f"the {kind} check could not read the output: {type(e).__name__}: {e}"
        if why:
            return why
    return layout.invariants(shim, doc)


# -- outline ------------------------------------------------------------------------------------------------------


def _outline(doc) -> list:
    pdf = doc.pdf
    cat = pdf.catalog()
    root = pdf.get(cat.get("Outlines"))
    if not isinstance(root, dict):
        return []
    page_of = {pg.get("_num"): i for i, pg in enumerate(pdf.pages())}
    dests = layout_pdf._named_dests(pdf)
    out: list = []
    stack = [(root.get("First"), 0)]
    seen = set()
    while stack and len(out) < 10000:
        ref, level = stack.pop()
        node = pdf.get(ref)
        if not isinstance(node, dict) or id(node) in seen:
            continue
        seen.add(id(node))
        if node.get("Next") is not None:
            stack.append((node.get("Next"), level))
        d = node.get("Dest")
        if d is None:
            d = (pdf.get(node.get("A")) or {}).get("D")
        dd = pdf.get(d)
        if isinstance(dd, (bytes, layout_pdf.Name)):
            dd = dests.get(layout_pdf._text_of(dd) if isinstance(dd, bytes) else str(dd))
        if isinstance(dd, dict):
            dd = pdf.get(dd.get("D"))
        pg = None
        top = None
        if isinstance(dd, list) and dd and isinstance(dd[0], layout_pdf.Ref):
            pg = page_of.get(dd[0].num)
        out.append({"title": layout_pdf._text_of(pdf.get(node.get("Title"))), "level": level, "page": pg, "dest": dd[1:] if isinstance(dd, list) else None,
                    "count": pdf.get(node.get("Count"))})
        if node.get("First") is not None:
            stack.append((node.get("First"), level + 1))
        # The first child is visited before the next sibling, which was pushed first.
    return out


def _check_outline(case, doc, a, pdf):
    got = _outline(doc)
    want = [list(e) for e in a["entries"]]
    have = [[e["title"], e["level"], e["page"]] for e in got]
    if have != want:
        return f"outline {have}, expected {want}"
    if "dest_y" in a:
        pgs = doc.pages
        for e, y in zip(got, a["dest_y"]):
            d = e["dest"] or []
            if len(d) < 3 or d[2] is None or not layout._close(pgs[e["page"]].h - float(d[2]), y, layout.TOL):
                return f"outline entry {e['title']!r}: destination {d}, expected {y} from the top of the page"
    return None


# -- links and destinations -----------------------------------------------------------------------------------------


def _check_link_to(case, doc, a, pdf):
    tol = min(a.get("tol", layout.TOL), layout.TOL)
    pi = a.get("page", 0)
    page = doc.pages[pi]
    got = []
    for l in page.links:
        if "uri" in a and l["uri"] != a["uri"]:
            continue
        if "rect" in a and not layout._box_ok(l["rect"], a["rect"], tol):
            continue
        if "dest_page" in a and l.get("dest_page") != a["dest_page"]:
            continue
        if "contents" in a and l.get("contents") != a["contents"]:
            continue
        if "dest_y" in a:
            d = l.get("dest") or []
            if len(d) < 3 or d[0] != "XYZ" or d[2] is None or not layout._close(page.h - float(d[2]), a["dest_y"], tol):
                continue
        if "dest_x" in a:
            d = l.get("dest") or []
            if len(d) < 2 or d[1] is None or not layout._close(float(d[1]), a["dest_x"], tol):
                continue
        got.append(l)
    want = a.get("count", 1)
    if len(got) != want:
        return (f"page {pi}: expected {want} link(s) with {layout._describe(a)}, found {len(got)} of "
                f"{[(l['rect'], l['uri'], l.get('dest_page'), l.get('dest')) for l in page.links]}")
    return None


def _check_dest_names(case, doc, a, pdf):
    names = sorted(layout_pdf._named_dests(doc.pdf))
    if a.get("absent"):
        for n in a["absent"]:
            if n in names:
                return f"destination {n!r} should not exist"
    if "names" in a and names != sorted(a["names"]):
        return f"named destinations {names}, expected {sorted(a['names'])}"
    if "count" in a and len(names) != a["count"]:
        return f"{len(names)} named destinations, expected {a['count']}: {names}"
    return None


# -- images ---------------------------------------------------------------------------------------------------------


def _image_objects(doc):
    """(object number, stream) of every image drawn, by first use in the content of each page (forms followed)."""
    pdf = doc.pdf
    order: list = []
    seen: set = set()

    def walk(data: bytes, res: dict, depth: int):
        xo = pdf.get(res.get("XObject")) or {}
        for m in re.finditer(rb"/([^\s/<>\[\]()%]+)\s+Do\b", data):
            ref = xo.get(layout_pdf.Name(m.group(1).decode("latin-1")))
            st = pdf.get(ref)
            if not isinstance(st, layout_pdf.Stream):
                continue
            sub = st.dic.get("Subtype")
            if sub == "Image":
                key = ref.num if isinstance(ref, layout_pdf.Ref) else id(st)
                if key not in seen:
                    seen.add(key)
                    order.append((key, st))
            elif sub == "Form" and depth < 6:
                walk(pdf.decode(st), pdf.get(st.dic.get("Resources")) or res, depth + 1)

    for pg in pdf.pages():
        c = pdf.get(pg.get("Contents"))
        parts = c if isinstance(c, list) else [c]
        data = b"\n".join(pdf.decode(pdf.get(x)) for x in parts if isinstance(pdf.get(x), layout_pdf.Stream))
        walk(data, pdf.get(pg.get("Resources")) or {}, 0)
    return order


def _rgb_samples(pdf, st) -> list | None:
    """The image's pixels as RGB triples (row by row) for the colour spaces the cases use; None when not decodable here."""
    w, h = int(pdf.get(st.dic.get("Width"))), int(pdf.get(st.dic.get("Height")))
    bpc = int(pdf.get(st.dic.get("BitsPerComponent")) or 8)
    cs = pdf.get(st.dic.get("ColorSpace"))
    data = pdf.decode(st)
    if not data:
        return None
    name = cs if isinstance(cs, str) else (cs[0] if isinstance(cs, list) else None)
    palette = None
    if name == "Indexed":
        pal = pdf.get(cs[3])
        palette = pal.raw if isinstance(pal, layout_pdf.Stream) else bytes(pal)
        if isinstance(pal, layout_pdf.Stream):
            palette = pdf.decode(pal)
        n = 1
    elif name in ("DeviceRGB", "CalRGB"):
        n = 3
    elif name in ("DeviceGray", "CalGray"):
        n = 1
    elif name == "ICCBased":
        prof = pdf.get(cs[1])
        n = int(pdf.get(prof.dic.get("N")))
    else:
        return None
    rowbytes = (w * n * bpc + 7) // 8
    if len(data) < rowbytes * h:
        return None
    out = []
    for y in range(h):
        row = data[y * rowbytes:(y + 1) * rowbytes]
        vals = []
        if bpc == 8:
            vals = list(row)
        elif bpc == 16:
            vals = [row[i] for i in range(0, len(row), 2)]
        else:
            mask = (1 << bpc) - 1
            for i in range(w * n):
                bit = i * bpc
                vals.append((row[bit // 8] >> (8 - bpc - bit % 8)) & mask)
            if palette is None:
                vals = [v * 255 // mask for v in vals]
        for x in range(w):
            if palette is not None:
                i = vals[x]
                out.append(tuple(palette[3 * i:3 * i + 3]))
            elif n == 1:
                out.append((vals[x],) * 3)
            else:
                out.append(tuple(vals[x * n:x * n + 3]))
    return out


def _gray_samples(pdf, st) -> list | None:
    w, h = int(pdf.get(st.dic.get("Width"))), int(pdf.get(st.dic.get("Height")))
    bpc = int(pdf.get(st.dic.get("BitsPerComponent")) or 8)
    data = pdf.decode(st)
    if bpc != 8 or len(data) < w * h:
        return None
    return list(data[:w * h])


def _check_images(case, doc, a, pdf_bytes):
    objs = _image_objects(doc)
    pdf = doc.pdf
    if "count" in a and len(objs) != a["count"]:
        return f"expected {a['count']} image object(s) drawn, found {len(objs)}"
    if "distinct" in a:
        n = sum(1 for o in pdf.objs.values() if isinstance(o, layout_pdf.Stream) and o.dic.get("Subtype") == "Image")
        masks = {pdf.get(o.dic.get("SMask")) and id(pdf.get(o.dic.get("SMask"))) for o in pdf.objs.values() if isinstance(o, layout_pdf.Stream) and o.dic.get("Subtype") == "Image"}
        masks.discard(None)
        masks.discard(False)
        if n - len(masks) != a["distinct"]:
            return f"expected {a['distinct']} picture object(s) (soft masks apart), found {n - len(masks)} of {n} image objects"
    if "masks" in a:
        ms = {id(pdf.get(o.dic.get("SMask"))) for o in pdf.objs.values() if isinstance(o, layout_pdf.Stream) and o.dic.get("Subtype") == "Image" and pdf.get(o.dic.get("SMask")) is not None}
        if len(ms) != a["masks"]:
            return f"{len(ms)} soft mask object(s), expected {a['masks']}"
    for i, w in enumerate(a.get("placements", [])):
        pi = a.get("page", 0)
        its = [x for x in doc.pages[pi].items if x["op"] == "image"]
        if i >= len(its):
            return f"placement {i}: only {len(its)} image(s) on page {pi}"
        b = its[i]["bbox"]
        bw, bh = b[2] - b[0], b[3] - b[1]
        tol = layout.TOL
        if "w" in w and not layout._close(bw, w["w"], tol):
            return f"placement {i}: width {bw:.3f}, expected {w['w']}"
        if "h" in w and not layout._close(bh, w["h"], tol):
            return f"placement {i}: height {bh:.3f}, expected {w['h']}"
        if "ratio" in w and not layout._close(bw / bh, w["ratio"], 1e-6):
            return f"placement {i}: proportions {bw / bh:.6f}, expected {w['ratio']}"
        if "clip" in w and (its[i]["clip"] is None or not layout._box_ok(its[i]["clip"], w["clip"], tol)):
            return f"placement {i}: clipped to {its[i]['clip']}, expected {w['clip']}"
    for i, w in enumerate(a.get("images", [])):
        if i >= len(objs):
            return f"image {i}: only {len(objs)} image object(s) are drawn"
        _, st = objs[i]
        if "width" in w and int(pdf.get(st.dic.get("Width"))) != w["width"]:
            return f"image {i}: width {pdf.get(st.dic.get('Width'))}, expected {w['width']}"
        if "height" in w and int(pdf.get(st.dic.get("Height"))) != w["height"]:
            return f"image {i}: height {pdf.get(st.dic.get('Height'))}, expected {w['height']}"
        if "filter" in w:
            f = pdf.get(st.dic.get("Filter"))
            f = [str(pdf.get(x)) for x in (f if isinstance(f, list) else [f])] if f is not None else []
            if f != ([w["filter"]] if isinstance(w["filter"], str) else w["filter"]):
                return f"image {i}: filters {f}, expected {w['filter']}"
        if "colorspace" in w:
            cs = pdf.get(st.dic.get("ColorSpace"))
            nm = str(pdf.get(cs[0])) if isinstance(cs, list) else str(cs)
            if nm != w["colorspace"]:
                return f"image {i}: colour space {nm}, expected {w['colorspace']}"
        if "raw_sha256" in w and hashlib.sha256(st.raw).hexdigest() != w["raw_sha256"]:
            return f"image {i}: the stored bytes are not the file's (sha256 {hashlib.sha256(st.raw).hexdigest()[:16]}...)"
        if "rgb_b64" in w:
            got = _rgb_samples(pdf, st)
            if got is None:
                return f"image {i}: cannot read its samples (filter {st.dic.get('Filter')}, colour space {st.dic.get('ColorSpace')})"
            want = [tuple(base64.b64decode(w["rgb_b64"])[j:j + 3]) for j in range(0, len(base64.b64decode(w["rgb_b64"])), 3)]
            if got != want:
                bad = next(k for k in range(min(len(got), len(want))) if got[k] != want[k]) if len(got) == len(want) else -1
                return f"image {i}: samples differ (first at pixel {bad}: {got[bad] if bad >= 0 else len(got)} vs {want[bad] if bad >= 0 else len(want)})"
        if "smask" in w:
            sm = pdf.get(st.dic.get("SMask"))
            if w["smask"] is None:
                if sm is not None:
                    return f"image {i}: has a soft mask, expected none"
            else:
                if not isinstance(sm, layout_pdf.Stream):
                    return f"image {i}: no soft mask"
                if "alpha_b64" in w["smask"]:
                    got = _gray_samples(pdf, sm)
                    if got is None or bytes(got) != base64.b64decode(w["smask"]["alpha_b64"]):
                        return f"image {i}: soft mask samples {got and bytes(got)[:16].hex()}, expected {base64.b64decode(w['smask']['alpha_b64'])[:16].hex()}"
        if "predictor" in w:
            parms = pdf.get(st.dic.get("DecodeParms"))
            if isinstance(parms, list):
                parms = pdf.get(parms[-1]) if parms else None
            p = int(pdf.get(parms.get("Predictor"))) if isinstance(parms, dict) and "Predictor" in parms else 1
            if (p >= 10) != w["predictor"]:
                return f"image {i}: predictor {p}, expected {'a PNG predictor' if w['predictor'] else 'none'}"
    return None


# -- structure ------------------------------------------------------------------------------------------------------


def _check_figures(case, doc, a, pdf_bytes):
    pdf = doc.pdf
    figs = [o for o in pdf.objs.values() if isinstance(o, dict) and str(o.get("S", "")) == "Figure" and "P" in o]
    alts = sorted(layout_pdf._text_of(pdf.get(o.get("Alt"))) if "Alt" in o else None for o in figs)
    alts_s = sorted(x for x in alts if x is not None)
    if "alts" in a and alts_s != sorted(a["alts"]):
        return f"Figure alternate texts {alts_s}, expected {sorted(a['alts'])}"
    if "count" in a and len(figs) != a["count"]:
        return f"{len(figs)} Figure element(s), expected {a['count']}"
    if "without_alt" in a and sum(1 for x in alts if x is None) != a["without_alt"]:
        return f"{sum(1 for x in alts if x is None)} Figure element(s) without /Alt, expected {a['without_alt']}"
    if "artifact_images" in a:
        pi = a.get("page", 0)
        n = sum(1 for i in doc.pages[pi].items if i["op"] == "image" and i["artifact"])
        if n != a["artifact_images"]:
            return f"page {pi}: {n} image(s) painted as artifacts, expected {a['artifact_images']}"
    if "tagged_images" in a:
        pi = a.get("page", 0)
        n = sum(1 for i in doc.pages[pi].items if i["op"] == "image" and not i["artifact"])
        if n != a["tagged_images"]:
            return f"page {pi}: {n} image(s) painted as content, expected {a['tagged_images']}"
    return None


def _check_struct_count(case, doc, a, pdf_bytes):
    n = sum(1 for o in doc.pdf.objs.values() if isinstance(o, dict) and str(o.get("S", "")) == a["type"] and "P" in o)
    if n != a["n"]:
        return f"{n} structure element(s) of type {a['type']}, expected {a['n']}"
    return None


# -- table of contents --------------------------------------------------------------------------------------------


def _check_toc(case, doc, a, pdf_bytes):
    """Table-of-contents lines of a page: every line that starts at the given baseline row. Each entry is {title,
    x_title, number, x_number_end, leader} in `entries`, in reading order; `leader` is the set of characters between
    the title and the number (or empty)."""
    pi = a.get("page", 0)
    rows = [l for l in layout_pdf.lines(doc.pages[pi])]
    want = a["entries"]
    mine = rows[a.get("first_line", 0):a.get("first_line", 0) + len(want)]
    tol = layout.TOL
    if len(mine) != len(want):
        return f"page {pi}: {len(rows)} text lines, expected the table of contents to supply {len(want)} from line {a.get('first_line', 0)}"
    for k, (row, w) in enumerate(zip(mine, want)):
        runs = row["runs"]
        text = row["text"]
        title = w["title"]
        if not text.startswith(title):
            return f"page {pi} entry {k}: line {text!r} does not start with {title!r}"
        rest = text[len(title):]
        m = re.fullmatch(r"([ .\-_·]*)(.*)", rest)
        leader, num = m.group(1), m.group(2).strip()
        if num != w["number"]:
            return f"page {pi} entry {k} ({title!r}): number {num!r}, expected {w['number']!r}"
        if w.get("x_title") is not None and not layout._close(row["x0"], w["x_title"], tol):
            return f"page {pi} entry {k} ({title!r}): title starts at x={row['x0']:.3f}, expected {w['x_title']}"
        if "x_end" in w and not layout._close(row["x1"], w["x_end"], tol):
            return f"page {pi} entry {k} ({title!r}): the number ends at x={row['x1']:.3f}, expected {w['x_end']}"
        if "leader_chars" in w:
            ch = sorted(set(leader.replace(" ", "")))
            if ch != sorted(w["leader_chars"]):
                return f"page {pi} entry {k} ({title!r}): leader characters {ch}, expected {sorted(w['leader_chars'])}"
        if w.get("baseline") is not None and not layout._close(row["baseline"], w["baseline"], tol):
            return f"page {pi} entry {k} ({title!r}): baseline {row['baseline']:.3f}, expected {w['baseline']}"
        if "min_gap" in w:
            # Space between the end of the title and the first thing after it (leader or number) is at least the gap.
            title_end = None
            pos = 0
            for t in runs:
                for g in t["glyphs"]:
                    if pos < len(title):
                        pos += 1
                        title_end = g["x"] + g["adv"]
            after = [g["x"] for t in runs for g in t["glyphs"] if g["u"].strip()]
            nxt = [x for x in after if title_end is not None and x >= title_end - 1e-6]
            first_after = min(nxt) if nxt else None
            if title_end is None or first_after is None or first_after - title_end < w["min_gap"] - tol:
                return f"page {pi} entry {k} ({title!r}): {None if first_after is None else first_after - title_end} between title and leader or number, expected at least {w['min_gap']}"
    if "pitch" in a:
        for k in range(len(mine) - 1):
            if not layout._close(mine[k + 1]["baseline"] - mine[k]["baseline"], a["pitch"], tol):
                return f"page {pi}: entries {k} and {k + 1} are {mine[k + 1]['baseline'] - mine[k]['baseline']:.3f} apart, expected {a['pitch']}"
    if a.get("leader_grid"):
        # The leaders of all entries form one grid: the same pitch in every entry and the same phase from one entry to the next.
        pitch = phase = None
        for k, row in enumerate(mine):
            ch = want[k].get("leader_chars", ["."])
            if not ch:
                continue
            xs = sorted(g["x"] for t in row["runs"] for g in t["glyphs"] if g["u"] == ch[0])
            if len(xs) < 3:
                continue
            d = [round(xs[i + 1] - xs[i], 2) for i in range(len(xs) - 1)]
            if max(d) - min(d) > 0.05:
                return f"page {pi} entry {k}: leader pitch varies, {d}"
            if pitch is None:
                pitch, phase = d[0], xs[0]
            elif abs(d[0] - pitch) > 0.05 or min(abs(((xs[0] - phase) / pitch) - round((xs[0] - phase) / pitch)), 1) * pitch > 0.05:
                return f"page {pi} entry {k}: leaders do not line up with the first entry's (pitch {d[0]} vs {pitch}, first dot {xs[0]:.2f} vs {phase:.2f})"
    return None


_CHECKS = {"outline": _check_outline, "link_to": _check_link_to, "images": _check_images, "figures": _check_figures, "barcode": check_barcode,
           "toc": _check_toc, "struct_count": _check_struct_count, "dest_names": _check_dest_names}
