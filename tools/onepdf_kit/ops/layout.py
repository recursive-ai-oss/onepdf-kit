"""Operations `layout` and `layout_paragraph`: see docs/suite-layout.md.

`layout`            lays out the document in `operation.args.document` and answers the PDF bytes twice. The judge reads
                    the PDF with the kit's own reader (`layout_pdf`) and evaluates `expect.checks` and the standing
                    invariants. Fonts and images are the case's `operation.inputs` (file references), sent as `inputs`.
`layout_paragraph`  the paragraph engine alone: lines, widths and content widths, judged against `expect`.

Only the kit compares. Positions are judged within `TOL` points unless a check states a tighter `tol`.
"""

from __future__ import annotations

import base64
import re

from ..cases import CaseError, b64, read_ref
from . import layout_pdf

TOL = 0.02          # points; docs/tolerance.md
ANGLE_TOL = 1e-6


def request(case):
    op = case.operation
    inputs = {name: b64(read_ref(case.base, ref)) for name, ref in op.get("inputs", {}).items()}
    args = dict(op.get("args", {}))
    if case.op == "layout" and "document" not in args:
        raise CaseError(f"{case.where}: layout needs args.document")
    return {"input": "", "inputs": inputs}, args


def check(case):
    request(case)
    if case.expect.get("status", "ok") == "ok" and case.op == "layout" and "checks" not in case.expect:
        raise CaseError(f"{case.where}: expect.checks is missing")


def _close(a, b, tol):
    return a is not None and abs(a - b) <= tol


def _box_ok(got, want, tol):
    return all(_close(g, w, tol) for g, w in zip(got, want))


def _color_ok(got, want) -> bool:
    if isinstance(want, dict):
        return isinstance(got, dict) and all(got.get(k) == v for k, v in want.items())
    return got == want


def _runs_lines(page: layout_pdf.Page, want_tol: float):
    return layout_pdf.lines(page, tol=max(want_tol, 0.5))


def _doc_tokens(doc: layout_pdf.Document, stream_order: bool = True) -> str:
    out = []
    for p in doc.pages:
        if stream_order:
            out.append("".join(t["text"] if t["actual_text"] is None else t["text"] for t in p.items if t["op"] == "text" and t["mode"] != 3))
        else:
            out.append("\n".join(l["text"] for l in layout_pdf.lines(p)))
    return "\f".join(out)


def _match_items(items, c, tol, keys):
    res = []
    for it in items:
        ok = True
        for k in keys:
            if k in c:
                if k == "bbox":
                    ok = ok and _box_ok(it["bbox"], c["bbox"], tol)
                elif k == "color":
                    ok = ok and _color_ok(it.get("color"), c["color"])
                elif k == "stroke_color":
                    ok = ok and _color_ok(it.get("stroke_color"), c["stroke_color"])
                elif k == "alpha":
                    ok = ok and _close(it.get("alpha", 1.0), c["alpha"], 1e-4)
                elif k == "clip":
                    ok = ok and it.get("clip") is not None and _box_ok(it["clip"], c["clip"], tol)
                elif k == "no_clip":
                    ok = ok and (it.get("clip") is None) == c["no_clip"]
                elif k == "lw":
                    ok = ok and _close(it.get("lw"), c["lw"], tol)
                elif k == "dash":
                    ok = ok and it.get("dash") == c["dash"]
                elif k == "cap":
                    ok = ok and it.get("cap") == c["cap"]
                elif k == "rect":
                    ok = ok and it.get("rect") == c["rect"]
                elif k == "x0":
                    ok = ok and _close(it["bbox"][0], c["x0"], tol)
                elif k == "x1":
                    ok = ok and _close(it["bbox"][2], c["x1"], tol)
                elif k == "y0":
                    ok = ok and _close(it["bbox"][1], c["y0"], tol)
                elif k == "bbox_h":
                    ok = ok and _close(it["bbox"][3] - it["bbox"][1], c["bbox_h"], tol)
                elif k == "y_centre":
                    ok = ok and _close((it["bbox"][1] + it["bbox"][3]) / 2, c["y_centre"], tol)
                elif k == "ops":
                    ok = ok and it["op"] in c["ops"]
                elif k == "shading_type":
                    ok = ok and it.get("shading_type") == c["shading_type"]
                elif k == "artifact":
                    ok = ok and it.get("artifact") == c["artifact"]
        if ok:
            res.append(it)
    return res


