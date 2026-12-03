"""Content-stream execution for the recorder: operators of ISO 32000-2 8.2 to 8.10, 9.3 to 9.4, 11.6 and 14.6."""

from __future__ import annotations

import math

from record_interpret_core import (OP_LIMIT, OpLimit, Color, Ctx, GState, IDENT, Rec, Stop, box_text, fmt, fnv64, inter, mapt, mmul, mtext,
                                   norm_rect, num, obj_text)
from record_interpret_cs import CS
from record_interpret_fn import Function, clip, num_list
from record_interpret_pdf import Name, Op, Ref, Stream, content_tokens, decode_stream

MAX_FORM_DEPTH = 32
BLEND = {"Normal", "Compatible", "Multiply", "Screen", "Overlay", "Darken", "Lighten", "ColorDodge", "ColorBurn", "HardLight",
         "SoftLight", "Difference", "Exclusion", "Hue", "Saturation", "Color", "Luminosity"}


def path_text(path) -> str:
    out = []
    for seg in path:
        out.append(seg[0] + "".join(" " + fmt(v) for v in seg[1:]))
    return " ".join(out)


def rect_path(b):
    x0, y0, x1, y1 = b
    return [("M", x0, y0), ("L", x1, y0), ("L", x1, y1), ("L", x0, y1), ("Z",)]


def bbox_of(m, b):
    pts = [mapt(m, b[0], b[1]), mapt(m, b[2], b[1]), mapt(m, b[2], b[3]), mapt(m, b[0], b[3])]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [min(xs), min(ys), max(xs), max(ys)]


