"""A small PDF reader and content-stream recorder for the `layout` judge.

It reads the PDF a library wrote (any layout of objects: classic tables, cross-reference streams, object streams are
all found by scanning for `n g obj`, because the layout judge reads files a library has just produced and needs no
repair logic) and interprets each page's content into what the judge measures: filled and stroked paths with their
device-space boxes and colours, text runs with the position of every glyph, images, and link annotations.

It is the kit's own recorder: operator semantics come from ISO 32000-2 (8.2 graphics state, 8.5 path painting, 9.4 text
objects, 9.3 text state, 9.7 composite fonts, 9.10.3 ToUnicode CMaps). It is cross-checked against pdftotext and pdfium
by `tests/test_layout_pdf.py`, never against the library under test.

Coordinates in the result are points with the origin at the top left of the page and y growing downwards.
"""

from __future__ import annotations

import re
import zlib
from dataclasses import dataclass, field

MAX_OBJECTS = 200000
MAX_CONTENT_OPS = 2_000_000


class Name(str):
    pass


@dataclass(frozen=True)
class Ref:
    num: int
    gen: int = 0


@dataclass
class Stream:
    dic: dict
    raw: bytes


class Op(str):
    """A content-stream operator or other bare keyword."""


WS = b" \t\r\n\f\0"
DELIM = b"()<>[]{}/%"
_NUM = re.compile(rb"[+-]?(?:\d+\.?\d*|\.\d+)")
_REFRE = re.compile(rb"(\d+)\s+(\d+)\s+R(?![A-Za-z0-9])")


def parse(data: bytes, pos: int = 0, depth: int = 0):
    """One object at `pos` -> (value, new position). Keywords come back as `Op`; `None` and booleans as themselves."""
    n = len(data)
    while pos < n:
        c = data[pos:pos + 1]
        if c in (b" ", b"\t", b"\r", b"\n", b"\f", b"\0"):
            pos += 1
        elif c == b"%":
            while pos < n and data[pos] not in (10, 13):
                pos += 1
        else:
            break
    if pos >= n:
        return None, n
    if depth > 64:
        raise ValueError("nesting")
    c = data[pos:pos + 1]
    if c == b"/":
        m = re.compile(rb"[^\x00\t\n\f\r ()<>\[\]{}/%]*").match(data, pos + 1)
        raw = m.group(0)
        raw = re.sub(rb"#([0-9A-Fa-f]{2})", lambda x: bytes([int(x.group(1), 16)]), raw)
        return Name(raw.decode("latin-1")), m.end()
    if c == b"(":
        out = bytearray()
        level = 1
        pos += 1
        while pos < n and level:
            ch = data[pos]
            if ch == 0x5C:
                pos += 1
                e = data[pos:pos + 1]
                if e in (b"n", b"r", b"t", b"b", b"f"):
                    out.append({b"n": 10, b"r": 13, b"t": 9, b"b": 8, b"f": 12}[e])
                elif e in (b"(", b")", b"\\"):
                    out += e
                elif e in (b"\r", b"\n"):
                    if e == b"\r" and data[pos + 1:pos + 2] == b"\n":
                        pos += 1
                elif e and e in b"01234567":
                    j = pos
                    while j < pos + 3 and j < n and data[j] in b"01234567":
                        j += 1
                    out.append(int(data[pos:j], 8) & 255)
                    pos = j - 1
                else:
                    out += e
            elif ch == 0x28:
                level += 1
                out.append(ch)
            elif ch == 0x29:
                level -= 1
                if level:
                    out.append(ch)
            else:
                out.append(ch)
            pos += 1
        return bytes(out), pos
    if c == b"<":
        if data[pos + 1:pos + 2] == b"<":
            d = {}
            pos += 2
            while pos < n:
                k, pos = parse(data, pos, depth + 1)
                if isinstance(k, Op):
                    break
                v, pos = parse(data, pos, depth + 1)
                if isinstance(v, Op) and v == ">>":
                    break
                if isinstance(k, Name):
                    d[str(k)] = v
            return d, pos
        end = data.find(b">", pos)
        end = n if end < 0 else end
        hx = re.sub(rb"[^0-9A-Fa-f]", b"", data[pos + 1:end])
        if len(hx) % 2:
            hx += b"0"
        return bytes.fromhex(hx.decode()), end + 1
    if c == b"[":
        arr = []
        pos += 1
        while True:
            v, pos = parse(data, pos, depth + 1)
            if isinstance(v, Op) and v == "]" or pos >= n and v is None:
                break
            arr.append(v)
        return arr, pos
    if c == b"]":
        return Op("]"), pos + 1
    if c == b">" and data[pos + 1:pos + 2] == b">":
        return Op(">>"), pos + 2
    m = _NUM.match(data, pos)
    if m and (m.end() >= n or data[m.end()] in WS + DELIM):
        r = _REFRE.match(data, pos)
        if r and b"." not in m.group(0):
            return Ref(int(r.group(1)), int(r.group(2))), r.end()
        t = m.group(0)
        return (float(t) if b"." in t else int(t)), m.end()
    m = re.compile(rb"[^\x00\t\n\f\r ()<>\[\]{}/%]+").match(data, pos)
    if not m:
        return Op(chr(data[pos])), pos + 1
    w = m.group(0)
    if w == b"true":
        return True, m.end()
    if w == b"false":
        return False, m.end()
    if w == b"null":
        return None, m.end()
    return Op(w.decode("latin-1")), m.end()