def _text_items(page, c, tol):
    """Lines (default) or single runs (`run: true`) of a page that match a text check."""
    if c.get("run"):
        cand = [{"text": t["text"], "x0": t["x0"], "x1": t["x1"], "baseline": t["baseline"], "size": t["size"], "color": t["color"],
                 "alpha": t["alpha"], "font": t["font"], "clip": t["clip"], "artifact": t["artifact"], "mode": t["mode"]} for t in page.items if t["op"] == "text"]
    else:
        cand = [{"text": l["text"], "x0": l["x0"], "x1": l["x1"], "baseline": l["baseline"], "size": l["size"], "color": l["runs"][0]["color"],
                 "alpha": l["runs"][0]["alpha"], "font": l["runs"][0]["font"], "clip": l["runs"][0]["clip"], "artifact": l["runs"][0]["artifact"],
                 "mode": l["runs"][0]["mode"]} for l in layout_pdf.lines(page)]
    out = []
    for it in cand:
        if "text" in c and it["text"] != c["text"]:
            continue
        if "contains" in c and c["contains"] not in it["text"]:
            continue
        if "x0" in c and not _close(it["x0"], c["x0"], tol):
            continue
        if "x1" in c and not _close(it["x1"], c["x1"], tol):
            continue
        if "baseline" in c and not _close(it["baseline"], c["baseline"], tol):
            continue
        if "size" in c and not _close(it["size"], c["size"], tol):
            continue
        if "color" in c and not _color_ok(it["color"], c["color"]):
            continue
        if "alpha" in c and not _close(it["alpha"], c["alpha"], 1e-4):
            continue
        if "font_contains" in c and c["font_contains"] not in it["font"]:
            continue
        if "artifact" in c and it["artifact"] != c["artifact"]:
            continue
        if "clip" in c and (it["clip"] is None or not _box_ok(it["clip"], c["clip"], tol)):
            continue
        out.append(it)
    return out


def _describe(c) -> str:
    return ", ".join(f"{k}={v}" for k, v in c.items() if k not in ("page", "count", "tol"))


def _color_at(stops, t):
    """Piecewise linear colour of a stop list at t, taking the later stop at a hard edge."""
    if t <= stops[0][0]:
        return stops[0][1]
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t0 <= t < t1:
            f = (t - t0) / (t1 - t0)
            return [a + (b - a) * f for a, b in zip(c0, c1)]
    return stops[-1][1]


def _stops_equal(got, want) -> bool:
    """The two stop lists describe the same colour ramp: equal colours at 41 sample positions (and the same count of components)."""
    if not got or not want or len(got[0][1]) != len(want[0][1]):
        return False
    for k in range(41):
        t = k / 40 + 0.0123 * (1 if k < 40 else 0)
        a, b = _color_at(got, min(t, 1.0)), _color_at(want, min(t, 1.0))
        if not all(abs(x - y) <= 2e-3 for x, y in zip(a, b)):
            return False
    return True


def _poly_area(poly) -> float:
    a = 0.0
    for i in range(len(poly) - 1):
        a += poly[i][0] * poly[i + 1][1] - poly[i + 1][0] * poly[i][1]
    a += poly[-1][0] * poly[0][1] - poly[0][0] * poly[-1][1]
    return abs(a) / 2


def _inside(poly, x, y) -> bool:
    """Non-zero winding rule point test."""
    wn = 0
    for i in range(len(poly)):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % len(poly)]
        if y0 <= y:
            if y1 > y and (x1 - x0) * (y - y0) - (x - x0) * (y1 - y0) > 0:
                wn += 1
        elif y1 <= y and (x1 - x0) * (y - y0) - (x - x0) * (y1 - y0) < 0:
            wn -= 1
    return wn != 0