def exec_stream(self: Rec, data: bytes, res: dict, g: GState, ctx: Ctx) -> None:
    pdf = self.pdf
    gstack: list[GState] = []
    clips = [0]
    path: list = []
    cur = (0.0, 0.0)
    start = (0.0, 0.0)
    pend = None            # "nonzero" / "evenodd" when W or W* was seen
    tm = list(IDENT)
    tlm = list(IDENT)
    tclip = False
    ctx_base_depth = self.depth

    def pop_clips(n):
        for _ in range(n):
            self.emit("pop-clip")
            self.depth -= 1

    def push_clip(kind, p):
        self.put_gs(g)
        self.emit(f"clip {kind} {path_text(p)}")
        self.depth += 1
        clips[-1] += 1

    def finish_path(paint: str, close=False, even=False):
        nonlocal path, pend
        p = list(path)
        if close and p:
            p.append(("Z",))
        if p and paint != "n" and not self.hidden:
            self.put_gs(g)
            if paint == "f":
                self.emit(f"fill {'evenodd' if even else 'nonzero'} {path_text(p)}")
            elif paint == "S":
                self.emit(f"stroke {path_text(p)}")
            elif paint == "B":
                self.emit(f"fillstroke {'evenodd' if even else 'nonzero'} {path_text(p)}")
        if pend and p:
            push_clip(pend, p)
        path = []
        pend = None

    for op, a in content_tokens(data):
        self.ops += a[0] if op == "nrun" else 1
        if self.ops > OP_LIMIT:
            raise OpLimit()
        if op == "nrun":
            finish_path("n")
            continue
        try:
            if op == "q":
                gstack.append(g.copy())
                clips.append(0)
            elif op == "Q":
                if gstack:
                    pop_clips(clips.pop())
                    g_new = gstack.pop()
                    g.__dict__.update(g_new.__dict__)
            elif op == "cm" and len(a) >= 6:
                g.ctm = mmul([num(v) for v in a[:6]], g.ctm)
            elif op == "w":
                g.lw = num(a[0])
            elif op == "J":
                g.cap = int(num(a[0]))
            elif op == "j":
                g.join = int(num(a[0]))
            elif op == "M":
                g.miter = num(a[0])
            elif op == "d":
                g.dash = [num(v) for v in a[0]]
                g.phase = num(a[1])
            elif op == "ri":
                g.ri = str(a[0])
            elif op == "i":
                g.flat = num(a[0])
            elif op == "gs":
                set_extgstate(self, g, res, str(a[0]), ctx)
            # ---- path construction
            elif op == "m":
                cur = start = (num(a[0]), num(a[1]))
                path.append(("M", *cur))
            elif op == "l":
                cur = (num(a[0]), num(a[1]))
                path.append(("L", *cur))
            elif op == "c":
                v = [num(x) for x in a[:6]]
                path.append(("C", *v))
                cur = (v[4], v[5])
            elif op == "v":
                v = [num(x) for x in a[:4]]
                path.append(("C", cur[0], cur[1], *v))
                cur = (v[2], v[3])
            elif op == "y":
                v = [num(x) for x in a[:4]]
                path.append(("C", v[0], v[1], v[2], v[3], v[2], v[3]))
                cur = (v[2], v[3])
            elif op == "h":
                path.append(("Z",))
                cur = start
            elif op == "re":
                x, y, w, h = [num(v) for v in a[:4]]
                path += [("M", x, y), ("L", x + w, y), ("L", x + w, y + h), ("L", x, y + h), ("Z",)]
                cur = start = (x, y)
            # ---- painting
            elif op in ("S", "s"):
                finish_path("S", close=(op == "s"))
            elif op in ("f", "F"):
                finish_path("f")
            elif op == "f*":
                finish_path("f", even=True)
            elif op in ("B", "b"):
                finish_path("B", close=(op == "b"))
            elif op in ("B*", "b*"):
                finish_path("B", close=(op == "b*"), even=True)
            elif op == "n":
                finish_path("n")
            elif op == "W":
                pend = "nonzero"
            elif op == "W*":
                pend = "evenodd"
            # ---- colour
            elif op in ("g", "G", "rg", "RG", "k", "K"):
                if not ctx.uncolored:
                    name = {"g": "DeviceGray", "rg": "DeviceRGB", "k": "DeviceCMYK"}[op.lower()]
                    cs = CS(pdf, Name(name), res)
                    col = Color(cs.text([num(v) for v in a]), comps=[num(v) for v in a])
                    if op.islower():
                        g.fill_cs, g.fill = cs, col
                    else:
                        g.stroke_cs, g.stroke = cs, col
            elif op in ("cs", "CS"):
                if not ctx.uncolored:
                    cs = CS(pdf, a[0], res)
                    col = Color(cs.text(cs.initial())) if cs.kind != "pattern" else Color("gray(0)")
                    col.comps = cs.initial()
                    if op == "cs":
                        g.fill_cs, g.fill = cs, col
                    else:
                        g.stroke_cs, g.stroke = cs, col
            elif op in ("sc", "scn", "SC", "SCN"):
                if not ctx.uncolored:
                    fill = op.islower()
                    cs = g.fill_cs if fill else g.stroke_cs
                    col = make_color(self, cs, a, res, ctx)
                    if col is not None:
                        if fill:
                            g.fill = col
                        else:
                            g.stroke = col
                    else:
                        self.skipped(op)
            elif op == "sh":
                self.put_gs(g)
                import record_interpret_shade as sh
                d = pdf.res((pdf.res(res.get("Shading")) or {}).get(str(a[0])))
                if d is not None:
                    line = sh.shading_line(pdf, d, res)
                    if line:
                        self.emit(line)
            elif op == "Do":
                do_xobject(self, g, res, str(a[0]), ctx)
            elif op == "BI":
                import record_interpret_img as im
                self.put_gs(g)
                self.emit(im.inline_line(self, a[0], a[1], res, g))
            # ---- marked content
            elif op in ("BMC", "BDC"):
                begin_mc(self, g, res, op, a)
            elif op == "EMC":
                end_mc(self)
            # ---- text
            elif op == "BT":
                tm, tlm, tclip = list(IDENT), list(IDENT), False
            elif op == "ET":
                if tclip:
                    self.put_gs(g)
                    self.emit("text-clip")
                    self.depth += 1
                    clips[-1] += 1
                    tclip = False
            elif op == "Tc":
                g.tc = num(a[0])
            elif op == "Tw":
                g.tw = num(a[0])
            elif op == "Tz":
                g.th = num(a[0]) / 100.0
            elif op == "TL":
                g.tl = num(a[0])
            elif op == "Tf":
                g.fontname = str(a[0])
                g.size = num(a[1])
                g.font = self.load_font(res, g.fontname)
            elif op == "Tr":
                g.mode = int(num(a[0]))
            elif op == "Ts":
                g.rise = num(a[0])
            elif op == "Td":
                tlm = mmul([1, 0, 0, 1, num(a[0]), num(a[1])], tlm)
                tm = list(tlm)
            elif op == "TD":
                g.tl = -num(a[1])
                tlm = mmul([1, 0, 0, 1, num(a[0]), num(a[1])], tlm)
                tm = list(tlm)
            elif op == "Tm":
                tlm = [num(v) for v in a[:6]]
                tm = list(tlm)
            elif op == "T*":
                tlm = mmul([1, 0, 0, 1, 0, -g.tl], tlm)
                tm = list(tlm)
            elif op in ("Tj", "'", '"', "TJ"):
                if op in ("'", '"'):
                    if op == '"':
                        g.tw, g.tc = num(a[0]), num(a[1])
                    tlm = mmul([1, 0, 0, 1, 0, -g.tl], tlm)
                    tm = list(tlm)
                items = a[0] if op == "TJ" and a and isinstance(a[0], list) else [a[-1]] if a else []
                for it in items:
                    if isinstance(it, bytes):
                        tm, c = show_string(self, g, res, it, tm, ctx)
                        tclip = tclip or c
                    elif isinstance(it, (int, float)):
                        v = -num(it) / 1000.0 * g.size
                        if g.font is not None and g.font.vertical:
                            tm = mmul([1, 0, 0, 1, 0, v], tm)
                        else:
                            tm = mmul([1, 0, 0, 1, v * g.th, 0], tm)
            elif op in ("d0", "d1"):
                if op == "d1":
                    ctx.d1 = True
            else:
                pass  # unknown or irrelevant operators (MP, DP, BX, EX, ...) change nothing the format records
        except (IndexError, TypeError, ValueError, KeyError):
            self.skipped(op)
    # unbalanced q: everything still open is closed with the stream
    for n in clips:
        pop_clips(n)
    while self.mc_stack and self.mc_stack[-1][1] is ctx:
        end_mc(self)


