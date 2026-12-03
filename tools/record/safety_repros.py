#!/usr/bin/env python3
"""Records the `seed` cases of the safety suite: the minimised files that once crashed or hung a reader, taken from the
C# project's public test data, run as survival cases.

    python3 tools/record/safety_repros.py --source DIR [--write | --check]

DIR is the `testdata` directory of that project. A PDF is copied byte for byte. The three repros that are not PDFs (a
content stream and two font programs) are wrapped in the smallest page that uses them; the case's provenance says so.
Nothing here has an expected content: the case judges survival only.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT / "tools"))
sys.dont_write_bytecode = True
from gen.safety_pdf import skeleton  # noqa: E402
from gen import safety_fonts  # noqa: E402

REFS = ["onepdf-csharp testdata/repros (the project's own minimised reproductions of crashes and hangs; CC0 here, see SOURCE.md)",
        "ISO 32000-2 7.5 (file structure): a reader recovers what it can from damaged files and never fails outside its own error types"]
ENCRYPTED = {"encrypted-objstm-aes128": "up"}


def wrap(name: str, data: bytes) -> bytes:
    if name == "content-clip-outside-q-left-open" or name.startswith("tag-rounded-tj-adjustment"):
        return skeleton(content=data).build()
    if name == "fontembed-zero-glyph-count":
        return safety_fonts.font_pdf("ttf", data)
    raise SystemExit(f"no wrapper for {name}")


def entries(src: Path):
    for p in sorted((src / "repros").iterdir()):
        if p.suffix == ".pdf":
            yield p.stem, p.read_bytes(), "the file, byte for byte"
        elif p.suffix in (".txt", ".bin") and not p.name.endswith(".lines.txt"):
            yield p.stem, wrap(p.stem, p.read_bytes()), "wrapped in the smallest page that uses it (%s)" % p.name


def build(src: Path) -> dict:
    out = {}
    for stem, data, how in entries(src):
        case = {
            "id": f"seed:safety/repros/{stem}", "suite": "safety", "origin": "bug",
            "refs": REFS, "tags": [], "requires": ["survive"],
            "provenance": {"source": f"onepdf-csharp testdata/repros/{stem} ({how})", "licence": "CC0-1.0, as SOURCE.md records",
                           "witness": "none: the case judges survival (time, memory and the kind of error), never content"},
            "operation": {"type": "survive", "input": {"file": "input.pdf"}, "limits": {"time_ms": 30000, "memory_mb": 1024}},
            "expect": {"survive": {"errors": ["format", "limit"]}},
        }
        if stem in ENCRYPTED:
            case["operation"]["args"] = {"password": ENCRYPTED[stem]}
            case["expect"]["survive"]["errors"] = ["format", "limit", "encryption", "password"]
        out[f"suites/safety/seed/repros/{stem}"] = (case, data)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, type=Path)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    cases = build(a.source)
    differ = 0
    for rel, (case, data) in cases.items():
        d = KIT / rel
        text = json.dumps(case, indent=1, ensure_ascii=False) + "\n"
        if a.write:
            d.mkdir(parents=True, exist_ok=True)
            (d / "case.json").write_text(text, "utf-8")
            (d / "input.pdf").write_bytes(data)
        if a.check:
            if not (d / "case.json").exists() or (d / "case.json").read_text("utf-8") != text or (d / "input.pdf").read_bytes() != data:
                differ += 1
                print(f"differs: {rel}")
    print(f"{len(cases)} repro cases, {differ} differ")
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
