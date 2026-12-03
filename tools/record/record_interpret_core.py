"""The interpreter behind record_interpret.py: graphics state, paths, colour, text, XObjects, patterns, shadings,
transparency, marked content, optional content and annotations, written as the display-list text format."""

from __future__ import annotations

import copy
import math
import re

from record_interpret_fn import Function, clip, num_list
from record_interpret_pdf import Name, Op, Pdf, Ref, Stream, content_tokens, decode_stream

# ---------------------------------------------------------------- numbers and text


def fmt(x: float) -> str:
    """Four decimals, ties to even, no exponent, no trailing zeros, no negative zero (display-list format, Numbers)."""
    if isinstance(x, bool):
        x = int(x)
    if x != x:
        return "nan"
    if x in (math.inf, -math.inf):
        return "inf" if x > 0 else "-inf"
    if abs(x) >= 1e14:
        return "huge" if x > 0 else "-huge"
    q = round(x * 10000)
    if q == 0:
        return "0"
    sign = "-" if q < 0 else ""
    q = abs(q)
    ip, fp = divmod(q, 10000)
    s = f"{sign}{ip}"
    if fp:
        s += "." + f"{fp:04d}".rstrip("0")
    return s


def fnv64(data: bytes) -> str:
    h = 0xcbf29ce484222325
    for b in data:
        h = ((h ^ b) * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return f"{h:016x}"


def name_text(n: str) -> str:
    out = []
    for ch in n:
        o = ord(ch)
        if o <= 32 or o >= 127 or ch in "()<>[]{}/%#":
            out.append("#%02x" % o if o < 256 else ch)
        else:
            out.append(ch)
    return "/" + "".join(out)


def obj_text(pdf: Pdf, v, depth: int = 0) -> str:
    """The canonical object form of the format's Objects section."""
    if depth > 8:
        return "..."
    if isinstance(v, Ref):
        return f"{v.n} {v.g} R"
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, Name):
        return name_text(v)
    if isinstance(v, bytes):
        return "<" + v.hex() + ">"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return fmt(v)
    if isinstance(v, list):
        return "[" + " ".join(obj_text(pdf, x, depth + 1) for x in v) + "]"
    if isinstance(v, dict):
        return "<<" + " ".join(f"{name_text(k)} {obj_text(pdf, v[k], depth + 1)}" for k in sorted(v, key=lambda s: s.encode("utf-8"))) + ">>"
    if isinstance(v, Stream):
        return "stream" + obj_text(pdf, v.d, depth)
    return str(v)


# ---------------------------------------------------------------- matrices


def mmul(a, b):
    """a then b (row-vector convention: p' = p a b)."""
    return [float(a[0] * b[0]) + float(a[1] * b[2]), float(a[0] * b[1]) + float(a[1] * b[3]),
            float(a[2] * b[0]) + float(a[3] * b[2]), float(a[2] * b[1]) + float(a[3] * b[3]),
            float(a[4] * b[0]) + float(a[5] * b[2]) + b[4], float(a[4] * b[1]) + float(a[5] * b[3]) + b[5]]


def mapt(m, x, y):
    return float(x * m[0]) + float(y * m[2]) + m[4], float(x * m[1]) + float(y * m[3]) + m[5]


def mtext(m) -> str:
    return "[" + " ".join(fmt(v) for v in m) + "]"


IDENT = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]


def box_text(b) -> str:
    return " ".join(fmt(v) for v in b)


# ---------------------------------------------------------------- state


class GState:
    def __init__(self) -> None:
        self.ctm = list(IDENT)
        self.fill = None          # Color
        self.stroke = None
        self.fill_cs = None
        self.stroke_cs = None
        self.lw = 1.0
        self.cap = 0
        self.join = 0
        self.miter = 10.0
        self.dash: list[float] = []
        self.phase = 0.0
        self.flat = 1.0
        self.ri = "RelativeColorimetric"
        self.fa = 1.0
        self.sa = 1.0
        self.bm = "Normal"
        self.sm = 0
        self.ais = 0
        self.op = [0, 0, 0]
        self.tk = True
        # text state
        self.tc = 0.0
        self.tw = 0.0
        self.th = 1.0
        self.tl = 0.0
        self.font = None
        self.fontname = ""
        self.size = 0.0
        self.mode = 0
        self.rise = 0.0
        self.sm_desc = None

    def copy(self) -> "GState":
        g = copy.copy(self)
        g.op = list(self.op)        # q and Q restore the overprint flags too (8.4.2)
        g.dash = list(self.dash)
        return g