def _ink_rects(page, color):
    """Axis-aligned rectangles painted in `color`: fills of rectangles, and straight horizontal or vertical strokes
    widened by the line width. Returns (rects, other) where `other` counts painted items that are not rectangles."""
    rects, other = [], 0
    for it in page.items:
        if it["op"] in ("fill", "fillstroke") and _color_ok(it.get("color"), color) and it.get("alpha", 1) > 0:
            if it["rect"]:
                rects.append(it["bbox"])
            else:
                other += 1
        if it["op"] in ("stroke", "fillstroke") and _color_ok(it.get("stroke_color"), color) and "line" in it:
            (x0, y0), (x1, y1) = it["line"]
            h = it["lw"] / 2
            if abs(y0 - y1) < 1e-6:
                rects.append((min(x0, x1), y0 - h, max(x0, x1), y0 + h))
            elif abs(x0 - x1) < 1e-6:
                rects.append((x0 - h, min(y0, y1), x0 + h, max(y0, y1)))
            else:
                other += 1
        if it["op"] in ("stroke", "fillstroke") and _color_ok(it.get("stroke_color"), color) and "line" not in it:
            # A stroked axis-aligned rectangle (re then S): the band of width lw centred on its edges.
            polys = it.get("polys") or []
            if len(polys) == 1 and it["rect"]:
                x0, y0, x1, y1 = it["bbox"]
                h = it["lw"] / 2
                rects += [(x0 - h, y0 - h, x1 + h, y0 + h), (x0 - h, y1 - h, x1 + h, y1 + h), (x0 - h, y0 + h, x0 + h, y1 - h), (x1 - h, y0 + h, x1 + h, y1 - h)]
            else:
                other += 1
    return rects, other


def _union_diff(a, b) -> float:
    """Area covered by exactly one of two sets of rectangles."""
    xs = sorted({v for r in a + b for v in (r[0], r[2])})
    ys = sorted({v for r in a + b for v in (r[1], r[3])})
    diff = 0.0
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            ina = any(r[0] <= cx <= r[2] and r[1] <= cy <= r[3] for r in a)
            inb = any(r[0] <= cx <= r[2] and r[1] <= cy <= r[3] for r in b)
            if ina != inb:
                diff += (xs[i + 1] - xs[i]) * (ys[j + 1] - ys[j])
    return diff