Rec.exec = exec_stream
Rec.skipped = lambda self, op: None


def set_extgstate(self: Rec, g: GState, res: dict, name: str, ctx: Ctx) -> None:
    pdf = self.pdf
    d = pdf.res((pdf.res(res.get("ExtGState")) or {}).get(name))
    if not isinstance(d, dict):
        return
    r = pdf.res
    for k, v in d.items():
        v = r(v)
        if k == "LW":
            g.lw = num(v)
        elif k == "LC":
            g.cap = int(num(v))
        elif k == "LJ":
            g.join = int(num(v))
        elif k == "ML":
            g.miter = num(v)
        elif k == "D" and isinstance(v, list) and len(v) == 2:
            g.dash = [num(r(x)) for x in r(v[0])]
            g.phase = num(r(v[1]))
        elif k == "RI":
            g.ri = str(v)
        elif k == "FL":
            g.flat = num(v)
        elif k == "CA":
            g.sa = num(v)
        elif k == "ca":
            g.fa = num(v)
        elif k == "AIS":
            g.ais = 1 if v else 0
        elif k == "BM":
            n = r(v[0]) if isinstance(v, list) and v else v
            names = [str(r(x)) for x in v] if isinstance(v, list) else [str(v)]
            ok = [x for x in names if x in BLEND]
            g.bm = "Normal" if not ok or ok[0] == "Compatible" else ok[0]
        elif k == "OP":
            # OP is the stroking overprint, and the non-stroking one too unless `op` is present (Table 57).
            g.op[1] = 1 if v else 0
            if "op" not in d:
                g.op[0] = g.op[1]
        elif k == "op":
            g.op[0] = 1 if v else 0
        elif k == "OPM":
            g.op[2] = int(num(v))
        elif k == "TK":
            g.tk = bool(v)
        elif k == "Font" and isinstance(v, list) and len(v) == 2:
            # 9.3.1 / Table 57: [font size] stands in for Tf; the font is a dictionary, not a resource name.
            raw = d["Font"][0] if isinstance(d["Font"], list) else None
            fd = pdf.res(raw)
            if isinstance(fd, dict) and isinstance(num(r(v[1])), float):
                import record_interpret_font as fm
                key = raw.n if isinstance(raw, Ref) else f"gs@{id(fd)}"
                if key not in self.fonts:
                    self.fonts[key] = fm.Font(pdf, fd, "")
                g.font = self.fonts[key]
                g.fontname = ""
                g.size = num(r(v[1]))
        elif k == "SMask":
            if isinstance(v, dict):
                g.sm_desc = {"id": None, "dict": v, "ctm": list(g.ctm), "state": g.copy()}
                g.sm = -1   # replaced by the id at definition
            else:
                g.sm_desc = None
                g.sm = 0


