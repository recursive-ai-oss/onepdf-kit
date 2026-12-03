#!/usr/bin/env python3
"""Records the `seed` cases of the syntax suite: well-formed files taken unmodified from the C# project's public test
data, with the expectation read from qpdf (never from the library under test).

    python3 tools/record/syntax_seeds.py --source DIR [--write | --check]

DIR is the `testdata` directory of that project. Files with any qpdf warning are left out: repairs belong to the
`repair` suite. Each case holds the file as `input.pdf` byte for byte, and expects every object's value, and the stored
and decoded digests of each stream whose filters qpdf decodes (Flate, LZW, ASCIIHex, ASCII85, RunLength).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT / "tools"))
sys.dont_write_bytecode = True
from gen import witness  # noqa: E402

GENERAL = {"/FlateDecode", "/LZWDecode", "/ASCIIHexDecode", "/ASCII85Decode", "/RunLengthDecode", "/Fl", "/LZW", "/AHx", "/A85", "/RL"}
# qpdf's reading of these differs from the bytes in the file, so it cannot witness them.
SKIP = {"verapdf/Isartor test files/PDFA-1b/6.1 File structure/6.1.3 File trailer/isartor-6-1-3-t02-fail-a.pdf"}
REFS = ["ISO 32000-2 7.5 (file structure) and 7.3 (objects): the objects of the file as qpdf reads them"]


def listing() -> list[tuple[str, str]]:
    """(group, relative path under testdata) of every seed, in a fixed order."""
    out = [("generated", f"generated/pdf/{n}.pdf") for n in (
        "raw-acroform", "raw-annotations", "raw-annotations-objstm", "raw-appearance-markup", "raw-appearance-markup-needap",
        "raw-appearance-widgets", "raw-appearance-widgets-needap", "raw-base", "raw-base-linearized", "raw-base-objstm",
        "raw-base-rotated-90", "raw-embedded-files", "raw-incremental-update", "raw-knockout-paint", "raw-knockout-tk",
        "raw-metadata", "raw-outlines-labels", "raw-pattern-tiling", "raw-rotated-pages", "raw-shading-axial-radial",
        "raw-shading-mesh", "raw-std14-encodings", "raw-type3", "chrome-links-outline-objstm", "lo-report")]
    out += [("repros", f"repros/{n}.pdf") for n in ("appearance-short-line-ending-array", "pages-duplicate-dangling-reference")]
    out += [("pdf20examples", f"pdf20examples/{n}.pdf") for n in (
        "PDF 2.0 UTF-8 string and annotation", "PDF 2.0 image with BPC", "PDF 2.0 via incremental save", "PDF 2.0 with offset start",
        "PDF 2.0 with page level output intent", "Simple PDF 2.0 file", "pdf20-utf8-test")]
    sel = (Path(__file__).parent / "syntax_seeds_verapdf.txt").read_text("utf-8").splitlines()
    out += [("verapdf", f"verapdf/{p}") for p in sel if p]
    return out


def slug(path: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", Path(path).stem).strip("-").lower()


def clean(pdf: bytes) -> bool:
    with tempfile.NamedTemporaryFile(suffix=".pdf", dir=None) as f:
        f.write(pdf)
        f.flush()
        r = subprocess.run([witness.qpdf_path(), "--check", f.name], capture_output=True)
    return r.returncode == 0 and b"WARNING" not in r.stderr + r.stdout and b"ERROR" not in r.stderr + r.stdout


def expectation(pdf: bytes) -> tuple[dict, list[str]]:
    j = witness.run_qpdf(pdf, "none")["qpdf"][1]
    size = j["trailer"]["value"]["/Size"]
    objs = witness.objects_of(pdf)
    out = []
    tags = {"open.path", "cos.stream.read"}
    for n in sorted(objs):
        e = objs[n]
        v = e["value"]
        if isinstance(v, dict) and "stream" in v:
            s = v["stream"]
            filt = s["dict"].get("Filter")
            names = [filt] if isinstance(filt, dict) and "name" in filt else [x for x in (filt if isinstance(filt, list) else [])]
            names = ["/" + (x["name"] if isinstance(x, dict) else "") for x in names]
            st = {"dict": s["dict"], "raw": s["raw"]}
            if all(x in GENERAL for x in names):
                st["decoded"] = s["decoded"]
            v = {"stream": st}
        out.append({"number": n, "generation": e["generation"], "value": v})
    return {"status": "ok", "objects": out, "size": size}, sorted(tags)


def case_files(group: str, rel: str, root: Path) -> dict | None:
    data = (root / rel).read_bytes()
    if not clean(data):
        return None
    exp, tagset = expectation(data)
    size = exp.pop("size")
    head = re.match(rb"\s*%PDF-(\d\.\d)", data[:1100])
    if re.search(rb"/Type\s*/XRef", data):
        tagset.append("xref.stream")
    if re.search(rb"/Type\s*/ObjStm", data):
        tagset.append("xref.objstm")
    if re.search(rb"(?m)^xref\s*$", data):
        tagset.append("xref.table")
    if data.count(b"startxref") > 1:
        tagset.append("xref.revisions")
    cid = f"seed:syntax/{group}/{slug(rel)}"
    case = {"id": cid, "suite": "syntax", "origin": "collection",
            "refs": REFS, "tags": [f"feature:{t}" for t in sorted(set(tagset))], "requires": ["dump"],
            "provenance": {"source": f"testdata/{rel} of the C# project (copied unmodified, see SOURCE.md)", "sha256": hashlib.sha256(data).hexdigest(),
                           "expectation": "qpdf 12.3.2 --json=2 (tools/gen/witness.py); no library under test was consulted"},
            "operation": {"type": "dump", "input": {"file": "input.pdf"}, "args": {"probe": [1, size]}},
            "expect": exp}
    return {"case.json": (json.dumps(case, indent=1, ensure_ascii=False) + "\n").encode(), "input.pdf": data}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    root = Path(a.source)
    made, skipped = {}, []
    for group, rel in listing():
        if rel in SKIP:
            continue
        files = case_files(group, rel, root)
        if files is None:
            skipped.append(rel)
            continue
        made[f"{group}/{slug(rel)}"] = files
    print(f"{len(made)} seed cases; {len(skipped)} left out because qpdf warns: {skipped}")
    base = KIT / "suites" / "syntax" / "seed"
    if a.write:
        import shutil
        shutil.rmtree(base, ignore_errors=True)
        for name, files in made.items():
            d = base / name
            d.mkdir(parents=True, exist_ok=True)
            for f, b in files.items():
                (d / f).write_bytes(b)
    if a.check:
        differ = 0
        have = {p.relative_to(base).as_posix(): p.read_bytes() for p in base.rglob("*") if p.is_file()} if base.is_dir() else {}
        want = {f"{n}/{f}": b for n, fs in made.items() for f, b in fs.items()}
        for k in sorted(set(have) | set(want)):
            if have.get(k) != want.get(k):
                differ += 1
                print("differs:", k)
        print(f"{differ} differ")
        return 1 if differ else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