def _predictor(data: bytes, parms: dict) -> bytes:
    pred = int(parms.get("Predictor", 1))
    if pred < 10:
        return data
    cols = int(parms.get("Columns", 1))
    colors = int(parms.get("Colors", 1))
    bpc = int(parms.get("BitsPerComponent", 8))
    bpp = max(1, colors * bpc // 8)
    row = (colors * bpc * cols + 7) // 8
    out = bytearray()
    prev = bytearray(row)
    for i in range(0, len(data) - row, row + 1):
        f = data[i]
        cur = bytearray(data[i + 1:i + 1 + row])
        for j in range(row):
            a = cur[j - bpp] if j >= bpp else 0
            b = prev[j]
            c = prev[j - bpp] if j >= bpp else 0
            if f == 1:
                cur[j] = (cur[j] + a) & 255
            elif f == 2:
                cur[j] = (cur[j] + b) & 255
            elif f == 3:
                cur[j] = (cur[j] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                cur[j] = (cur[j] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out += cur
        prev = cur
    return bytes(out)


class PdfFile:
    def __init__(self, data: bytes):
        self.data = data
        self.objs: dict[int, object] = {}
        self.trailer: dict = {}
        self._scan()

    # -- reading -----------------------------------------------------------------------------------------------
    def _scan(self) -> None:
        data = self.data
        pos = 0
        pat = re.compile(rb"(?<![0-9])(\d+)\s+(\d+)\s+obj\b")
        count = 0
        while True:
            m = pat.search(data, pos)
            if not m:
                break
            count += 1
            if count > MAX_OBJECTS:
                break
            try:
                obj, p = parse(data, m.end())
            except (ValueError, RecursionError):
                pos = m.end()
                continue
            # A stream: the keyword follows the dictionary.
            sm = re.compile(rb"\s*stream(\r\n|\n|\r)").match(data, p)
            if isinstance(obj, dict) and sm:
                start = sm.end()
                ln = obj.get("Length")
                end = None
                if isinstance(ln, int) and data[start + ln:start + ln + 30].lstrip(b"\r\n ").startswith(b"endstream"):
                    end = start + ln
                else:
                    e = data.find(b"endstream", start)
                    end = e if e >= 0 else len(data)
                    while end > start and data[end - 1:end] in (b"\n", b"\r") and ln is None:
                        end -= 1
                        if data[end - 1:end] == b"\r" and data[end:end + 1] == b"\n":
                            end -= 1
                            break
                        break
                obj = Stream(obj, data[start:end])
                p = end
            self.objs[int(m.group(1))] = obj
            pos = max(p, m.end())
        # Trailer dictionary: the last `trailer` keyword, else a cross-reference stream's dictionary.
        for m in re.finditer(rb"trailer", data):
            try:
                t, _ = parse(data, m.end())
            except (ValueError, RecursionError):
                continue
            if isinstance(t, dict) and "Root" in t:
                self.trailer = t
        for o in list(self.objs.values()):
            if isinstance(o, Stream):
                t = o.dic.get("Type")
                if t == "XRef" and "Root" in o.dic:
                    self.trailer = o.dic
        for num, o in list(self.objs.items()):
            if isinstance(o, Stream) and o.dic.get("Type") == "ObjStm":
                self._objstm(o)
        if "Root" not in self.trailer:
            for num, o in self.objs.items():
                if isinstance(o, dict) and o.get("Type") == "Catalog":
                    self.trailer = {"Root": Ref(num)}

    def _objstm(self, st: Stream) -> None:
        body = self.decode(st)
        n, first = int(st.dic.get("N", 0)), int(st.dic.get("First", 0))
        head, p = [], 0
        for _ in range(2 * n):
            v, p = parse(body, p)
            head.append(v)
        for i in range(n):
            try:
                num, off = int(head[2 * i]), int(head[2 * i + 1])
                obj, _ = parse(body, first + off)
            except (ValueError, TypeError, IndexError, RecursionError):
                continue
            self.objs.setdefault(num, obj)

    def get(self, o):
        for _ in range(32):
            if isinstance(o, Ref):
                o = self.objs.get(o.num)
            else:
                return o
        return None

    def decode(self, st: Stream) -> bytes:
        data = st.raw
        filters = self.get(st.dic.get("Filter"))
        parms = self.get(st.dic.get("DecodeParms"))
        if filters is None:
            return data
        fl = [self.get(f) for f in (filters if isinstance(filters, list) else [filters])]
        pl = [self.get(x) for x in (parms if isinstance(parms, list) else [parms] * len(fl))]
        for f, pm in zip(fl, pl + [None] * len(fl)):
            if f in ("FlateDecode", "Fl"):
                try:
                    data = zlib.decompress(data)
                except zlib.error:
                    d = zlib.decompressobj()
                    data = d.decompress(data)
                if isinstance(pm, dict):
                    data = _predictor(data, {k: self.get(v) for k, v in pm.items()})
            elif f in ("ASCIIHexDecode", "AHx"):
                data = bytes.fromhex(re.sub(rb"[^0-9A-Fa-f]", b"", data.split(b">")[0]).decode())
            else:
                return b""  # image filters are not decoded here
        return data

    # -- document ----------------------------------------------------------------------------------------------
    def catalog(self) -> dict:
        return self.get(self.trailer.get("Root")) or {}

    def pages(self) -> list[dict]:
        """Page dictionaries in order, with inherited attributes copied in; the tree is walked iteratively."""
        root = self.get(self.catalog().get("Pages"))
        out: list[dict] = []
        stack = [(root, {})]
        seen = set()
        while stack:
            node, inh = stack.pop()
            num = node.num if isinstance(node, Ref) else None
            node = self.get(node)
            if not isinstance(node, dict) or id(node) in seen:
                continue
            seen.add(id(node))
            inherited = dict(inh)
            for k in ("MediaBox", "CropBox", "Resources", "Rotate"):
                if k in node:
                    inherited[k] = node[k]
            if node.get("Type") == "Pages" or "Kids" in node:
                kids = self.get(node.get("Kids")) or []
                for k in reversed(kids):
                    stack.append((k, inherited))
            else:
                pg = dict(inherited)
                pg.update(node)
                pg["_num"] = num
                out.append(pg)
        return out


# -- fonts --------------------------------------------------------------------------------------------------------


@dataclass
class Font:
    two_byte: bool
    widths: dict = field(default_factory=dict)
    default_width: float = 1000.0
    to_unicode: dict = field(default_factory=dict)
    base: str = ""
    has_widths: bool = True
    winansi: bool = False
    first_char: int = 0
    embedded: bool = False

    def width(self, code: int) -> float:
        return self.widths.get(code, self.default_width)

    def unicode(self, code: int) -> str:
        u = self.to_unicode.get(code)
        if u is not None:
            return u
        if self.winansi and code < 256:
            return bytes([code]).decode("cp1252", "replace")
        return "\ufffd"


def _hex_text(b: bytes) -> str:
    return b.decode("utf-16-be", "replace")


def parse_tounicode(data: bytes) -> dict:
    out: dict[int, str] = {}
    for blk in re.finditer(rb"beginbfchar(.*?)endbfchar", data, re.S):
        for a, b in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]*)>", blk.group(1)):
            out[int(a, 16)] = _hex_text(bytes.fromhex(b.decode().ljust(len(b) + len(b) % 2, "0")))
    for blk in re.finditer(rb"beginbfrange(.*?)endbfrange", data, re.S):
        body = blk.group(1)
        for m in re.finditer(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(<[0-9A-Fa-f]*>|\[[^\]]*\])", body):
            lo, hi = int(m.group(1), 16), int(m.group(2), 16)
            dst = m.group(3)
            if dst.startswith(b"["):
                for i, x in enumerate(re.findall(rb"<([0-9A-Fa-f]*)>", dst)):
                    if lo + i <= hi:
                        out[lo + i] = _hex_text(bytes.fromhex(x.decode()))
            else:
                base = bytes.fromhex(dst[1:-1].decode())
                for c in range(lo, min(hi, lo + 65535) + 1):
                    k = int.from_bytes(base[-2:], "big") + (c - lo)
                    out[c] = _hex_text(base[:-2] + (k & 0xFFFF).to_bytes(2, "big")) if len(base) >= 2 else ""
    return out


def load_font(pdf: PdfFile, fd) -> Font:
    fd = pdf.get(fd) or {}
    sub = fd.get("Subtype")
    tu = {}
    s = pdf.get(fd.get("ToUnicode"))
    if isinstance(s, Stream):
        tu = parse_tounicode(pdf.decode(s))
    if sub == "Type0":
        desc = pdf.get((pdf.get(fd.get("DescendantFonts")) or [None])[0]) or {}
        f = Font(True, default_width=float(pdf.get(desc.get("DW", 1000))), to_unicode=tu, base=str(fd.get("BaseFont", "")))
        fdesc = pdf.get(desc.get("FontDescriptor")) or {}
        f.embedded = any(k in fdesc for k in ("FontFile", "FontFile2", "FontFile3"))
        w = pdf.get(desc.get("W")) or []
        i = 0
        w = [pdf.get(x) for x in w]
        while i < len(w):
            c = w[i]
            nxt = w[i + 1] if i + 1 < len(w) else None
            if isinstance(nxt, list):
                for j, x in enumerate(nxt):
                    f.widths[int(c) + j] = float(pdf.get(x))
                i += 2
            else:
                for cc in range(int(c), int(nxt) + 1):
                    f.widths[cc] = float(pdf.get(w[i + 2]))
                i += 3
        return f
    f = Font(False, to_unicode=tu, base=str(fd.get("BaseFont", "")))
    f.first_char = int(pdf.get(fd.get("FirstChar", 0)) or 0)
    sdesc = pdf.get(fd.get("FontDescriptor")) or {}
    f.embedded = any(k in sdesc for k in ("FontFile", "FontFile2", "FontFile3"))
    widths = pdf.get(fd.get("Widths"))
    if isinstance(widths, list):
        for i, x in enumerate(widths):
            f.widths[f.first_char + i] = float(pdf.get(x))
        desc = pdf.get(fd.get("FontDescriptor")) or {}
        f.default_width = float(pdf.get(desc.get("MissingWidth", 0)) or 0)
    else:
        f.has_widths = False
        f.default_width = 500.0
    f.winansi = True
    return f


# -- content ------------------------------------------------------------------------------------------------------


def mul(a, b):
    """Matrix product `a x b` (row vectors, ISO 32000-2 8.3.4): points transform by a first, then b."""
    return (float(a[0] * b[0]) + float(a[1] * b[2]), float(a[0] * b[1]) + float(a[1] * b[3]),
            float(a[2] * b[0]) + float(a[3] * b[2]), float(a[2] * b[1]) + float(a[3] * b[3]),
            float(a[4] * b[0]) + float(a[5] * b[2]) + b[4], float(a[4] * b[1]) + float(a[5] * b[3]) + b[5])


def apply(m, x, y):
    return float(m[0] * x) + float(m[2] * y) + m[4], float(m[1] * x) + float(m[3] * y) + m[5]


IDENT = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def hexcolor(c) -> str:
    return "#" + "".join(f"{max(0, min(255, round(v * 255))):02x}" for v in c)


def cmyk_rgb(c, m, y, k):
    return ((1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k))


@dataclass
class GS:
    ctm: tuple = IDENT
    fill: object = "#000000"
    stroke: object = "#000000"
    fill_cs: str = "DeviceGray"
    stroke_cs: str = "DeviceGray"
    ca: float = 1.0
    CA: float = 1.0
    lw: float = 1.0
    cap: int = 0
    dash: tuple = ()
    font: Font | None = None
    fname: str = ""
    size: float = 0.0
    tc: float = 0.0
    tw: float = 0.0
    th: float = 1.0
    tl: float = 0.0
    rise: float = 0.0
    mode: int = 0
    clip: tuple | None = None  # device-space box of the intersection of rectangular clips

    def copy(self):
        return GS(**self.__dict__)


def _box(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def _isect(a, b):
    if a is None:
        return b
    return (max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3]))