def make_color(self: Rec, cs: CS, a: list, res: dict, ctx: Ctx):
    pdf = self.pdf
    if cs is None:
        return None
    if cs.kind == "pattern":
        if not a or not isinstance(a[-1], Name):
            return None
        comps = [num(v) for v in a[:-1]]
        pname = str(a[-1])
        pobj_raw = (pdf.res(res.get("Pattern")) or {}).get(pname)
        pobj = pdf.res(pobj_raw)
        if pobj is None:
            return None
        key = pobj_raw.n if isinstance(pobj_raw, Ref) else f"{pname}@{id(pobj)}"
        btxt = ""
        if cs.base is not None:
            t = cs.base.text(comps)
            kind, _, inner = t.partition("(")
            btxt = f" {kind} {inner[:-1]}"
        col = Color("", kind="pattern", comps=comps)
        col.pattern = {"key": key, "name": pname, "obj": pobj, "ctx": ctx, "base": getattr(self, "pbase", None)}
        col.text = lambda pid, pname=pname, btxt=btxt: f"pattern(#{pid} /{pname}{btxt})"
        return col
    comps = [num(v) for v in a]
    if len(comps) != cs.n:
        return None
    return Color(cs.text(comps), comps=comps)


def define_pattern(self: Rec, col: Color, g: GState) -> None:
    pdf = self.pdf
    p = col.pattern
    self.pat_n += 1
    pid = self.pat_n
    self.pat_ids[p["key"]] = pid
    obj = p["obj"]
    d = obj.d if isinstance(obj, Stream) else obj
    pm = num_list(pdf, d.get("Matrix")) or list(IDENT)
    pbase = p["ctx"].pbase if hasattr(p["ctx"], "pbase") else self.base
    m = mmul(pm, pbase)
    ptype = pdf.res(d.get("PatternType"))
    saved = (self.last_gs, self.depth)
    if ptype == 2:
        import record_interpret_shade as sh
        self.open(f"pattern-def #{pid} /{p['name']} shading matrix={mtext(m)}")
        sd = pdf.res(d.get("Shading"))
        line = sh.shading_line(pdf, sd, {})
        if line:
            self.emit(line)
        self.close("end-pattern-def")
    elif isinstance(obj, Stream):
        bbox = norm_rect(num_list(pdf, d.get("BBox")))
        xs, ys = num(pdf.res(d.get("XStep", 0))), num(pdf.res(d.get("YStep", 0)))
        paint, tile = int(num(pdf.res(d.get("PaintType", 1)))), int(num(pdf.res(d.get("TilingType", 1))))
        self.open(f"pattern-def #{pid} /{p['name']} tiling paint={paint} tile={tile} bbox={box_text(bbox)} step={fmt(xs)} {fmt(ys)} matrix={mtext(m)}")
        cg = GState()
        cg.fill = Color("gray(0)", comps=[0.0])
        cg.stroke = Color("gray(0)", comps=[0.0])
        cg.fill_cs = cg.stroke_cs = CS(pdf, Name("DeviceGray"), None)
        self.last_gs = None
        sub = Ctx(uncolored=(paint == 2), kind="pattern")
        sub.pbase = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
        old_hidden = self.hidden
        self.exec_clipped(decode_stream(pdf, obj)[0], pdf.res(d.get("Resources")) or {}, cg, sub, bbox)
        self.hidden = old_hidden
        self.close("end-pattern-def")
    self.last_gs, self.depth = None, saved[1]


def exec_clipped(self: Rec, data: bytes, res: dict, g: GState, ctx: Ctx, bbox) -> None:
    """A form-like body: the BBox clip first, then the content, then the clip closes."""
    self.put_gs(g)
    self.emit(f"clip nonzero {path_text(rect_path(bbox))}")
    self.depth += 1
    self.exec(data, res, g, ctx)
    self.depth -= 1
    self.emit("pop-clip")


