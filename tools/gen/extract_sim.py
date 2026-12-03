"""Content streams written together with what they show: each text-showing operator also records the glyphs it
produces, from the text-state rules of ISO 32000-2 9.3 and 9.4 (a recorder in the sense of docs/suite-extract.md)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .extract_pdf import Name, Pdf, Raw, Ref, pt, num, utf16

ASCENT, DESCENT = 0.9, -0.2    # the glyph box of horizontal writing (docs: ascent 0.9, descent -0.2 em)


def mul(a, b):
    """The matrix that applies `a` first and then `b` (PDF order, row vectors)."""
    return [a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3],
            a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
            a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5]]


def apply(m, x, y):
    return (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])


def r3(x: float) -> float:
    """Three decimals, ties to even, no negative zero (the extraction JSON's number form)."""
    v = round(x, 3)
    return 0.0 if v == 0 else v


def page_transform(box, rotate):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if rotate == 0:
        return [1, 0, 0, 1, -x0, -y0], (w, h)
    if rotate == 90:
        return [0, -1, 1, 0, -y0, w + x0], (h, w)
    if rotate == 180:
        return [-1, 0, 0, -1, w + x0, h + y0], (w, h)
    if rotate == 270:
        return [0, 1, -1, 0, h + y0, -x0], (h, w)
    raise ValueError(rotate)


# ---- fonts -------------------------------------------------------------------------------------------------

class Font:
    """A font resource and its truth: width and Unicode of every code the cases use."""
    key: str
    vertical = False
    name_out: str | None = None      # what FontName must be (BaseFont without a subset tag), None when no name is promised

    def encode(self, text: str) -> bytes:
        raise NotImplementedError

    def decode(self, data: bytes):
        """The codes of a string as a list of (code bytes, text, width in 1/1000 em)."""
        raise NotImplementedError

    def emit(self, pdf: Pdf) -> int:
        raise NotImplementedError


class SimpleFont(Font):
    """A non-embedded simple font with explicit /Widths: advance and text of each code are stated by the case."""

    def __init__(self, key, base="Helvetica", encoding=None, table=None, widths=None, tounicode=None, tu_style="char",
                 flags=32, subtype="Type1", name_out="auto", extra=None, first=32, last=255, diffs=None, tu_ranges=None):
        self.key, self.base, self.encoding, self.flags = key, base, encoding, flags
        self.table = table or {}
        self.widths = widths or {}
        self.tounicode, self.tu_style, self.tu_ranges = tounicode, tu_style, tu_ranges
        self.subtype, self.extra, self.first, self.last, self.diffs = subtype, extra or {}, first, last, diffs
        self.name_out = (base.split("+", 1)[-1]) if name_out == "auto" else name_out

    def width(self, code):
        return self.widths.get(code, 250 if code == 32 else 500)

    def encode(self, text):
        inv = {v: k for k, v in self.table.items()}
        return bytes(inv[ch] for ch in text)

    def decode(self, data):
        return [(bytes([c]), self.table[c], self.width(c)) for c in data]

    def emit(self, pdf):
        from .extract_pdf import cmap_to_unicode
        d = {"Type": Name("Font"), "Subtype": Name(self.subtype), "BaseFont": Name(self.base),
             "FirstChar": self.first, "LastChar": self.last,
             "Widths": [self.width(c) for c in range(self.first, self.last + 1)]}
        enc = self.encoding
        if self.diffs is not None:
            e = {"Type": Name("Encoding"), "Differences": self.diffs}
            if enc:
                e["BaseEncoding"] = Name(enc)
            d["Encoding"] = e
        elif enc:
            d["Encoding"] = Name(enc)
        if self.flags is not None:
            d["FontDescriptor"] = Ref(pdf.add({"Type": Name("FontDescriptor"), "FontName": Name(self.base), "Flags": self.flags,
                                           "FontBBox": [-100, -250, 1000, 900], "ItalicAngle": 0, "Ascent": 900, "Descent": -200,
                                           "CapHeight": 700, "StemV": 80}))
        if self.tounicode is not None:
            d["ToUnicode"] = Ref(pdf.stream({}, cmap_to_unicode(self.tounicode, 1, self.tu_ranges, self.tu_style)))
        d.update(self.extra)
        return pdf.add(d)


class CidFont(Font):
    """A Type 0 font over a predefined or identity CMap, not embedded. `table` maps code bytes to text."""

    def __init__(self, key, cmap="Identity-H", registry="Adobe", ordering="Identity", table=None, tounicode=None,
                 tu_width=2, base="KitCid", dw=1000, name_out="auto", subtype="CIDFontType2", embed=None,
                 cid_to_gid=None, tu_style="char", vwidth=None):
        self.key, self.cmap, self.registry, self.ordering = key, cmap, registry, ordering
        self.table = table or {}
        self.tounicode, self.tu_width, self.base, self.dw, self.subtype = tounicode, tu_width, base, dw, subtype
        self.embed, self.cid_to_gid, self.tu_style = embed, cid_to_gid, tu_style
        self.vertical = cmap.endswith("-V")
        self.name_out = base.split("+", 1)[-1] if name_out == "auto" else name_out
        self.codes_by_text = {v: k for k, v in self.table.items()}

    def encode(self, text):
        return b"".join(self.codes_by_text[ch] for ch in text)

    def decode(self, data):
        out, i = [], 0
        keys = sorted(self.table, key=len, reverse=True)
        while i < len(data):
            for k in keys:
                if data.startswith(k, i):
                    out.append((k, self.table[k], self.dw))
                    i += len(k)
                    break
            else:
                raise ValueError(f"code at {i} of {data!r} is not in the table of {self.key}")
        return out

    def emit(self, pdf):
        from .extract_pdf import cmap_to_unicode
        desc = {"Type": Name("FontDescriptor"), "FontName": Name(self.base), "Flags": 4 if self.embed else 6,
                "FontBBox": [0, -200, 1000, 900], "ItalicAngle": 0, "Ascent": 900, "Descent": -200, "CapHeight": 700, "StemV": 80}
        if self.embed:
            desc["FontFile2"] = Ref(pdf.stream({"Length1": len(self.embed)}, self.embed, flate=True))
        cidfont = {"Type": Name("Font"), "Subtype": Name(self.subtype), "BaseFont": Name(self.base),
                   "CIDSystemInfo": {"Registry": self.registry, "Ordering": self.ordering, "Supplement": 0},
                   "FontDescriptor": Ref(pdf.add(desc)), "DW": self.dw}
        if self.subtype == "CIDFontType2":
            cidfont["CIDToGIDMap"] = Name("Identity") if self.cid_to_gid is None else self.cid_to_gid
        d = {"Type": Name("Font"), "Subtype": Name("Type0"), "BaseFont": Name(self.base),
             "Encoding": Name(self.cmap), "DescendantFonts": [Ref(pdf.add(cidfont))]}
        if self.tounicode is not None:
            d["ToUnicode"] = Ref(pdf.stream({}, cmap_to_unicode(self.tounicode, self.tu_width, None, self.tu_style)))
        return pdf.add(d)


class Type3Font(Font):
    """A Type 3 font whose glyph procedures draw a box; names in /Differences or /ToUnicode give the text."""

    def __init__(self, key, glyphs, table, widths=None, tounicode=None, use_names=True):
        # glyphs: code -> glyph name; table: code -> text truth
        self.key, self.glyphs, self.table, self.widths, self.tounicode, self.use_names = key, glyphs, table, widths or {}, tounicode, use_names
        self.name_out = None

    def width(self, code):
        return self.widths.get(code, 600)

    def encode(self, text):
        inv = {v: k for k, v in self.table.items()}
        return bytes(inv[ch] for ch in text)

    def decode(self, data):
        return [(bytes([c]), self.table[c], self.width(c)) for c in data]

    def emit(self, pdf):
        from .extract_pdf import cmap_to_unicode
        procs = {}
        for code, gname in self.glyphs.items():
            w = self.width(code)
            body = f"{w} 0 0 0 {w} 700 d1\n50 0 {w - 100} 700 re f\n".encode()
            procs[gname] = Ref(pdf.stream({}, body))
        diffs = []
        for code in sorted(self.glyphs):
            diffs += [code, Name(self.glyphs[code])]
        first, last = min(self.glyphs), max(self.glyphs)
        d = {"Type": Name("Font"), "Subtype": Name("Type3"), "FontBBox": [0, 0, 1000, 700], "FontMatrix": [0.001, 0, 0, 0.001, 0, 0],
             "CharProcs": procs, "Encoding": {"Type": Name("Encoding"), "Differences": diffs}, "FirstChar": first, "LastChar": last,
             "Widths": [self.width(c) if c in self.glyphs else 0 for c in range(first, last + 1)],
             "Resources": {}}
        if self.tounicode is not None:
            from .extract_pdf import cmap_to_unicode as cm
            d["ToUnicode"] = Ref(pdf.stream({}, cm(self.tounicode, 1)))
        return pdf.add(d)


def helvetica(key="F1", base="Helvetica") -> SimpleFont:
    """WinAnsi text with every glyph 500 units wide and the space 250 (the widths are the PDF's own: ISO 32000-2 9.2.4)."""
    table = {}
    for c in range(32, 256):
        try:
            ch = bytes([c]).decode("cp1252")
        except UnicodeDecodeError:
            continue
        if c != 0xA0:
            table[c] = ch
    return SimpleFont(key, base=base, encoding="WinAnsiEncoding", table=table)


# ---- content -----------------------------------------------------------------------------------------------

@dataclass
class G:
    """One glyph as the producer sees it, in the order shown."""
    text: str
    font: Font
    matrix: list
    advance: float
    color: int = -1
    mode: int = 0
    visible: bool = True
    mcid: int = -1
    vertical: bool = False
    span: int = 0
    actual: str | None = None
    clipped: bool = False
    offpage: bool = False
    dup: bool = False
    code: bytes = b""

    @property
    def size(self):
        return math.hypot(self.matrix[2], self.matrix[3])

    def box(self):
        if self.vertical:
            pts = [(-0.5, -self.advance), (0.5, -self.advance), (0.5, 0), (-0.5, 0)]
        else:
            pts = [(0, DESCENT), (self.advance, DESCENT), (self.advance, ASCENT), (0, ASCENT)]
        return [apply(self.matrix, x, y) for x, y in pts]

    def bounds(self):
        c = self.box()
        xs, ys = [p[0] for p in c], [p[1] for p in c]
        return [min(xs), min(ys), max(xs), max(ys)]


class Content:
    """A page's content stream and the glyphs it shows."""

    def __init__(self, box, rotate=0, user_unit=1.0):
        self.box, self.rotate = box, rotate
        self.P, self.size = page_transform(box, rotate)
        self.ops: list[bytes] = []
        self.glyphs: list[G] = []
        self.fonts: dict[str, Font] = {}
        self.ctm = [1, 0, 0, 1, 0, 0]
        self.stack: list = []
        self.fill = 0           # 0xRRGGBB, -1 for patterns and Lab
        self.font: Font | None = None
        self.fs = 0.0
        self.tc = self.tw = self.ts = 0.0
        self.th = 1.0
        self.tl = 0.0
        self.mode = 0
        self.alpha = 1.0        # fill opacity (ca)
        self.alpha_s = 1.0      # stroke opacity (CA)
        self.tm = [1, 0, 0, 1, 0, 0]
        self.tlm = [1, 0, 0, 1, 0, 0]
        self.clip = None        # (x0, y0, x1, y1) in upright space, axis-aligned
        self.mc: list = []      # open marked-content sequences: dicts
        self.next_span = 1
        self.in_text = False

    # -- plumbing
    def raw(self, text: str | bytes):
        self.ops.append(text.encode("latin-1") if isinstance(text, str) else text)

    def op(self, operands, name):
        self.ops.append((" ".join(num(x).decode() if isinstance(x, (int, float)) else str(x) for x in operands) + (" " if operands else "") + name).encode("latin-1"))

    def build(self) -> bytes:
        return b"\n".join(self.ops) + b"\n"

    def resources(self, pdf: Pdf) -> dict:
        fonts = {}
        for key, f in self.fonts.items():
            if f.key not in pdf.fonts:
                pdf.fonts[f.key] = f.emit(pdf)
            fonts[key] = Ref(pdf.fonts[f.key])
        return {"Font": fonts} if fonts else {}

    # -- graphics state
    def q(self):
        self.stack.append((list(self.ctm), self.fill, self.clip, self.alpha, self.alpha_s))
        self.raw("q")

    def Q(self):
        self.ctm, self.fill, self.clip, self.alpha, self.alpha_s = self.stack.pop()
        self.raw("Q")

    def cm(self, *m):
        self.op(m, "cm")
        self.ctm = mul(list(m), self.ctm)

    def rgb(self, r, g, b):
        self.op([r, g, b], "rg")
        self.fill = round(r * 255) << 16 | round(g * 255) << 8 | round(b * 255)

    def gray(self, g):
        self.op([g], "g")
        v = round(g * 255)
        self.fill = v << 16 | v << 8 | v

    def cmyk(self, c, m, y, k):
        self.op([c, m, y, k], "k")
        # Pure channels only: every conversion formula agrees on 0 and 1.
        self.fill = round(255 * (1 - c) * (1 - k)) << 16 | round(255 * (1 - m) * (1 - k)) << 8 | round(255 * (1 - y) * (1 - k))

    def fill_unknown(self, ops: str):
        """Patterns and Lab colours have no RGB: -1."""
        self.raw(ops)
        self.fill = -1

    def clip_rect(self, x, y, w, h):
        self.raw(f"{num(x).decode()} {num(y).decode()} {num(w).decode()} {num(h).decode()} re W n")
        m = mul(self.ctm, self.P)
        pts = [apply(m, x, y), apply(m, x + w, y), apply(m, x + w, y + h), apply(m, x, y + h)]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        c = (min(xs), min(ys), max(xs), max(ys))
        if self.clip:
            c = (max(c[0], self.clip[0]), max(c[1], self.clip[1]), min(c[2], self.clip[2]), min(c[3], self.clip[3]))
        self.clip = c

    def gs(self, name, ca=None, CA=None):
        """Select an ExtGState by name; the caller adds it to the page's resources (see Doc.page)."""
        self.raw(f"/{name} gs")
        if ca is not None:
            self.alpha = ca
        if CA is not None:
            self.alpha_s = CA

    # -- marked content
    def bmc(self, tag, props: dict | None = None, actual: str | None = None, actual_raw: bytes | None = None):
        d = dict(props or {})
        entry = {"mcid": d.get("MCID"), "actual": actual, "span": 0}
        if actual is not None:
            d["ActualText"] = utf16(actual) if actual_raw is None else actual_raw
            if not any(m["span"] for m in self.mc):
                entry["span"] = self.next_span
                self.next_span += 1
                entry["first"] = True
        self.mc.append(entry)
        self.raw(f"/{tag} " + (pt(d).decode("latin-1") + " BDC" if d else "BMC"))

    def emc(self):
        self.mc.pop()
        self.raw("EMC")

    # -- text
    def bt(self):
        self.raw("BT")
        self.tm = [1, 0, 0, 1, 0, 0]
        self.tlm = [1, 0, 0, 1, 0, 0]
        self.in_text = True

    def et(self):
        self.raw("ET")
        self.in_text = False

    def tf(self, font: Font, size, res=None):
        res = res or font.key
        self.fonts[res] = font
        self.raw(f"/{res} {num(size).decode()} Tf")
        self.font, self.fs = font, size

    def Tc(self, v): self.op([v], "Tc"); self.tc = v
    def Tw(self, v): self.op([v], "Tw"); self.tw = v
    def Tz(self, v): self.op([v], "Tz"); self.th = v / 100.0
    def TL(self, v): self.op([v], "TL"); self.tl = v
    def Ts(self, v): self.op([v], "Ts"); self.ts = v
    def Tr(self, v): self.op([v], "Tr"); self.mode = v

    def Tm(self, *m):
        self.op(m, "Tm")
        self.tm = self.tlm = list(m)

    def Td(self, x, y):
        self.op([x, y], "Td")
        self.tlm = mul([1, 0, 0, 1, x, y], self.tlm)
        self.tm = list(self.tlm)

    def TD(self, x, y):
        self.op([x, y], "TD")
        self.tl = -y
        self.tlm = mul([1, 0, 0, 1, x, y], self.tlm)
        self.tm = list(self.tlm)

    def Tstar(self):
        self.raw("T*")
        self.tlm = mul([1, 0, 0, 1, 0, -self.tl], self.tlm)
        self.tm = list(self.tlm)

    def _paints(self) -> bool:
        """Render modes 3 and 7 paint nothing; the others paint with the fill, the stroke or both, and an opacity of 0
        for everything painted makes the glyph invisible."""
        m = self.mode
        if m in (3, 7):
            return False
        fill, stroke = self.alpha > 0, self.alpha_s > 0
        if m in (0, 4):
            return fill
        if m in (1, 5):
            return stroke
        return fill or stroke

    def _shown(self, data: bytes):
        f = self.font
        for code, text, w in f.decode(data):
            vertical = f.vertical
            trm = mul([self.fs * self.th, 0, 0, self.fs, 0, self.ts], mul(self.tm, self.ctm))
            m = mul(trm, self.P)
            adv = 1.0 if vertical else w / 1000.0
            g = G(text=text, font=f, matrix=m, advance=adv, color=self.fill, mode=self.mode,
                  visible=self._paints(), vertical=vertical, code=code)
            for e in reversed(self.mc):
                if e["mcid"] is not None:
                    g.mcid = e["mcid"]
                    break
            for e in self.mc:
                if e["span"]:
                    g.span = e["span"]
                    break
            if g.span:
                owner = next(e for e in self.mc if e["span"])
                if owner.get("first"):
                    g.actual = owner["actual"]
                    owner["first"] = False
            # clip and page tests
            b = g.bounds()
            if self.clip and (b[2] < self.clip[0] or b[0] > self.clip[2] or b[3] < self.clip[1] or b[1] > self.clip[3]):
                g.clipped = True
            cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            if cx < -1 or cy < -1 or cx > self.size[0] + 1 or cy > self.size[1] + 1:
                g.offpage = True
            self.glyphs.append(g)
            # advance
            if vertical:
                t = -1.0 * self.fs + self.tc + (self.tw if code == b" " else 0)
                self.tm = mul([1, 0, 0, 1, 0, t], self.tm)
            else:
                t = (w / 1000.0 * self.fs + self.tc + (self.tw if (code == b"\x20") else 0)) * self.th
                self.tm = mul([1, 0, 0, 1, t, 0], self.tm)

    def Tj(self, text_or_bytes):
        data = self.font.encode(text_or_bytes) if isinstance(text_or_bytes, str) else text_or_bytes
        self.raw(pt(data) + b" Tj")
        self._shown(data)

    def TJ(self, items):
        parts, out = [], []
        for it in items:
            if isinstance(it, (int, float)):
                out.append(num(it))
                self._adjust(it)
            else:
                data = self.font.encode(it) if isinstance(it, str) else it
                out.append(pt(data))
                self._shown(data)
        self.raw(b"[" + b" ".join(out) + b"] TJ")

    def _adjust(self, n):
        if self.font.vertical:
            self.tm = mul([1, 0, 0, 1, 0, -n / 1000.0 * self.fs], self.tm)
        else:
            self.tm = mul([1, 0, 0, 1, -n / 1000.0 * self.fs * self.th, 0], self.tm)

    def quote(self, text):
        """The ' operator: T* then show."""
        data = self.font.encode(text) if isinstance(text, str) else text
        self.raw(pt(data) + b" '")
        self.tlm = mul([1, 0, 0, 1, 0, -self.tl], self.tlm)
        self.tm = list(self.tlm)
        self._shown(data)

    def dquote(self, aw, ac, text):
        data = self.font.encode(text) if isinstance(text, str) else text
        self.raw(num(aw) + b" " + num(ac) + b" " + pt(data) + b" \"")
        self.tw, self.tc = aw, ac
        self.tlm = mul([1, 0, 0, 1, 0, -self.tl], self.tlm)
        self.tm = list(self.tlm)
        self._shown(data)

    # -- authoring helpers on top of the operators
    def line(self, x, y, text, font: Font, size, **kw):
        """One line of text at a baseline position: BT Tf Td Tj ET, in upright-neutral user space."""
        self.bt()
        self.tf(font, size)
        self.Td(x, y)
        self.Tj(text)
        self.et()