def _fn_stops(pdf: PdfFile, fn, depth=0):
    """Colour stops [(t, [components])] of a type 2 or type 3 function with domain [0 1] (the shadings a layout writes)."""
    fn = pdf.get(fn)
    d = fn.dic if isinstance(fn, Stream) else fn
    if not isinstance(d, dict) or depth > 4:
        return []
    ft = d.get("FunctionType")
    dom = [float(pdf.get(x)) for x in pdf.get(d.get("Domain", [0, 1]))]
    if ft == 2:
        c0 = [float(pdf.get(x)) for x in pdf.get(d.get("C0", [0.0]))]
        c1 = [float(pdf.get(x)) for x in pdf.get(d.get("C1", [1.0]))]
        return [(dom[0], c0), (dom[1], c1)]
    if ft == 3:
        fns = pdf.get(d.get("Functions")) or []
        bounds = [float(pdf.get(x)) for x in pdf.get(d.get("Bounds")) or []]
        edges = [dom[0]] + bounds + [dom[1]]
        out = []
        for i, f in enumerate(fns):
            sub = _fn_stops(pdf, f, depth + 1)
            if len(sub) >= 2:
                out.append((edges[i], sub[0][1]))
                out.append((edges[i + 1], sub[-1][1]))
        # A stitching function repeats the colour where two pieces meet; a stop is listed once.
        return [s for i, s in enumerate(out) if i == 0 or s != out[i - 1]]
    return []


