"""Building blocks for the hostile files of the `safety` suite (docs/suite-safety.md).

Unlike the generators that carry ground truth, these files have none: the only judgement is survival. So the builder is
small and sloppy on purpose: objects are written as given, the cross-reference table is correct unless a case says
otherwise, and a stream's `/Length` is the real length unless a case overrides it.
"""

from __future__ import annotations

import struct
import zlib

from .casegen import Spec

HDR = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n"
ID = b"[<0123456789abcdef0123456789abcdef><0123456789abcdef0123456789abcdef>]"

REFS_SAFE = ["onepdf-csharp docs/repair.md ('Limits checked while reading'): every input is hostile, so no crash or hang, "
             "no page over 10 s and peak memory under 1 GiB (the family's security design)"]


def b(x) -> bytes:
    return x if isinstance(x, (bytes, bytearray)) else str(x).encode("latin-1")


def flate(data: bytes, level: int = 9) -> bytes:
    return zlib.compress(data, level)


class P:
    """A set of objects written in number order, then a classic cross-reference table and trailer."""

    def __init__(self):
        self.o: dict[int, bytes] = {}

    def add(self, n: int, body) -> "P":
        self.o[n] = b(body)
        return self

    def stream(self, n: int, d, data: bytes, length=None, z: bool = False) -> "P":
        """`d` is dictionary entries as text (no brackets). `z` Flate-compresses the data and adds the filter."""
        if z:
            data = flate(data)
            d = (b(d) + b" /Filter /FlateDecode")
        ln = len(data) if length is None else length
        self.o[n] = b"<<" + b(d) + b" /Length " + b(ln) + b">>\nstream\n" + data + b"\nendstream"
        return self

    def build(self, root: int = 1, trailer: bytes = b"", size: int | None = None, xref: bool = True, tail: bytes = b"") -> bytes:
        out = bytearray(HDR)
        offs = {}
        for n in sorted(self.o):
            offs[n] = len(out)
            out += f"{n} 0 obj\n".encode() + self.o[n] + b"\nendobj\n"
        top = max(self.o) + 1 if self.o else 1
        size = top if size is None else size
        if xref:
            pos = len(out)
            out += b"xref\n0 " + b(top) + b"\n0000000000 65535 f \n"
            for n in range(1, top):
                if n in offs:
                    out += f"{offs[n]:010d} 00000 n \n".encode()
                else:
                    out += b"0000000000 65535 f \n"
            out += b"trailer\n<</Size " + b(size) + b" /Root " + b(root) + b" 0 R /ID " + ID + b" " + b(trailer) + b">>\n"
            out += b"startxref\n" + b(pos) + b"\n%%EOF\n"
        else:
            out += b"trailer\n<</Root " + b(root) + b" 0 R>>\n"
        return bytes(out) + tail

    def build_objstm(self, packed: set[int], extra_trailer: bytes = b"", per_stream: int = 1 << 30) -> bytes:
        """Objects in `packed` go into object streams (numbers above every object); the rest stay plain; the
        cross-reference data is a stream. Used where the point is a very large object count in a small file."""
        out = bytearray(HDR)
        entries: dict[int, tuple] = {}
        for n in sorted(self.o):
            if n not in packed:
                entries[n] = (1, len(out), 0)
                out += f"{n} 0 obj\n".encode() + self.o[n] + b"\nendobj\n"
        nums = sorted(packed)
        nxt = max(self.o) + 1
        groups = [nums[i:i + per_stream] for i in range(0, len(nums), per_stream)] or [[]]
        for g in groups:
            sn = nxt
            nxt += 1
            head, body = bytearray(), bytearray()
            for idx, n in enumerate(g):
                head += f"{n} {len(body)} ".encode()
                body += self.o[n] + b"\n"
                entries[n] = (2, sn, idx)
            data = flate(bytes(head) + bytes(body))
            entries[sn] = (1, len(out), 0)
            out += f"{sn} 0 obj\n<</Type/ObjStm/N {len(g)}/First {len(head)}/Filter/FlateDecode/Length {len(data)}>>\nstream\n".encode()
            out += data + b"\nendstream\nendobj\n"
        xn = nxt
        entries[xn] = (1, len(out), 0)
        rows = bytearray()
        for n in range(xn + 1):
            t, a, c = entries.get(n, (0, 0, 0))
            rows += struct.pack(">BII", t, a, c)
        data = flate(bytes(rows))
        out += (f"{xn} 0 obj\n<</Type/XRef/Size {xn + 1}/W[1 4 4]/Root 1 0 R/ID ".encode() + ID + b" " + b(extra_trailer) +
                f"/Filter/FlateDecode/Length {len(data)}>>\nstream\n".encode() + data + b"\nendstream\nendobj\n")
        out += f"startxref\n{entries[xn][1]}\n%%EOF\n".encode()
        return bytes(out)


