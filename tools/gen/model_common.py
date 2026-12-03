"""Shared helpers of the `model` case modules: a small document skeleton, text strings and dates, and the
step that turns a built file plus its model truth into a case."""

from __future__ import annotations

import datetime as dt
import hashlib
import zlib

from .casegen import Spec
from .common import tags
from .pdfb import Doc, N, S, Ref, D, Rl, Dm  # noqa: F401

PROV = {"generator": "tools/gen/model_*.py (every object is chosen by the generator, and the expected model is what the "
                     "generator put in, read through the clause named in refs)",
        "witness": "qpdf 12.4.2 and pypdfium2 5.9.0 read the same bytes (build.py --witness, tools/gen/model_witness.py)"}

# case id -> what the witness run compares (filled by `case`)
WIT: dict[str, dict] = {}

PAGE = "ISO 32000-2 7.7.3 (page tree)"
BOXES = "ISO 32000-2 14.11.2 (page boundaries)"


def Tp(text: str) -> dict:
    """A text string in PDFDocEncoding (ASCII subset, ISO 32000-2 7.9.2.2)."""
    return S(text.encode("ascii"))


def Tu(text: str) -> dict:
    """A text string as UTF-16BE with a byte-order mark."""
    return S(b"\xfe\xff" + text.encode("utf-16-be"))


def Tu8(text: str) -> dict:
    """A text string as UTF-8 with a byte-order mark (PDF 2.0)."""
    return S(b"\xef\xbb\xbf" + text.encode("utf-8"))


def pdfdate(d: dt.datetime, style: str = "plus") -> bytes:
    """`D:YYYYMMDDHHmmSSOHH'mm` (7.9.4); style `plus` writes the offset with apostrophes, `z` writes Z."""
    s = d.strftime("D:%Y%m%d%H%M%S")
    off = d.utcoffset()
    if style == "z" or off is None or off == dt.timedelta(0):
        return (s + "Z").encode()
    mins = int(off.total_seconds() // 60)
    sign = "+" if mins >= 0 else "-"
    mins = abs(mins)
    return f"{s}{sign}{mins // 60:02d}'{mins % 60:02d}".encode()


def utc(d: dt.datetime) -> str:
    return d.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def tz(h: int, m: int = 0) -> dt.timezone:
    return dt.timezone(dt.timedelta(hours=h, minutes=m) if h >= 0 else -dt.timedelta(hours=-h, minutes=m))


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def digest(b: bytes) -> dict:
    return {"length": len(b), "sha256": sha(b)}


def flate(b: bytes) -> bytes:
    return zlib.compress(b, 9)


def rect(l, b, r, t) -> list:
    return [l, b, r, t]


def arr(*xs) -> list:
    return list(xs)


MEDIA = [0, 0, 200, 200]


def fix(v):
    """Python floats become PDF reals; lists and dictionaries are walked."""
    if isinstance(v, float):
        return Rl(v)
    if isinstance(v, list):
        return [fix(x) for x in v]
    if isinstance(v, dict):
        if "real" in v or "string" in v or "name" in v or "ref" in v:
            return v
        return {k: fix(x) for k, x in v.items()}
    return v


class Skel:
    """Catalog 1, page-tree root 2, pages 3.., extras from the numbers the caller picks."""

    def __init__(self, pages=None, catalog=None, root_pages=None, version="1.7", info=None):
        self.pages = [dict(p) for p in (pages if pages is not None else [{}])]
        self.catalog = dict(catalog or {})
        self.root_pages = dict(root_pages or {})
        self.objs: dict[int, object] = {}
        self.streams: dict[int, tuple] = {}
        self.version = version
        self.info = info
        self.raw_objs: dict[int, tuple] = {}
        self.page_node_objs: dict[int, object] = {}   # replaces the flat page tree: number -> dict value

    def put(self, n: int, v):
        self.objs[n] = v
        return Ref(n)

    def stream(self, n: int, d: dict, raw: bytes, decoded: bytes | None = None, filters=None):
        self.streams[n] = (d, raw, decoded, filters)
        return Ref(n)

    def build(self) -> bytes:
        doc = Doc(self.version)
        self.pages, self.catalog, self.root_pages = fix(self.pages), fix(self.catalog), fix(self.root_pages)
        self.objs = {n: fix(v) for n, v in self.objs.items()}
        self.streams = {n: (fix(d), r, dc, f) for n, (d, r, dc, f) in self.streams.items()}
        self.page_node_objs = {n: fix(v) for n, v in self.page_node_objs.items()}
        kids = []
        for i, p in enumerate(self.pages):
            n = 3 + i
            kids.append(Ref(n))
        cat = {"Type": N("Catalog"), "Pages": Ref(2)}
        cat.update(self.catalog)
        doc.put(1, 0, Dm(cat))
        if not self.page_node_objs:
            node = {"Type": N("Pages"), "Kids": kids, "Count": len(self.pages)}
            node.update(self.root_pages)
            doc.put(2, 0, Dm(node))
            for i, p in enumerate(self.pages):
                d = {"Type": N("Page"), "Parent": Ref(2)}
                if "Resources" not in p and "Resources" not in self.root_pages:
                    d["Resources"] = D()   # required on every page, inheritable (7.7.3.3)
                d.update(p)
                doc.put(3 + i, 0, Dm({k: v for k, v in d.items() if v is not None}))
        else:
            for n, v in self.page_node_objs.items():
                doc.put(n, 0, v)
        allnums = sorted(set(self.objs) | set(self.streams))
        for n in allnums:
            if n in self.streams:
                d, raw, decoded, filters = self.streams[n]
                doc.put_stream(n, 0, d, raw, decoded, filters)
            else:
                doc.put(n, 0, self.objs[n])
        doc.xref_table(root=1, info=self.info, page_count=len(self.pages))
        return doc.finish()


def case(cid: str, pdf: bytes, view: str, model: dict, rows: list[str], refs: list[str], args: dict | None = None,
         witness: dict | None = None, provenance: dict | None = None) -> Spec:
    a = {"view": view}
    a.update(args or {})
    if witness is not None:
        WIT[cid] = dict(witness, view=view)
    return Spec(id=cid, suite="model", refs=refs, expect={"status": "ok", "model": model}, args=a, op="model",
                files={"input.pdf": pdf}, tags=tags(*rows), requires=["model"], provenance=provenance or dict(PROV))


def rect_case(cid: str, model: dict, rows: list[str], refs: list[str], args: dict, view: str = "rect") -> Spec:
    return Spec(id=cid, suite="model", refs=refs, expect={"status": "ok", "model": model}, args={"view": view, **args},
                op="model", files={}, tags=tags(*rows), requires=["model"],
                provenance={"generator": "tools/gen/model_pages.py (rectangles chosen by the generator; the answer is the arithmetic of ISO 32000-2 7.9.5)",
                            "witness": "none (arithmetic on the values given)"})