class Recorder:
    """Interprets content streams of one page into `items`."""

    def __init__(self, pdf: PdfFile, page: dict):
        self.pdf = pdf
        self.items: list[dict] = []
        mb = [float(pdf.get(x)) for x in pdf.get(page.get("CropBox") or page.get("MediaBox") or [0, 0, 612, 792])]
        self.x0, self.y0, self.x1, self.y1 = mb
        self.w, self.h = self.x1 - self.x0, self.y1 - self.y0
        self.fonts: dict[int, Font] = {}
        self._seen_spans: set = set()
        self.ops = 0
        self.page = page

    def dev(self, x, y):
        return x - self.x0, self.y1 - y

    # A judge may ask for the marked content of a form's `Do` to apply to what the form draws (ISO 32000-2 14.6: a form
    # painted inside an artifact is part of that artifact); the default leaves each form's content unmarked.
    inherit_marked_content = False
    # Paths with this many points or more keep no polygons (a judge that reads a barcode raises it).
    max_poly_points = 4000

    def run(self, data: bytes, res: dict, gs: GS, depth: int = 0, outer_mc=None) -> None:
        pdf = self.pdf
        stack: list[GS] = []
        path: list[list[tuple]] = []
        cur: list[tuple] = []
        pending_clip = False
        tm = tlm = IDENT
        mc: list[tuple] = list(outer_mc or []) if self.inherit_marked_content else []  # (tag, props)
        operands: list = []
        pos = 0
        n = len(data)
        res = pdf.get(res) or {}

        def paint(kind: str, close=False):
            nonlocal path, cur, pending_clip
            if cur:
                path.append(cur)
            cur_path = path
            path, cur = [], []
            if kind != "n" and cur_path:
                pts = [p for sp in cur_path for p in sp]
                dpts = [self.dev(*p) for p in pts]
                box = _box(dpts)
                single = len(cur_path) == 1
                axis = False
                if single:
                    sp = [self.dev(*p) for p in cur_path[0]]
                    if len(sp) == 5 and sp[0] == sp[4] or len(sp) == 4:
                        q = sp[:4]
                        axis = ((abs(q[0][0] - q[1][0]) < 1e-6 and abs(q[1][1] - q[2][1]) < 1e-6 and abs(q[2][0] - q[3][0]) < 1e-6 and abs(q[3][1] - q[0][1]) < 1e-6) or
                                (abs(q[0][1] - q[1][1]) < 1e-6 and abs(q[1][0] - q[2][0]) < 1e-6 and abs(q[2][1] - q[3][1]) < 1e-6 and abs(q[3][0] - q[0][0]) < 1e-6))
                op = {"fill": "fill", "stroke": "stroke", "both": "fillstroke"}[kind]
                it = {"op": op, "bbox": box, "rect": axis, "npoints": len(pts), "subpaths": len(cur_path), "clip": gs.clip,
                      "tag": mc[-1][0] if mc else None, "artifact": any(t == "Artifact" for t, _ in mc)}
                if kind in ("fill", "both"):
                    it["color"] = gs.fill
                    it["alpha"] = gs.ca
                if kind in ("stroke", "both"):
                    it["stroke_color"] = gs.stroke
                    it["stroke_alpha"] = gs.CA
                    it["lw"] = gs.lw
                    it["dash"] = list(gs.dash)
                    it["cap"] = gs.cap
                if len(dpts) == 2 and kind == "stroke":
                    it["line"] = [dpts[0], dpts[1]]
                it["polys"] = [[self.dev(*p) for p in sp] for sp in cur_path] if len(pts) < self.max_poly_points else []
                self.items.append(it)
            if pending_clip:
                if cur_path:
                    gs.clip = _isect(gs.clip, _box([self.dev(*p) for sp in cur_path for p in sp]))
                pending_clip = False

        while pos < n:
            tok, pos = parse(data, pos)
            if tok is None and pos >= n:
                break
            if not isinstance(tok, Op):
                operands.append(tok)
                continue
            op = str(tok)
            self.ops += 1
            if self.ops > MAX_CONTENT_OPS:
                return
            a = operands
            operands = []
            try:
                if op == "q":
                    stack.append(gs.copy())
                elif op == "Q":
                    if stack:
                        gs = stack.pop()
                elif op == "cm":
                    gs.ctm = mul(tuple(float(x) for x in a[:6]), gs.ctm)
                elif op == "w":
                    gs.lw = float(a[0])
                elif op == "J":
                    gs.cap = int(a[0])
                elif op == "d":
                    gs.dash = tuple(float(x) for x in a[0])
                elif op == "gs":
                    eg = pdf.get((pdf.get(res.get("ExtGState")) or {}).get(a[0])) or {}
                    if "ca" in eg:
                        gs.ca = float(pdf.get(eg["ca"]))
                    if "CA" in eg:
                        gs.CA = float(pdf.get(eg["CA"]))
                elif op == "m":
                    if cur:
                        path.append(cur)
                    cur = [apply(gs.ctm, float(a[0]), float(a[1]))]
                elif op == "l":
                    cur.append(apply(gs.ctm, float(a[0]), float(a[1])))
                elif op in ("c", "v", "y") and cur:
                    # Curves are flattened (16 steps); control points map affinely, so this is done after the CTM.
                    p0 = cur[-1]
                    q = [apply(gs.ctm, float(a[i]), float(a[i + 1])) for i in range(0, len(a) - 1, 2)]
                    if op == "c":
                        p1, p2, p3 = q
                    elif op == "v":
                        p1, p2, p3 = p0, q[0], q[1]
                    else:
                        p1, p2, p3 = q[0], q[1], q[1]
                    for k in range(1, 17):
                        t = k / 16
                        u = 1 - t
                        cur.append((float(u * u * u) * p0[0] + float(3 * u * u * t) * p1[0] + float(3 * u * t * t) * p2[0] + float(t * t * t) * p3[0],
                                    float(u * u * u) * p0[1] + float(3 * u * u * t) * p1[1] + float(3 * u * t * t) * p2[1] + float(t * t * t) * p3[1]))
                elif op == "h":
                    if cur:
                        cur.append(cur[0])
                elif op == "re":
                    x, y, w, h = (float(v) for v in a[:4])
                    if cur:
                        path.append(cur)
                    cur = [apply(gs.ctm, x, y), apply(gs.ctm, x + w, y), apply(gs.ctm, x + w, y + h), apply(gs.ctm, x, y + h), apply(gs.ctm, x, y)]
                elif op in ("f", "F", "f*"):
                    paint("fill")
                elif op in ("S", "s"):
                    paint("stroke")
                elif op in ("B", "B*", "b", "b*"):
                    paint("both")
                elif op == "n":
                    paint("n")
                elif op in ("W", "W*"):
                    pending_clip = True
                elif op in ("g", "G"):
                    c = hexcolor((float(a[0]),) * 3)
                    if op == "g":
                        gs.fill, gs.fill_cs = c, "DeviceGray"
                    else:
                        gs.stroke, gs.stroke_cs = c, "DeviceGray"
                elif op in ("rg", "RG"):
                    c = hexcolor([float(x) for x in a[:3]])
                    if op == "rg":
                        gs.fill, gs.fill_cs = c, "DeviceRGB"
                    else:
                        gs.stroke, gs.stroke_cs = c, "DeviceRGB"
                elif op in ("k", "K"):
                    c = hexcolor(cmyk_rgb(*[float(x) for x in a[:4]]))
                    if op == "k":
                        gs.fill, gs.fill_cs = c, "DeviceCMYK"
                    else:
                        gs.stroke, gs.stroke_cs = c, "DeviceCMYK"
                elif op in ("cs", "CS"):
                    nm = str(a[0])
                    if nm not in ("DeviceGray", "DeviceRGB", "DeviceCMYK", "Pattern"):
                        csd = pdf.get((pdf.get(res.get("ColorSpace")) or {}).get(nm))
                        nm = "Pattern" if csd == "Pattern" or (isinstance(csd, list) and csd and csd[0] == "Pattern") else (
                            "DeviceRGB" if isinstance(csd, list) and csd and csd[0] in ("ICCBased", "CalRGB", "Lab") else "DeviceGray")
                    if op == "cs":
                        gs.fill_cs, gs.fill = nm, "#000000"
                    else:
                        gs.stroke_cs, gs.stroke = nm, "#000000"
                elif op in ("sc", "scn", "SC", "SCN"):
                    cs = gs.fill_cs if op in ("sc", "scn") else gs.stroke_cs
                    if a and isinstance(a[-1], Name):
                        pat = pdf.get((pdf.get(res.get("Pattern")) or {}).get(a[-1])) or {}
                        sh = pdf.get(pat.get("Shading")) or {}
                        sh = sh.dic if isinstance(sh, Stream) else sh
                        c = {"pattern": str(a[-1]), "pattern_type": pat.get("PatternType"), "shading_type": sh.get("ShadingType")}
                    else:
                        v = [float(x) for x in a]
                        c = hexcolor((v[0],) * 3) if len(v) == 1 else hexcolor(v[:3]) if len(v) == 3 else hexcolor(cmyk_rgb(*v[:4])) if len(v) == 4 else "#000000"
                    if op in ("sc", "scn"):
                        gs.fill = c
                    else:
                        gs.stroke = c
                elif op == "sh":
                    sh = pdf.get((pdf.get(res.get("Shading")) or {}).get(a[0])) or {}
                    sh = sh.dic if isinstance(sh, Stream) else sh
                    self.items.append({"op": "shading", "shading_type": sh.get("ShadingType"), "clip": gs.clip, "bbox": gs.clip or (0, 0, self.w, self.h),
                                       "alpha": gs.ca, **self.shading_geometry(sh, gs.ctm)})
                elif op == "BT":
                    tm = tlm = IDENT
                elif op == "Tf":
                    gs.fname = str(a[0])
                    fobj = (pdf.get(res.get("Font")) or {}).get(a[0])
                    key = fobj.num if isinstance(fobj, Ref) else id(fobj)
                    if key not in self.fonts:
                        self.fonts[key] = load_font(pdf, fobj)
                    gs.font = self.fonts[key]
                    gs.size = float(a[1])
                elif op == "Tc":
                    gs.tc = float(a[0])
                elif op == "Tw":
                    gs.tw = float(a[0])
                elif op == "Tz":
                    gs.th = float(a[0]) / 100
                elif op == "TL":
                    gs.tl = float(a[0])
                elif op == "Ts":
                    gs.rise = float(a[0])
                elif op == "Tr":
                    gs.mode = int(a[0])
                elif op in ("Td", "TD"):
                    if op == "TD":
                        gs.tl = -float(a[1])
                    tlm = mul((1, 0, 0, 1, float(a[0]), float(a[1])), tlm)
                    tm = tlm
                elif op == "Tm":
                    tm = tlm = tuple(float(x) for x in a[:6])
                elif op == "T*":
                    tlm = mul((1, 0, 0, 1, 0, -gs.tl), tlm)
                    tm = tlm
                elif op in ("Tj", "TJ", "'", '"'):
                    if op in ("'", '"'):
                        if op == '"':
                            gs.tw, gs.tc = float(a[0]), float(a[1])
                        tlm = mul((1, 0, 0, 1, 0, -gs.tl), tlm)
                        tm = tlm
                        arr = [a[-1]]
                    elif op == "Tj":
                        arr = [a[0]]
                    else:
                        arr = a[0]
                    tm = self.show(arr, gs, tm, mc)
                elif op == "BMC":
                    mc.append((str(a[0]), {}))
                elif op == "BDC":
                    props = a[1] if len(a) > 1 else {}
                    if isinstance(props, Name):
                        props = pdf.get((pdf.get(res.get("Properties")) or {}).get(props)) or {}
                    mc.append((str(a[0]), {k: pdf.get(v) for k, v in props.items()} if isinstance(props, dict) else {}))
                elif op == "EMC":
                    if mc:
                        mc.pop()
                elif op == "Do":
                    xo = pdf.get((pdf.get(res.get("XObject")) or {}).get(a[0]))
                    if isinstance(xo, Stream):
                        st = xo.dic.get("Subtype")
                        if st == "Image":
                            x0, y0 = apply(gs.ctm, 0, 0)
                            pts = [self.dev(*apply(gs.ctm, px, py)) for px, py in ((0, 0), (1, 0), (1, 1), (0, 1))]
                            self.items.append({"op": "image", "bbox": _box(pts), "clip": gs.clip, "alpha": gs.ca,
                                               "tag": mc[-1][0] if mc else None, "artifact": any(t == "Artifact" for t, _ in mc),
                                               "width": pdf.get(xo.dic.get("Width")), "height": pdf.get(xo.dic.get("Height"))})
                        elif st == "Form" and depth < 12:
                            g2 = gs.copy()
                            fm = pdf.get(xo.dic.get("Matrix"))
                            if fm:
                                g2.ctm = mul(tuple(float(pdf.get(x)) for x in fm), g2.ctm)
                            bb = pdf.get(xo.dic.get("BBox"))
                            if bb:
                                b = [float(pdf.get(x)) for x in bb]
                                pts = [self.dev(*apply(g2.ctm, px, py)) for px, py in ((b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3]))]
                                g2.clip = _isect(g2.clip, _box(pts))
                            self.run(pdf.decode(xo), pdf.get(xo.dic.get("Resources")) or res, g2, depth + 1, mc)
            except (IndexError, TypeError, ValueError, KeyError):
                continue

    def shading_geometry(self, sh: dict, ctm) -> dict:
        """Coordinates of an axial or radial shading mapped to the page (top-left origin), its colour stops and extend."""
        pdf = self.pdf
        out: dict = {}
        co = [float(pdf.get(x)) for x in pdf.get(sh.get("Coords")) or []]
        if sh.get("ShadingType") == 2 and len(co) == 4:
            out["coords"] = [*self.dev(*apply(ctm, co[0], co[1])), *self.dev(*apply(ctm, co[2], co[3]))]
        elif sh.get("ShadingType") == 3 and len(co) == 6:
            k = (abs(ctm[0] * ctm[3] - ctm[1] * ctm[2])) ** 0.5
            out["coords"] = [*self.dev(*apply(ctm, co[0], co[1])), co[2] * k, *self.dev(*apply(ctm, co[3], co[4])), co[5] * k]
        ext = pdf.get(sh.get("Extend"))
        if ext:
            out["extend"] = [bool(pdf.get(x)) for x in ext]
        out["stops"] = _fn_stops(pdf, sh.get("Function"))
        cs = pdf.get(sh.get("ColorSpace"))
        out["colorspace"] = str(cs[0] if isinstance(cs, list) else cs)
        return out

    def show(self, arr, gs: GS, tm, mc):
        font = gs.font
        glyphs = []
        for el in arr:
            if isinstance(el, (int, float)):
                adj = -float(el) / 1000 * gs.size * gs.th
                tm = mul((1, 0, 0, 1, adj, 0), tm)
                continue
            if not isinstance(el, bytes) or font is None:
                continue
            step = 2 if font.two_byte else 1
            for i in range(0, len(el) - step + 1, step):
                code = int.from_bytes(el[i:i + step], "big")
                w = font.width(code)
                m = mul(mul((gs.size * gs.th, 0, 0, gs.size, 0, gs.rise), tm), gs.ctm)
                ox, oy = apply((1, 0, 0, 1, 0, 0), m[4], m[5])
                dx, dy = self.dev(ox, oy)
                adv_ts = w / 1000 * gs.size + gs.tc + (gs.tw if (step == 1 and code == 32) else 0)
                glyphs.append({"u": font.unicode(code), "code": code, "x": dx, "y": dy, "adv": float(w / 1000 * gs.size * gs.th * (m[0] / (gs.size * gs.th) if gs.size else 1))})
                tm = mul((1, 0, 0, 1, adv_ts * gs.th, 0), tm)
        if glyphs:
            m = mul((gs.size, 0, 0, gs.size, 0, 0), mul(tm, gs.ctm))
            scale_y = (gs.ctm[2] ** 2 + gs.ctm[3] ** 2) ** 0.5 * (tm[2] ** 2 + tm[3] ** 2) ** 0.5
            sx = (gs.ctm[0] ** 2 + gs.ctm[1] ** 2) ** 0.5 * (tm[0] ** 2 + tm[1] ** 2) ** 0.5
            ex, ey = self.dev(*apply(mul(tm, gs.ctm), 0, 0))
            # Text under /ActualText stands for the whole marked-content span: the first run of the span carries it.
            span = next((p for t, p in reversed(mc) if p.get("ActualText") is not None), None)
            text = "".join(g["u"] for g in glyphs)
            if span is not None:
                if id(span) in self._seen_spans:
                    text = ""
                else:
                    self._seen_spans.add(id(span))
                    text = _text_of(span["ActualText"])
            self.items.append({
                "op": "text", "text": text, "glyphs": glyphs, "x0": glyphs[0]["x"], "x1": ex,
                "baseline": glyphs[0]["y"], "size": gs.size * scale_y, "color": gs.fill, "stroke_color": gs.stroke, "alpha": gs.ca,
                "mode": gs.mode, "font": font.base if font else "", "clip": gs.clip, "xscale": sx,
                "has_widths": font.has_widths if font else False, "embedded": font.embedded if font else False,
                "tag": mc[-1][0] if mc else None, "artifact": any(t == "Artifact" for t, _ in mc),
                "actual_text": next((p.get("ActualText") for t, p in reversed(mc) if p.get("ActualText") is not None), None),
                "mcid": next((p.get("MCID") for t, p in reversed(mc) if "MCID" in p), None),
            })
        return tm


