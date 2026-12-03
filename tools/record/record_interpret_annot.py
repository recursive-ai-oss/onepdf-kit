"""Annotation appearances (ISO 32000-2 12.5.5): the normal appearance, placed into the annotation's rectangle."""

from __future__ import annotations

from record_interpret_core import (Ctx, GState, IDENT, box_text, fmt, mapt, mmul, name_text, norm_rect)
from record_interpret_fn import num_list
from record_interpret_pdf import Name, Ref, Stream, decode_stream


def run(rec, pg) -> None:
    pdf = rec.pdf
    mode = rec.opts.get("annotations", "view")
    if mode == "none":
        return
    for ar in pdf.res(pg.get("Annots")) or []:
        a = pdf.res(ar)
        if not isinstance(a, dict):
            continue
        sub = str(pdf.res(a.get("Subtype")))
        flags = int(pdf.res(a.get("F", 0)) or 0)
        if sub == "Popup" or flags & 2:
            continue
        if mode == "view" and flags & 32:
            continue
        if mode == "print" and not flags & 4:
            continue
        if not rec.oc_visible(a.get("OC")):
            continue
        rect = norm_rect(num_list(pdf, a.get("Rect")))
        ap = pdf.res(a.get("AP"))
        n = pdf.res(ap.get("N")) if isinstance(ap, dict) else None
        if isinstance(n, dict):
            st = pdf.res(a.get("AS"))
            n = pdf.res(n.get(str(st))) if st is not None else None
        generated = not isinstance(n, Stream) or need_regen(rec, a, sub)
        if generated:
            # Art the library builds itself is not judged (docs/suite-interpret.md): only that a bracket for it exists.
            if sub == "Widget" and str(pdf.res(a.get("FT"))) == "Sig":
                continue          # signature fields get no generated appearance (docs/appearance-generation.md)
            if rec.opts.get("generate_appearances", True) and sub in GENERATED:
                rec.emit(f"begin-annot {name_text(sub)} rect={box_text(rect)} flags={flags} generated=1")
                rec.emit("end-annot")
            continue
        rec.emit(f"begin-annot {name_text(sub)} rect={box_text(rect)} flags={flags}")
        rec.depth += 1
        rec.last_gs = None
        draw(rec, n, rect)
        rec.depth -= 1
        rec.emit("end-annot")
        rec.last_gs = None


GENERATED = {"Square", "Circle", "Line", "Polygon", "PolyLine", "Ink", "Caret", "Highlight", "Underline", "StrikeOut", "Squiggly", "FreeText", "Text", "Widget"}


def need_regen(rec, a, sub) -> bool:
    """Under /NeedAppearances text and choice fields are rebuilt; buttons keep their stored art (docs/appearance-generation.md)."""
    pdf = rec.pdf
    if sub != "Widget" or not rec.opts.get("generate_appearances", True):
        return False
    form = pdf.res(pdf.root().get("AcroForm")) or {}
    if not pdf.res(form.get("NeedAppearances")):
        return False
    ft = pdf.res(a.get("FT"))
    return str(ft) in ("Tx", "Ch")


def draw(rec, form: Stream, rect) -> None:
    pdf = rec.pdf
    fd = form.d
    bbox = norm_rect(num_list(pdf, fd.get("BBox")))
    m = num_list(pdf, fd.get("Matrix")) or list(IDENT)
    pts = [mapt(m, bbox[0], bbox[1]), mapt(m, bbox[2], bbox[1]), mapt(m, bbox[2], bbox[3]), mapt(m, bbox[0], bbox[3])]
    tb = [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]
    sx = (rect[2] - rect[0]) / (tb[2] - tb[0]) if tb[2] > tb[0] else 1.0
    sy = (rect[3] - rect[1]) / (tb[3] - tb[1]) if tb[3] > tb[1] else 1.0
    a = [sx, 0.0, 0.0, sy, rect[0] - tb[0] * sx, rect[1] - tb[1] * sy]
    g = GState()
    from record_interpret_cs import CS
    from record_interpret_core import Color
    g.fill = Color("gray(0)", comps=[0.0])
    g.stroke = Color("gray(0)", comps=[0.0])
    g.fill_cs = g.stroke_cs = CS(pdf, Name("DeviceGray"), None)
    g.ctm = mmul(mmul(m, a), rec.base)
    ctx = Ctx(kind="annot")
    ctx.pbase = g.ctm
    rec.exec_clipped(decode_stream(pdf, form)[0], pdf.res(fd.get("Resources")) or {}, g, ctx, bbox)
