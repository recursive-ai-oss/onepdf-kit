"""Font programs for the interpretation cases, written byte by byte from the format specifications, with a small
reference interpreter for each charstring language so the expected outlines come from the operators, not from a library.

- Type 1 (Adobe Type 1 Font Format, chapters 5 to 8): PFA or PFB wrapping, eexec and charstring encryption, `/Subrs`,
  OtherSubrs 0 to 3 (flex and hint replacement), `seac`, `sbw`, `div`, `hsbw`.
- CFF (Adobe Technical Note 5176) with Type 2 charstrings (Technical Note 5177): charset formats 0, 1 and 2, encoding formats
  0 and 1 with supplements, CID-keyed fonts with FDArray and FDSelect formats 0 and 3, local and global subroutines with their
  bias, `hintmask`, flex operators and the four-argument `endchar` that composes an accented glyph.
- TrueType with composite glyphs placed by the glyph program.

Outlines are lists of closed contours of points (curve segments by their end points), the form the judge compares.
"""

from __future__ import annotations

import struct

STD_ENC = {65: "A", 66: "B", 67: "C", 194: "acute", 32: "space"}


# ------------------------------------------------------------------ Type 1


def t1num(v: int) -> bytes:
    if -107 <= v <= 107:
        return bytes([v + 139])
    if 108 <= v <= 1131:
        v -= 108
        return bytes([v // 256 + 247, v % 256])
    if -1131 <= v <= -108:
        v = -v - 108
        return bytes([v // 256 + 251, v % 256])
    return b"\xff" + struct.pack(">i", v)


T1OPS = {"hstem": b"\x01", "vstem": b"\x03", "vmoveto": b"\x04", "rlineto": b"\x05", "hlineto": b"\x06", "vlineto": b"\x07",
         "rrcurveto": b"\x08", "closepath": b"\x09", "callsubr": b"\x0a", "return": b"\x0b", "hsbw": b"\x0d", "endchar": b"\x0e",
         "rmoveto": b"\x15", "hmoveto": b"\x16", "vhcurveto": b"\x1e", "hvcurveto": b"\x1f", "dotsection": b"\x0c\x00",
         "vstem3": b"\x0c\x01", "hstem3": b"\x0c\x02", "seac": b"\x0c\x06", "sbw": b"\x0c\x07", "div": b"\x0c\x0c",
         "callothersubr": b"\x0c\x10", "pop": b"\x0c\x11", "setcurrentpoint": b"\x0c\x21"}


def t1asm(tokens) -> bytes:
    return b"".join(T1OPS[t] if isinstance(t, str) else t1num(t) for t in tokens)


def t1encrypt(data: bytes, r: int, lead: bytes) -> bytes:
    out = bytearray()
    for b in lead + data:
        c = b ^ (r >> 8)
        r = ((c + r) * 52845 + 22719) & 0xFFFF
        out.append(c)
    return bytes(out)


class T1Interp:
    """The Type 1 charstring operators that build an outline (hints are read and dropped)."""

    def __init__(self, glyphs: dict, subrs: dict):
        self.glyphs, self.subrs = glyphs, subrs

    def run(self, name: str):
        self.st, self.ps, self.cur = [], [], (0, 0)
        self.contours, self.open = [], None
        self.flex, self.flex_pts = False, []
        self.done = False
        self.seac = None
        self._exec(self.glyphs[name])
        if self.open:
            self.contours.append(self.open)
        if self.seac:
            asb, adx, ady, bch, ach = self.seac
            sbx = self.sbx
            base = T1Interp(self.glyphs, self.subrs).run(STD_ENC[bch])
            acc = T1Interp(self.glyphs, self.subrs)
            ac = acc.run(STD_ENC[ach])
            dx, dy = sbx + adx - asb, ady
            self.contours = base + [[(x + dx, y + dy) for x, y in c] for c in ac]
        return self.contours

    def _move(self, dx, dy):
        self.cur = (self.cur[0] + dx, self.cur[1] + dy)
        if self.flex:
            return
        if self.open:
            self.contours.append(self.open)
        self.open = [self.cur]

    def _line(self, dx, dy):
        self.cur = (self.cur[0] + dx, self.cur[1] + dy)
        self.open.append(self.cur)

    def _exec(self, toks):
        st = self.st
        for t in toks:
            if self.done:
                return
            if not isinstance(t, str):
                st.append(t)
                continue
            if t == "hsbw":
                self.sbx = st[0]
                self.cur = (st[0], 0)
            elif t == "sbw":
                self.sbx = st[0]
                self.cur = (st[0], st[1])
            elif t == "rmoveto":
                self._move(st[-2], st[-1])
            elif t == "hmoveto":
                self._move(st[-1], 0)
            elif t == "vmoveto":
                self._move(0, st[-1])
            elif t == "rlineto":
                self._line(st[-2], st[-1])
            elif t == "hlineto":
                self._line(st[-1], 0)
            elif t == "vlineto":
                self._line(0, st[-1])
            elif t == "rrcurveto":
                a = st[-6:]
                self._line(a[0] + a[2] + a[4], a[1] + a[3] + a[5])
            elif t == "hvcurveto":
                a = st[-4:]
                self._line(a[0] + a[1], a[2] + a[3])
            elif t == "vhcurveto":
                a = st[-4:]
                self._line(a[1] + a[3], a[0] + a[2])
            elif t == "closepath":
                if self.open:
                    self.contours.append(self.open)
                    self.open = None
            elif t == "callsubr":
                n = st.pop()
                self._exec(self.subrs[n])
                continue
            elif t == "return":
                return
            elif t == "div":
                b = st.pop()
                a = st.pop()
                st.append(a / b)
                continue
            elif t == "callothersubr":
                n_other = st.pop()
                n = st.pop()
                args = [st.pop() for _ in range(n)]
                args.reverse()
                if n_other == 1:
                    self.flex, self.flex_pts = True, []
                elif n_other == 2:
                    self.flex_pts.append(self.cur)
                elif n_other == 0:
                    ref, p2, p3, p4, p5, p6, p7 = self.flex_pts
                    self.flex = False
                    self.open.append(p4)
                    self.open.append(p7)
                    self.ps = [args[2], args[1]]
                elif n_other == 3:
                    self.ps = [args[0]]
                continue
            elif t == "pop":
                st.append(self.ps.pop())
                continue
            elif t == "setcurrentpoint":
                self.cur = (st[-2], st[-1])
            elif t == "seac":
                self.seac = tuple(st[-5:])
                self.done = True
                return
            elif t == "endchar":
                self.done = True
                return
            st.clear()


def type1_font(name: str, glyphs: dict, subrs: dict, encoding: dict | None = None, lenIV: int = 4, hexeexec: bool = False, pfb: bool = False):
    """`glyphs`: name -> token list; `subrs`: index -> token list. Returns (font file bytes, (length1, length2, length3))."""
    lead = bytes(lenIV)

    def enc_cs(toks):
        raw = t1asm(toks)
        return t1encrypt(raw, 4330, lead)

    top = max(subrs) + 1 if subrs else 0
    private = b"dup /Private 8 dict dup begin\n/RD {string currentfile exch readstring pop} executeonly def\n/ND {noaccess def} executeonly def\n/NP {noaccess put} executeonly def\n"
    private += b"/lenIV %d def\n/BlueValues [] def\n" % lenIV
    private += b"/Subrs %d array\n" % top
    for i in range(top):
        if i in subrs:
            p = enc_cs(subrs[i])
            private += b"dup %d %d RD " % (i, len(p)) + p + b" NP\n"
    private += b"ND\n2 index /CharStrings %d dict dup begin\n" % len(glyphs)
    for n, toks in glyphs.items():
        p = enc_cs(toks)
        private += b"/%s %d RD " % (n.encode(), len(p)) + p + b" ND\n"
    private += b"end\nend\nreadonly put\nnoaccess put\ndup /FontName get exch definefont pop\nmark currentfile closefile\n"
    enc = t1encrypt(private, 55665, bytes([0x7f, 0x80, 0x81, 0x82]))      # lead bytes that are not all hex digits
    if hexeexec:
        hx = enc.hex().encode()
        enc = b"\n".join(hx[i:i + 64] for i in range(0, len(hx), 64))
    if encoding:
        e = b"/Encoding 256 array\n0 1 255 {1 index exch /.notdef put} for\n" + b"".join(b"dup %d /%s put\n" % (c, n.encode()) for c, n in encoding.items()) + b"readonly def\n"
    else:
        e = b"/Encoding StandardEncoding def\n"
    head = (b"%!PS-AdobeFont-1.0: " + name.encode() + b" 1.0\n11 dict begin\n/FontInfo 1 dict dup begin /FullName (" + name.encode() + b") def end readonly def\n"
            b"/FontName /" + name.encode() + b" def\n/PaintType 0 def\n/FontType 1 def\n/FontMatrix [0.001 0 0 0.001 0 0] readonly def\n" + e +
            b"/FontBBox {0 0 1300 800} readonly def\ncurrentdict end\ncurrentfile eexec\n")
    tail = b"\n" + (b"0" * 64 + b"\n") * 8 + b"cleartomark\n"
    if not pfb:
        return head + enc + tail, (len(head), len(enc), len(tail))
    half = len(enc) // 2

    def seg(kind, data):
        return b"\x80" + bytes([kind]) + struct.pack("<I", len(data)) + data
    out = seg(1, head) + seg(2, enc[:half]) + seg(2, enc[half:]) + seg(1, tail) + b"\x80\x03"
    return out, (len(head) + 6, len(enc) + 12, len(tail) + 8)


# ------------------------------------------------------------------ CFF


def t2num(v) -> bytes:
    if isinstance(v, float) and v != int(v):
        return b"\xff" + struct.pack(">i", int(round(v * 65536)))
    v = int(v)
    if -107 <= v <= 107:
        return bytes([v + 139])
    if 108 <= v <= 1131:
        v -= 108
        return bytes([v // 256 + 247, v % 256])
    if -1131 <= v <= -108:
        v = -v - 108
        return bytes([v // 256 + 251, v % 256])
    return b"\x1c" + struct.pack(">h", v)


T2OPS = {"hstem": b"\x01", "vstem": b"\x03", "vmoveto": b"\x04", "rlineto": b"\x05", "hlineto": b"\x06", "vlineto": b"\x07",
         "rrcurveto": b"\x08", "callsubr": b"\x0a", "return": b"\x0b", "endchar": b"\x0e", "hstemhm": b"\x12", "hintmask": b"\x13",
         "cntrmask": b"\x14", "rmoveto": b"\x15", "hmoveto": b"\x16", "vstemhm": b"\x17", "rcurveline": b"\x18", "rlinecurve": b"\x19",
         "vvcurveto": b"\x1a", "hhcurveto": b"\x1b", "callgsubr": b"\x1d", "vhcurveto": b"\x1e", "hvcurveto": b"\x1f",
         "hflex": b"\x0c\x22", "flex": b"\x0c\x23", "hflex1": b"\x0c\x24", "flex1": b"\x0c\x25"}


def t2asm(tokens) -> bytes:
    out = b""
    for t in tokens:
        if isinstance(t, bytes):
            out += t                      # the mask bytes after hintmask / cntrmask
        elif isinstance(t, str):
            out += T2OPS[t]
        else:
            out += t2num(t)
    return out


def bias(n: int) -> int:
    return 107 if n < 1240 else 1131 if n < 33900 else 32768


class T2Interp:
    def __init__(self, glyphs, gsubrs, lsubrs_of):
        self.glyphs, self.gsubrs, self.lsubrs_of = glyphs, gsubrs, lsubrs_of

    def run(self, name):
        self.st, self.cur, self.nstems = [], (0, 0), 0
        self.contours, self.open, self.done, self.first = [], None, False, True
        self.lsubrs = self.lsubrs_of(name)
        self._exec(self.glyphs[name])
        if self.open:
            self.contours.append(self.open)
        return self.contours

    def _move(self, dx, dy):
        self.cur = (self.cur[0] + dx, self.cur[1] + dy)
        if self.open:
            self.contours.append(self.open)
        self.open = [self.cur]

    def _pt(self, dx, dy):
        self.cur = (self.cur[0] + dx, self.cur[1] + dy)
        self.open.append(self.cur)

    def _stems(self):
        self.nstems += len(self.st) // 2
        self.st.clear()

    def _exec(self, toks):
        st = self.st
        i = 0
        while i < len(toks) and not self.done:
            t = toks[i]
            i += 1
            if not isinstance(t, str):
                if isinstance(t, (int, float)):
                    st.append(t)
                continue
            if t in ("hstem", "vstem", "hstemhm", "vstemhm"):
                if len(st) % 2:
                    st.pop(0)
                self._stems()
            elif t in ("hintmask", "cntrmask"):
                if len(st) % 2:
                    st.pop(0)
                self._stems()
                i += 1                      # the mask bytes follow as one token
            elif t == "rmoveto":
                a = st[-2:]
                self._move(*a)
                st.clear()
            elif t == "hmoveto":
                self._move(st[-1], 0)
                st.clear()
            elif t == "vmoveto":
                self._move(0, st[-1])
                st.clear()
            elif t == "rlineto":
                for k in range(0, len(st), 2):
                    self._pt(st[k], st[k + 1])
                st.clear()
            elif t in ("hlineto", "vlineto"):
                h = t == "hlineto"
                for v in st:
                    self._pt(v, 0) if h else self._pt(0, v)
                    h = not h
                st.clear()
            elif t == "rrcurveto":
                for k in range(0, len(st), 6):
                    a = st[k:k + 6]
                    self._pt(a[0] + a[2] + a[4], a[1] + a[3] + a[5])
                st.clear()
            elif t == "rcurveline":
                n = (len(st) - 2) // 6
                for k in range(n):
                    a = st[6 * k:6 * k + 6]
                    self._pt(a[0] + a[2] + a[4], a[1] + a[3] + a[5])
                self._pt(st[-2], st[-1])
                st.clear()
            elif t == "rlinecurve":
                n = (len(st) - 6) // 2
                for k in range(n):
                    self._pt(st[2 * k], st[2 * k + 1])
                a = st[-6:]
                self._pt(a[0] + a[2] + a[4], a[1] + a[3] + a[5])
                st.clear()
            elif t == "hhcurveto":
                a = list(st)
                dy1 = a.pop(0) if len(a) % 4 else 0
                while a:
                    dx1, dx2, dy2, dx3 = a[:4]
                    del a[:4]
                    self._pt(dx1 + dx2 + dx3, dy1 + dy2)
                    dy1 = 0
                st.clear()
            elif t == "vvcurveto":
                a = list(st)
                dx1 = a.pop(0) if len(a) % 4 else 0
                while a:
                    dy1, dx2, dy2, dy3 = a[:4]
                    del a[:4]
                    self._pt(dx1 + dx2, dy1 + dy2 + dy3)
                    dx1 = 0
                st.clear()
            elif t in ("hvcurveto", "vhcurveto"):
                a = list(st)
                h = t == "hvcurveto"
                while len(a) >= 4:
                    last = a[4] if len(a) == 5 else 0
                    d = a[:4]
                    del a[:5 if len(a) == 5 else 4]
                    if h:
                        self._pt(d[0] + d[1] + last, d[2] + d[3])
                    else:
                        self._pt(d[1] + d[3], d[0] + d[2] + last)
                    h = not h
                st.clear()
            elif t in ("flex", "hflex"):
                a = st
                if t == "flex":
                    self._pt(a[0] + a[2] + a[4], a[1] + a[3] + a[5])
                    self._pt(a[6] + a[8] + a[10], a[7] + a[9] + a[11])
                else:
                    self._pt(a[0] + a[1] + a[3], a[2])
                    self._pt(a[4] + a[5] + a[6], -a[2])
                st.clear()
            elif t == "callsubr":
                n = st.pop() + bias(len(self.lsubrs))
                self._exec(self.lsubrs[n])
            elif t == "callgsubr":
                n = st.pop() + bias(len(self.gsubrs))
                self._exec(self.gsubrs[n])
            elif t == "return":
                return
            elif t == "endchar":
                if len(st) >= 4:
                    adx, ady, bch, ach = st[-4:]
                    base = T2Interp(self.glyphs, self.gsubrs, self.lsubrs_of).run(STD_ENC[int(bch)])
                    ac = T2Interp(self.glyphs, self.gsubrs, self.lsubrs_of).run(STD_ENC[int(ach)])
                    if self.open:
                        self.contours.append(self.open)
                        self.open = None
                    self.contours = base + [[(x + adx, y + ady) for x, y in c] for c in ac]
                self.done = True
                return


def index(items: list[bytes]) -> bytes:
    if not items:
        return b"\x00\x00"
    off = [1]
    for it in items:
        off.append(off[-1] + len(it))
    size = 1 if off[-1] < 256 else 2 if off[-1] < 65536 else 4
    fmt = {1: ">B", 2: ">H", 4: ">I"}[size]
    return struct.pack(">HB", len(items), size) + b"".join(struct.pack(fmt, o) for o in off) + b"".join(items)


def dnum(v: int) -> bytes:
    return b"\x1d" + struct.pack(">i", v)


def dreal(v: float) -> bytes:
    s = repr(float(v)).replace("e-", "c").replace("e", "b").replace("-", "e")
    if s.endswith(".0"):
        s = s[:-2]
    nib = [int(c, 16) if c in "0123456789" else {".": 10, "b": 11, "c": 12, "e": 14}[c] for c in s] + [15]
    if len(nib) % 2:
        nib.append(15)
    return b"\x1e" + bytes((nib[i] << 4) | nib[i + 1] for i in range(0, len(nib), 2))


def dop(op) -> bytes:
    return bytes([op]) if isinstance(op, int) else bytes([12, op[1]])


def cff_font(name: str, glyphs: dict, widths: dict, *, cid: dict | None = None, encoding: dict | None = None, enc_format: int = 0,
             supplement: dict | None = None, charset_format: int = 0, fdselect_format: int = 3, gsubrs=None, local_subrs=None,
             fds=None, fd_of=None, cids: dict | None = None):
    """A CFF font set. `glyphs`: name -> Type 2 token list in glyph order (first is .notdef). Simple fonts: charset by name, optional
    `encoding` {code: glyph name} and `supplement`. CID-keyed fonts (`cid=(registry, ordering, supplement)`): `cids` {glyph name: CID},
    `fds` a list of {default, nominal, subrs} private dictionaries and `fd_of` {glyph name: index into fds}."""
    names = list(glyphs)
    gsubrs = gsubrs or []
    strings: list[bytes] = []

    def sid(s: str) -> int:
        b = s.encode()
        if b not in strings:
            strings.append(b)
        return 391 + strings.index(b)

    def charstring(n, default, nominal):
        toks = list(glyphs[n])
        w = widths[n]
        if w != default:
            # the width, relative to nominalWidthX, is the first operand of the first stack-clearing operator
            for k, t in enumerate(toks):
                if isinstance(t, str):
                    toks.insert(k - _operands_before(toks, k), w - nominal)
                    break
        return t2asm(toks)

    def _operands_before(toks, k):
        n = 0
        while k - n - 1 >= 0 and not isinstance(toks[k - n - 1], (str, bytes)):
            n += 1
        return n

    # private dicts
    if cid:
        privs = fds
    else:
        privs = [{"default": local_subrs.get("default", 0) if local_subrs else 0, "nominal": local_subrs.get("nominal", 0) if local_subrs else 0,
                  "subrs": (local_subrs or {}).get("subrs", [])}]
    which = (lambda n: fd_of[n]) if cid else (lambda n: 0)
    cs = [charstring(n, privs[which(n)]["default"], privs[which(n)]["nominal"]) for n in names]
    charstrings = index(cs)
    # charset
    if cid:
        ids = [cids[n] for n in names[1:]]
    else:
        ids = [sid(n) for n in names[1:]]
    if charset_format == 0:
        charset = b"\x00" + b"".join(struct.pack(">H", i) for i in ids)
    else:
        runs = []
        for i in ids:
            if runs and runs[-1][0] + runs[-1][1] + 1 == i:
                runs[-1][1] += 1
            else:
                runs.append([i, 0])
        f = ">HB" if charset_format == 1 else ">HH"
        charset = bytes([charset_format]) + b"".join(struct.pack(f, a, b) for a, b in runs)
    # encoding
    enc = b""
    if not cid and encoding is not None:
        gid_of = {n: i for i, n in enumerate(names)}
        codes = [(c, gid_of[n]) for c, n in sorted(encoding.items())]
        by_gid = sorted(codes, key=lambda x: x[1])
        if enc_format == 0:
            # format 0 lists the code of glyphs 1..nCodes in glyph order (a code of 0 for a glyph with none)
            n = max(g for _, g in codes)
            lst = [0] * n
            for c, g in codes:
                lst[g - 1] = c
            enc = b"\x00" + bytes([n]) + bytes(lst)
        else:
            runs = []
            for c, g in by_gid:
                if runs and runs[-1][0] + runs[-1][1] + 1 == c and runs[-1][2] + runs[-1][1] + 1 == g:
                    runs[-1][1] += 1
                else:
                    runs.append([c, 0, g])
            n = len(runs)
            enc = b"\x01" + bytes([n]) + b"".join(bytes([a, b]) for a, b, _ in runs)
        if supplement:
            enc = bytes([enc[0] | 0x80]) + enc[1:] + bytes([len(supplement)]) + b"".join(bytes([c]) + struct.pack(">H", sid(n)) for c, n in supplement.items())
    # FDSelect
    fdsel = b""
    if cid:
        sel = [fd_of[n] for n in names]
        if fdselect_format == 0:
            fdsel = b"\x00" + bytes(sel)
        else:
            runs = []
            for g, f in enumerate(sel):
                if not runs or runs[-1][1] != f:
                    runs.append((g, f))
            fdsel = b"\x03" + struct.pack(">H", len(runs)) + b"".join(struct.pack(">HB", g, f) for g, f in runs) + struct.pack(">H", len(sel))
    # layout, two passes for the offsets
    header = b"\x01\x00\x04\x02"
    name_idx = index([name.encode()])
    gsub_idx = index([t2asm(s) for s in gsubrs])

    def privdict(p, subr_off):
        d = dnum(p["default"]) + dop(20) + dnum(p["nominal"]) + dop(21)
        if p["subrs"]:
            d += dnum(subr_off) + dop(19)
        return d

    def build(top_off):
        # top dict is fixed-width so the layout does not move between passes
        strs = index(list(strings))
        pos = top_off["after_top"] + len(strs) + len(gsub_idx)
        parts = {}
        parts["charset"] = pos
        pos += len(charset)
        if enc:
            parts["enc"] = pos
            pos += len(enc)
        if fdsel:
            parts["fdsel"] = pos
            pos += len(fdsel)
        parts["cs"] = pos
        pos += len(charstrings)
        priv_blocks = []
        for p in privs:
            base = len(privdict(p, 0))
            pd = privdict(p, base)
            sub = index([t2asm(s) for s in p["subrs"]]) if p["subrs"] else b""
            priv_blocks.append((pos, pd, sub))
            pos += len(pd) + len(sub)
        fdarray = b""
        if cid:
            fds_dicts = [dnum(len(pd)) + dnum(po) + dop(18) for po, pd, _ in priv_blocks]
            fdarray = index(fds_dicts)
            parts["fdarray"] = pos
            pos += len(fdarray)
        body = charset + enc + fdsel + charstrings + b"".join(pd + sub for _, pd, sub in priv_blocks) + fdarray
        return strs, parts, priv_blocks, body

    def top_dict(parts, priv_blocks):
        d = b""
        if cid:
            d += dnum(sid(cid[0])) + dnum(sid(cid[1])) + dnum(cid[2]) + dop((12, 30))
            d += dnum(max(cids.values()) + 1) + dop((12, 34))
        d += dnum(parts["charset"]) + dop(15)
        if enc:
            d += dnum(parts["enc"]) + dop(16)
        d += dnum(parts["cs"]) + dop(17)
        if cid:
            d += dnum(parts["fdarray"]) + dop((12, 36)) + dnum(parts["fdsel"]) + dop((12, 37))
        else:
            d += dnum(len(priv_blocks[0][1])) + dnum(priv_blocks[0][0]) + dop(18)
        d += dreal(0) + dreal(-200) + dreal(1300) + dreal(900) + dop(5)
        return d

    # strings must be complete before sizing: touch every SID the top dict uses
    if cid:
        sid(cid[0]); sid(cid[1])
    dummy_parts = {"charset": 0, "cs": 0, "fdarray": 0, "fdsel": 0, "enc": 0}
    dummy_priv = [(0, privdict(p, 0), b"") for p in privs]
    top_len = len(index([top_dict(dummy_parts, dummy_priv)]))
    strs, parts, priv_blocks, body = build({"after_top": len(header) + len(name_idx) + top_len})
    top_idx = index([top_dict(parts, priv_blocks)])
    assert len(top_idx) == top_len
    out = header + name_idx + top_idx + strs + gsub_idx + body
    return out
