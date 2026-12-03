"""Reading a saved document back for the operations that edit one (`form_edit`, `annot_edit`).

An editing library's answer is bytes, so the kit judges what independent readers find in them:

* `qpdf --check` and `qpdf --json` give the objects, the form field tree, the annotations and the decoded streams;
* `pdftotext` and pdfium (pypdfium2) give the text of every page.

Nothing here looks at how a library wrote the file except through those readers. Expectations are construction,
the specification's rules and the readers' own readings (docs/suite-forms.md, docs/suite-annotate.md).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .cases import ROOT


class ToolMissing(Exception):
    pass


def cache_dir() -> Path:
    return Path(os.environ.get("KIT_CACHE") or ROOT / "out" / "cache")


def qpdf_path() -> str:
    p = cache_dir() / "tools" / "qpdf" / "qpdf"
    if p.exists():
        return str(p)
    found = shutil.which("qpdf")
    if found:
        return found
    raise ToolMissing("qpdf is not installed: run tools/fetch-tools.sh (docs/running.md)")


def _file(data: bytes):
    t = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR"))
    p = Path(t.name) / "in.pdf"
    p.write_bytes(data)
    return t, str(p)


_CHECKS: dict = {}
_TEXTS: dict = {}
_PDFIUM: dict = {}


def qpdf_check(pdf: bytes) -> tuple[int, str]:
    key = hashlib.sha256(pdf).hexdigest()
    if key not in _CHECKS:
        _CHECKS[key] = _qpdf_check(pdf)
    return _CHECKS[key]


def _qpdf_check(pdf: bytes) -> tuple[int, str]:
    t, p = _file(pdf)
    with t:
        r = subprocess.run([qpdf_path(), "--check", p], capture_output=True)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


_CACHE: dict = {}


def qpdf_json(pdf: bytes, decode: bool = True) -> dict:
    """`qpdf --json=2` of the file with stream data inline, generalised-decoded (or as stored with `decode=False`)."""
    key = (hashlib.sha256(pdf).hexdigest(), decode)
    if key in _CACHE:
        return _CACHE[key]
    t, p = _file(pdf)
    with t:
        cmd = [qpdf_path(), "--json=2", "--json-key=qpdf", "--json-stream-data=inline", f"--decode-level={'generalized' if decode else 'none'}",
               "--warning-exit-0", p]
        r = subprocess.run(cmd, capture_output=True)
        if r.returncode not in (0, 3):
            raise RuntimeError(f"qpdf could not read the file ({r.returncode}): {r.stderr.decode('utf-8', 'replace')[:300]}")
        # qpdf writes a number as the file spelled it (`+1`, `.5`, `-.5`), which is not JSON.
        text = re.sub(rb'(?m)^(\s*"value": |\s+)([+-]?)(\.\d)', lambda m: m.group(1) + (b"-" if m.group(2) == b"-" else b"") + b"0" + m.group(3), r.stdout)
        text = re.sub(rb'(?m)^(\s*"value": |\s+)\+(?=\d)', rb"\1", text)
        try:
            j = json.loads(text)
        except ValueError as e:
            raise RuntimeError(f"qpdf output is not JSON: {e}") from None
    _CACHE[key] = j
    return j


def pdftotext_pages(pdf: bytes) -> list[str]:
    key = hashlib.sha256(pdf).hexdigest()
    if key not in _TEXTS:
        _TEXTS[key] = _pdftotext_pages(pdf)
    return _TEXTS[key]


def _pdftotext_pages(pdf: bytes) -> list[str]:
    exe = shutil.which("pdftotext")
    if not exe:
        raise ToolMissing("pdftotext is not installed (poppler-utils)")
    t, p = _file(pdf)
    with t:
        r = subprocess.run([exe, "-enc", "UTF-8", p, "-"], capture_output=True)
        if r.returncode:
            raise RuntimeError("pdftotext could not read the file: " + r.stderr.decode("utf-8", "replace")[:200])
        return [" ".join(x.split()) for x in r.stdout.decode("utf-8", "replace").split("\f")][:-1] or [""]


# Runs inside the pypdfium2 venv. API per https://pypdfium2.readthedocs.io/en/stable/python_api.html:
# PdfDocument (len, indexing), PdfPage.get_size/get_textpage/render, PdfBitmap.to_pil,
# PdfTextPage.get_text_range/search/get_charbox, PdfTextSearcher.get_next.
PDFIUM_SCRIPT = r"""
import json, sys
import pypdfium2 as pdfium

req = json.loads(sys.argv[2])
doc = pdfium.PdfDocument(sys.argv[1])
out = {"text": [], "samples": [], "search": []}

for i in range(len(doc)):
    out["text"].append(doc[i].get_textpage().get_text_range())

# Sample points are PDF points with the origin bottom-left; the bitmap's origin is top-left,
# and at scale 1 one bitmap pixel is one point.
renders = {}
for page, x, y in req.get("samples", []):
    if page not in renders:
        pg = doc[page]
        renders[page] = (pg.render(scale=1).to_pil().convert("RGB"), pg.get_size()[1])
    img, height = renders[page]
    px = min(max(int(x), 0), img.width - 1)
    py = min(max(int(round(height - y)), 0), img.height - 1)
    out["samples"].append(list(img.getpixel((px, py))))

