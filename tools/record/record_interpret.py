#!/usr/bin/env python3
"""Records the expected display list of every `interpret` case from the operator semantics of ISO 32000-2.

    python3 tools/record/record_interpret.py [--write] [--check]

The recorder reads a case's own `input.pdf` (our generator wrote it; the reader in record_interpret_pdf.py is the
recorder's own), interprets the page's content stream the way clauses 8, 9, 11 and 12.5 say, and writes the result
in the display-list text format (docs/suite-interpret.md) to the file the case names as `expect.file`.

  --write  rewrite every `expected.txt`
  --check  recompute and report cases whose committed file differs (0 differ expected)

The recorder is total: input it does not understand is skipped the way the specification says a viewer skips it,
never an exception.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import record_interpret_core as core  # noqa: E402

KIT = HERE.parents[1]


def record_case(case_dir: Path, meta: dict) -> str:
    data = (case_dir / "input.pdf").read_bytes()
    return core.record(data, meta["operation"].get("args", {}))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--filter", default="")
    a = ap.parse_args()
    differ = n = 0
    for cj in sorted((KIT / "suites" / "interpret").rglob("case.json")):
        meta = json.loads(cj.read_text("utf-8"))
        ex = meta.get("expect", {})
        if "file" not in ex or a.filter not in meta["id"]:
            continue
        n += 1
        text = record_case(cj.parent, meta)
        out = cj.parent / ex["file"]
        if a.write:
            out.write_text(text, encoding="utf-8")
        elif not out.exists() or out.read_text("utf-8") != text:
            differ += 1
            print(f"differs: {meta['id']}")
    print(f"{n} cases recorded, {differ} differ")
    return 1 if differ and a.check else 0


if __name__ == "__main__":
    sys.exit(main())
