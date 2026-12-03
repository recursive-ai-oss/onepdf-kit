"""A reader for the PDFs the interpretation cases are made of: classic cross-reference tables, direct stream
lengths, no encryption. It is the recorder's own and shares nothing with any library under test."""

from __future__ import annotations

import re
import zlib

WS = b"\x00\t\n\x0c\r "
DELIM = b"()<>[]{}/%"


class Name(str):
    pass


class Ref:
    __slots__ = ("n", "g")

    def __init__(self, n: int, g: int = 0) -> None:
        self.n, self.g = n, g

    def __repr__(self) -> str:
        return f"{self.n} {self.g} R"


class Stream:
    def __init__(self, d: dict, raw: bytes) -> None:
        self.d, self.raw = d, raw


class Op(str):
    """A keyword (operator) in a content stream."""


class Lexer:
    def __init__(self, data: bytes, pos: int = 0) -> None:
        self.s, self.i = data, pos

    def skip(self) -> None:
        s = self.s
        while self.i < len(s):
            c = s[self.i]
            if c in WS:
                self.i += 1
            elif c == 0x25:
                while self.i < len(s) and s[self.i] not in b"\r\n":
                    self.i += 1
            else:
                break

    def token(self):
        """The next object or keyword; None at the end. Arrays and dictionaries are read whole."""
        self.skip()
        s = self.s
        if self.i >= len(s):
            return None
        c = s[self.i]
        if c == 0x2F:  # /
            j = self.i + 1
            while j < len(s) and s[j] not in WS and s[j] not in DELIM:
                j += 1
            raw = s[self.i + 1:j]
            self.i = j
            return Name(re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes([int(m.group(1), 16)]), raw).decode("latin-1"))
        if c == 0x28:
            return self._lit()
        if s[self.i:self.i + 2] == b"<<":
            self.i += 2
            d = {}
            while True:
                k = self.token()
                if k is None or (isinstance(k, Op) and k == ">>"):
                    break
                v = self.value()
                d[str(k)] = v
            return d
        if c == 0x3C:
            j = s.index(b">", self.i)
            h = re.sub(rb"\s", b"", s[self.i + 1:j])
            self.i = j + 1
            if len(h) % 2:
                h += b"0"
            return bytes.fromhex(h.decode())
        if s[self.i:self.i + 2] == b">>":
            self.i += 2
            return Op(">>")
        if c == 0x5B:
            self.i += 1
            a = []
            while True:
                self.skip()
                if self.i >= len(s):
                    break
                if s[self.i] == 0x5D:
                    self.i += 1
                    break
                a.append(self.value())
            return a
        if c in b"]{}":
            self.i += 1
            return Op(chr(c))
        j = self.i
        while j < len(s) and s[j] not in WS and s[j] not in DELIM:
            j += 1
        if j == self.i:           # a stray delimiter such as `)` or `>`: skipped as a one-character keyword
            j = self.i + 1
        w = s[self.i:j]
        self.i = j
        if re.fullmatch(rb"[+-]?\d+", w):
            return int(w)
        if re.fullmatch(rb"[+-]?(\d+\.?\d*|\.\d+)", w):
            return float(w)
        t = w.decode("latin-1")
        if t == "true":
            return True
        if t == "false":
            return False
        if t == "null":
            return None
        return Op(t)

    def value(self):
        """An object, with `n g R` folded into a Ref."""
        t = self.token()
        if isinstance(t, int) and not isinstance(t, bool):
            save = self.i
            t2 = self.token()
            if isinstance(t2, int) and not isinstance(t2, bool):
                t3 = self.token()
                if isinstance(t3, Op) and t3 == "R":
                    return Ref(t, t2)
            self.i = save
        return t

    def _lit(self) -> bytes:
        s = self.s
        self.i += 1
        depth, out = 1, bytearray()
        while self.i < len(s):
            c = s[self.i]
            self.i += 1
            if c == 0x5C:
                e = s[self.i]
                self.i += 1
                m = {0x6E: 10, 0x72: 13, 0x74: 9, 0x62: 8, 0x66: 12}
                if e in m:
                    out.append(m[e])
                elif 0x30 <= e <= 0x37:
                    v = e - 0x30
                    for _ in range(2):
                        if self.i < len(s) and 0x30 <= s[self.i] <= 0x37:
                            v = v * 8 + s[self.i] - 0x30
                            self.i += 1
                    out.append(v & 255)
                elif e in b"\r\n":
                    if e == 13 and s[self.i:self.i + 1] == b"\n":
                        self.i += 1
                else:
                    out.append(e)
            elif c == 0x28:
                depth += 1
                out.append(c)
            elif c == 0x29:
                depth -= 1
                if depth == 0:
                    break
                out.append(c)
            else:
                out.append(c)
        return bytes(out)