def evaluate(case, doc: layout_pdf.Document, diagnostics) -> str | None:
    exp = case.expect
    if "pages" in exp and len(doc.pages) != exp["pages"]:
        return f"expected {exp['pages']} pages, got {len(doc.pages)}"
    if "page_size" in exp:
        for i, p in enumerate(doc.pages):
            if not (_close(p.w, exp["page_size"][0], TOL) and _close(p.h, exp["page_size"][1], TOL)):
                return f"page {i} is {p.w} x {p.h}, expected {exp['page_size']}"
    for c in exp.get("checks", []):
        kind = next(iter(c))
        a = c[kind] if isinstance(c[kind], dict) else {}
        tol = min(a.get("tol", TOL), TOL)
        pi = a.get("page", 0)
        want = a.get("count", 1)
        if kind in ("fill", "stroke", "paint", "image", "shading") and pi >= len(doc.pages):
            return f"{kind} check names page {pi}; the document has {len(doc.pages)}"
        if kind == "fill":
            got = _match_items(doc.pages[pi].fills(), a, tol, ("bbox", "color", "alpha", "clip", "no_clip", "rect", "artifact", "x0", "x1", "y0", "bbox_h", "y_centre"))
            if len(got) != want:
                return f"page {pi}: expected {want} fill(s) with {_describe(a)}, found {len(got)}; fills on the page: {_fills(doc.pages[pi])}"
        elif kind == "stroke":
            got = _match_items(doc.pages[pi].strokes(), a, tol, ("bbox", "stroke_color", "lw", "dash", "cap", "clip", "no_clip", "artifact"))
            if len(got) != want:
                return f"page {pi}: expected {want} stroke(s) with {_describe(a)}, found {len(got)}; strokes: {[(s['bbox'], s.get('stroke_color'), s.get('lw'), s.get('dash')) for s in doc.pages[pi].strokes()][:8]}"
        elif kind == "paint":
            got = _match_items([i for i in doc.pages[pi].items if i["op"] != "text"], a, tol, ("bbox", "color", "ops", "alpha", "shading_type", "clip", "rect"))
            if len(got) != want:
                return f"page {pi}: expected {want} painted item(s) with {_describe(a)}, found {len(got)}"
        elif kind == "image":
            got = _match_items([i for i in doc.pages[pi].items if i["op"] == "image"], a, tol, ("bbox", "clip", "alpha"))
            if len(got) != want:
                return f"page {pi}: expected {want} image(s) with {_describe(a)}, found {len(got)}"
        elif kind == "shading":
            got = [i for i in doc.pages[pi].items if i["op"] == "shading"]
            if "shading_type" in a:
                got = [i for i in got if i.get("shading_type") == a["shading_type"]]
            if "clip" in a:
                got = [i for i in got if i.get("clip") is not None and _box_ok(i["clip"], a["clip"], tol)]
            if "coords" in a:
                got = [i for i in got if "coords" in i and len(i["coords"]) == len(a["coords"]) and all(_close(x, y, max(tol, 0.01)) for x, y in zip(i["coords"], a["coords"]))]
            if "stops" in a:
                got = [i for i in got if _stops_equal(i.get("stops", []), [(s[0], s[1]) for s in a["stops"]])]
            if "colorspace" in a:
                got = [i for i in got if i.get("colorspace") == a["colorspace"]]
            if "extend" in a:
                got = [i for i in got if i.get("extend") == a["extend"]]
            if len(got) != want:
                return f"page {pi}: expected {want} shading(s) with {_describe(a)}, found {len(got)}: {[(i.get('coords'), i.get('stops')) for i in doc.pages[pi].items if i['op'] == 'shading'][:3]}"
        elif kind == "ink":
            # The region painted in a colour equals the union of the stated rectangles (however the library draws it).
            got, other = _ink_rects(doc.pages[pi], a["color"])
            if other:
                return f"page {pi}: {other} item(s) in {a['color']} are not rectangles or straight lines"
            d = _union_diff(got, [tuple(r) for r in a["rects"]])
            if d > a.get("area_tol", 0.05):
                return f"page {pi}: ink in {a['color']} differs from the expected region by {d:.3f} pt^2; painted rectangles {[[round(v, 2) for v in r] for r in got][:8]}"
        elif kind == "line_style":
            # Every stroke of a colour is solid (no dash), dashed (dashes longer than the width, with gaps) or dotted
            # (dots no longer than the width, with gaps).
            strokes = [it for it in doc.pages[pi].items if it["op"] in ("stroke", "fillstroke") and _color_ok(it.get("stroke_color"), a["color"])]
            if len(strokes) < a.get("min", 1):
                return f"page {pi}: expected strokes in {a['color']}, found {len(strokes)}"
            for it in strokes:
                dash = it["dash"]
                lw = it["lw"]
                kind_ = "solid" if not dash else ("dotted" if dash[0] <= lw + 1e-6 else "dashed")
                if kind_ != a["style"] or (dash and (len(dash) < 2 or dash[1] <= 0)):
                    return f"page {pi}: a stroke in {a['color']} is {kind_} (dash {dash}, width {lw}), expected {a['style']}"
        elif kind == "area":
            tot = 0.0
            for it in doc.pages[pi].items:
                if it["op"] in ("fill", "fillstroke") and _color_ok(it.get("color"), a["color"]):
                    tot += sum(_poly_area(sp) for sp in it["polys"] if len(sp) > 2)
            if abs(tot - a["value"]) > max(a.get("abs", 0.0), a.get("rel", 0.005) * a["value"]):
                return f"page {pi}: painted area in {a['color']} is {tot:.3f}, expected {a['value']:.3f}"
        elif kind == "covers":
            hit = any(_inside(sp, a["point"][0], a["point"][1]) for it in doc.pages[pi].items
                      if it["op"] in ("fill", "fillstroke") and _color_ok(it.get("color"), a["color"]) for sp in it["polys"] if len(sp) > 2)
            if hit != a.get("inside", True):
                return f"page {pi}: the point {a['point']} is {'not ' if not hit else ''}covered by {a['color']}, expected {'covered' if a.get('inside', True) else 'uncovered'}"
        elif kind == "text":
            if pi >= len(doc.pages):
                return f"text check names page {pi}; the document has {len(doc.pages)}"
            got = _text_items(doc.pages[pi], a, tol)
            if len(got) != want:
                seen = [(l["text"], round(l["x0"], 3), round(l["x1"], 3), round(l["baseline"], 3)) for l in layout_pdf.lines(doc.pages[pi])][:12]
                return f"page {pi}: expected {want} text line(s) with {_describe(a)}, found {len(got)}; lines on the page: {seen}"
        elif kind == "lines":
            if pi >= len(doc.pages):
                return f"lines check names page {pi}; the document has {len(doc.pages)}"
            got = [l["text"] for l in layout_pdf.lines(doc.pages[pi])]
            if got != a["texts"]:
                return f"page {pi}: text lines {got}, expected {a['texts']}"
        elif kind == "count":
            n = len(_match_items([i for i in doc.pages[pi].items if i["op"] != "text"], a, tol, ("color", "ops", "rect", "alpha", "artifact")))
            if n != a["n"]:
                return f"page {pi}: expected {a['n']} painted item(s) with {_describe(a)}, found {n}"
        elif kind == "page_count_text":
            n = sum(1 for _ in doc.pages[pi].texts())
            if n != a["n"]:
                return f"page {pi}: expected {a['n']} text runs, found {n}"
        elif kind == "once":
            full = _doc_tokens(doc)
            for tok in a["tokens"]:
                if full.count(tok) != 1:
                    return f"token {tok!r} appears {full.count(tok)} times in the output text, expected once"
        elif kind == "absent":
            full = _doc_tokens(doc)
            for tok in a["tokens"]:
                if tok in full:
                    return f"token {tok!r} is in the output text but should not be"
        elif kind == "order":
            full = _doc_tokens(doc)
            last = -1
            for tok in a["tokens"]:
                j = full.find(tok, last + 1)
                if j < 0:
                    return f"token {tok!r} not found after position {last}: stream text is {full[:200]!r}"
                last = j
        elif kind == "text_equals":
            full = _doc_tokens(doc)
            if full != a["text"]:
                return f"output text {full!r}, expected {a['text']!r}"
        elif kind == "page_of":
            for tok, pg in a["tokens"].items():
                where = [p.index for p in doc.pages if tok in _doc_tokens(layout_pdf.Document([p], doc.pdf, doc.info))]
                if where != [pg]:
                    return f"token {tok!r} is on pages {where}, expected only {pg}"
        elif kind == "link":
            if pi >= len(doc.pages):
                return f"link check names page {pi}"
            got = [l for l in doc.pages[pi].links
                   if ("uri" not in a or l["uri"] == a["uri"]) and ("rect" not in a or _box_ok(l["rect"], a["rect"], tol))
                   and ("dest_page" not in a or l.get("dest_page") == a["dest_page"]) and ("contents" not in a or l.get("contents") == a["contents"])]
            if len(got) != want:
                return f"page {pi}: expected {want} link(s) with {_describe(a)}, found {len(got)} of {[ (l['rect'], l['uri'], l.get('dest_page')) for l in doc.pages[pi].links]}"
        elif kind == "links":
            n = len(doc.pages[pi].links)
            if n != a["n"]:
                return f"page {pi}: expected {a['n']} link annotations, found {n}"
        elif kind == "diagnostic":
            if not any(a["contains"] in d for d in diagnostics):
                return f"no layout diagnostic contains {a['contains']!r}: {diagnostics}"
        elif kind == "no_diagnostics":
            if diagnostics:
                return f"unexpected diagnostics: {diagnostics}"
        elif kind == "glyph_gaps":
            # Advance between consecutive glyph origins of a run, by index: {"run_text": "ab", "gaps": [..]}
            runs = [t for p in doc.pages[pi:pi + 1] for t in p.items if t["op"] == "text" and t["text"] == a["run_text"]]
            if len(runs) != 1:
                return f"page {pi}: expected one run {a['run_text']!r}, found {len(runs)}"
            xs = [g["x"] for g in runs[0]["glyphs"]] + [runs[0]["x1"]]
            gaps = [xs[i + 1] - xs[i] for i in range(len(xs) - 1)]
            if len(gaps) != len(a["gaps"]) or not all(_close(g, w, tol) for g, w in zip(gaps, a["gaps"])):
                return f"glyph advances {[round(g, 3) for g in gaps]}, expected {a['gaps']}"
        elif kind == "glyph_x":
            runs = [t for p in doc.pages[pi:pi + 1] for t in p.items if t["op"] == "text" and t["text"] == a["run_text"]]
            if len(runs) != 1:
                return f"page {pi}: expected one run {a['run_text']!r}, found {len(runs)}"
            xs = [g["x"] for g in runs[0]["glyphs"]]
            if len(xs) != len(a["xs"]) or not all(_close(g, w, tol) for g, w in zip(xs, a["xs"])):
                return f"glyph origins {[round(g, 3) for g in xs]}, expected {a['xs']}"
        elif kind in ("unembedded_fonts", "subset_fonts"):
            # Every named font is drawn on the document's pages, and is (not) an embedded subset with a six-letter tag.
            runs = [t for p in doc.pages for t in p.items if t["op"] == "text"]
            for name in a["names"]:
                mine = [t for t in runs if name in t["font"]]
                if not mine:
                    return f"no text is drawn in a font named {name!r}; fonts used: {sorted({t['font'] for t in runs})}"
                for t in mine:
                    tagged = re.match(r"^[A-Z]{6}\+", t["font"]) is not None
                    if kind == "subset_fonts" and not (t["embedded"] and tagged):
                        return f"font {t['font']!r} is not an embedded subset (embedded {t['embedded']}, tag {tagged})"
                    if kind == "unembedded_fonts" and t["embedded"]:
                        return f"font {t['font']!r} is embedded; it should be the PDF standard font"
        elif kind == "visual":
            # The glyphs of one line (same baseline) from left to right: their characters as drawn and where each starts.
            gl = [(g["x"], g["u"]) for t in doc.pages[pi].items if t["op"] == "text" and abs(t["baseline"] - a["baseline"]) <= 0.5 for g in t["glyphs"]]
            gl.sort(key=lambda g: g[0])
            got_s = "".join(u for _, u in gl)
            if got_s != a["chars"]:
                return f"page {pi}: line at baseline {a['baseline']} is drawn as {got_s!r}, expected {a['chars']!r}"
            if "x" in a and (len(a["x"]) != len(gl) or not all(_close(g[0], w, tol) for g, w in zip(gl, a["x"]))):
                return f"page {pi}: glyph origins {[round(g[0], 2) for g in gl]}, expected {a['x']}"
        elif kind == "pdftotext":
            # The text pdftotext extracts from the page (it applies the bidirectional algorithm to the drawn glyphs, so right-to-left text
            # comes back in logical order) contains every token; directional marks it inserts are removed. Without pdftotext the check passes.
            from .. import readback
            pages = readback.pdftotext_pages(doc.raw)
            if pages is not None:
                got = re.sub("[\u202a-\u202e\u2066-\u2069\u200e\u200f]", "", pages[pi] if pi < len(pages) else "")
                for tok in a["tokens"]:
                    if tok not in got:
                        return f"page {pi}: pdftotext text {got[:120]!r} does not contain {tok!r}"
        elif kind == "glyph_origins":
            # Every glyph drawn in a font whose name contains `font_contains` (all fonts when absent), as (x, y relative to the line's
            # baseline); the baseline is the most common glyph y. Compared sorted, so the drawing order does not matter. `origins` are [x, dy].
            gl = [g for t in doc.pages[pi].items if t["op"] == "text" and a.get("font_contains", "") in t["font"] for g in t["glyphs"]]
            if not gl:
                return f"page {pi}: no glyphs drawn in a font containing {a.get('font_contains')!r}"
            ys = [round(g["y"], 2) for g in gl]
            base = max(set(ys), key=lambda v: (ys.count(v), -v))
            got = sorted((round(g["x"], 3), round(g["y"] - base, 3)) for g in gl)
            want_o = sorted((round(x, 3), round(dy, 3)) for x, dy in a["origins"])
            if len(got) != len(want_o) or not all(_close(g[0], w[0], tol) and _close(g[1], w[1], tol) for g, w in zip(got, want_o)):
                return f"page {pi}: glyph origins (x, dy) {got}, expected {want_o}"
        elif kind == "lang":
            n = sum(1 for o in doc.pdf.objs.values() if isinstance(o, dict) and "Lang" in o and layout_pdf._text_of(doc.pdf.get(o["Lang"])) == a["tag"])
            if n < a.get("min", 1):
                return f"expected objects with /Lang {a['tag']!r}, found {n}"
        elif kind == "struct":
            # Structure elements of a type (/S) in the file: {"type": "Aside", "count": 1}
            n = sum(1 for o in doc.pdf.objs.values() if isinstance(o, dict) and str(o.get("S", "")) == a["type"] and "K" in o and "P" in o)
            if n != a.get("count", 1):
                return f"expected {a.get('count', 1)} structure element(s) of type {a['type']}, found {n}"
        elif kind == "th_scope":
            # TH structure elements whose table attributes (/A, owner /Table) carry /Scope of this value (ISO 32000-2 14.8.5.7).
            n = 0
            for o in doc.pdf.objs.values():
                if isinstance(o, dict) and str(o.get("S", "")) == "TH" and "K" in o and "P" in o:
                    attrs = doc.pdf.get(o.get("A"))
                    for at in (attrs if isinstance(attrs, list) else [attrs]):
                        at = doc.pdf.get(at)
                        if isinstance(at, dict) and str(doc.pdf.get(at.get("Scope", ""))) == a["scope"]:
                            n += 1
            if n != a.get("count", 1):
                return f"expected {a.get('count', 1)} TH element(s) with /Scope /{a['scope']}, found {n}"
        elif kind == "sequence":
            # The listed painted items occur in this order in the page's content (back to front).
            want_seq = list(a["items"])
            k = 0
            for it in doc.pages[pi].items:
                if k < len(want_seq):
                    w = want_seq[k]
                    ok = it["op"] == w["op"] if "op" in w else True
                    if ok and "text" in w:
                        ok = it["op"] == "text" and it["text"] == w["text"]
                    if ok and "color" in w:
                        ok = _color_ok(it.get("color"), w["color"])
                    if ok:
                        k += 1
            if k != len(want_seq):
                return f"page {pi}: painted items do not occur in the order {want_seq}; matched {k}"
        elif kind == "run_angle":
            # Direction of the text: the angle (degrees, absolute value) from the first glyph origin to the last.
            import math
            runs = [t for p in doc.pages[pi:pi + 1] for t in p.items if t["op"] == "text" and t["text"] == a["run_text"] and len(t["glyphs"]) > 1]
            if len(runs) != 1:
                return f"page {pi}: expected one multi-glyph run {a['run_text']!r}, found {len(runs)}"
            g0, g1 = runs[0]["glyphs"][0], runs[0]["glyphs"][-1]
            ang = abs(math.degrees(math.atan2(g1["y"] - g0["y"], g1["x"] - g0["x"])))
            if not _close(ang, a["angle_abs"], a.get("angle_tol", 0.01)):
                return f"run {a['run_text']!r} runs at {ang:.3f} degrees, expected {a['angle_abs']}"
        elif kind == "glyph_codes":
            runs = [t for p in doc.pages[pi:pi + 1] for t in p.items if t["op"] == "text" and t["text"] == a["run_text"]]
            if len(runs) != 1:
                return f"page {pi}: expected one run {a['run_text']!r}, found {len(runs)}"
            n = len(runs[0]["glyphs"])
            if n != a["glyphs"]:
                return f"run {a['run_text']!r} has {n} glyphs, expected {a['glyphs']}"
        else:
            raise CaseError(f"{case.where}: unknown check {kind!r}")
    return None


