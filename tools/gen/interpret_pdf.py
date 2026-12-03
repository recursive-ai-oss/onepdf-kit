"""A small PDF writer for the interpretation cases: every object is spelled out by the case, so the bytes are known."""

from __future__ import annotations

import zlib


class Pdf:
    """Objects are numbered from 5; 1 is the catalog, 2 the page tree, 3 the page, 4 its content stream."""

    def __init__(self, content: bytes | str = b"", resources: str = "", media: str = "0 0 200 200", page_extra: str = "",
                 catalog_extra: str = "", version: str = "1.7") -> None:
        self.objs: dict[int, bytes] = {}
        self.next = 5
        self.version = version
        self.media = media
        self.resources = resources
        self.page_extra = page_extra
        self.catalog_extra = catalog_extra
        self.content = content.encode("latin-1") if isinstance(content, str) else content
        self.contents = None        # object numbers of a /Contents array, when the page has several streams

    def add(self, body: bytes | str) -> int:
        n = self.next
        self.next += 1
        self.objs[n] = body.encode("latin-1") if isinstance(body, str) else body
        return n

    def reserve(self) -> int:
        n = self.next
        self.next += 1
        return n

    def put(self, n: int, body: bytes | str) -> int:
        self.objs[n] = body.encode("latin-1") if isinstance(body, str) else body
        return n

    def stream(self, dict_body: str, data: bytes | str, flate: bool = False, number: int | None = None) -> int:
        """A stream object; `dict_body` is the entries between << and >> (no /Length)."""
        raw = data.encode("latin-1") if isinstance(data, str) else data
        if dict_body and not dict_body.startswith("/"):
            dict_body = "/" + dict_body
        if flate:
            raw = zlib.compress(raw, 9)
            dict_body += " /Filter /FlateDecode"
        body = f"<< {dict_body} /Length {len(raw)} >>\nstream\n".encode("latin-1") + raw + b"\nendstream"
        return self.put(number, body) if number else self.add(body)

    def _contents(self) -> str:
        return "[" + " ".join(f"{n} 0 R" for n in self.contents) + "]" if self.contents else "4 0 R"

    def finish(self) -> bytes:
        objs = dict(self.objs)
        objs[1] = f"<< /Type /Catalog /Pages 2 0 R {self.catalog_extra} >>".encode()
        objs[2] = b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>"
        objs[3] = f"<< /Type /Page /Parent 2 0 R /MediaBox [{self.media}] /Contents {self._contents()} /Resources << {self.resources} >> {self.page_extra} >>".encode("latin-1")
        c = self.content
        objs[4] = b"<< /Length %d >>\nstream\n" % len(c) + c + b"\nendstream"
        out = f"%PDF-{self.version}\n%\xe2\xe3\xcf\xd3\n".encode("latin-1")
        offs = {}
        top = max(objs) + 1
        for n in range(1, top):
            if n in objs:
                offs[n] = len(out)
                out += b"%d 0 obj\n" % n + objs[n] + b"\nendobj\n"
        x = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % top
        for n in range(1, top):
            out += (b"%010d 00000 n \n" % offs[n]) if n in offs else b"0000000000 65535 f \n"
        out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (top, x)
        return out
