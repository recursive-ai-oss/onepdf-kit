"""Reading a saved document back, for operations whose answer is a file.

A writer's answer is bytes, so the kit judges what it can read from them. This module is the shared machinery:

* `execute` (used as an operation's `execute` hook) sends the case's script, decodes the saved outputs, and
  reads each one back through the adapter's own `dump` operation (docs/canonical-json.md), optionally runs the
  script a second time (in the same process or a fresh one) to compare bytes, and returns the answer with the
  readings attached under keys that start with an underscore.
* `Qpdf` reads a file with the pinned `qpdf` (structure, `--check`, the cross-reference listing, encryption
  parameters, outlines, page labels, form fields). `pdftotext` is a second reader of page text where installed.
* `judge` compares everything with the case's expectation (docs/suite-write.md lists the keys).

Nothing here looks at what any library wrote except as bytes and as the library's own `dump`; expectations are
construction, the spec's rules and the witness tools' readings, never another library's bytes.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import canon, protocol
from .cases import ROOT, CaseError, b64, read_ref


class ToolMissing(Exception):
    pass


# -- tools ------------------------------------------------------------------------------------------------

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


def _tmp(data: bytes) -> tuple[tempfile.TemporaryDirectory, str]:
    t = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR"))
    p = Path(t.name) / "in.pdf"
    p.write_bytes(data)
    return t, str(p)


def _pw(password) -> list[str]:
    return [] if password is None else [f"--password={password}"]


def qpdf_check(pdf: bytes, password=None) -> tuple[int, str]:
    t, p = _tmp(pdf)
    with t:
        r = subprocess.run([qpdf_path(), "--check", *_pw(password), p], capture_output=True)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def qpdf_xref(pdf: bytes, password=None) -> dict[int, tuple]:
    """object number -> ("n", offset) or ("c", object stream number, index) from `qpdf --show-xref`."""
    t, p = _tmp(pdf)
    with t:
        r = subprocess.run([qpdf_path(), "--show-xref", *_pw(password), p], capture_output=True)
        out = {}
        for line in r.stdout.decode("utf-8", "replace").splitlines():
            m = re.fullmatch(r"(\d+)/(\d+): uncompressed; offset = (\d+)", line)
            if m:
                out[int(m.group(1))] = ("n", int(m.group(3)))
                continue
            m = re.fullmatch(r"(\d+)/(\d+): compressed; stream = (\d+), index = (\d+)", line)
            if m:
                out[int(m.group(1))] = ("c", int(m.group(3)), int(m.group(4)))
        return out


_JSON_CACHE: dict = {}


def qpdf_json(pdf: bytes, password=None, decode: bool = True, keys=("qpdf", "pages", "outlines", "pagelabels", "acroform", "encrypt")) -> dict:
    cache_key = (hashlib.sha256(pdf).hexdigest(), password, decode, tuple(keys))
    if cache_key in _JSON_CACHE:
        return _JSON_CACHE[cache_key]
    t, p = _tmp(pdf)
    with t:
        cmd = [qpdf_path(), "--json=2", "--json-stream-data=inline", f"--decode-level={'generalized' if decode else 'none'}",
               "--warning-exit-0", *_pw(password)]
        for k in keys:
            cmd.append(f"--json-key={k}")
        r = subprocess.run(cmd + [p], capture_output=True)
        if r.returncode not in (0, 3):
            raise RuntimeError(f"qpdf could not read the file ({r.returncode}): {r.stderr.decode('utf-8', 'replace')[:300]}")
        # qpdf writes numbers as the file spelled them (`+1`, `.5`, `-.5`), which is not JSON.
        text = re.sub(rb'(?m)^(\s*"value": |\s+)([+-]?)(\.\d)', lambda m: m.group(1) + (b"-" if m.group(2) == b"-" else b"") + b"0" + m.group(3), r.stdout)
        text = re.sub(rb'(?m)^(\s*"value": |\s+)\+(?=\d)', rb"\1", text)
        try:
            j = json.loads(text)
        except ValueError as e:
            raise RuntimeError(f"qpdf output is not JSON: {e}") from None
    _JSON_CACHE[cache_key] = j
    return j


def pdftotext_pages(pdf: bytes, password=None) -> list[str] | None:
    """Text of every page by pdftotext, or None when it is not installed."""
    exe = shutil.which("pdftotext")
    if not exe:
        return None
    t, p = _tmp(pdf)
    with t:
        r = subprocess.run([exe, *(["-upw", password] if password else []), "-enc", "UTF-8", p, "-"], capture_output=True)
        if r.returncode:
            return None
        return [" ".join(x.split()) for x in r.stdout.decode("utf-8", "replace").split("\f")][:-1] or [""]


# -- the model of a file, from qpdf's JSON ------------------------------------------------------------------

REF = re.compile(r"(\d+) (\d+) R")


def _name(s: str) -> str:
    return re.sub(r"#([0-9A-Fa-f]{2})", lambda m: chr(int(m.group(1), 16)), s)


class Reading:
    """One reading of a file by qpdf: objects by (number, generation), the trailer, and walks over the page tree."""

    def __init__(self, pdf: bytes, password=None):
        self.pdf, self.password = pdf, password
        self.j = qpdf_json(pdf, password, True)
        self.raw = qpdf_json(pdf, password, False, keys=("qpdf",))
        self.objs = {}
        self.trailer = {}
        for key, ent in self.j["qpdf"][1].items():
            if key == "trailer":
                self.trailer = ent["value"]
                continue
            m = re.fullmatch(r"obj:(\d+) (\d+) R", key)
            if m:
                self.objs[(int(m.group(1)), int(m.group(2)))] = ent
        self.raw_objs = {}
        for key, ent in self.raw["qpdf"][1].items():
            m = re.fullmatch(r"obj:(\d+) (\d+) R", key)
            if m:
                self.raw_objs[(int(m.group(1)), int(m.group(2)))] = ent
        self._pages = None

    # -- values
    def deref(self, v):
        seen = 0
        while isinstance(v, str) and REF.fullmatch(v) and seen < 50:
            m = REF.fullmatch(v)
            ent = self.objs.get((int(m.group(1)), int(m.group(2))))
            if ent is None:
                return None
            v = ent["value"] if "value" in ent else {"__stream__": ent["stream"]}
            seen += 1
        if isinstance(v, dict) and "__stream__" in v:
            return v
        return v

    def dict_of(self, v):
        v = self.deref(v)
        if isinstance(v, dict) and "__stream__" in v:
            return v["__stream__"]["dict"]
        return v if isinstance(v, dict) else None

    def get(self, d, key):
        d = self.dict_of(d)
        return self.deref(d.get("/" + key)) if d else None

    def stream_bytes(self, v) -> bytes | None:
        v = self.deref(v)
        if isinstance(v, dict) and "__stream__" in v:
            return base64.b64decode(v["__stream__"]["data"])
        return None

    def at(self, path: str):
        """`Root/Pages/Kids/0`: a value, following references; a missing step gives None."""
        cur = self.trailer
        for part in path.split("/"):
            cur = self.deref(cur)
            if isinstance(cur, dict) and "__stream__" in cur:
                cur = cur["__stream__"]["dict"]
            if isinstance(cur, list):
                try:
                    cur = cur[int(part)]
                except (ValueError, IndexError):
                    return None
            elif isinstance(cur, dict):
                if "/" + part not in cur:
                    return None
                cur = cur["/" + part]
            else:
                return None
        return cur

    # -- pages
    def pages(self) -> list[dict]:
        if self._pages is not None:
            return self._pages
        root = self.get(self.trailer, "Root")
        top = root.get("/Pages") if isinstance(root, dict) else None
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
                out.append({"ref": ref, "dict": node, "inherited": inh})
        self._pages = out
        return out

    def page_index_of(self, ref) -> int | None:
        for i, p in enumerate(self.pages()):
            if p["ref"] == ref:
                return i + 1
        return None

    @staticmethod
    def _rect(v):
        return [float(x) for x in v] if isinstance(v, list) and len(v) == 4 and all(isinstance(x, (int, float)) for x in v) else None

    def page_model(self, i: int) -> dict:
        p = self.pages()[i]
        d, inh = p["dict"], p["inherited"]
        media = self._rect(self.deref(inh.get("MediaBox"))) or [0.0, 0.0, 612.0, 792.0]
        media = [min(media[0], media[2]), min(media[1], media[3]), max(media[0], media[2]), max(media[1], media[3])]

        def box(name, default):
            r = self._rect(self.deref(d.get("/" + name) if name not in ("CropBox",) else inh.get("CropBox")))
            if r is None:
                return default
            r = [min(r[0], r[2]), min(r[1], r[3]), max(r[0], r[2]), max(r[1], r[3])]
            c = [max(r[0], media[0]), max(r[1], media[1]), min(r[2], media[2]), min(r[3], media[3])]
            return c if c[0] < c[2] and c[1] < c[3] else default

        crop = box("CropBox", media)
        rot = self.deref(inh.get("Rotate"))
        uu = self.deref(d.get("/UserUnit"))
        contents = self.deref(d.get("/Contents"))
        refs = contents if isinstance(contents, list) else ([d.get("/Contents")] if contents is not None else [])
        data = b"\n".join(self.stream_bytes(r) or b"" for r in refs)
        texts = [_unescape_pdf_string(m.group(1)) for m in re.finditer(rb"\(((?:\\.|[^\\)])*)\)\s*Tj", data)]
        return {"media": media, "crop": crop, "bleed": box("BleedBox", crop), "trim": box("TrimBox", crop), "art": box("ArtBox", crop),
                "rotate": (rot % 360) if isinstance(rot, int) else 0, "user_unit": float(uu) if isinstance(uu, (int, float)) else 1.0,
                "text": " ".join(texts), "contents_sha256": hashlib.sha256(data).hexdigest(),
                "annots": self._annots(d)}

    def _annots(self, d) -> list[dict]:
        arr = self.deref(d.get("/Annots"))
        out = []
        for a in arr if isinstance(arr, list) else []:
            ad = self.dict_of(a)
            if not ad:
                continue
            e = {"subtype": _name(ad.get("/Subtype", "/")[1:])}
            r = self._rect(self.deref(ad.get("/Rect")))
            if r:
                e["rect"] = r
            if e["subtype"] == "Link":
                e["page"], e["uri"] = self._link_target(ad)
            out.append(e)
        return out

    def _link_target(self, ad):
        dest, uri = ad.get("/Dest"), None
        act = self.dict_of(ad.get("/A"))
        if dest is None and act:
            if act.get("/S") == "/GoTo":
                dest = act.get("/D")
            elif act.get("/S") == "/URI":
                u = act.get("/URI")
                uri = u[2:] if isinstance(u, str) and u[:2] in ("u:", "b:") else None
        return (self.dest_page(dest) if dest is not None else None), uri

    def dest_page(self, dest, depth=0) -> int | None:
        dest = self.deref(dest) if not isinstance(dest, list) else dest
        if isinstance(dest, dict) and "/D" in dest:
            return self.dest_page(dest["/D"], depth + 1)
        if isinstance(dest, str) and depth < 3:
            dest = dest[2:] if dest[:2] in ("u:", "b:") else dest
            return self.dest_page(self.named_dests().get(dest), depth + 1) if dest in self.named_dests() else None
        if isinstance(dest, list) and dest:
            return self.page_index_of(dest[0]) if isinstance(dest[0], str) else None
        return None

    def named_dests(self) -> dict:
        """Names of the catalog's /Dests dictionary and /Names /Dests tree, to their (raw) destination values."""
        if hasattr(self, "_nd"):
            return self._nd
        out: dict = {}
        root = self.get(self.trailer, "Root") or {}
        old = self.dict_of(root.get("/Dests"))
        for k, v in (old or {}).items():
            out[_name(k[1:])] = v
        names = self.dict_of(root.get("/Names"))
        tree = names.get("/Dests") if names else None
        stack, seen = [tree], set()
        while stack:
            n = stack.pop()
            nd = self.dict_of(n)
            if not nd or id(nd) in seen:
                continue
            seen.add(id(nd))
            arr = self.deref(nd.get("/Names"))
            if isinstance(arr, list):
                for k, v in zip(arr[0::2], arr[1::2]):
                    if isinstance(k, str):
                        out[k[2:] if k[:2] in ("u:", "b:") else k] = self.deref(v) if isinstance(v, str) and REF.fullmatch(v) else v
            kids = self.deref(nd.get("/Kids"))
            if isinstance(kids, list):
                stack.extend(reversed(kids))
        for k, v in list(out.items()):
            out[k] = self.deref(v) if isinstance(v, str) and REF.fullmatch(v) else v
        self._nd = out
        return out

    # -- catalog extras
    def page_labels(self) -> list[str]:
        n = len(self.pages())
        ranges = sorted((r["index"], r["label"]) for r in self.j.get("pagelabels", []))
        out = []
        for i in range(n):
            cur = None
            for start, lab in ranges:
                if start <= i:
                    cur = (start, lab)
            if cur is None:
                out.append(str(i + 1))
                continue
            start, lab = cur
            num = i - start + int(lab.get("/St", 1))
            style = lab.get("/S")
            pre = lab.get("/P", "")
            pre = pre[2:] if pre[:2] in ("u:", "b:") else pre
            out.append(pre + _label_number(style, num))
        return out

    def struct(self) -> dict:
        root = self.get(self.trailer, "Root") or {}
        st = root.get("/StructTreeRoot")
        types, pages, stack, seen = [], set(), [st], set()
        while stack:
            n = stack.pop()
            d = self.dict_of(n)
            if d is None or (isinstance(n, str) and n in seen):
                continue
            if isinstance(n, str):
                seen.add(n)
            if "/S" in d:
                types.append(_name(d["/S"][1:]))
            pg = d.get("/Pg")
            if pg is not None and self.page_index_of(pg):
                pages.add(self.page_index_of(pg))
            k = self.deref(d.get("/K")) if not isinstance(d.get("/K"), list) else d.get("/K")
            for item in (k if isinstance(k, list) else [d.get("/K")]):
                if isinstance(item, str) and REF.fullmatch(item):
                    stack.append(item)
                elif isinstance(item, dict) and "/Pg" in item:
                    pgi = self.page_index_of(item["/Pg"])
                    if pgi:
                        pages.add(pgi)
        return {"types": sorted(types), "pages": sorted(pages)}

    def outlines(self) -> list:
        def conv(items):
            return [{"title": o.get("title"), "page": o.get("destpageposfrom1"), "kids": conv(o.get("kids", []))} for o in items]
        return conv(self.j.get("outlines", []))

    def fields(self) -> list[dict]:
        return [{"name": f.get("fullname"), "page": f.get("pageposfrom1")} for f in self.j.get("acroform", {}).get("fields", [])]