def define_softmask(self: Rec, g: GState) -> None:
    pdf = self.pdf
    sd = g.sm_desc
    d = sd["dict"]
    form = pdf.res(d.get("G"))
    self.mask_n += 1
    sd["id"] = self.mask_n
    g.sm = self.mask_n
    if not isinstance(form, Stream):
        return
    fd = form.d
    fm = num_list(pdf, fd.get("Matrix")) or list(IDENT)
    bbox = norm_rect(num_list(pdf, fd.get("BBox")))
    t = str(pdf.res(d.get("S", "Luminosity"))).lower()
    bc = pdf.res(d.get("BC"))
    tr = pdf.res(d.get("TR"))
    trs = "null"
    table = "none"
    if tr is not None and not (isinstance(tr, Name) and tr == "Identity"):
        trs = obj_text(pdf, tr)
        f = Function(pdf, d.get("TR"))
        table = "".join("%02x" % int(clip(math.floor(clip(f([i / 255.0])[0], 0.0, 1.0) * 255.0 + 0.5), 0, 255)) for i in range(256))
    elif isinstance(tr, Name):
        trs = "/Identity"
    bcs = obj_text(pdf, bc) if bc is not None else "null"
    self.emit_raw_open(f"begin-softmask id={sd['id']} type={t} bbox={box_text(bbox_of(fm, bbox))} bc={bcs} tr={trs} trtable={table}")
    mg = sd["state"].copy()
    mg.fa = mg.sa = 1.0
    mg.bm = "Normal"
    mg.sm = 0
    mg.ais = 0
    mg.sm_desc = None
    mg.ctm = mmul(fm, sd["ctm"])
    ctx = Ctx(kind="mask")
    ctx.pbase = mg.ctm
    saved_last = self.last_gs
    self.last_gs = None
    self.exec_clipped(decode_stream(pdf, form)[0], pdf.res(fd.get("Resources")) or {}, mg, ctx, bbox)
    self.depth -= 1
    self.emit("end-softmask")
    self.last_gs = None


def emit_raw_open(self: Rec, text: str) -> None:
    self.emit(text)
    self.depth += 1


Rec.define_pattern = define_pattern
Rec.exec_clipped = exec_clipped
Rec.define_softmask = define_softmask
Rec.emit_raw_open = emit_raw_open


# ---------------------------------------------------------------- XObjects and marked content


def do_xobject(self: Rec, g: GState, res: dict, name: str, ctx: Ctx) -> None:
    pdf = self.pdf
    raw = (pdf.res(res.get("XObject")) or {}).get(name)
    xo = pdf.res(raw)
    if not isinstance(xo, Stream):
        return
    if not self.oc_visible(xo.d.get("OC")):
        return
    st = pdf.res(xo.d.get("Subtype"))
    if st == "Image":
        import record_interpret_img as im
        self.put_gs(g)
        self.emit(im.xobject_line(self, name, xo, res, g))
        return
    if st != "Form" or len(self.form_stack) >= MAX_FORM_DEPTH or id(xo) in self.form_stack:
        return
    fm = num_list(pdf, xo.d.get("Matrix")) or list(IDENT)
    bbox = norm_rect(num_list(pdf, xo.d.get("BBox")))
    sub_res = pdf.res(xo.d.get("Resources")) or res
    self.put_gs(g)
    fg = g.copy()
    fg.ctm = mmul(fm, g.ctm)
    grp = pdf.res(xo.d.get("Group"))
    self.form_stack.append(id(xo))
    sub = Ctx(uncolored=ctx.uncolored, kind="form")
    sub.pbase = fg.ctm
    is_group = isinstance(grp, dict) and pdf.res(grp.get("S")) == "Transparency"
    # A group that cannot change the result (not isolated, not knockout, opaque, normal blend, no soft mask) is not reported.
    if is_group and not (pdf.res(grp.get("I", False)) or pdf.res(grp.get("K", False)) or g.fa < 1 or g.bm != "Normal" or g.sm):
        is_group = False
    if is_group:
        iso = 1 if pdf.res(grp.get("I", False)) else 0
        ko = 1 if pdf.res(grp.get("K", False)) else 0
        cs = obj_text(pdf, grp.get("CS")) if grp.get("CS") is not None else "null"
        fg.fa = fg.sa = 1.0
        fg.bm = "Normal"
        fg.sm = 0
        fg.sm_desc = None
        fg.ais = 0
        self.emit_raw_open(f"begin-group bbox={box_text(bbox_of(fm, bbox))} isolated={iso} knockout={ko} cs={cs}")
        self.last_gs = None
    self.exec_clipped(decode_stream(pdf, xo)[0], sub_res, fg, sub, bbox)
    if is_group:
        self.depth -= 1
        self.emit("end-group")
        self.last_gs = None
    self.form_stack.pop()
    # the form's graphics state changes never reach the caller (8.10.1: it is run between q and Q)