def _fills(page) -> list:
    return [([round(x, 2) for x in f["bbox"]], f.get("color"), f.get("alpha")) for f in page.fills()][:10]


def invariants(case, doc: layout_pdf.Document) -> str | None:
    """Standing properties of every laid-out document (docs/suite-layout.md)."""
    if case.expect.get("invariants") is False:
        return None
    for p in doc.pages:
        for t in p.texts():
            if t["x0"] < -TOL or t["x1"] > p.w + TOL or t["baseline"] < -TOL or t["baseline"] > p.h + TOL:
                if not case.expect.get("overflow_ok"):
                    return f"page {p.index}: text {t['text']!r} lies outside the page ({t['x0']:.2f}..{t['x1']:.2f}, baseline {t['baseline']:.2f}, page {p.w} x {p.h})"
        if case.expect.get("overlap_ok"):
            continue
        # No two glyph boxes overlap: ascent 0.8 and descent 0.2 em are the test fonts' metrics.
        boxes = []
        for t in p.texts():
            if t["size"] <= 0:
                continue
            for g in t["glyphs"]:
                if g["u"].strip():
                    boxes.append((g["x"], g["y"] - 0.8 * t["size"], g["x"] + g["adv"], g["y"] + 0.2 * t["size"], t["text"]))
        boxes.sort()
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                if b[0] >= a[2] - 0.01:
                    break
                if b[1] < a[3] - 0.01 and a[1] < b[3] - 0.01 and b[0] < a[2] - 0.01:
                    return f"page {p.index}: text {a[4]!r} and {b[4]!r} overlap"
    return None