def _label_number(style, n: int) -> str:
    if style == "/D":
        return str(n)
    if style in ("/R", "/r"):
        vals = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
        s, m = "", n
        for v, t in vals:
            while m >= v:
                s += t
                m -= v
        return s if style == "/R" else s.lower()
    if style in ("/A", "/a"):
        letter = chr(ord("A") + (n - 1) % 26) * ((n - 1) // 26 + 1)
        return letter if style == "/A" else letter.lower()
    return ""


def _unescape_pdf_string(b: bytes) -> str:
    out = bytearray()
    i = 0
    while i < len(b):
        c = b[i]
        if c == 0x5C and i + 1 < len(b):
            i += 1
            n = b[i:i + 1]
            out += {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}.get(n, n)
        else:
            out.append(c)
        i += 1
    return out.decode("latin-1")


def graph_signature(r: Reading) -> dict:
    """The reachable graph from /Root and /Info with objects numbered by first visit (keys sorted), so two files
    holding the same graph under different object numbers give equal signatures. Streams are their dictionary
    without /Length, /Filter and /DecodeParms plus the SHA-256 of the decoded bytes."""
    order: dict = {}
    queue: list = []

    def number(ref: str) -> int:
        if ref not in order:
            order[ref] = len(order)
            queue.append(ref)
        return order[ref]

    def enc(v):
        if isinstance(v, str) and REF.fullmatch(v):
            m = REF.fullmatch(v)
            if (int(m.group(1)), int(m.group(2))) not in r.objs:
                return None
            return {"@": number(v)}
        if isinstance(v, list):
            return [enc(x) for x in v]
        if isinstance(v, dict):
            return {k: enc(x) for k, x in sorted(v.items()) if enc(x) is not None}
        return v

    for k in ("/Root", "/Info"):
        if k in r.trailer:
            number(r.trailer[k])
    sig, i = {}, 0
    while i < len(queue):
        ref = queue[i]
        i += 1
        m = REF.fullmatch(ref)
        ent = r.objs.get((int(m.group(1)), int(m.group(2))))
        if ent is None:
            continue
        if "stream" in ent:
            d = {k: x for k, x in ent["stream"]["dict"].items() if k not in ("/Length", "/Filter", "/DecodeParms")}
            body = {"stream": enc(d), "sha256": hashlib.sha256(base64.b64decode(ent["stream"]["data"])).hexdigest()}
        else:
            body = enc(ent["value"])
        sig[order[ref]] = body
    return sig


def diff_signatures(a: dict, b: dict) -> str | None:
    if a == b:
        return None
    if len(a) != len(b):
        return f"the output holds {len(b)} reachable objects, the input {len(a)}"
    for k in sorted(a):
        if a[k] != b.get(k):
            return f"reachable object #{k} differs: input {json.dumps(a[k], sort_keys=True)[:200]} output {json.dumps(b.get(k), sort_keys=True)[:200]}"
    return "reachable graphs differ"


# -- comparing qpdf's values with the case's -------------------------------------------------------------------

def to_canon(v):
    """A qpdf JSON value as the kit's canonical value; text strings stay as {"text": ...}, qpdf shows them decoded."""
    if v is None or isinstance(v, (bool, int)):
        return v
    if isinstance(v, float):
        return {"real": v}
    if isinstance(v, list):
        return [to_canon(x) for x in v]
    if isinstance(v, dict):
        if "__stream__" in v:
            return {"stream": {"dict": to_canon(v["__stream__"]["dict"])["dict"]}}
        return {"dict": {canon.name_text(_name(k[1:]).encode("latin-1")): to_canon(x) for k, x in v.items() if x is not None}}
    if isinstance(v, str):
        m = REF.fullmatch(v)
        if m:
            return {"ref": [int(m.group(1)), int(m.group(2))]}
        if v.startswith("/"):
            return {"name": canon.name_text(_name(v[1:]).encode("latin-1"))}
        if v.startswith("b:"):
            return {"string": v[2:].lower()}
        if v.startswith("u:"):
            return {"text": v[2:]}
    raise ValueError(f"unknown qpdf value {v!r}")


def veq(exp, act, refs_loose: bool = True) -> bool:
    """Equality of an expected canonical value and a qpdf-read one: numbers by value, strings by text when qpdf shows
    text, references by shape only when the case says the number is not fixed (`{"ref": "any"}`)."""
    if isinstance(exp, bool) or isinstance(act, bool):
        return exp is act
    if isinstance(exp, dict) and exp.get("ref") == "any":
        return isinstance(act, dict) and "ref" in act
    if isinstance(exp, (int, float)) and isinstance(act, dict) and set(act) == {"real"}:
        return float(exp) == act["real"]
    if isinstance(exp, dict) and set(exp) == {"real"}:
        e = exp["real"]
        if isinstance(act, (int, float)):
            return abs(act - e) <= 1e-6
        return isinstance(act, dict) and set(act) == {"real"} and abs(act["real"] - e) <= 1e-6 * max(1, abs(e))
    if isinstance(exp, dict) and set(exp) == {"string"} and isinstance(act, dict) and set(act) == {"text"}:
        from .textstr import text_of
        return text_of(bytes.fromhex(exp["string"])) == act["text"]
    if isinstance(exp, dict) and set(exp) == {"text"} and isinstance(act, dict) and set(act) == {"string"}:
        return veq(act, exp)
    if isinstance(exp, dict) and set(exp) == {"dict"} and isinstance(act, dict) and set(act) == {"dict"}:
        return exp["dict"].keys() == act["dict"].keys() and all(veq(exp["dict"][k], act["dict"][k]) for k in exp["dict"])
    if isinstance(exp, list) and isinstance(act, list):
        return len(exp) == len(act) and all(veq(a, b) for a, b in zip(exp, act))
    return exp == act


# -- the chained request ---------------------------------------------------------------------------------

def script_request(case):
    """(payload, args) of a script case: `operation.input` is the primary document, `operation.inputs` the others."""
    op = case.operation
    args = copy.deepcopy(op.get("args", {}))
    payload = {"input": b64(read_ref(case.base, op["input"])) if "input" in op else ""}
    if op.get("inputs"):
        payload["inputs"] = {k: b64(read_ref(case.base, v)) for k, v in op["inputs"].items()}
    if not isinstance(args.get("steps", []), list):
        raise CaseError(f"{case.where}: args.steps must be a list")
    return payload, args


def _dump(adapter, case, tag: str, pdf: bytes, password, revisions: bool) -> dict:
    args = {"probe": [1, 500], "revisions": revisions}
    if password is not None:
        args["open"] = {"password": password}
    return adapter.run(f"{case.id}#{tag}", "dump", {"input": b64(pdf)}, args)


def execute(case, adapter, payload, args):
    """Run the script; attach `_outputs` (bytes), `_dumps` (the library's reading of each output) and `_again`."""
    resp = adapter.run(case.id, case.op, payload, args)
    if resp.get("status") != "ok":
        return resp
    outs = [base64.b64decode(o) for o in resp.get("outputs", [])]
    resp["_outputs"] = outs
    exp = case.expect
    pw = exp.get("read_password")
    want_rev = bool(exp.get("revisions") or any("revisions" in o for o in exp.get("outputs", []) if isinstance(o, dict)))
    resp["_dumps"] = [_dump(adapter, case, f"readback{i}", o, _pw_for(exp, i), want_rev) for i, o in enumerate(outs)]
    again = exp.get("repeat")
    if again == "process":
        r2 = adapter.run(case.id + "#again", case.op, payload, args)
        resp["_again"] = [base64.b64decode(o) for o in r2.get("outputs", [])] if r2.get("status") == "ok" else None
    elif again == "fresh":
        fresh = protocol.Adapter(adapter.manifest, adapter.dir, adapter.log)
        fresh.start()
        try:
            r2 = fresh.run(case.id + "#again", case.op, payload, args)
        finally:
            fresh.close()
        resp["_again"] = [base64.b64decode(o) for o in r2.get("outputs", [])] if r2.get("status") == "ok" else None
    return resp


def _pw_for(exp: dict, i: int):
    outs = exp.get("outputs", [])
    if i < len(outs) and isinstance(outs[i], dict):
        return outs[i].get("password")
    return exp.get("read_password")


# -- judging ---------------------------------------------------------------------------------------------

def _startxref_kind(pdf: bytes) -> str | None:
    """`table` or `stream` by what the last startxref points at (ISO 32000-2 7.5.5, 7.5.8)."""
    i = pdf.rfind(b"startxref")
    if i < 0:
        return None
    m = re.match(rb"startxref\s+(\d+)", pdf[i:i + 40])
    if not m:
        return None
    off = int(m.group(1))
    head = pdf[off:off + 40].lstrip()
    if head.startswith(b"xref"):
        return "table"
    if re.match(rb"\d+\s+\d+\s+obj", head):
        return "stream"
    return None


def _header_version(pdf: bytes) -> str | None:
    m = re.match(rb"%PDF-(\d\.\d)", pdf[:1024].lstrip(b"\x00\r\n\t "))
    return m.group(1).decode() if m else None


def _vkey(v: str) -> tuple:
    a, b = v.split(".")
    return int(a), int(b)


def judge(case, resp, input_pdf: bytes | None = None) -> str | None:
    exp = case.expect
    if exp.get("status") == "error":
        return None if resp["status"] == "error" else f"expected the library to refuse, it answered {resp['status']!r}"
    if resp["status"] == "error":
        return f"the library refused: {resp['error']['category']}: {resp['error'].get('message', '')[:300]}"
    if resp["status"] != "ok":
        return f"unexpected status {resp['status']!r}"
    try:
        return _judge_ok(case, exp, resp, input_pdf)
    except ToolMissing as e:
        return str(e)
    except RuntimeError as e:
        return str(e)


def _judge_ok(case, exp, resp, input_pdf) -> str | None:
    got_fail = [(f["step"], f["kind"]) for f in resp.get("failures", [])]
    want_fail = [(f["step"], f["kind"]) for f in exp.get("failures", [])]
    if got_fail != want_fail:
        msgs = "; ".join(f"step {f['step']} {f['kind']}: {f['message'][:120]}" for f in resp.get("failures", []))
        return f"refused calls: expected {want_fail}, got {got_fail}" + (f" ({msgs})" if msgs else "")
    d = _judge_steps(exp, resp)
    if d:
        return d
    outs = resp.get("_outputs", [])
    eouts = exp.get("outputs")
    if eouts is not None and len(eouts) != len(outs):
        return f"expected {len(eouts)} saved files, got {len(outs)}"
    for i, o in enumerate(outs):
        e = eouts[i] if eouts else {}
        d = _judge_output(case, i, o, e, resp["_dumps"][i], input_pdf, outs)
        if d:
            return f"output {i}: {d}" if len(outs) > 1 else d
    if "repeat" in exp:
        again = resp.get("_again")
        if again is None:
            return "the repeated run did not answer"
        if again != outs:
            if exp.get("repeat_equal", True):
                return "the same script and options wrote different bytes the second time"
    if exp.get("outputs_equal") is not None:
        same = len(set(outs)) == 1
        if same != exp["outputs_equal"]:
            return f"the {len(outs)} saves {'are' if same else 'are not'} byte-identical, expected {'identical' if exp['outputs_equal'] else 'different'}"
    return None


def _subset(exp, act, path: str) -> str | None:
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            return f"{path}: expected an object, got {act!r}"
        for k, v in exp.items():
            if k not in act:
                return f"{path}/{k}: missing"
            d = _subset(v, act[k], f"{path}/{k}")
            if d:
                return d
        return None
    if isinstance(exp, list):
        if not isinstance(act, list) or len(exp) != len(act):
            return f"{path}: expected {exp!r}, got {act!r}"
        for i, (a, b) in enumerate(zip(exp, act)):
            d = _subset(a, b, f"{path}[{i}]")
            if d:
                return d
        return None
    if isinstance(exp, (int, float)) and not isinstance(exp, bool) and isinstance(act, (int, float)):
        return None if abs(exp - act) <= 1e-9 else f"{path}: expected {exp}, got {act}"
    return None if exp == act else f"{path}: expected {exp!r}, got {act!r}"


def _judge_steps(exp, resp) -> str | None:
    for key, e in exp.get("steps", {}).items():
        i = int(key)
        got = resp.get("steps", [])
        if i >= len(got):
            return f"step {i}: no report"
        d = _subset(e, got[i], f"step {i}")
        if d:
            return d
    return None


def _judge_output(case, i: int, pdf: bytes, e: dict, dump: dict, input_pdf, outs) -> str | None:
    pw = e.get("password")
    # 1. the structure witness accepts the file (ISO 32000-2 7.5: a conforming file)
    if e.get("clean", True):
        rc, text = qpdf_check(pdf, pw)
        if rc != 0:
            return f"qpdf --check fails ({rc}): {_first_problem(text)}"
    # 2. the header and the cross-reference form
    hv = _header_version(pdf)
    if hv is None:
        return "the file does not start with %PDF-x.y"
    if "header_version" in e and e["header_version"] != hv:
        return f"header version: expected {e['header_version']}, got {hv}"
    if "min_version" in e and _vkey(hv) < _vkey(e["min_version"]):
        return f"header version {hv} is below {e['min_version']}"
    kind = _startxref_kind(pdf)
    if "xref" in e and kind != e["xref"]:
        return f"cross-reference form: expected {e['xref']}, got {kind}"
    xr = qpdf_xref(pdf, pw)
    compressed = {n for n, v in xr.items() if v[0] == "c"}
    # ISO 32000-2 7.5.8: cross-reference streams and object streams are PDF 1.5
    if (kind == "stream" or compressed) and _vkey(hv) < (1, 5):
        return f"header version {hv} but the file uses cross-reference or object streams (1.5)"
    r = Reading(pdf, pw)
    if compressed:
        # 7.5.7: stream objects and the encryption dictionary are never in an object stream; the library keeps the catalog out too
        root = REF.fullmatch(r.trailer.get("/Root", ""))
        if root and int(root.group(1)) in compressed:
            return "the catalog is inside an object stream"
        enc = REF.fullmatch(r.trailer.get("/Encrypt", "")) if isinstance(r.trailer.get("/Encrypt"), str) else None
        if enc and int(enc.group(1)) in compressed:
            return "the encryption dictionary is inside an object stream"
        for (n, g), ent in r.objs.items():
            if "stream" in ent and n in compressed:
                return f"stream object {n} is inside an object stream"
    if e.get("objstm") == "none" and compressed:
        return f"expected no object streams, {len(compressed)} objects are compressed"
    if e.get("objstm") == "some" and not compressed:
        return "expected objects in object streams, none are"
    # 3. the library's own reading of the output (the canonical dump) agrees with qpdf's
    d = _judge_dump(dump, r, xr, e)
    if d:
        return d
    # 4. what the case states about the content
    for check in (_judge_pages, _judge_at, _judge_catalog, _judge_encrypt, _judge_graph, _judge_incremental, _judge_ids):
        d = check(case, e, pdf, r, input_pdf, xr)
        if d:
            return d
    return None


def _first_problem(text: str) -> str:
    for line in text.splitlines():
        if line.startswith(("WARNING", "ERROR", "qpdf: ")) or "error" in line.lower():
            return line[:240]
    return text.strip().splitlines()[-1][:240] if text.strip() else ""


def _judge_dump(dump, r: Reading, xr, e) -> str | None:
    if dump.get("status") != "ok":
        err = dump.get("error", {})
        return f"the library cannot read its own output back: {dump.get('status')} {err.get('category', '')} {err.get('message', dump.get('detail', ''))[:200]}"
    pages = len(r.pages())
    if "revisions" in dump:
        last = dump["revisions"][-1]
        if last.get("page_count") != pages:
            return f"read back by the library: {last.get('page_count')} pages, qpdf reads {pages}"
    if "revisions" in e:
        got = len(dump.get("revisions", []))
        if got != e["revisions"]:
            return f"the library reads {got} revisions of the output, expected {e['revisions']}"
    # every non-stream object the library reads equals qpdf's reading
    by_num = {k[0]: v for k, v in r.objs.items()}
    for ent in dump["objects"]:
        n = ent["number"]
        q = by_num.get(n)
        if q is None:
            if _is_xref_or_objstm(ent):
                continue
            return f"the library reads object {n}, qpdf does not"
        if "stream" in q:
            v = ent["value"].get("stream")
            if v is None:
                return f"object {n}: qpdf sees a stream, the library does not"
            raw = r.raw_objs.get((n, ent["generation"]), {}).get("stream", {}).get("data")
            if raw is not None and v["raw"]["sha256"] != canon.sha256(base64.b64decode(raw)):
                return f"object {n}: stored stream bytes differ between the library's reading and qpdf's"
            dec = v.get("decoded", {})
            if "sha256" in dec and dec["sha256"] != canon.sha256(base64.b64decode(q["stream"]["data"])):
                return f"object {n}: decoded stream bytes differ between the library's reading and qpdf's"
        else:
            qv = to_canon(q["value"])
            if qv is None:
                continue
            if not veq(_strip_refs_to_missing(ent["value"], by_num), qv) and not veq(qv, ent["value"]):
                return f"object {n}: the library reads {canon.show(ent['value'])}, qpdf reads {canon.show(qv)}"
    for n in by_num:
        if n not in {ent["number"] for ent in dump["objects"]} and n <= 500 and not _qpdf_bookkeeping(r, n):
            return f"qpdf reads object {n}, the library does not"
    return None


def _strip_refs_to_missing(v, by_num):
    return v


def _is_xref_or_objstm(ent) -> bool:
    s = ent["value"].get("stream") if isinstance(ent["value"], dict) else None
    return bool(s) and s["dict"].get("Type") in ({"name": "XRef"}, {"name": "ObjStm"})


def _qpdf_bookkeeping(r: Reading, n: int) -> bool:
    ent = r.objs.get((n, 0))
    if not ent:
        return False
    return "stream" in ent and ent["stream"]["dict"].get("/Type") in ("/XRef", "/ObjStm")


def _judge_pages(case, e, pdf, r: Reading, input_pdf, xr) -> str | None:
    pages = e.get("pages")
    if pages is None and "page_count" not in e:
        return None
    n = len(r.pages())
    want = len(pages) if pages is not None else e["page_count"]
    if n != want:
        return f"page count: expected {want}, got {n}"
    if pages is None:
        return None
    txt = pdftotext_pages(pdf, e.get("password"))
    for i, p in enumerate(pages):
        m = r.page_model(i)
        for k, v in p.items():
            if k == "annots":
                if _annot_subset(v, m["annots"]):
                    return f"page {i + 1} annotations: {_annot_subset(v, m['annots'])}"
                continue
            if k in ("media", "crop", "bleed", "trim", "art"):
                if any(abs(a - b) > 1e-6 for a, b in zip(v, m[k])) or len(v) != 4:
                    return f"page {i + 1} {k} box: expected {v}, got {m[k]}"
            elif k in ("rotate", "user_unit", "text"):
                if v != m[k] and not (k == "user_unit" and abs(v - m[k]) < 1e-9):
                    return f"page {i + 1} {k}: expected {v!r}, got {m[k]!r}"
            elif k == "contents_same_as_input_page":
                pass
            elif k in ("explicit",):
                pass
            else:
                return f"page {i + 1}: unknown expectation key {k!r}"
        if "text" in p and txt is not None and i < len(txt) and not e.get("skip_pdftotext"):
            if txt[i] != " ".join(p["text"].split()):
                return f"page {i + 1} text by pdftotext: expected {p['text']!r}, got {txt[i]!r}"
    return None


def _annot_subset(exp: list, got: list) -> str | None:
    if len(exp) != len(got):
        return f"expected {len(exp)} annotations, got {len(got)}: {got}"
    for a, b in zip(exp, got):
        for k, v in a.items():
            if k == "rect":
                if any(abs(x - y) > 1e-6 for x, y in zip(v, b.get("rect", [9e9] * 4))):
                    return f"rect {v} vs {b.get('rect')}"
            elif b.get(k) != v:
                return f"{k}: expected {v!r}, got {b.get(k)!r}"
    return None


def _judge_at(case, e, pdf, r: Reading, input_pdf, xr) -> str | None:
    for c in e.get("at", []):
        v = r.at(c["path"])
        if c.get("absent"):
            if v is not None:
                return f"{c['path']}: expected absent, got {canon.show(to_canon(v))}"
            continue
        if v is None:
            return f"{c['path']}: missing, expected {canon.show(c.get('is'))}"
        if "is" in c:
            act = to_canon(v)
            if not veq(c["is"], act):
                return f"{c['path']}: expected {canon.show(c['is'])}, got {canon.show(act)}"
        if "stream_decoded" in c:
            data = r.stream_bytes(v)
            want = base64.b64decode(c["stream_decoded"])
            if data != want:
                return f"{c['path']}: decoded stream is {len(data or b'')} bytes, expected {len(want)}"
        if "stream_filter" in c:
            raw = _raw_stream_dict(r, c["path"])
            flt = raw.get("/Filter") if raw else None
            norm = [flt] if isinstance(flt, str) else (flt or [])
            if norm != c["stream_filter"]:
                return f"{c['path']}: stored filters expected {c['stream_filter']}, got {norm}"
    return None


def _raw_stream_dict(r: Reading, path: str):
    """The stored dictionary of the stream at a path: the same walk over the undecoded reading."""
    root = {"trailer": r.raw["qpdf"][1]["trailer"]["value"]}
    cur = root["trailer"]
    for part in path.split("/"):
        if isinstance(cur, str) and REF.fullmatch(cur):
            m = REF.fullmatch(cur)
            ent = r.raw_objs.get((int(m.group(1)), int(m.group(2))))
            cur = (ent.get("value") if "value" in ent else ent["stream"]["dict"]) if ent else None
        if isinstance(cur, list):
            cur = cur[int(part)]
        elif isinstance(cur, dict):
            cur = cur.get("/" + part)
        else:
            return None
    if isinstance(cur, str) and REF.fullmatch(cur):
        m = REF.fullmatch(cur)
        ent = r.raw_objs.get((int(m.group(1)), int(m.group(2))))
        return ent["stream"]["dict"] if ent and "stream" in ent else None
    return None


def _judge_catalog(case, e, pdf, r: Reading, input_pdf, xr) -> str | None:
    if "outlines" in e and r.outlines() != e["outlines"]:
        return f"outlines: expected {json.dumps(e['outlines'])[:300]}, got {json.dumps(r.outlines())[:300]}"
    if "labels" in e and r.page_labels() != e["labels"]:
        return f"page labels: expected {e['labels']}, got {r.page_labels()}"
    if "named_dests" in e:
        got = {k: r.dest_page(v) for k, v in r.named_dests().items()}
        if got != e["named_dests"]:
            return f"named destinations: expected {e['named_dests']}, got {got}"
    if "fields" in e and r.fields() != e["fields"]:
        return f"form fields: expected {e['fields']}, got {r.fields()}"
    if "struct" in e and r.struct() != e["struct"]:
        return f"structure tree: expected {e['struct']}, got {r.struct()}"
    if "attachments" in e:
        got = sorted(r.j.get("attachments", {}))
        if got != e["attachments"]:
            return f"attachments: expected {e['attachments']}, got {got}"
    return None


def _judge_graph(case, e, pdf, r: Reading, input_pdf, xr) -> str | None:
    if not e.get("same_graph_as_input"):
        return None
    if input_pdf is None:
        raise CaseError(f"{case.where}: same_graph_as_input needs an input")
    before = graph_signature(Reading(input_pdf, e.get("input_password")))
    return diff_signatures(before, graph_signature(r))


def _judge_incremental(case, e, pdf, r: Reading, input_pdf, xr) -> str | None:
    if "prefix_of_input" in e:
        is_prefix = input_pdf is not None and pdf.startswith(input_pdf)
        if is_prefix != e["prefix_of_input"]:
            return "the saved file " + ("does not start with" if e["prefix_of_input"] else "starts with") + " the original bytes"
    if "changed_objects" in e:
        base = len(input_pdf or b"")
        changed = set()
        for n, v in xr.items():
            if v[0] == "n" and v[1] >= base:
                changed.add(n)
            elif v[0] == "c" and xr.get(v[1], ("n", 0))[1] >= base:
                changed.add(n)
        changed = {n for n in changed if not _qpdf_bookkeeping(r, n)}
        if sorted(changed) != sorted(e["changed_objects"]):
            return f"objects written after the original bytes: expected {sorted(e['changed_objects'])}, got {sorted(changed)}"
    if "object_count" in e:
        if len(xr) != e["object_count"]:
            return f"the file holds {len(xr)} objects, expected {e['object_count']}"
    if "object_numbers_include" in e:
        miss = [n for n in e["object_numbers_include"] if n not in xr]
        if miss:
            return f"objects {miss} are not in the file"
    if "object_numbers_exclude_count" in e and len(xr) > e["object_numbers_exclude_count"]:
        return f"the file holds {len(xr)} objects, at most {e['object_numbers_exclude_count']} expected"
    return None


def _judge_ids(case, e, pdf, r: Reading, input_pdf, xr) -> str | None:
    if "id" not in e:
        return None
    ids = r.trailer.get("/ID")
    want = e["id"]
    if want == "absent":
        return None if ids is None else f"expected no /ID, got {ids}"
    if ids is None or len(ids) != 2:
        return f"/ID: expected two strings, got {ids}"
    got = [x[2:] if x[:2] == "b:" else x for x in ids]
    if want == "derived":
        if not got[0] or got[0] != got[1] and not e.get("id_may_differ"):
            return f"/ID: expected a derived identifier, got {got}"
        return None
    if got != [want[0], want[1]] and not (len(want) == 1 and got[0] == want[0] and got[1] == want[0]):
        return f"/ID: expected {want}, got {got}"
    return None


def _judge_encrypt(case, e, pdf, r: Reading, input_pdf, xr) -> str | None:
    want = e.get("encrypt")
    if want is None:
        return None
    enc = r.j.get("encrypt", {})
    if want is False:
        return None if not enc.get("encrypted") else "expected a clear file, qpdf reports it encrypted"
    if not enc.get("encrypted"):
        return "expected an encrypted file, qpdf reports it clear"
    par = enc["parameters"]
    for k in ("R", "V", "P", "bits", "method"):
        if k in want:
            got = par.get("filemethod" if k == "method" else k)
            if got != want[k]:
                return f"encryption {k}: expected {want[k]!r}, got {got!r}"
    for k in ("stringmethod", "streammethod"):
        if k in want and par.get(k) != want[k]:
            return f"encryption {k}: expected {want[k]!r}, got {par.get(k)!r}"
    for k, v in want.get("capabilities", {}).items():
        if enc["capabilities"].get(k) != v:
            return f"encryption capability {k}: expected {v}, got {enc['capabilities'].get(k)}"
    if "user_matched" in want and enc.get("userpasswordmatched") != want["user_matched"]:
        return f"user password matched: expected {want['user_matched']}, got {enc.get('userpasswordmatched')}"
    if "owner_matched" in want and enc.get("ownerpasswordmatched") != want["owner_matched"]:
        return f"owner password matched: expected {want['owner_matched']}, got {enc.get('ownerpasswordmatched')}"
    for pwd, role in want.get("opens_with", {}).items():
        d = _opens(pdf, pwd)
        if d is not None:
            return f"password {pwd!r}: {d}"
    for pwd in want.get("refuses", []):
        if _opens(pdf, pwd) is None:
            return f"password {pwd!r} should not open the file but does"
    if want.get("metadata_clear"):
        # 7.6.2 and 7.6.4: with /EncryptMetadata false the metadata stream stays readable without a key
        meta = _metadata_raw(pdf)
        if meta is None or b"<?xpacket" not in meta and b"<x:xmpmeta" not in meta:
            return "the metadata stream is not stored in the clear"
    if want.get("metadata_encrypted"):
        meta = _metadata_raw(pdf)
        if meta is not None and (b"<?xpacket" in meta or b"<x:xmpmeta" in meta):
            return "the metadata stream is stored in the clear"
    return None


def _metadata_raw(pdf: bytes) -> bytes | None:
    """The stored bytes of the first /Type /Metadata stream, found by scanning (so no key is involved)."""
    m = re.search(rb"/Type\s*/Metadata.*?stream\r?\n", pdf, re.S)
    if not m:
        m = re.search(rb"/Subtype\s*/XML.*?stream\r?\n", pdf, re.S)
    if not m:
        return None
    end = pdf.find(b"endstream", m.end())
    return pdf[m.end():end]


def _opens(pdf: bytes, pwd: str) -> str | None:
    t, p = _tmp(pdf)
    with t:
        r = subprocess.run([qpdf_path(), "--check", f"--password={pwd}", p], capture_output=True)
        return None if r.returncode == 0 else (r.stderr + r.stdout).decode("utf-8", "replace").strip().splitlines()[-1][:160]
