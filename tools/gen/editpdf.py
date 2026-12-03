"""Small documents for the forms and annotate suites: a classic cross-reference table, a fixed `/ID`, every object written
as PDF syntax by the caller. Nothing here is random, so the files are the same on every run."""

from __future__ import annotations

import zlib

ID = "<4B49544B49544B49544B49544B49544B>"


class Pdf:
    def __init__(self, version: str = "1.7"):
        self.version = version
        self.objs: dict[int, bytes] = {}
        self.next = 1

    def reserve(self) -> int:
        n = self.next
        self.next += 1
        return n

    def set(self, n: int, body) -> int:
        self.objs[n] = body.encode("latin-1") if isinstance(body, str) else body
        return n

    def add(self, body) -> int:
        return self.set(self.reserve(), body)

    def stream(self, dict_body: str, data: bytes | str, n: int | None = None, flate: bool = False) -> int:
        if isinstance(data, str):
            data = data.encode("latin-1")
        extra = ""
        if flate:
            data = zlib.compress(data, 9)
            extra = "/Filter /FlateDecode "
        n = self.reserve() if n is None else n
        return self.set(n, f"<< {dict_body} {extra}/Length {len(data)} >>\nstream\n".encode("latin-1") + data + b"\nendstream")

    def finish(self, root: int, info: int | None = None, id_hex: str = ID) -> bytes:
        out = bytearray(f"%PDF-{self.version}\n%\xe2\xe3\xcf\xd3\n".encode("latin-1"))
        offsets = {}
        for n in sorted(self.objs):
            offsets[n] = len(out)
            out += f"{n} 0 obj\n".encode() + self.objs[n] + b"\nendobj\n"
        size = max(self.objs) + 1
        xref = len(out)
        out += f"xref\n0 {size}\n".encode() + b"0000000000 65535 f \n"
        for n in range(1, size):
            out += (f"{offsets[n]:010d} 00000 n \n" if n in offsets else "0000000000 00000 f \n").encode()
        trailer = f"trailer\n<< /Size {size} /Root {root} 0 R" + (f" /Info {info} 0 R" if info else "") + f" /ID [{id_hex} {id_hex}] >>\nstartxref\n{xref}\n%%EOF\n"
        out += trailer.encode()
        return bytes(out)


def size_of(pdf: bytes) -> int:
    """`/Size` of the file: the first object number a later revision may use."""
    import re
    return int(re.findall(rb"/Size (\d+)", pdf)[-1])
