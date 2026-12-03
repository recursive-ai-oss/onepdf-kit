"""A small PDF writer for the `extract` suite: every byte is chosen here, and the text of every glyph is known
by construction (the author states which Unicode value each code stands for)."""

from __future__ import annotations

import zlib


class Raw(bytes):
    """Bytes written as they are."""


class Ref:
    def __init__(self, n: int):
        self.n = n


class Name(str):
    """A PDF name (written `/Name`)."""


def num(x) -> bytes:
    if isinstance(x, int):
        return str(x).encode()
    s = f"{x:.6f}".rstrip("0").rstrip(".")
    return (s if s not in ("", "-0") else "0").encode()


def pt(v) -> bytes:
    """A Python value as PDF syntax: dict, list, int, float, bool, Name, Ref, bytes (hex string), Raw."""
    if isinstance(v, Raw):
        return bytes(v)
    if v is True:
        return b"true"
    if v is False:
        return b"false"
    if isinstance(v, Ref):
        return f"{v.n} 0 R".encode()
    if isinstance(v, Name):
        return b"/" + bytes(v, "latin-1")
    if isinstance(v, (int, float)):
        return num(v)
    if isinstance(v, (bytes, bytearray)):
        return b"<" + bytes(v).hex().upper().encode() + b">"
    if isinstance(v, str):
        # Plain text strings are PDFDocEncoding-safe ASCII; written as hex to avoid any escaping.
        return b"<" + v.encode("latin-1").hex().upper().encode() + b">"
    if isinstance(v, (list, tuple)):
        return b"[" + b" ".join(pt(x) for x in v) + b"]"
    if isinstance(v, dict):
        return b"<<" + b" ".join(b"/" + k.encode("latin-1") + b" " + pt(x) for k, x in v.items()) + b">>"
    raise TypeError(f"cannot write {type(v)}")


def utf16(s: str) -> bytes:
    """A PDF text string in UTF-16BE with a byte-order mark (ISO 32000-2 7.9.2.2)."""
    return b"\xfe\xff" + s.encode("utf-16-be")


class Pdf:
    """Objects numbered in the order they are added; classic cross-reference table; no compression unless asked."""

    def __init__(self, version: str = "1.7"):
        self.version = version
        self.bodies: list[bytes | None] = [None]
        self.fonts: dict[str, int] = {}

    def reserve(self) -> int:
        self.bodies.append(None)
        return len(self.bodies) - 1

    def set(self, n: int, body) -> int:
        self.bodies[n] = body if isinstance(body, bytes) else pt(body)
        return n

    def add(self, body) -> int:
        return self.set(self.reserve(), body)

    def stream(self, d: dict, data: bytes, flate: bool = False, n: int | None = None) -> int:
        d = dict(d)
        if flate:
            data = zlib.compress(data, 9)
            d["Filter"] = Name("FlateDecode")
        d["Length"] = len(data)
        body = pt(d) + b"\nstream\n" + data + b"\nendstream"
        return self.set(self.reserve() if n is None else n, body)

    def finish(self, root: int, trailer_extra: dict | None = None) -> bytes:
        out = bytearray(b"%PDF-" + self.version.encode() + b"\n%\xe2\xe3\xcf\xd3\n")
        offs = [0] * len(self.bodies)
        for n in range(1, len(self.bodies)):
            body = self.bodies[n]
            if body is None:
                raise ValueError(f"object {n} was reserved and never set")
            offs[n] = len(out)
            out += f"{n} 0 obj\n".encode() + body + b"\nendobj\n"
        xref = len(out)
        out += f"xref\n0 {len(self.bodies)}\n".encode() + b"0000000000 65535 f \n"
        for n in range(1, len(self.bodies)):
            out += f"{offs[n]:010d} 00000 n \n".encode()
        t = {"Size": len(self.bodies), "Root": Ref(root)}
        t.update(trailer_extra or {})
        out += b"trailer\n" + pt(t) + f"\nstartxref\n{xref}\n%%EOF\n".encode()
        return bytes(out)


def cmap_to_unicode(entries: dict[int, str], width: int = 1, ranges: list | None = None, style: str = "char") -> bytes:
    """A ToUnicode CMap (ISO 32000-2 9.10.3; Adobe Technote 5411) mapping `width`-byte codes to text.

    `style` is `char` (one beginbfchar entry per code), `range` (consecutive codes with consecutive targets are
    folded into beginbfrange entries) or `array` (every range written with an array of destinations)."""
    def hx(code: int) -> str:
        return f"{code:0{2 * width}X}"

    def dst(s: str) -> str:
        return s.encode("utf-16-be", "surrogatepass").hex().upper()

    lines = ["/CIDInit /ProcSet findresource begin", "12 dict begin", "begincmap", "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
             "/CMapName /Adobe-Identity-UCS def", "/CMapType 2 def", "1 begincodespacerange", f"<{'00' * width}> <{'FF' * width}>", "endcodespacerange"]
    codes = sorted(entries)
    if style == "char":
        for i in range(0, len(codes), 100):
            chunk = codes[i:i + 100]
            lines.append(f"{len(chunk)} beginbfchar")
            lines += [f"<{hx(c)}> <{dst(entries[c])}>" for c in chunk]
            lines.append("endbfchar")
    else:
        # runs of consecutive codes whose single-code-point targets are consecutive
        runs: list[list[int]] = []
        for c in codes:
            t = entries[c]
            if runs and c == runs[-1][-1] + 1 and len(t) == 1 and len(entries[runs[-1][-1]]) == 1 and ord(t) == ord(entries[runs[-1][-1]]) + 1 and style == "range":
                runs[-1].append(c)
            else:
                runs.append([c])
        lines.append(f"{len(runs)} beginbfrange")
        for r in runs:
            if style == "range":
                lines.append(f"<{hx(r[0])}> <{hx(r[-1])}> <{dst(entries[r[0]])}>")
            else:
                lines.append(f"<{hx(r[0])}> <{hx(r[-1])}> [" + " ".join(f"<{dst(entries[c])}>" for c in r) + "]")
        lines.append("endbfrange")
    for lo, hi, text in (ranges or []):
        lines.append("1 beginbfrange")
        lines.append(f"<{hx(lo)}> <{hx(hi)}> <{dst(text)}>")
        lines.append("endbfrange")
    lines += ["endcmap", "CMapName currentdict /CMap defineresource pop", "end", "end"]
    return ("\n".join(lines) + "\n").encode("ascii")
