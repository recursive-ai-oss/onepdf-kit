#!/usr/bin/env python3
"""Generate the kit's own cases.

    python3 tools/gen/build.py [--suite syntax|filters ...] [--write] [--check] [--witness]

  --write    rewrite suites/<suite>/own from the generator
  --check    regenerate in memory and report files that differ from the committed ones (0 differ expected)
  --witness  read every generated file with qpdf (and pdfium for CCITT) and report any disagreement with the truth
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.dont_write_bytecode = True
from gen import casegen, common  # noqa: E402

KIT = casegen.KIT


def all_specs(suites: list[str]) -> list:
    out = []
    if "syntax" in suites:
        from gen import syntax_structure, syntax_lexical, syntax_streams
        out += syntax_structure.cases() + syntax_lexical.cases() + syntax_streams.cases()
    if "model" in suites:
        from gen import model_pages, model_meta, model_nav, model_data
        out += model_pages.cases() + model_meta.cases() + model_nav.cases() + model_data.cases()
    if "filters" in suites:
        from gen import filter_cases
        out += filter_cases.cases()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", action="append", choices=["syntax", "filters", "model"])
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--witness", action="store_true")
    a = ap.parse_args()
    suites = a.suite or ["syntax", "filters", "model"]
    specs = all_specs(suites)
    print(f"{len(specs)} generated cases")
    rc = 0
    if a.witness:
        from gen import witness
        bad = 0
        for s in specs:
            w = common.WITNESS.get(s.id)
            if not w:
                continue
            try:
                probs = witness.check(w["pdf"], w["objects"], w["probe"])
            except RuntimeError as e:
                probs = [str(e)]
            if probs:
                bad += 1
                print(f"WITNESS DISAGREES {s.id}")
                for p in probs[:5]:
                    print("   ", p)
        print(f"witness: {len([s for s in specs if s.id in common.WITNESS])} files read, {bad} disagree")
        rc |= 1 if bad else 0
    if a.write:
        for suite in suites:
            casegen.replace_tree(suite, "own")
        casegen.write_all(specs, KIT)
        print("written")
    if a.check:
        rc |= casegen.check(specs, suites, {s: "own" for s in suites})
    return rc


if __name__ == "__main__":
    sys.exit(main())