Rec.do_xobject = do_xobject


def begin_mc(self: Rec, g: GState, res: dict, op: str, a: list) -> None:
    pdf = self.pdf
    tag = str(a[0]) if a else ""
    props = None
    if op == "BDC" and len(a) > 1:
        p = a[1]
        if isinstance(p, Name):
            p = (pdf.res(res.get("Properties")) or {}).get(str(p))
        props = p
    hide = False
    if tag == "OC" and props is not None:
        hide = not self.oc_visible(props)
    if hide:
        self.hidden += 1
    self.mc_stack.append((hide, None))
    if not hide:
        self.emit(f"begin-mc {name_text(tag)} props={obj_text(pdf, pdf.res(props)) if props is not None else 'null'}")
        self.depth += 1


def end_mc(self: Rec) -> None:
    if not self.mc_stack:
        return
    hide, _ = self.mc_stack.pop()
    if hide:
        self.hidden -= 1
    else:
        self.depth -= 1
        self.emit("end-mc")


from record_interpret_core import name_text  # noqa: E402

Rec.begin_mc = begin_mc
Rec.end_mc = end_mc


def oc_visible(self: Rec, oc) -> bool:
    import record_interpret_oc as oc_mod
    return oc_mod.visible(self, oc)


Rec.oc_visible = oc_visible


def load_font(self: Rec, res: dict, name: str):
    import record_interpret_font as fm
    raw = (self.pdf.res(res.get("Font")) or {}).get(name)
    key = (raw.n if isinstance(raw, Ref) else f"{name}@{id(res)}")
    if key not in self.fonts:
        d = self.pdf.res(raw)
        self.fonts[key] = fm.Font(self.pdf, d, name) if isinstance(d, dict) else None
    return self.fonts[key]


Rec.load_font = load_font


def show_string(self: Rec, g: GState, res: dict, s: bytes, tm: list, ctx: Ctx):
    import record_interpret_font as fm
    f = g.font
    clipping = g.mode >= 4
    if f is None:
        return tm, False
    glyphs = f.decode(s)
    vert = f.vertical
    fs, th = g.size, g.th
    ox = oy = 0.0
    parts = []
    positions = []
    for gl in glyphs:
        wsp = g.tw if (gl.code == 32 and gl.nbytes == 1) else 0.0
        if vert:
            vx, vy, w1 = gl.v
            offx, offy = -vx * fs * th, -vy * fs + g.rise
            positions.append((ox + offx, oy + offy))
            adv = (0.0, float(w1 * fs) + g.tc + wsp)
            parts.append(gl.text(ox + offx, oy + offy, v=True))
            oy += adv[1]
        else:
            positions.append((ox, g.rise))
            parts.append(gl.text(ox, 0.0))
            ox += (float(gl.w * fs) + g.tc + wsp) * th
    advx, advy = (ox, oy)
    if g.mode != 3 or True:
        self.put_gs(g)
        self.emit(f"text font={name_text(g.fontname)} size={fmt(g.size)} mode={g.mode} tc={fmt(g.tc)} tw={fmt(g.tw)} th={fmt(g.th)} rise={fmt(g.rise)} tm={mtext(tm)} vert={1 if vert else 0} adv={fmt(advx)} {fmt(advy)} codes={s.hex()} glyphs=[{' '.join(parts)}]")
    if f.type3 and g.mode != 3 and self.opts.get("glyph_outlines", True):
        for gl, (px, py) in zip(glyphs, positions):
            f.type3_glyph(self, g, gl, tm, px, py)
    return mmul([1, 0, 0, 1, advx, advy], tm), clipping


Rec.show_string = show_string