class Color:
    """A colour as the format prints it: `text` is the whole form (`rgb(1 0 0)`, `pattern(#1 /P1)`), `comps` the
    components in the final space."""

    def __init__(self, text: str, kind: str = "dev", comps=None, pattern=None, base=None) -> None:
        self.text, self.kind, self.comps, self.pattern, self.base = text, kind, comps or [], pattern, base


def gs_line(g: GState, pat_id) -> str:
    def c(col):
        if col.kind == "pattern":
            return col.text(pat_id) if callable(col.text) else col.text
        return col.text
    s = (f"gs ctm={mtext(g.ctm)} fill={c(g.fill)} stroke={c(g.stroke)} lw={fmt(g.lw)} cap={g.cap} join={g.join} "
         f"miter={fmt(g.miter)} dash=[{' '.join(fmt(d) for d in g.dash)}] phase={fmt(g.phase)} flat={fmt(g.flat)} "
         f"ri={g.ri} fa={fmt(g.fa)} sa={fmt(g.sa)} bm={g.bm} sm={g.sm} ais={g.ais} op={g.op[0]}{g.op[1]}{g.op[2]}")
    if not g.tk:
        s += " tk=0"
    return s


# ---------------------------------------------------------------- the interpreter

from record_interpret_cs import CS  # noqa: E402

DEFAULT_GS_KEYS = None


OP_LIMIT = 1 << 24      # the most content operators one page runs (docs/suite-interpret.md, Limits)


class OpLimit(Exception):
    pass


class Stop(Exception):
    pass


def num(v, default=0.0):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