def judge(case, resp):
    exp = case.expect
    if case.op == "layout_paragraph":
        return _judge_paragraph(case, resp)
    if exp.get("status") == "error":
        if resp["status"] != "error":
            return "expected the library to refuse this document, it laid it out"
        return None
    if resp["status"] == "error":
        return f"the library refused the document: {resp['error'].get('message', '')[:300]}"
    pdf = base64.b64decode(resp["pdf"])
    again = base64.b64decode(resp["pdf_again"])
    if pdf != again:
        return "two layouts of the same description are not byte-identical"
    try:
        doc = layout_pdf.read(pdf)
    except (ValueError, KeyError, TypeError, IndexError, RecursionError) as e:  # a file the kit's own reader cannot read
        return f"the output PDF cannot be read: {type(e).__name__}: {e}"
    doc.raw = pdf
    why = evaluate(case, doc, resp.get("diagnostics", []))
    return why or invariants(case, doc)


def _judge_paragraph(case, resp):
    exp = case.expect
    if exp.get("status") == "error":
        return None if resp["status"] == "error" else "expected an error, the engine answered"
    if resp["status"] == "error":
        return f"the engine refused: {resp['error'].get('message', '')[:300]}"
    tol = min(exp.get("tol", TOL), TOL)
    for k in ("text", "min_content", "max_content", "height", "width"):
        if k in exp:
            if isinstance(exp[k], str):
                if resp[k] != exp[k]:
                    return f"{k}: expected {exp[k]!r}, got {resp[k]!r}"
            elif not _close(resp[k], exp[k], tol):
                return f"{k}: expected {exp[k]}, got {resp[k]}"
    if "warnings" in exp and exp["warnings"] != (len(resp["warnings"]) > 0):
        return f"warnings: expected {'some' if exp['warnings'] else 'none'}, got {resp['warnings']}"
    if "line_count" in exp and len(resp["lines"]) != exp["line_count"]:
        return f"line_count: expected {exp['line_count']}, got {len(resp['lines'])}"
    text = resp["text"]
    for name, got_lines in (("lines", resp["lines"]), ("split_first", resp.get("split", {}).get("first")), ("split_rest", resp.get("split", {}).get("rest"))):
        if name in exp:
            want = exp[name]
            if got_lines is None:
                return f"{name}: the engine did not answer a split"
            if len(want) != len(got_lines):
                return f"{name}: expected {len(want)} lines, got {len(got_lines)}: {[text[l['start']:l['end']] for l in got_lines]}"
            for i, (w, g) in enumerate(zip(want, got_lines)):
                if "text" in w and text[g["start"]:g["end"]].rstrip(" ") != w["text"].rstrip(" "):
                    return f"{name}[{i}]: text {text[g['start']:g['end']]!r}, expected {w['text']!r}"
                for k in ("top", "height", "baseline", "width", "x"):
                    if k in w and not _close(g[k], w[k], tol):
                        return f"{name}[{i}].{k}: expected {w[k]}, got {g[k]}"
                for k in ("ends_with_hyphen", "paragraph_end", "overflows"):
                    if k in w and g[k] != w[k]:
                        return f"{name}[{i}].{k}: expected {w[k]}, got {g[k]}"
    return None