class Pdf:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.offs: dict[int, int] = {}
        for m in re.finditer(rb"(?m)^(\d+) (\d+) obj\b", data):
            self.offs[int(m.group(1))] = m.end()
        self.cache: dict[int, object] = {}
        tr = data.rfind(b"trailer")
        self.trailer = Lexer(data, tr + 7).value() if tr >= 0 else {}

    def get(self, n: int):
        if n not in self.cache:
            if n not in self.offs:
                self.cache[n] = None
            else:
                lx = Lexer(self.data, self.offs[n])
                v = lx.value()
                lx.skip()
                if isinstance(v, dict) and self.data[lx.i:lx.i + 6] == b"stream":
                    i = lx.i + 6
                    if self.data[i:i + 2] == b"\r\n":
                        i += 2
                    elif self.data[i:i + 1] in (b"\n", b"\r"):
                        i += 1
                    ln = self.res(v.get("Length"))
                    v = Stream(v, self.data[i:i + ln])
                self.cache[n] = v
        return self.cache[n]

    def res(self, v):
        while isinstance(v, Ref):
            v = self.get(v.n)
        return v

    def root(self) -> dict:
        return self.res(self.trailer["Root"])

    def page(self, index: int = 0) -> dict:
        """The index-th leaf of the page tree, with inherited attributes folded in."""
        out: list = []

        def walk(node, inh):
            node = self.res(node)
            inh = dict(inh)
            for k in ("Resources", "MediaBox", "CropBox", "Rotate"):
                if k in node:
                    inh[k] = node[k]
            if node.get("Type") == "Pages" or "Kids" in node:
                for k in self.res(node["Kids"]):
                    walk(k, inh)
            else:
                d = dict(inh)
                d.update(node)
                out.append(d)

        walk(self.root()["Pages"], {})
        return out[index]

    def decoded(self, s: Stream) -> bytes:
        """The stream's bytes with ASCIIHex, ASCII85, RunLength, Flate and LZW-free filter chains undone; image filters
        (DCT, JPX, JBIG2, CCITT) stop the chain and the remaining bytes are returned."""
        return decode_stream(self, s)[0]


def _flt(pdf: Pdf, d: dict) -> list:
    f = pdf.res(d.get("Filter", d.get("F")))
    if f is None:
        return []
    return [pdf.res(x) for x in (f if isinstance(f, list) else [f])]


def decode_stream(pdf: Pdf, s: Stream) -> tuple[bytes, str | None]:
    """(bytes, name of the first filter that could not be undone or None)."""
    data = s.raw
    parms = pdf.res(s.d.get("DecodeParms", s.d.get("DP")))
    plist = parms if isinstance(parms, list) else [parms] * 8
    for k, f in enumerate(_flt(pdf, s.d)):
        f = str(f)
        pr = pdf.res(plist[k]) if k < len(plist) else None
        if f in ("FlateDecode", "Fl"):
            data = zlib.decompress(data)
            data = predictor(pdf, data, pr)
        elif f in ("ASCIIHexDecode", "AHx"):
            h = re.sub(rb"[\s]", b"", data.split(b">")[0])
            if len(h) % 2:
                h += b"0"
            data = bytes.fromhex(h.decode())
        elif f in ("ASCII85Decode", "A85"):
            import base64
            t = data.strip()
            if t.startswith(b"<~"):
                t = t[2:]
            t = t.split(b"~>")[0]
            data = base64.a85decode(t, adobe=False)
        elif f in ("RunLengthDecode", "RL"):
            out, i = bytearray(), 0
            while i < len(data):
                n = data[i]
                i += 1
                if n == 128:
                    break
                if n < 128:
                    out += data[i:i + n + 1]
                    i += n + 1
                else:
                    out += data[i:i + 1] * (257 - n)
                    i += 1
            data = bytes(out)
        else:
            return data, f
    return data, None


