"""Shadings (ISO 32000-2 8.7.4) as the format's `shading` record states them."""

from __future__ import annotations

from record_interpret_cs import CS
from record_interpret_fn import Function, num_list
from record_interpret_pdf import Stream


def shading_line(pdf, sd, res) -> str | None:
    from record_interpret_core import box_text, fmt, mtext, norm_rect
    d = sd.d if isinstance(sd, Stream) else sd
    if not isinstance(d, dict):
        return None
    r = pdf.res
    st = int(r(d.get("ShadingType", 0)))
    cs = CS(pdf, d.get("ColorSpace"), res)
    fn = d.get("Function")
    fns = None
    if fn is not None:
        fo = r(fn)
        fns = [Function(pdf, x) for x in fo] if isinstance(fo, list) else [Function(pdf, fn)]

    def ev(t):
        if fns is None:
            return [t]
        if len(fns) == 1:
            return fns[0]([t])
        return [f([t])[0] for f in fns]

    bbox = num_list(pdf, d.get("BBox"))
    bg = num_list(pdf, d.get("Background"))
    aa = 1 if r(d.get("AntiAlias", False)) else 0
    head = (f"shading type={st} cs={cs.text_name()} fn={1 if fn is not None else 0} bbox={box_text(norm_rect(bbox)) if bbox else 'none'} "
            f"bg={('(' + cs.text_comps(bg) + ')') if bg else 'none'} aa={aa}")
    if st in (2, 3):
        coords = num_list(pdf, d.get("Coords"))
        dom = num_list(pdf, d.get("Domain")) or [0.0, 1.0]
        ext = r(d.get("Extend")) or [False, False]
        e = "".join("1" if r(x) else "0" for x in ext[:2])
        t0, t1 = dom[0], dom[1]

        def c(t):
            return "(" + cs.text_comps(ev(t)) + ")"
        return head + f" coords=({' '.join(fmt(v) for v in coords)}) domain=({fmt(t0)} {fmt(t1)}) extend={e} at-start={c(t0)} at-mid={c(t0 + (t1 - t0) / 2)} at-end={c(t1)}"
    if st == 1:
        dom = num_list(pdf, d.get("Domain")) or [0.0, 1.0, 0.0, 1.0]
        m = num_list(pdf, d.get("Matrix")) or [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
        cx, cy = (dom[0] + dom[1]) / 2, (dom[2] + dom[3]) / 2
        out = fns[0]([cx, cy]) if len(fns) == 1 else [f([cx, cy])[0] for f in fns]
        return head + f" domain=({' '.join(fmt(v) for v in dom)}) matrix={mtext(m)} at-centre=({cs.text_comps(out)})"
    from record_interpret_mesh import mesh_fields
    return head + mesh_fields(pdf, sd, st, cs, fns)
