#!/usr/bin/env python3
"""Records the `seed` cases of the model suite: files already vendored for the syntax suite, read by independent tools
(qpdf for the object structure, pdfium for page labels, sizes and Info text) and never by the library under test.

    $KIT_CACHE/venv/bin/python tools/record/model_seeds.py [--write | --check]

A case names the vendored file by path (no copy). What it expects is stated per view and limited to what a witness
reports; the spec clause (ISO 32000-2) the witness's reading follows is in `refs`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT / "tools"))
sys.dont_write_bytecode = True
from gen import witness  # noqa: E402

SEEDS = KIT / "suites" / "syntax" / "seed"
OUT = KIT / "suites" / "model" / "seed"
# group/name -> views recorded for it
FILES = {
    "generated/raw-outlines-labels": ["pages", "outline", "labels"],
    "generated/raw-embedded-files": ["pages", "embedded"],
    "generated/raw-acroform": ["pages", "form"],
    "generated/raw-annotations": ["pages", "annotations"],
    "generated/raw-annotations-objstm": ["annotations"],
    "generated/raw-metadata": ["pages", "info"],
    "generated/raw-rotated-pages": ["pages"],
    "generated/raw-base-rotated-90": ["pages"],
    "generated/chrome-links-outline-objstm": ["pages", "outline", "annotations"],
    "generated/lo-report": ["pages", "info", "outline"],
    "pdf20examples/pdf-2.0-utf-8-string-and-annotation": ["pages", "info", "annotations"],
    "pdf20examples/simple-pdf-2.0-file": ["pages", "info"],
    "pdf20examples/pdf20-utf8-test": ["pages", "info"],
}
ROWS = {"pages": ["model.pages.collection", "model.pages.inherit", "model.geometry.boxes", "model.geometry.rotate"],
        "outline": ["model.outline"], "labels": ["model.labels"], "info": ["model.info"],
        "embedded": ["model.embedded"], "form": ["model.form.fields", "model.form.values"],
        "annotations": ["model.annotations"]}
REFS = {"pages": "ISO 32000-2 7.7.3 (page tree, inherited attributes) and 14.11.2 (page boundaries), read from the raw objects",
        "outline": "ISO 32000-2 12.3.3 (document outline), read by qpdf --json",
        "labels": "ISO 32000-2 12.4.2 (page labels), read by pdfium",
        "info": "ISO 32000-2 14.3.3 (document information dictionary), read by pdfium",
        "embedded": "ISO 32000-2 7.11.4 (embedded file streams), read by qpdf --json",
        "form": "ISO 32000-2 12.7.4 (field dictionaries), read by qpdf --json",
        "annotations": "ISO 32000-2 12.5.2 (annotation dictionaries), read from the raw objects"}


def qjson(pdf: Path, *keys: str) -> dict:
    r = subprocess.run([witness.qpdf_path(), "--json=2", *[f"--json-key={k}" for k in keys], str(pdf)], capture_output=True)
    return json.loads(r.stdout)


class Objects:
    def __init__(self, pdf: Path):
        data = qjson(pdf, "qpdf")["qpdf"]
        self.objs = {k[4:]: v["value"] if "value" in v else v for k, v in data[1].items() if k.startswith("obj:")}

    def get(self, v):
        for _ in range(64):
            if isinstance(v, str) and v.endswith(" R") and v.split()[0].isdigit():
                v = self.objs.get(v)
            else:
                break
        return v

    def dict(self, v):
        v = self.get(v)
        return v if isinstance(v, dict) else {}

    def text(self, v):
        v = self.get(v)
        if isinstance(v, str) and v[:2] == "u:":
            return v[2:]
        if isinstance(v, str) and v[:2] == "b:":
            return witness.text_of(bytes.fromhex(v[2:]))
        return None

    def num(self, x):
        x = self.get(x)
        return x if isinstance(x, (int, float)) else 0


def rect_of(o: Objects, v):
    a = o.get(v)
    if not isinstance(a, list) or len(a) != 4:
        return None
    n = [o.num(x) for x in a]
    return [min(n[0], n[2]), min(n[1], n[3]), max(n[0], n[2]), max(n[1], n[3])]


def inherited(o: Objects, page: dict, key: str):
    d = page
    for _ in range(64):
        if not d:
            break
        if key in d:
            return d[key]
        d = o.dict(d.get("/Parent"))
    return None


def pages_view(o: Objects, pdf: Path) -> dict:
    import pypdfium2 as pdfium
    qp = qjson(pdf, "pages")["pages"]
    out = []
    doc = pdfium.PdfDocument(str(pdf))
    for i, p in enumerate(qp):
        num = int(p["object"].split()[0])
        d = o.dict(p["object"])
        media = rect_of(o, inherited(o, d, "/MediaBox")) or [0, 0, 612, 792]
        crop = rect_of(o, inherited(o, d, "/CropBox")) or media
        crop = [max(crop[0], media[0]), max(crop[1], media[1]), min(crop[2], media[2]), min(crop[3], media[3])]
        rot = int(o.num(inherited(o, d, "/Rotate"))) % 360
        w, h = crop[2] - crop[0], crop[3] - crop[1]
        if rot % 180 == 90:
            w, h = h, w
        size = doc[i].get_size()
        if abs(size[0] - w) > 1e-3 or abs(size[1] - h) > 1e-3 or doc[i].get_rotation() != rot:
            raise SystemExit(f"{pdf}: the two witnesses disagree on page {i}: raw {w, h, rot}, pdfium {size}, {doc[i].get_rotation()}")
        out.append({"index": i, "object": num, "index_of": i, "media": media, "crop": crop, "rotate": rot})
    doc.close()
    return {"count": len(out), "pages": out}


def outline_view(o: Objects, pdf: Path) -> dict:
    def conv(items):
        res = []
        for it in items:
            e = {"title": it["title"], "children": conv(it["kids"])}
            if it["kids"]:
                e["open"] = it["open"]
            if it.get("destpageposfrom1"):
                e["destination"] = {"page": it["destpageposfrom1"] - 1}
            res.append(e)
        return res
    return {"items": conv(qjson(pdf, "outlines")["outlines"])}


def labels_view(o: Objects, pdf: Path) -> dict:
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(str(pdf))
    labels = [doc.get_page_label(i) for i in range(len(doc))]
    doc.close()
    return {"labels": labels, "page_labels": labels}


def info_view(o: Objects, pdf: Path) -> dict:
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(str(pdf))
    md = doc.get_metadata_dict()
    doc.close()
    res = {}
    for key, field in (("Title", "title"), ("Author", "author"), ("Subject", "subject"), ("Keywords", "keywords"), ("Creator", "creator"), ("Producer", "producer")):
        res[field] = md.get(key) or None
    return res


def embedded_view(o: Objects, pdf: Path) -> dict:
    att = qjson(pdf, "attachments")["attachments"]
    files = []
    for v in att.values():
        s = v["streams"].get("/F") or next(iter(v["streams"].values()), {})
        e = {"name": v["preferredname"], "has_content": True}
        if v.get("description"):
            e["description"] = v["description"]
        if s.get("mimetype"):
            e["mime_type"] = s["mimetype"]
        if s.get("checksum"):
            e["checksum"] = s["checksum"]
        files.append(e)
    return {"files": files}


def form_view(o: Objects, pdf: Path) -> dict:
    fields = qjson(pdf, "acroform")["acroform"].get("fields", [])
    # qpdf lists one entry per widget, so a field with several widgets repeats
    return {"terminal": list(dict.fromkeys(f["fullname"] for f in fields))}


def annotations_view(o: Objects, pdf: Path) -> dict:
    qp = qjson(pdf, "pages")["pages"]
    pages = []
    for i, p in enumerate(qp):
        d = o.dict(p["object"])
        annots = []
        for a in o.get(d.get("/Annots")) or []:
            ad = o.dict(a)
            if not ad:
                continue
            annots.append({"subtype": (ad.get("/Subtype") or "")[1:], "rect": rect_of(o, ad.get("/Rect")), "contents": o.text(ad.get("/Contents"))})
        pages.append({"index": i, "annotations": annots})
    return {"pages": pages}


VIEW_FN = {"pages": pages_view, "outline": outline_view, "labels": labels_view, "info": info_view, "embedded": embedded_view,
           "form": form_view, "annotations": annotations_view}


def specs() -> dict[str, str]:
    out = {}
    for name, views in FILES.items():
        pdf = SEEDS / name / "input.pdf"
        o = Objects(pdf)
        sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
        for view in views:
            model = VIEW_FN[view](o, pdf)
            if (view == "embedded" and not model["files"]) or (view == "form" and not model["terminal"]):
                continue   # nothing a witness reports, so nothing to judge
            group, slug = name.split("/")
            cid = f"seed:model/{group}/{slug}/{view}"
            case = {"id": cid, "suite": "model", "origin": "collection", "refs": [REFS[view], f"suites/syntax/seed/{name}"],
                    "tags": [f"feature:{r}" for r in ROWS[view]], "requires": ["model"],
                    "provenance": {"source": f"suites/syntax/seed/{name}/input.pdf (SOURCE.md)", "sha256": sha,
                                   "witness": "qpdf 12.4.2 --json=2 and pypdfium2 5.9.0 (tools/record/model_seeds.py)"},
                    "operation": {"type": "model", "input": {"path": f"suites/syntax/seed/{name}/input.pdf"}, "args": {"view": view}},
                    "expect": {"status": "ok", "model": model}}
            out[f"{group}/{slug}/{view}/case.json"] = json.dumps(case, indent=1, ensure_ascii=False) + "\n"
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    want = specs()
    if a.write:
        if OUT.exists():
            shutil.rmtree(OUT)
        for rel, text in want.items():
            p = OUT / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        print(f"wrote {len(want)} seed cases")
    if a.check:
        have = {p.relative_to(OUT).as_posix(): p.read_text("utf-8") for p in OUT.rglob("case.json")} if OUT.is_dir() else {}
        differ = [k for k in sorted(set(want) | set(have)) if want.get(k) != have.get(k)]
        for k in differ[:20]:
            print("differs:", k)
        print(f"model seeds: {len(want)} generated, {len(have)} committed, {len(differ)} differ")
        return 1 if differ else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
