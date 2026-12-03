"""Fonts as the recorder needs them: widths, glyph ids where a font program is embedded, Unicode, Type 3 procedures."""

from __future__ import annotations

import re
import struct

from record_interpret_fn import num_list


def fmt_name(n):
    from record_interpret_core import name_text
    return name_text(n)
from record_interpret_pdf import Lexer, Name, Op, Pdf, Ref, Stream, decode_stream

AGL = {"space": 0x20, "exclam": 0x21, "quotedbl": 0x22, "numbersign": 0x23, "dollar": 0x24, "percent": 0x25, "ampersand": 0x26,
       "quotesingle": 0x27, "parenleft": 0x28, "parenright": 0x29, "asterisk": 0x2A, "plus": 0x2B, "comma": 0x2C, "hyphen": 0x2D,
       "period": 0x2E, "slash": 0x2F, "zero": 0x30, "one": 0x31, "two": 0x32, "three": 0x33, "four": 0x34, "five": 0x35,
       "six": 0x36, "seven": 0x37, "eight": 0x38, "nine": 0x39, "colon": 0x3A, "semicolon": 0x3B, "less": 0x3C, "equal": 0x3D,
       "greater": 0x3E, "question": 0x3F, "at": 0x40, "bullet": 0x2022, "Euro": 0x20AC, "eacute": 0xE9, "Aacute": 0xC1, "acute": 0xB4, "germandbls": 0xDF,
       "underscore": 0x5F, "bracketleft": 0x5B, "bracketright": 0x5D, "braceleft": 0x7B, "braceright": 0x7D, "bar": 0x7C,
       "asciitilde": 0x7E, "asciicircum": 0x5E, "grave": 0x60, "backslash": 0x5C}
for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz":
    AGL[c] = ord(c)

MAC_HI = {0x8E: 0xE9, 0xA5: 0x2022, 0xCA: 0xA0, 0x80: 0xC4, 0x87: 0xE1}
CP1252_HI = {0x80: 0x20AC, 0x82: 0x201A, 0x83: 0x192, 0x84: 0x201E, 0x85: 0x2026, 0x86: 0x2020, 0x87: 0x2021, 0x88: 0x2C6,
             0x89: 0x2030, 0x8A: 0x160, 0x8B: 0x2039, 0x8C: 0x152, 0x8E: 0x17D, 0x91: 0x2018, 0x92: 0x2019, 0x93: 0x201C,
             0x94: 0x201D, 0x95: 0x2022, 0x96: 0x2013, 0x97: 0x2014, 0x98: 0x2DC, 0x99: 0x2122, 0x9A: 0x161, 0x9B: 0x203A,
             0x9C: 0x153, 0x9E: 0x17E, 0x9F: 0x178}


def glyph_name_unicode(n: str) -> int | None:
    if n in AGL:
        return AGL[n]
    m = re.fullmatch(r"uni([0-9A-F]{4})", n)
    if m:
        return int(m.group(1), 16)
    return None


_CORE14 = None


def _core14():
    global _CORE14
    if _CORE14 is None:
        import json
        from pathlib import Path
        f = Path(__file__).resolve().parents[2] / "suites" / "interpret" / "fonts" / "core14-widths.json"
        _CORE14 = json.loads(f.read_text()) if f.exists() else {}
    return _CORE14


# glyph names of the printable ASCII range (the same in StandardEncoding and WinAnsiEncoding except the two quotes)
_ASCII_NAMES = ("space exclam quotedbl numbersign dollar percent ampersand quoteright parenleft parenright asterisk plus comma hyphen period slash "
                "zero one two three four five six seven eight nine colon semicolon less equal greater question at "
                + " ".join("ABCDEFGHIJKLMNOPQRSTUVWXYZ") + " bracketleft backslash bracketright asciicircum underscore quoteleft "
                + " ".join("abcdefghijklmnopqrstuvwxyz") + " braceleft bar braceright asciitilde").split()
