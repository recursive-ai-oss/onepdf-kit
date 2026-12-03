#!/usr/bin/env python3
"""Writes the `seed` cases of the interpret suite: real files, judged by structural invariants only.

    python3 tools/record/interpret_seeds.py --source DIR [--write | --check]

DIR is the `testdata` directory of the C# project. Two groups:

- `realworld`: 22 PDFs made by real producers (two smaller files from each of eleven categories), copied unmodified to
  `suites/interpret/seed/realworld/<name>/input.pdf` with their source and licence in that directory's SOURCE.md. Each is
  interpreted at its first page and at a later page.
- `vendored`: files already vendored for the syntax suite (named by path, never copied again).

The standard does not say what a real file's display list is, so no expected text is recorded. A case states what must hold
for any correct interpretation (`expect.invariants`, docs/suite-interpret.md): the page is complete, every bracket (clip,
group, soft mask, marked content, pattern, glyph, annotation) is closed, no number is nan, inf or huge, and every item's
device-space bounds are finite and ordered. The page counts come from qpdf.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT / "tools"))
sys.dont_write_bytecode = True
from gen import witness  # noqa: E402

OUT = KIT / "suites" / "interpret" / "seed"
VENDORED = KIT / "suites" / "syntax" / "seed"
REFS = ["docs/display-list-format.md (brackets, numbers, boxes)", "ISO 32000-2 8.4.2 (q and Q nest), 8.5.4 (clipping), 11.4 (groups), 14.6 (marked content)"]
ROWS = ["interpret.page", "interpret.displaylist.record"]
MAX_SIZE = 400_000


def npages(pdf: Path) -> int:
    r = subprocess.run([witness.qpdf_path(), "--show-npages", str(pdf)], capture_output=True, text=True)
    return int(r.stdout.strip()) if r.returncode in (0, 3) and r.stdout.strip().isdigit() else 1


def selection(root: Path) -> list[dict]:
    rows = [r for r in csv.DictReader((root / "MANIFEST.csv").open(encoding="utf-8")) if r["path"].startswith("testdata/realworld/pdf/")]
    by = {}
    for r in rows:
        p = root / r["path"].removeprefix("testdata/")
        cat = p.name.rsplit("-", 2)[0]
        by.setdefault(cat, []).append((p.stat().st_size, p.name, r))
    out = []
    for cat in sorted(by):
        small = [x for x in sorted(by[cat]) if x[0] <= MAX_SIZE][:2]
        out += [x[2] | {"file": root / x[2]["path"].removeprefix("testdata/")} for x in small]
    return out


def case(cid: str, source: str, sha: str, inp: dict, page: int) -> dict:
    return {"id": cid, "suite": "interpret", "origin": "collection", "refs": REFS, "tags": [f"feature:{r}" for r in ROWS], "requires": ["interpret"],
            "provenance": {"source": source, "sha256": sha,
                           "expectation": "invariants only: no expected display list exists for a real file (docs/suite-interpret.md, Judged by invariants)"},
            "operation": {"type": "interpret", "input": inp, "args": {"page": page, "items": True}},
            "expect": {"status": "ok", "invariants_only": True, "invariants": {"finite": True, "items_sane": True, "min_records": 3}}}


def build(root: Path) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    sources = ["# Real files for the interpretation seeds\n",
               "Unmodified copies of PDFs from the C# project's `testdata/realworld/` (its `MANIFEST.csv` lists each file's source, licence and SHA-256).",
               "US federal works (17 U.S.C. 105) are in the public domain. CC BY 4.0 files keep their attribution: licence text at",
               "https://creativecommons.org/licenses/by/4.0/legalcode. `tools/record/interpret_seeds.py --check` verifies every digest.\n",
               "| file | source | licence | SHA-256 | attribution |", "|---|---|---|---|---|"]
    for r in selection(root):
        f = r["file"]
        data = f.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        if sha != r["sha256"]:
            raise SystemExit(f"{f.name}: digest differs from MANIFEST.csv")
        slug = f.stem
        n = npages(f)
        pages = sorted({0, min(n - 1, 2)})
        files[f"realworld/{slug}/input.pdf"] = data
        for p in pages:
            c = case(f"seed:interpret/realworld/{slug}/p{p}", f"testdata/realworld/pdf/{f.name} of the C# project (copied unmodified, see SOURCE.md)", sha, {"path": f"suites/interpret/seed/realworld/{slug}/input.pdf"}, p)
            files[f"realworld/{slug}/p{p}/case.json"] = (json.dumps(c, indent=1, ensure_ascii=False) + "\n").encode()
        sources.append(f"| `{f.name}` | {r['source_url']} | {r['license']} | `{sha}` | {r['attribution']} |")
    # files vendored for the syntax suite: by path
    for group in ("generated", "pdf20examples"):
        for d in sorted((VENDORED / group).iterdir()):
            pdf = d / "input.pdf"
            data = pdf.read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            c = case(f"seed:interpret/vendored/{group}/{d.name}", f"suites/syntax/seed/{group}/{d.name}/input.pdf (SOURCE.md)", sha,
                     {"path": f"suites/syntax/seed/{group}/{d.name}/input.pdf"}, 0)
            files[f"vendored/{group}/{d.name}/case.json"] = (json.dumps(c, indent=1, ensure_ascii=False) + "\n").encode()
    files["realworld/SOURCE.md"] = ("\n".join(sources) + "\n").encode()
    return files


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    made = build(Path(a.source))
    ncase = sum(1 for k in made if k.endswith("case.json"))
    print(f"{ncase} seed cases, {sum(1 for k in made if k.endswith('input.pdf'))} vendored files")
    if a.write:
        shutil.rmtree(OUT, ignore_errors=True)
        for k, b in made.items():
            p = OUT / k
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b)
    if a.check:
        have = {p.relative_to(OUT).as_posix(): p.read_bytes() for p in OUT.rglob("*") if p.is_file()} if OUT.is_dir() else {}
        differ = 0
        for k in sorted(set(have) | set(made)):
            if have.get(k) != made.get(k):
                differ += 1
                print("differs:", k)
        print(f"{differ} differ")
        return 1 if differ else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
