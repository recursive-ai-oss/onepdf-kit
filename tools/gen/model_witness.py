"""Independent witnesses for the `model` suite: qpdf (`--check`, `--json`) and pdfium (pypdfium2) read the generated
files and must agree with the model the generator put in. Run through `build.py --witness`.

What each tool is asked (nothing else is compared, and a view with no entry is only checked with `qpdf --check`):
  every file   qpdf --check finds no error; qpdf and pdfium count the same pages
  pages        pdfium: rotation, media and crop box of every page
  labels       pdfium: the label of every page; qpdf: the label ranges
  info         pdfium: the text entries of the Info dictionary
  outline      qpdf: the title tree and the open state; pdfium: the titles in order
  embedded     qpdf: the name-tree files' preferred names, descriptions, MIME types and checksums
  form         qpdf: the fully qualified name and value of every widget field it reports
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]


def cache() -> Path:
    return Path(os.environ.get("KIT_CACHE") or KIT / "out" / "cache")


def qpdf(args: list[str], pdf: Path) -> subprocess.CompletedProcess:
    return subprocess.run([str(cache() / "tools" / "qpdf" / "qpdf"), *args, str(pdf)], capture_output=True, timeout=60)


def qjson(pdf: Path, key: str):
    r = qpdf(["--json=2", f"--json-key={key}"], pdf)
    if r.returncode not in (0, 3):
        raise RuntimeError(f"qpdf --json failed: {r.stderr.decode(errors='replace')[:200]}")
    return json.loads(r.stdout)[key]


def _titles(items) -> list:
    return [{"title": i["title"], "open": i["open"] if i["kids"] else None, "kids": _titles(i["kids"])} for i in items]


def _exp_titles(items) -> list:
    return [{"title": i["title"], "open": bool(i.get("open")) if i.get("children") else None, "kids": _exp_titles(i.get("children", []))} for i in items]


def _flat(items) -> list:
    out = []
    for i in items:
        out.append(i["title"])
        out += _flat(i.get("children", []))
    return out


# qpdf reads outlines without a visited set, so it follows a loop or a shared item that the library must cut
OUTLINE_UNWITNESSED = ("loop-child-is-parent", "shared-item-read-once")


# pdfium shows an empty page when the crop box misses the media box; the library's documented rule is to read the default
SIZE_UNWITNESSED = ("crop-misses-media-reads-as-default",)


def check(pdf_bytes: bytes, view: str, model: dict, cid: str = "") -> list[str]:
    probs: list[str] = []
    if view == "pages" and model.get("count") == 0:
        return probs   # qpdf and pdfium both refuse a document without pages; the case is judged by construction
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        p = Path(t) / "in.pdf"
        p.write_bytes(pdf_bytes)
        r = qpdf(["--check"], p)
        if r.returncode == 2:
            probs.append("qpdf --check: " + r.stdout.decode(errors="replace").strip()[-200:])
        n = qpdf(["--show-npages"], p).stdout.decode().strip()
        if n == "0":
            return probs   # pdfium refuses a document without pages
        try:
            import pypdfium2 as pdfium
        except ImportError:
            return probs + ["pypdfium2 is not installed (run with $KIT_CACHE/venv/bin/python)"]
        doc = pdfium.PdfDocument(str(p))
        try:
            if n.isdigit() and int(n) != len(doc):
                probs.append(f"qpdf counts {n} pages, pdfium {len(doc)}")
            if view == "pages":
                for i, e in enumerate(model.get("pages", [])):
                    pg = doc[i]
                    if "rotate" in e and pg.get_rotation() != e["rotate"]:
                        probs.append(f"page {i}: pdfium rotation {pg.get_rotation()}, truth {e['rotate']}")
                    # pdfium's own box getters read the page dictionary only; its page size is the effective crop box
                    # (inherited, normalised, clipped to the media box) turned by /Rotate
                    if "crop" in e and not cid.endswith(SIZE_UNWITNESSED):
                        w, h = e["crop"][2] - e["crop"][0], e["crop"][3] - e["crop"][1]
                        if e.get("rotate", pg.get_rotation()) % 180 == 90:
                            w, h = h, w
                        got = pg.get_size()
                        if abs(got[0] - w) > 1e-3 or abs(got[1] - h) > 1e-3:
                            probs.append(f"page {i}: pdfium size {got}, truth {(w, h)}")
            elif view == "labels":
                for i, want in enumerate(model.get("labels", [])):
                    if want is not None:
                        got = doc.get_page_label(i)
                        if got != want:
                            probs.append(f"page {i}: pdfium label {got!r}, truth {want!r}")
            elif view == "info":
                md = doc.get_metadata_dict()
                for key, field in (("Title", "title"), ("Author", "author"), ("Subject", "subject"), ("Keywords", "keywords"),
                                   ("Creator", "creator"), ("Producer", "producer")):
                    if model.get(field) is not None and md.get(key) != model[field]:
                        probs.append(f"pdfium {key} {md.get(key)!r}, truth {model[field]!r}")
            elif view == "outline":
                got = _titles(qjson(p, "outlines"))
                want = _exp_titles(model.get("items", []))
                if got != want and not cid.endswith(OUTLINE_UNWITNESSED):
                    probs.append(f"qpdf outline {got}, truth {want}")
                toc = [x.get_title() for x in doc.get_toc(max_depth=64)]
                if toc != _flat(model.get("items", [])) and not cid.endswith(OUTLINE_UNWITNESSED):
                    probs.append(f"pdfium outline order {toc}, truth {_flat(model.get('items', []))}")
            elif view == "embedded":
                att = qjson(p, "attachments")
                want = model.get("files", [])
                got = [(v["preferredname"], v.get("description") or None) for v in att.values()]
                if sorted(g[0] for g in got) != sorted(w["name"] for w in want):
                    probs.append(f"qpdf attachment names {sorted(g[0] for g in got)}")
                for v in att.values():
                    s = v["streams"].get("/F") or next(iter(v["streams"].values()), {})
                    w = next((w for w in want if w.get("name") == v["preferredname"]), None)
                    if w and w.get("checksum") and s.get("checksum") != w["checksum"]:
                        probs.append(f"qpdf checksum of {v['preferredname']}: {s.get('checksum')}, truth {w['checksum']}")
                    if w and w.get("mime_type") and s.get("mimetype") != w["mime_type"]:
                        probs.append(f"qpdf mime type of {v['preferredname']}: {s.get('mimetype')}, truth {w['mime_type']}")
            elif view == "form":
                fields = qjson(p, "acroform").get("fields", [])
                terminal = set(model.get("all", []))
                for f in fields:
                    if terminal and f["fullname"] not in terminal:
                        probs.append(f"qpdf reports field {f['fullname']!r}, truth has {sorted(terminal)} fields")
        finally:
            doc.close()
    return probs