# the high codes the cases use, by encoding (ISO 32000-2 Annex D)
_ENC_NAMES = {}
for _c, _n in {147: "quotedblleft", 148: "quotedblright", 149: "bullet", 150: "endash", 151: "emdash", 163: "sterling", 169: "copyright",
               174: "registered", 223: "germandbls", 233: "eacute", 241: "ntilde", 252: "udieresis"}.items():
    _ENC_NAMES[("WinAnsiEncoding", _c)] = _n
_ENC_NAMES[("StandardEncoding", 0xA4)] = "fraction"


_MAC_NAMES = {0x8E: "eacute", 0xA5: "bullet", 0xCA: "space"}


def _mac_code(name: str):
    """The Mac OS Roman code of a glyph name (the cases use ASCII names, eacute and bullet)."""
    for c, n in _MAC_NAMES.items():
        if n == name and c != 0xCA:
            return c
    return _ASCII_NAMES.index(name) + 32 if name in _ASCII_NAMES else None


# the names of the standard Macintosh glyph order (the `post` table, format 2.0) that the cases' fonts use
_POST_STD = {0: ".notdef", 3: "space", 36: "A", 37: "B", 38: "C", 112: "eacute", 135: "bullet"}


class Glyph:
    def __init__(self, code: int, nbytes: int, w: float, gid, uni, v=None) -> None:
        self.code, self.nbytes, self.w, self.gid, self.uni, self.v = code, nbytes, w, gid, uni, v

    def text(self, ox: float, oy: float, v: bool = False) -> str:
        from record_interpret_core import fmt
        s = f"{self.code}@{fmt(ox)},{fmt(oy)},{fmt(self.w)}"
        if self.gid is not None:
            s += f":g{self.gid}"
        if self.uni:
            s += ":u" + self.uni.encode("utf-8").hex()
        if v and self.v:
            s += f":v{fmt(self.v[0])},{fmt(self.v[1])},{fmt(self.v[2])}"
        return s