# search() yields (start index, count) per match; the first match's first character box is l, b, r, t.
for page, needle in req.get("search", []):
    tp = doc[page].get_textpage()
    hit = tp.search(needle).get_next()
    out["search"].append(None if hit is None else list(tp.get_charbox(hit[0])))

print(json.dumps(out))
"""


def pdfium_run(pdf: bytes, request: dict) -> dict:
    key = (hashlib.sha256(pdf).hexdigest(), json.dumps(request, sort_keys=True))
    if key not in _PDFIUM:
        _PDFIUM[key] = _pdfium_run(pdf, request)
    return _PDFIUM[key]


def _pdfium_run(pdf: bytes, request: dict) -> dict:
    py = cache_dir() / "venv" / "bin" / "python"
    if not py.exists():
        raise ToolMissing("the pypdfium2 venv is not installed: run tools/fetch-tools.sh (docs/running.md)")
    t, p = _file(pdf)
    with t:
        r = subprocess.run([str(py), "-c", PDFIUM_SCRIPT, p, json.dumps(request)], capture_output=True)
        if r.returncode:
            raise RuntimeError("pdfium could not read the file: " + r.stderr.decode("utf-8", "replace")[-300:])
        return json.loads(r.stdout)


def pdfium_pages(pdf: bytes) -> list[str]:
    return [" ".join(x.split()) for x in pdfium_run(pdf, {})["text"]]


REF = re.compile(r"(\d+) (\d+) R")


def text_value(v):
    """A qpdf string (`u:text` or `b:hex`) as text; anything else unchanged."""
    if isinstance(v, str):
        if v.startswith("u:"):
            return v[2:]
        if v.startswith("b:"):
            return bytes.fromhex(v[2:]).decode("latin-1")
    return v


class Reading:
    """One reading of a file by qpdf: objects by number, the trailer, pages, annotations and form fields."""

    def __init__(self, pdf: bytes, decode: bool = True):
        self.pdf = pdf
        self.j = qpdf_json(pdf, decode)
        self.objs: dict[int, dict] = {}
        self.trailer: dict = {}
        for key, ent in self.j["qpdf"][1].items():
            if key == "trailer":
                self.trailer = ent["value"]
                continue
            m = re.fullmatch(r"obj:(\d+) (\d+) R", key)
            if m:
                self.objs[int(m.group(1))] = ent
        self._pages = None

    # -- values --------------------------------------------------------------------------------------
    def deref(self, v):
        for _ in range(64):
            if isinstance(v, str) and REF.fullmatch(v):
                ent = self.objs.get(int(REF.fullmatch(v).group(1)))
                if ent is None:
                    return None
                v = ent["value"] if "value" in ent else {"__stream__": ent["stream"]}
            else:
                break
        return v

    @staticmethod
    def is_stream(v) -> bool:
        return isinstance(v, dict) and "__stream__" in v

    def dict_of(self, v):
        v = self.deref(v)
        if self.is_stream(v):
            return v["__stream__"]["dict"]
        return v if isinstance(v, dict) else None

    def get(self, d, key):
        d = self.dict_of(d)
        return self.deref(d.get("/" + key)) if d else None

    def stream_data(self, v) -> bytes | None:
        v = self.deref(v)
        return base64.b64decode(v["__stream__"]["data"]) if self.is_stream(v) else None

    @staticmethod
    def name(v) -> str | None:
        return v[1:] if isinstance(v, str) and v.startswith("/") else None

    def text(self, d, key):
        v = self.get(d, key)
        return text_value(v) if isinstance(v, str) and not v.startswith("/") else None

    def nums(self, v):
        v = self.deref(v)
        return [float(x) for x in v] if isinstance(v, list) and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v) else None

    def ref_number(self, v) -> int | None:
        m = REF.fullmatch(v) if isinstance(v, str) else None
        return int(m.group(1)) if m else None

    # -- document ------------------------------------------------------------------------------------
    def root(self):
        return self.get(self.trailer, "Root")

    def pages(self) -> list[dict]:
        """Page dictionaries in order, with their object numbers (`number`) and inherited attributes."""
        if self._pages is not None:
            return self._pages
        top = self.root().get("/Pages") if self.root() else None
        out, stack, seen = [], [(top, {})], set()
        while stack:
            ref, inh = stack.pop()
            node = self.dict_of(ref)
            if node is None or (isinstance(ref, str) and ref in seen):
                continue
            if isinstance(ref, str):
                seen.add(ref)
            inh = dict(inh)
            for k in ("Resources", "MediaBox", "CropBox", "Rotate"):
                if "/" + k in node:
                    inh[k] = node["/" + k]
            kids = self.deref(node.get("/Kids"))
            if isinstance(kids, list) and node.get("/Type") != "/Page":
                for k in reversed(kids):
                    stack.append((k, inh))
            else:
                out.append({"ref": ref, "number": self.ref_number(ref), "dict": node, "inherited": inh})
        self._pages = out
        return out

    def page_content(self, i: int) -> bytes:
        """The decoded content of page `i`, its streams joined by a newline."""
        c = self.deref(self.pages()[i]["dict"].get("/Contents"))
        parts = c if isinstance(c, list) else [self.pages()[i]["dict"].get("/Contents")]
        return b"\n".join(self.stream_data(p) or b"" for p in parts)

    def annotations(self, i: int) -> list[dict]:
        """The annotations of page `i`, each `{number, dict}`, in `/Annots` order."""
        arr = self.deref(self.pages()[i]["dict"].get("/Annots"))
        out = []
        for a in arr if isinstance(arr, list) else []:
            d = self.dict_of(a)
            if d is not None:
                out.append({"number": self.ref_number(a), "ref": a, "dict": d})
        return out

    # -- form ----------------------------------------------------------------------------------------
    def acroform(self):
        r = self.root()
        return self.dict_of(r.get("/AcroForm")) if r and "/AcroForm" in r else None

    def fields(self) -> list[dict]:
        """Terminal fields in tree order: `{name, dict, number, widgets: [{number, dict}], inherited}`.

        A field is terminal when none of its kids carries a partial name `/T` (ISO 32000-2 12.7.4.1). Its widgets are its
        kids without `/T`, or the field's own dictionary when it is merged with its widget."""
        af = self.acroform()
        if not af:
            return []
        out = []
        top = self.deref(af.get("/Fields"))
        stack = [(f, "", {}) for f in reversed(top if isinstance(top, list) else [])]
        seen = set()
        while stack:
            ref, prefix, inh = stack.pop()
            d = self.dict_of(ref)
            n = self.ref_number(ref)
            if d is None or (n is not None and n in seen):
                continue
            if n is not None:
                seen.add(n)
            inh = dict(inh)
            for k in ("FT", "Ff", "V", "DV", "MaxLen", "DA", "Q", "Opt"):
                if "/" + k in d:
                    inh[k] = d["/" + k]
            t = d.get("/T")
            name = prefix
            if t is not None:
                tt = text_value(self.deref(t))
                name = tt if not prefix else prefix + "." + tt
            kids = self.deref(d.get("/Kids"))
            kid_dicts = [(k, self.dict_of(k)) for k in kids] if isinstance(kids, list) else []
            fields = [(k, kd) for k, kd in kid_dicts if kd is not None and "/T" in kd]
            if fields:
                for k, kd in reversed(fields):
                    stack.append((k, name, inh))
                continue
            widgets = [{"number": self.ref_number(k), "dict": kd} for k, kd in kid_dicts if kd is not None]
            if not widgets and d.get("/Subtype") == "/Widget":
                widgets = [{"number": n, "dict": d}]
            out.append({"name": name, "dict": d, "number": n, "widgets": widgets, "inherited": inh})
        return out

    def field_value(self, f):
        """`/V` of a field as the kit reports it: text, a name without its slash (`{"name": ...}`), a list or None."""
        v = self.deref(f["inherited"].get("V"))
        if v is None:
            return None
        if isinstance(v, list):
            return [text_value(self.deref(x)) for x in v]
        if isinstance(v, str):
            if v.startswith("/"):
                return {"name": v[1:]}
            return text_value(v)
        return v