def _text_of(v) -> str:
    if isinstance(v, bytes):
        if v.startswith(b"\xfe\xff"):
            return v[2:].decode("utf-16-be", "replace")
        return v.decode("latin-1")
    return str(v) if v is not None else ""


class Page:
    def __init__(self, index: int, w: float, h: float, items: list, links: list):
        self.index, self.w, self.h, self.items, self.links = index, w, h, items, links

    def texts(self) -> list[dict]:
        return [i for i in self.items if i["op"] == "text" and i["mode"] != 3]

    def fills(self) -> list[dict]:
        return [i for i in self.items if i["op"] in ("fill", "fillstroke")]

    def strokes(self) -> list[dict]:
        return [i for i in self.items if i["op"] in ("stroke", "fillstroke")]


@dataclass
class Document:
    pages: list[Page]
    pdf: PdfFile
    info: dict


def read(data: bytes) -> Document:
    pdf = PdfFile(data)
    pgs = pdf.pages()
    obj_index = {pg.get("_num"): i for i, pg in enumerate(pgs)}
    dests = _named_dests(pdf)
    out = []
    for i, pg in enumerate(pgs):
        rec = Recorder(pdf, pg)
        c = pdf.get(pg.get("Contents"))
        parts = c if isinstance(c, list) else [c]
        content = b"\n".join(pdf.decode(pdf.get(x)) for x in parts if isinstance(pdf.get(x), Stream))
        rec.run(content, pg.get("Resources") or {}, GS())
        links = []
        for ar in pdf.get(pg.get("Annots")) or []:
            an = pdf.get(ar) or {}
            if an.get("Subtype") != "Link":
                continue
            r = [float(pdf.get(x)) for x in pdf.get(an.get("Rect"))]
            act = pdf.get(an.get("A")) or {}
            dest = an.get("Dest") or act.get("D")
            link = {"rect": [r[0] - rec.x0, rec.y1 - r[3], r[2] - rec.x0, rec.y1 - r[1]],
                    "uri": _text_of(pdf.get(act.get("URI"))) if act.get("S") == "URI" else None,
                    "contents": _text_of(pdf.get(an.get("Contents"))) if "Contents" in an else None}
            dd = pdf.get(dest)
            if isinstance(dd, (bytes, Name)):
                dd = dests.get(_text_of(dd) if isinstance(dd, bytes) else str(dd))
            if isinstance(dd, dict):
                dd = pdf.get(dd.get("D"))
            if isinstance(dd, list) and dd:
                pr = dd[0]
                link["dest_page"] = obj_index.get(pr.num) if isinstance(pr, Ref) else None
                link["dest"] = [str(pdf.get(x)) if isinstance(pdf.get(x), Name) else pdf.get(x) for x in dd[1:]]
            links.append(link)
        out.append(Page(i, rec.w, rec.h, rec.items, links))
    info = pdf.get(pdf.trailer.get("Info")) or {}
    return Document(out, pdf, {k: _text_of(pdf.get(v)) for k, v in info.items()})