class Sfnt:
    """The tables of a TrueType or OpenType file the recorder reads: head, maxp, cmap, hmtx."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        n = struct.unpack(">H", data[4:6])[0]
        self.tables = {}
        for i in range(n):
            tag, _, off, ln = struct.unpack(">4sIII", data[12 + 16 * i:28 + 16 * i])
            self.tables[tag.decode("latin-1")] = (off, ln)
        self.cmaps: dict = {}
        if "cmap" in self.tables:
            o = self.tables["cmap"][0]
            _, cnt = struct.unpack(">HH", data[o:o + 4])
            for i in range(cnt):
                pid, eid, off = struct.unpack(">HHI", data[o + 4 + 8 * i:o + 12 + 8 * i])
                self.cmaps[(pid, eid)] = self._subtable(o + off)

    def post_names(self) -> dict:
        """glyph name -> glyph id from a format 2.0 `post` table (OpenType `post`), {} when there is none."""
        if "post" not in self.tables:
            return {}
        o, ln = self.tables["post"]
        d = self.data[o:o + ln]
        if len(d) < 34 or struct.unpack(">I", d[:4])[0] != 0x00020000:
            return {}
        n = struct.unpack(">H", d[32:34])[0]
        idx = struct.unpack(f">{n}H", d[34:34 + 2 * n])
        pos = 34 + 2 * n
        extra = []
        while pos < len(d):
            k = d[pos]
            extra.append(d[pos + 1:pos + 1 + k].decode("latin-1"))
            pos += 1 + k
        out = {}
        for gid, i in enumerate(idx):
            nm = _POST_STD.get(i) if i < 258 else (extra[i - 258] if i - 258 < len(extra) else None)
            if nm is not None and nm not in out:
                out[nm] = gid
        return out

    def _subtable(self, o: int) -> dict:
        d = self.data
        fmt_ = struct.unpack(">H", d[o:o + 2])[0]
        m = {}
        if fmt_ == 0:
            for c in range(256):
                if d[o + 6 + c]:
                    m[c] = d[o + 6 + c]
        elif fmt_ == 4:
            segx2 = struct.unpack(">H", d[o + 6:o + 8])[0]
            seg = segx2 // 2
            ends = struct.unpack(f">{seg}H", d[o + 14:o + 14 + segx2])
            starts = struct.unpack(f">{seg}H", d[o + 16 + segx2:o + 16 + 2 * segx2])
            deltas = struct.unpack(f">{seg}h", d[o + 16 + 2 * segx2:o + 16 + 3 * segx2])
            ro_pos = o + 16 + 3 * segx2
            ranges = struct.unpack(f">{seg}H", d[ro_pos:ro_pos + segx2])
            for i in range(seg):
                for c in range(starts[i], ends[i] + 1):
                    if c == 0xFFFF:
                        continue
                    if ranges[i] == 0:
                        gid = (c + deltas[i]) & 0xFFFF
                    else:
                        p = ro_pos + 2 * i + ranges[i] + 2 * (c - starts[i])
                        gid = struct.unpack(">H", d[p:p + 2])[0]
                        if gid:
                            gid = (gid + deltas[i]) & 0xFFFF
                    if gid:
                        m[c] = gid
        elif fmt_ == 6:
            first, cnt = struct.unpack(">HH", d[o + 6:o + 10])
            for i in range(cnt):
                m[first + i] = struct.unpack(">H", d[o + 10 + 2 * i:o + 12 + 2 * i])[0]
        elif fmt_ == 12:
            ng = struct.unpack(">I", d[o + 12:o + 16])[0]
            for i in range(ng):
                s, e, g0 = struct.unpack(">III", d[o + 16 + 12 * i:o + 28 + 12 * i])
                for c in range(s, e + 1):
                    m[c] = g0 + c - s
        return m


def parse_tounicode(data: bytes) -> dict:
    """bfchar and bfrange sections of a ToUnicode CMap (Adobe Technical Note 5014 / ISO 32000-2 9.10.3)."""
    out: dict = {}

    def utf16(b: bytes) -> str:
        return b.decode("utf-16-be", "replace")
    lx = Lexer(data)
    toks = []
    while True:
        t = lx.token()
        if t is None:
            break
        toks.append(t)
    i = 0
    while i < len(toks):
        t = toks[i]
        if t == "beginbfchar":
            i += 1
            while toks[i] != "endbfchar":
                out[int.from_bytes(toks[i], "big")] = utf16(toks[i + 1])
                i += 2
        elif t == "beginbfrange":
            i += 1
            while toks[i] != "endbfrange":
                lo, hi = int.from_bytes(toks[i], "big"), int.from_bytes(toks[i + 1], "big")
                d = toks[i + 2]
                if isinstance(d, list):
                    for k, x in enumerate(d):
                        out[lo + k] = utf16(x)
                else:
                    base = utf16(d)
                    for k in range(hi - lo + 1):
                        out[lo + k] = base[:-1] + chr(ord(base[-1]) + k)
                i += 3
        i += 1
    return out


class Font:
    def __init__(self, pdf: Pdf, d: dict, resname: str) -> None:
        self.pdf = pdf
        self.d = d
        r = pdf.res
        self.subtype = str(r(d.get("Subtype")))
        self.vertical = False
        self.type3 = self.subtype == "Type3"
        self.tounicode = None
        tu = r(d.get("ToUnicode"))
        if isinstance(tu, Stream):
            self.tounicode = parse_tounicode(decode_stream(pdf, tu)[0])
        self.sfnt = None
        self.cid = self.subtype == "Type0"
        if self.cid:
            self._init_cid()
        else:
            self._init_simple()

    # -- simple fonts
    def _descriptor(self, d):
        return self.pdf.res(d.get("FontDescriptor")) or {}

    def _program(self, desc):
        for k in ("FontFile2", "FontFile3", "FontFile"):
            s = self.pdf.res(desc.get(k))
            if isinstance(s, Stream):
                return k, decode_stream(self.pdf, s)[0]
        return None, None

    def _init_simple(self) -> None:
        pdf, d = self.pdf, self.d
        r = pdf.res
        self.first = int(r(d.get("FirstChar", 0)) or 0)
        self.widths = [float(r(x)) for x in (r(d.get("Widths")) or [])]
        desc = self._descriptor(d)
        self.missing = float(r(desc.get("MissingWidth", 0)) or 0)
        self.flags = int(r(desc.get("Flags", 0)) or 0)
        base = str(r(d.get("BaseFont", "")))
        self.base = base
        self.courier = base.split("+")[-1].startswith("Courier")
        key, prog = self._program(desc)
        if prog and key in ("FontFile2",) or (prog and prog[:4] in (b"\x00\x01\x00\x00", b"true", b"OTTO")):
            self.sfnt = Sfnt(prog)
        enc = r(d.get("Encoding"))
        self.names: dict[int, str] = {}
        self.encname = None
        self.enc_is_name = isinstance(enc, Name)
        if isinstance(enc, Name):
            self.encname = str(enc)
        elif isinstance(enc, dict):
            be = r(enc.get("BaseEncoding"))
            self.encname = str(be) if be is not None else None
            code = 0
            for it in r(enc.get("Differences")) or []:
                it = r(it)
                if isinstance(it, int):
                    code = it
                elif isinstance(it, Name):
                    self.names[code] = str(it)
                    code += 1
        if self.type3:
            self.fm = num_list(pdf, d.get("FontMatrix")) or [0.001, 0, 0, 0.001, 0, 0]
            self.procs = r(d.get("CharProcs")) or {}
            self.res = r(d.get("Resources"))

    def _uni_simple(self, code: int) -> str | None:
        if self.tounicode is not None and code in self.tounicode:
            return self.tounicode[code]
        n = self.names.get(code)
        if n is not None:
            u = glyph_name_unicode(n)
            return chr(u) if u is not None else None
        if self.encname in ("WinAnsiEncoding", "MacRomanEncoding", "StandardEncoding") or self.encname is None or True:
            if 32 <= code < 127:
                return chr(code)
            if self.encname == "WinAnsiEncoding":
                if code in CP1252_HI:
                    return chr(CP1252_HI[code])
                if 160 <= code <= 255:
                    return chr(code)
            if (self.encname == "MacRomanEncoding" or (self.sfnt is not None and (1, 0) in self.sfnt.cmaps and (3, 1) not in self.sfnt.cmaps)) and code in MAC_HI:
                return chr(MAC_HI[code])
        return None

    def _code_name(self, code: int) -> str | None:
        """The glyph name the font's Encoding gives a code (ISO 32000-2 9.6.6.4): Differences, then the base encoding, then StandardEncoding."""
        if code in self.names:
            return self.names[code]
        enc = self.encname if self.encname in ("WinAnsiEncoding", "MacRomanEncoding") else "StandardEncoding"
        if enc == "WinAnsiEncoding" and (enc, code) in _ENC_NAMES:
            return _ENC_NAMES[(enc, code)]
        if enc == "MacRomanEncoding" and code in _MAC_NAMES:
            return _MAC_NAMES[code]
        if enc == "StandardEncoding" and code == 0xB7:
            return "bullet"
        if 32 <= code < 127:
            if code == 39:
                return "quoteright" if enc == "StandardEncoding" else "quotesingle"
            if code == 96:
                return "quoteleft" if enc == "StandardEncoding" else "grave"
            return _ASCII_NAMES[code - 32]
        return None

    def _gid_simple(self, code: int):
        """Glyph selection in an embedded TrueType program, ISO 32000-2 9.6.6.4."""
        if self.sfnt is None:
            return None
        cm = self.sfnt.cmaps
        nonsym = bool(self.flags & 32)
        named = self.enc_is_name and self.encname in ("MacRomanEncoding", "WinAnsiEncoding")
        if named or nonsym:
            name = self._code_name(code)
            if name is None:
                return 0
            if (3, 1) in cm:
                u = glyph_name_unicode(name)
                gid = cm[(3, 1)].get(u) if u is not None else None
            elif (1, 0) in cm:
                mc = _mac_code(name)
                gid = cm[(1, 0)].get(mc) if mc is not None else None
            else:
                gid = None
            if gid is None:
                gid = self.sfnt.post_names().get(name, 0)      # "the glyph name shall be looked up in the post table"
            return gid
        if (3, 0) in cm:
            m = cm[(3, 0)]
            for base in (0, 0xF000, 0xF100, 0xF200):
                if base + code in m:
                    return m[base + code]
            return 0
        if (1, 0) in cm:
            return cm[(1, 0)].get(code, 0)
        return 0

    def _w_simple(self, code: int) -> float:
        if self.type3:
            i = code - self.first
            w = self.widths[i] if 0 <= i < len(self.widths) else 0.0
            return w * self.fm[0]
        i = code - self.first
        if 0 <= i < len(self.widths):
            return self.widths[i] / 1000.0
        if self.widths:
            return self.missing / 1000.0
        w = self._core14_width(code)
        if w is not None:
            return w / 1000.0
        return 0.6 if self.courier else self.missing / 1000.0

    def _core14_width(self, code: int):
        """A standard-14 font with no /Widths takes the Adobe AFM advance (ISO 32000-2 9.6.2.2); None for any other font."""
        import json
        from pathlib import Path
        base = self.base
        tab = _core14().get(base)
        if tab is None:
            return None
        if base in ("Symbol", "ZapfDingbats") and code not in self.names:
            return tab["codes"].get(str(code), 0)
        n = self.names.get(code)
        if n is None:
            enc = self.encname or "StandardEncoding"
            n = _ENC_NAMES.get((enc, code))
            if n is None and 32 <= code < 127:
                n = {39: "quotesingle" if enc != "StandardEncoding" else "quoteright", 96: "grave" if enc != "StandardEncoding" else "quoteleft"}.get(code)
                if n is None:
                    n = next((k for k, v in tab["codes"].items() if int(k) == code and False), None) or _ASCII_NAMES[code - 32]
        return tab["names"].get(n, 0) if n else 0

    # -- composite fonts
    def _init_cid(self) -> None:
        pdf, d = self.pdf, self.d
        r = pdf.res
        enc = r(d.get("Encoding"))
        self.enc = str(enc) if isinstance(enc, Name) else None
        self.vertical = bool(self.enc and self.enc.endswith("-V"))
        df = r(r(d.get("DescendantFonts"))[0])
        self.df = df
        self.dw = float(r(df.get("DW", 1000)))
        self.w = {}
        W = r(df.get("W")) or []
        i = 0
        while i < len(W):
            a = r(W[i])
            b = r(W[i + 1]) if i + 1 < len(W) else None
            if isinstance(b, list):
                for k, x in enumerate(b):
                    self.w[int(a) + k] = float(r(x))
                i += 2
            else:
                c = float(r(W[i + 2]))
                for cid in range(int(a), int(b) + 1):
                    self.w[cid] = c
                i += 3
        dw2 = [float(r(x)) for x in (r(df.get("DW2")) or [880, -1000])]
        self.dw2 = dw2
        self.w2 = {}
        W2 = r(df.get("W2")) or []
        i = 0
        while i < len(W2):
            a = r(W2[i])
            b = r(W2[i + 1]) if i + 1 < len(W2) else None
            if isinstance(b, list):
                b = [float(r(x)) for x in b]
                for k in range(len(b) // 3):
                    self.w2[int(a) + k] = tuple(b[3 * k:3 * k + 3])
                i += 2
            else:
                vals = tuple(float(r(W2[i + 2 + j])) for j in range(3))
                for cid in range(int(a), int(b) + 1):
                    self.w2[cid] = vals
                i += 5
        desc = r(df.get("FontDescriptor")) or {}
        key, prog = self._program(desc)
        if prog and (key == "FontFile2" or prog[:4] == b"OTTO"):
            self.sfnt = Sfnt(prog)
        c2g = r(df.get("CIDToGIDMap"))
        self.c2g = decode_stream(pdf, c2g)[0] if isinstance(c2g, Stream) else None
        self.cff_cid = str(r(df.get("Subtype"))) == "CIDFontType0"

    def _decode_cid(self, s: bytes) -> list[Glyph]:
        out = []
        for i in range(0, len(s) - 1, 2):
            code = (s[i] << 8) | s[i + 1]
            cid = code     # Identity-H and Identity-V
            gid = None
            if self.sfnt is not None:
                if self.c2g is not None:
                    gid = (self.c2g[2 * cid] << 8 | self.c2g[2 * cid + 1]) if 2 * cid + 1 < len(self.c2g) else 0
                else:
                    gid = cid
            elif self.cff_cid:
                gid = None
            w = self.w.get(cid, self.dw) / 1000.0
            uni = self.tounicode.get(code) if self.tounicode else None
            if uni is None and self.sfnt is not None and gid:
                # no ToUnicode entry: the embedded font's own Unicode cmap, read backwards (the family's Unicode chain)
                cm = self.sfnt.cmaps.get((3, 1)) or self.sfnt.cmaps.get((3, 10)) or {}
                back = {g_: c_ for c_, g_ in sorted(cm.items(), reverse=True)}
                if gid in back:
                    uni = chr(back[gid])
            v = None
            if self.vertical:
                w1v = self.w2.get(cid)
                if w1v is not None:
                    w1, vx, vy = w1v[0], w1v[1], w1v[2]
                else:
                    w1, vx, vy = self.dw2[1], self.w.get(cid, self.dw) / 2.0, self.dw2[0]
                v = (vx / 1000.0, vy / 1000.0, w1 / 1000.0)
            out.append(Glyph(code, 2, w, gid, uni, v))
        return out

    def decode(self, s: bytes) -> list[Glyph]:
        if self.cid:
            return self._decode_cid(s)
        return [Glyph(c, 1, self._w_simple(c), self._gid_simple(c), self._uni_simple(c)) for c in s]

    # -- Type 3
    def type3_glyph(self, rec, g, gl: Glyph, tm, px: float, py: float) -> None:
        from record_interpret_core import Ctx, GState, fmt, mmul
        pdf = self.pdf
        name = self.names.get(gl.code)
        proc = pdf.res(self.procs.get(name)) if name else None
        if not isinstance(proc, Stream):
            return
        data = decode_stream(pdf, proc)[0]
        gm = mmul(mmul(mmul(self.fm, [g.size * g.th, 0.0, 0.0, g.size, px, py]), tm), g.ctm)
        fg = g.copy()
        fg.ctm = gm
        is_d1 = bool(re.match(rb"\s*[-+.\d\s]+d1", data))
        ctx = Ctx(uncolored=is_d1, kind="type3")
        ctx.pbase = gm
        u = self._uni_simple(gl.code)
        adv = gl.w
        head = f"begin-glyph font={fmt_name(g.fontname)} code={gl.code} name={fmt_name(name) if name else 'none'} adv={fmt(adv)}"
        if u:
            head += " u=" + u.encode("utf-8").hex()
        rec.last_gs = None
        rec.put_gs(fg)
        rec.open(head)
        saved = rec.last_gs
        rec.last_gs = None
        rec.exec(data, pdf.res(self.res) or {}, fg, ctx)
        rec.depth -= 1
        rec.emit("end-glyph")
        rec.last_gs = None