def predictor(pdf: Pdf, data: bytes, pr) -> bytes:
    pr = pdf.res(pr) if pr is not None else None
    if not isinstance(pr, dict):
        return data
    p = pdf.res(pr.get("Predictor", 1))
    if p is None or p < 10:
        return data
    cols = pdf.res(pr.get("Columns", 1))
    colors = pdf.res(pr.get("Colors", 1))
    bpc = pdf.res(pr.get("BitsPerComponent", 8))
    rb = (cols * colors * bpc + 7) // 8
    bpp = max(1, colors * bpc // 8)
    out = bytearray()
    prev = bytearray(rb)
    for r in range(0, len(data), rb + 1):
        f = data[r]
        row = bytearray(data[r + 1:r + 1 + rb])
        for i in range(len(row)):
            a = row[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if f == 1:
                row[i] = (row[i] + a) & 255
            elif f == 2:
                row[i] = (row[i] + b) & 255
            elif f == 3:
                row[i] = (row[i] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pp = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                row[i] = (row[i] + pp) & 255
        out += row
        prev = row
    return bytes(out)


def content_tokens(data: bytes):
    """Yield (operator, operands) from a content stream; inline images come as ("BI", [dict, bytes])."""
    lx = Lexer(data)
    ops: list = []
    n_run = re.compile(rb"(?:n[\x00\t\n\x0c\r ])+")
    while True:
        # A long run of `n` (end the path without painting) is read in one step: it changes nothing, and the operator-count
        # limit cases hold millions of them.
        if not ops:
            lx.skip()
            m = n_run.match(data, lx.i)
            if m and m.end() - m.start() >= 16:
                yield "nrun", [(m.end() - m.start()) // 2]
                lx.i = m.end()
                continue
        t = lx.value()
        if t is None and lx.i >= len(data):
            break
        if isinstance(t, Op):
            if t == "BI":
                d = {}
                while True:
                    k = lx.token()
                    if isinstance(k, Op) and k == "ID":
                        break
                    if k is None:
                        break
                    d[str(k)] = lx.value()
                # One white-space byte follows ID; the data runs to the EI that stands between white space.
                i = lx.i + 1
                known = _inline_length(d)
                if known is not None and re.match(rb"[\x00\t\n\x0c\r ]*EI(?=[\x00\t\n\x0c\r ]|$)", data[i + known:]):
                    m = re.compile(rb"[\x00\t\n\x0c\r ]*EI").match(data, i + known)
                    yield "BI", [d, data[i:i + known]]
                    lx.i = m.end()
                    ops = []
                    continue
                m = re.compile(rb"[\x00\t\n\x0c\r ]EI(?=[\x00\t\n\x0c\r ]|$)").search(data, i)
                end = m.start() if m else len(data)
                yield "BI", [d, data[i:end]]
                lx.i = m.end() if m else len(data)
                ops = []
                continue
            yield str(t), ops
            ops = []
        else:
            ops.append(t)


def _inline_length(d: dict):
    """The data length of an unfiltered inline image whose layout is known (8.9.7: a reader may rely on it)."""
    if "F" in d or "Filter" in d:
        return None
    try:
        w, h = int(d.get("W", d.get("Width"))), int(d.get("H", d.get("Height")))
        if d.get("IM", d.get("ImageMask")) is True:
            n, bpc = 1, 1
        else:
            bpc = int(d.get("BPC", d.get("BitsPerComponent")))
            cs = d.get("CS", d.get("ColorSpace"))
            if isinstance(cs, list):
                cs = cs[0]
            n = {"G": 1, "DeviceGray": 1, "RGB": 3, "DeviceRGB": 3, "CMYK": 4, "DeviceCMYK": 4, "I": 1, "Indexed": 1}[str(cs)]
        return h * ((w * n * bpc + 7) // 8)
    except (TypeError, KeyError, ValueError):
        return None