def shown_text(content: bytes) -> str:
    """The text a content stream shows, from its `Tj`, `TJ`, `'` and `"` operands, as Latin-1 text (the generated
    appearances use single-byte fonts)."""
    out = []
    tok = re.compile(rb"\(((?:\\.|[^\\()])*)\)|<([0-9A-Fa-f\s]*)>|(\bTj\b|\bTJ\b|\bT\*|[\[\]])")
    pending = []
    for m in tok.finditer(content):
        if m.group(1) is not None:
            s = re.sub(rb"\\([nrtbf()\\]|[0-7]{1,3})", lambda x: {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f",
                                                              b"(": b"(", b")": b")", b"\\": b"\\"}.get(x.group(1), bytes([int(x.group(1), 8) & 255]) if x.group(1)[:1].isdigit() else x.group(1)), m.group(1))
            pending.append(s.decode("latin-1"))
        elif m.group(2) is not None:
            h = re.sub(rb"\s", b"", m.group(2))
            if len(h) % 2:
                h += b"0"
            pending.append(bytes.fromhex(h.decode()).decode("latin-1"))
        elif m.group(3) in (b"Tj", b"TJ"):
            out.append("".join(pending))
            pending = []
    return " ".join(out)


def transformed_size(bbox, matrix):
    """Width and height of the BBox after the appearance Matrix (ISO 32000-2 12.5.5 algorithm 8.1)."""
    a, b, c, d, e, f = matrix or [1, 0, 0, 1, 0, 0]
    xs, ys = [], []
    for x, y in ((bbox[0], bbox[1]), (bbox[2], bbox[1]), (bbox[0], bbox[3]), (bbox[2], bbox[3])):
        xs.append(a * x + c * y + e)
        ys.append(b * x + d * y + f)
    return max(xs) - min(xs), max(ys) - min(ys)