class Rec:
    def __init__(self, pdf: Pdf, args: dict) -> None:
        self.pdf = pdf
        self.args = args
        self.opts = args.get("options", {})
        self.lines: list[str] = []
        self.depth = 0
        self.last_gs: str | None = None
        self.pat_ids: dict = {}
        self.pat_n = 0
        self.mask_n = 0
        self.hidden = 0
        self.fonts: dict = {}
        self.form_stack: list = []
        self.mc_stack: list = []   # True for sequences that hide their content

    # ---- output ----
    def emit(self, text: str) -> None:
        if self.hidden:
            return
        self.lines.append("  " * self.depth + text)

    def open(self, text: str) -> None:
        self.emit(text)
        self.depth += 1

    def close(self, text: str) -> None:
        self.depth -= 1
        self.emit(text)

    def gs_text(self, g: GState) -> str:
        def c(col):
            return col.text if isinstance(col.text, str) else col.text(self.pat_ids[col.pattern["key"]])
        s = (f"gs ctm={mtext(g.ctm)} fill={c(g.fill)} stroke={c(g.stroke)} lw={fmt(g.lw)} cap={g.cap} join={g.join} "
             f"miter={fmt(g.miter)} dash=[{' '.join(fmt(d) for d in g.dash)}] phase={fmt(g.phase)} flat={fmt(g.flat)} "
             f"ri={g.ri} fa={fmt(g.fa)} sa={fmt(g.sa)} bm={g.bm} sm={g.sm} ais={g.ais} op={g.op[0]}{g.op[1]}{g.op[2]}")
        return s + (" tk=0" if not g.tk else "")

    def put_gs(self, g: GState) -> None:
        if self.hidden:
            return
        for col in (g.fill, g.stroke):
            if col is not None and col.kind == "pattern" and col.pattern["key"] not in self.pat_ids:
                self.define_pattern(col, g)
        if g.sm_desc is not None and g.sm_desc.get("id") is None:
            self.define_softmask(g)
        line = self.gs_text(g)
        if line != self.last_gs:
            self.emit(line)
            self.last_gs = line

    def reset_gs(self) -> None:
        self.last_gs = None

    # ---- page ----
    def run(self) -> str:
        pdf = self.pdf
        pg = pdf.page(int(self.args.get("page", 0)))
        o = self.opts
        media = [num(pdf.res(v)) for v in pdf.res(pg.get("MediaBox", [0, 0, 612, 792]))]
        media = norm_rect(media)
        boxname = o.get("box", "CropBox")
        box = media

        def getbox(name):
            if name == "MediaBox":
                return media
            v = pdf.res(pg.get(name))
            if name != "CropBox" and v is None:
                return getbox("CropBox")
            if v is None:
                return media
            r = norm_rect([num(pdf.res(x)) for x in v])
            return inter(r, media)
        box = getbox(boxname)
        rot = int(num(pdf.res(pg.get("Rotate", 0)))) % 360
        if not o.get("apply_rotation", True):
            rot = 0
        unit = num(pdf.res(pg.get("UserUnit", 1)), 1.0) if o.get("apply_user_unit", True) else 1.0
        dpi = o.get("dpi", 0.0)
        scale = unit * (dpi / 72.0 if dpi > 0 else o.get("scale", 1.0))
        x0, y0, x1, y1 = box
        s = scale
        w, h = (x1 - x0) * s, (y1 - y0) * s
        if rot == 0:
            base = [s, 0.0, 0.0, -s, -x0 * s, y1 * s]
        elif rot == 90:
            base = [0.0, s, s, 0.0, -y0 * s, -x0 * s]
        elif rot == 180:
            base = [-s, 0.0, 0.0, s, x1 * s, -y0 * s]
        else:
            base = [0.0, -s, -s, 0.0, y1 * s, x1 * s]
        if rot in (90, 270):
            w, h = h, w
        self.base = base
        self.lines.append("onepdf-display-list 6")
        self.lines.append(f"page box={box_text(box)} name={boxname} rotate={rot} unit={fmt(unit)} scale={fmt(scale)} size={fmt(w)} {fmt(h)} base={mtext(base)}")
        self.depth = 1
        g = GState()
        g.ctm = list(base)
        g.fill = Color("gray(0)", comps=[0.0])
        g.stroke = Color("gray(0)", comps=[0.0])
        g.fill_cs = CS(pdf, Name("DeviceGray"), None)
        g.stroke_cs = g.fill_cs
        res = pdf.res(pg.get("Resources")) or {}
        self.res_stack = [res]
        self.page = pg
        conts = pdf.res(pg.get("Contents"))
        parts = []
        for c in (conts if isinstance(conts, list) else [conts]):
            c = pdf.res(c)
            if isinstance(c, Stream):
                parts.append(decode_stream(pdf, c)[0])
        self.ops = 0
        try:
            self.exec(b"\n".join(parts), res, g, Ctx())
        except OpLimit:
            self.depth = 1
        self.annotations(pg, g0=None)
        self.lines.append("end-page")
        return "\n".join(self.lines) + "\n"

    # ---- annotations are in record_interpret_annot.py (mixed in below)
    def annotations(self, pg, g0) -> None:
        import record_interpret_annot as an
        an.run(self, pg)


def norm_rect(r):
    r = (list(r) + [0, 0, 0, 0])[:4]
    return [min(r[0], r[2]), min(r[1], r[3]), max(r[0], r[2]), max(r[1], r[3])]


def inter(a, b):
    r = [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]
    return r if r[2] > r[0] and r[3] > r[1] else b


class Ctx:
    def __init__(self, uncolored=False, d1=False, depth=0, kind="page") -> None:
        self.uncolored, self.d1, self.depth, self.kind = uncolored, d1, depth, kind


def run_page(data: bytes, args: dict) -> str:
    rec = Rec(Pdf(data), args)
    try:
        return rec.run()
    except Stop:
        return "\n".join(rec.lines) + "\n"


def record(data: bytes, args: dict) -> str:
    return run_page(data, args)

import record_interpret_exec  # noqa: E402,F401  (adds the interpreter's methods to Rec)
