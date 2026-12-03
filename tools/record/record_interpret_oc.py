"""Optional content visibility (ISO 32000-2 8.11): the default configuration, OCMD policies and visibility
expressions, and the caller's per-group override (matched by the group's /Name)."""

from __future__ import annotations

from record_interpret_pdf import Name, Ref


def visible(rec, oc) -> bool:
    pdf = rec.pdf
    if oc is None:
        return True
    root = pdf.root()
    ocp = pdf.res(root.get("OCProperties"))
    if not isinstance(ocp, dict):
        return True
    d = pdf.res(ocp.get("D")) or {}
    base = str(pdf.res(d.get("BaseState", "ON")))
    on = {r.n for r in (pdf.res(d.get("ON")) or []) if isinstance(r, Ref)}
    off = {r.n for r in (pdf.res(d.get("OFF")) or []) if isinstance(r, Ref)}
    ov = rec.opts.get("oc_override") or {}
    show, hide = set(ov.get("show", [])), set(ov.get("hide", []))

    # Automatic states (8.11.4.4): for the View event, a group named by an /AS entry takes its /Usage /View /ViewState.
    auto = set()
    for a in pdf.res(d.get("AS")) or []:
        a = pdf.res(a)
        if isinstance(a, dict) and str(pdf.res(a.get("Event"))) == "View":
            auto |= {r.n for r in (pdf.res(a.get("OCGs")) or []) if isinstance(r, Ref)}

    def group_on(ref) -> bool:
        g = pdf.res(ref)
        if not isinstance(g, dict):
            return True
        nm = pdf.res(g.get("Name"))
        nm = nm.decode("latin-1") if isinstance(nm, bytes) else str(nm or "")
        if nm in hide:
            return False
        if nm in show:
            return True
        if isinstance(ref, Ref) and ref.n in auto:
            vs = pdf.res((pdf.res((pdf.res(g.get("Usage")) or {}).get("View")) or {}).get("ViewState"))
            if vs is not None:
                return str(vs) == "ON"
        if isinstance(ref, Ref):
            if ref.n in off:
                return False
            if ref.n in on:
                return True
        return base != "OFF"

    def vis(ref, depth=0) -> bool:
        o = pdf.res(ref)
        if not isinstance(o, dict) or depth > 8:
            return True
        t = pdf.res(o.get("Type"))
        if t == "OCMD":
            ve = pdf.res(o.get("VE"))
            if isinstance(ve, list):
                return expr(ve, depth + 1)
            g = o.get("OCGs")
            gl = pdf.res(g)
            refs = [] if gl is None else (gl if isinstance(gl, list) else [g])
            states = [group_on(x) for x in refs]
            p = str(pdf.res(o.get("P", "AnyOn")))
            if not states:
                return True
            return {"AllOn": all(states), "AnyOn": any(states), "AnyOff": not all(states), "AllOff": not any(states)}.get(p, any(states))
        return group_on(ref)

    def expr(e, depth) -> bool:
        if depth > 8 or not e:
            return True
        op = str(pdf.res(e[0]))
        args = e[1:]

        def val(x):
            xx = pdf.res(x)
            return expr(xx, depth + 1) if isinstance(xx, list) else group_on(x)
        if op == "Not":
            return not val(args[0]) if args else True
        vals = [val(x) for x in args]
        return all(vals) if op == "And" else any(vals)

    return vis(oc)