def skeleton(content: bytes = b"", res: bytes = b"", page_extra: bytes = b"", cat_extra: bytes = b"", z: bool = True,
             font: bool = True) -> P:
    """Catalog 1, page tree 2, one page 3, its content 4, Helvetica 5."""
    p = P()
    p.add(1, b"<</Type/Catalog/Pages 2 0 R " + cat_extra + b">>")
    p.add(2, b"<</Type/Pages/Kids[3 0 R]/Count 1>>")
    fonts = b"/Font<</F1 5 0 R>>" if font else b""
    p.add(3, b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<<" + fonts + res + b">>" + page_extra + b">>")
    p.stream(4, b"", content, z=z)
    p.add(5, b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>")
    return p


def hexs(data: bytes) -> bytes:
    return b"<" + data.hex().encode() + b">"


def spec(group: str, name: str, data: bytes, attack: str, refs, want: dict | None = None, args: dict | None = None,
         limits: dict | None = None, gen: str = "tools/gen/safety_*.py") -> Spec:
    w = {"errors": ["format", "limit"]}
    w.update(want or {})
    op = {"limits": limits} if limits else {}
    return Spec(id=f"own:safety/{group}/{name}", suite="safety", refs=list(refs) + REFS_SAFE, expect={"survive": w},
                args=dict(args or {}), op="survive", files={"input.pdf": data}, requires=["survive"],
                provenance={"generator": gen + ": a file built to stress one path of the read pipeline; it has no expected content",
                            "attack": attack,
                            "witness": "none: the case judges survival (time, memory and the kind of error), never content"},
                operation_extra=op)


# --- a tiny DER encoder, for the malformed signature containers --------------------------------------------------------

def der(tag: int, body: bytes) -> bytes:
    n = len(body)
    if n < 128:
        ln = bytes([n])
    else:
        nb = n.to_bytes((n.bit_length() + 7) // 8, "big")
        ln = bytes([0x80 | len(nb)]) + nb
    return bytes([tag]) + ln + body


def oid(dotted: str) -> bytes:
    a = [int(x) for x in dotted.split(".")]
    body = bytearray([a[0] * 40 + a[1]])
    for v in a[2:]:
        chunk = [v & 0x7F]
        v >>= 7
        while v:
            chunk.append(0x80 | (v & 0x7F))
            v >>= 7
        body += bytes(reversed(chunk))
    return der(0x06, bytes(body))


def seq(*parts: bytes) -> bytes:
    return der(0x30, b"".join(parts))


def sset(*parts: bytes) -> bytes:
    return der(0x31, b"".join(parts))


def integer(v: int) -> bytes:
    return der(0x02, v.to_bytes(max(1, (v.bit_length() + 8) // 8), "big", signed=True))


def flate_zeros(n: int, byte: int = 0) -> bytes:
    """Flate data that inflates to `n` copies of one byte, built in chunks so the generator itself stays small."""
    c = zlib.compressobj(9)
    chunk = bytes([byte]) * (1 << 20)
    out = bytearray()
    left = n
    while left > 0:
        k = min(left, len(chunk))
        out += c.compress(chunk[:k])
        left -= k
    out += c.flush()
    return bytes(out)
