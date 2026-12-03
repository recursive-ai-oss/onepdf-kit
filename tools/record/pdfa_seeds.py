#!/usr/bin/env python3
"""Records the `seed` cases of the pdfa suite: the veraPDF corpus files written for PDF/A-2 and PDF/A-3, taken unmodified from the
C# project's public test data. The expectation is veraPDF's own verdict (run here, at the pinned version) for the flavour the corpus
directory names: a file it accepts must draw no violation from the library's check, and a file it rejects must be reported by the
library for every failed clause the library documents as checked (docs/suite-pdfa.md).

    KIT_CACHE=... python3 tools/record/pdfa_seeds.py --source DIR [--write | --check]

DIR is the `testdata` directory of that project.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT / "tools"))
sys.dont_write_bytecode = True
from onepdf_kit import verapdf  # noqa: E402

FLAVOURS = {"PDF_A-2a": "2a", "PDF_A-2b": "2b", "PDF_A-2u": "2u", "PDF_A-3b": "3b"}
# The clauses the library's check covers (its documentation lists them); a failed clause outside this list is not expected from it.
CHECKED = ("6.1.2", "6.1.3", "6.1.7", "6.1.10", "6.1.13", "6.2.2", "6.2.3", "6.2.4.2", "6.2.4.3", "6.2.5", "6.2.6", "6.2.8.1", "6.2.8.2",
           "6.2.9", "6.2.10", "6.3", "6.4", "6.5", "6.6.2.1", "6.6.4", "6.8", "6.9")
REFS = ["ISO 19005-2:2011 and ISO 19005-3:2012: the clause each veraPDF corpus file is built to break or to satisfy"]


def slug(rel: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", Path(rel).stem.lower().replace("verapdf test suite ", "")).strip("-")


def covered(clause: str) -> bool:
    return any(clause == c or clause.startswith(c + ".") for c in CHECKED)


def case_files(flavour_dir: str, rel: str, root: Path) -> dict:
    data = (root / "verapdf" / rel).read_bytes()
    fl = FLAVOURS[flavour_dir]
    rep = verapdf.validate(data, fl)
    top = sorted({c for c in rep.clauses() if covered(c)})
    part, conf = int(fl[0]), fl[1].upper()
    violations = {"empty": True} if rep.compliant else ({"clauses": top} if top else {})
    exp = {"status": "ok", "input_verapdf": {"flavour": fl, "compliant": rep.compliant, "fails": sorted(rep.clauses())},
           "reports": {"0": {"violations": violations}} if violations else {}}
    cid = f"seed:pdfa/verapdf/{fl}-{slug(rel)}"
    case = {"id": cid, "suite": "pdfa", "origin": "collection", "refs": REFS,
            "tags": ["feature:pdfa.check", "feature:pdfa.options.part", "feature:pdfa.options.conformance"], "requires": ["pdfa_work"],
            "provenance": {"source": f"testdata/verapdf/{rel} of the C# project (copied unmodified, see SOURCE.md)", "sha256": hashlib.sha256(data).hexdigest(),
                           "expectation": f"veraPDF {verapdf.version()} --flavour {fl}; no library under test was consulted"},
            "operation": {"type": "pdfa_work", "input": {"file": "input.pdf"},
                          "args": {"open": {"editing": False}, "steps": [{"do": "check", "options": {"part": part, "conformance": conf}}]}},
            "expect": exp}
    return {"case.json": (json.dumps(case, indent=1, ensure_ascii=False) + "\n").encode(), "input.pdf": data}


def convert_files(flavour_dir: str, rel: str, root: Path) -> dict:
    """The same file offered to the converter: it either converts (and veraPDF accepts the result) or refuses with reasons."""
    data = (root / "verapdf" / rel).read_bytes()
    fl = FLAVOURS[flavour_dir]
    part, conf = int(fl[0]), fl[1].upper()
    if conf == "A":
        conf = "B"
    flavour = f"{part}{conf.lower()}"
    cid = f"seed:convert/verapdf/{fl}-{slug(rel)}"
    case = {"id": cid, "suite": "convert", "origin": "collection",
            "refs": ["ISO 19005-2:2011 and ISO 19005-3:2012: a converted file satisfies every clause; a file that cannot be converted is refused with reasons"],
            "tags": ["feature:convert.document", "feature:convert.refuse", "feature:convert.options.conformance"], "requires": ["pdfa_convert"],
            "provenance": {"source": f"testdata/verapdf/{rel} of the C# project (copied unmodified, see SOURCE.md)", "sha256": hashlib.sha256(data).hexdigest(),
                           "expectation": f"veraPDF {verapdf.version()} --flavour {flavour} on the converted file; no library under test was consulted"},
            "operation": {"type": "pdfa_convert", "input": {"file": "input.pdf"},
                          "args": {"options": {"part": part, "conformance": conf, "provider": "package"}}},
            "expect": {"status": "ok", "either": True, "output": {"verapdf": flavour, "header_version": "1.7"}}}
    return {"case.json": (json.dumps(case, indent=1, ensure_ascii=False) + "\n").encode(), "input.pdf": data}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    root = Path(a.source)
    made = {}
    for fd in sorted(FLAVOURS):
        for p in sorted((root / "verapdf" / fd).rglob("*.pdf")):
            rel = p.relative_to(root / "verapdf").as_posix()
            files = case_files(fd, rel, root)
            made[f"{FLAVOURS[fd]}-{slug(rel)}"] = files
    print(f"{len(made)} seed cases")
    cmade = {}
    for fd in sorted(FLAVOURS):
        for p in sorted((root / "verapdf" / fd).rglob("*.pdf")):
            rel = p.relative_to(root / "verapdf").as_posix()
            cmade[f"{FLAVOURS[fd]}-{slug(rel)}"] = convert_files(fd, rel, root)
    base = KIT / "suites" / "pdfa" / "seed" / "verapdf"
    cbase = KIT / "suites" / "convert" / "seed" / "verapdf"
    if a.write:
        import shutil
        for b, m in ((base, made), (cbase, cmade)):
            shutil.rmtree(b, ignore_errors=True)
            for name, files in m.items():
                d = b / name
                d.mkdir(parents=True, exist_ok=True)
                for f, data in files.items():
                    (d / f).write_bytes(data)
    if a.check:
        rc = 0
        for b, m in ((base, made), (cbase, cmade)):
            have = {p.relative_to(b).as_posix(): p.read_bytes() for p in b.rglob("*") if p.is_file()} if b.is_dir() else {}
            want = {f"{n}/{f}": data for n, fs in m.items() for f, data in fs.items()}
            differ = [k for k in sorted(set(have) | set(want)) if have.get(k) != want.get(k)]
            for k in differ[:20]:
                print("differs:", k)
            print(f"{b.relative_to(KIT)}: {len(differ)} differ")
            rc |= 1 if differ else 0
        return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