def _named_dests(pdf: PdfFile) -> dict:
    cat = pdf.catalog()
    out = {}
    d = pdf.get(cat.get("Dests"))
    if isinstance(d, dict):
        for k, v in d.items():
            out[k] = pdf.get(v)
    names = pdf.get((pdf.get(cat.get("Names")) or {}).get("Dests"))
    stack = [names] if names else []
    seen = 0
    while stack and seen < 10000:
        seen += 1
        node = pdf.get(stack.pop())
        if not isinstance(node, dict):
            continue
        arr = pdf.get(node.get("Names"))
        if isinstance(arr, list):
            for i in range(0, len(arr) - 1, 2):
                out[_text_of(pdf.get(arr[i]))] = pdf.get(arr[i + 1])
        for k in pdf.get(node.get("Kids")) or []:
            stack.append(k)
    return out


def lines(page: Page, tol: float = 0.5) -> list[dict]:
    """Text runs of a page gathered into lines: same baseline (within `tol`), left to right by first glyph."""
    rows: list[dict] = []
    for t in sorted(page.texts(), key=lambda t: (round(t["baseline"], 3), t["x0"])):
        for r in rows:
            if abs(r["baseline"] - t["baseline"]) <= tol:
                r["runs"].append(t)
                break
        else:
            rows.append({"baseline": t["baseline"], "runs": [t]})
    for r in rows:
        r["runs"].sort(key=lambda t: t["x0"])
        r["text"] = "".join(t["text"] for t in r["runs"])
        r["x0"] = min(t["x0"] for t in r["runs"])
        r["x1"] = max(t["x1"] for t in r["runs"])
        r["size"] = max(t["size"] for t in r["runs"])
    rows.sort(key=lambda r: (r["baseline"], r["x0"]))
    return rows
