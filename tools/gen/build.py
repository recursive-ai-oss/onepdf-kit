#!/usr/bin/env python3
"""Generate the kit's own cases.

    python3 tools/gen/build.py [--suite syntax|filters|interpret ...] [--write] [--check] [--witness]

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


# Every suite with generated cases, one per line so suites added side by side merge cleanly.
SUITES = [
    "syntax",
    "filters",
    "model",
    "interpret",
    "write",
    "pages",
    "create",
    "fonts",
    "extract",
    "repair",
    "decrypt",
    "safety",
    "layout",
    "forms",
    "annotate",
    "sign",
    "pdfua",
    "tagging",
    "structure",
    "pdfa",
    "convert",
    "hyphenation",
]


def all_specs(suites: list[str]) -> list:
    out = []
    if "syntax" in suites:
        from gen import access_cases, open_cases, syntax_structure, syntax_lexical, syntax_streams
        out += syntax_structure.cases() + syntax_lexical.cases() + syntax_streams.cases() + open_cases.cases()
        from gen import syntax_gaps
        out += access_cases.cases() + syntax_gaps.cases()
    if "safety" in suites:
        from gen import limits_cases
        out += limits_cases.cases()
        from gen import safety_cycles
        out += safety_cycles.cases()
        from gen import safety_data
        out += safety_data.cases()
        from gen import safety_streams
        out += safety_streams.cases()
        from gen import safety_fonts
        out += safety_fonts.cases()
        from gen import safety_files
        out += safety_files.cases()
    if "decrypt" in suites:
        from gen import decrypt_cases
        out += decrypt_cases.cases()
    if "repair" in suites:
        from gen import repair_cases, repair_filters, repair_pages_cases, repair_syntax_cases
        out += repair_cases.cases() + repair_syntax_cases.cases() + repair_pages_cases.cases() + repair_filters.cases()
        from gen import repair_strings
        out += repair_strings.cases()
    if "model" in suites:
        from gen import model_pages, model_meta, model_nav, model_data
        out += model_pages.cases() + model_meta.cases() + model_nav.cases() + model_data.cases()
    if "filters" in suites:
        from gen import filter_cases, filter_ccitt, filter_gaps
        out += filter_cases.cases() + filter_ccitt.cases() + filter_gaps.cases()
    if "interpret" in suites:
        from gen import interpret_cases
        out += interpret_cases.cases()
    if "write" in suites:
        from gen import write_cases
        out += write_cases.cases()
    if "pages" in suites:
        from gen import pages_cases3
        out += pages_cases3.cases()
    if "create" in suites:
        from gen import create_cases
        out += create_cases.cases()
    if "pdfa" in suites:
        from gen import pdfa_cases, pdfa_cases2, pdfa_more
        out += pdfa_cases.cases() + pdfa_cases2.cases() + pdfa_more.cases()
    if "convert" in suites:
        from gen import convert_cases, convert_more
        out += convert_cases.cases() + convert_more.cases()
    if "fonts" in suites:
        from gen import fonts_cases
        out += fonts_cases.cases()
    if "extract" in suites:
        from gen import extract_cases
        out += extract_cases.cases()
    if "layout" in suites:
        from gen import layout_all
        out += layout_all.cases()
    if "forms" in suites:
        from gen import forms_cases, forms_cases2
        out += forms_cases.cases() + forms_cases2.cases()
    if "annotate" in suites:
        from gen import annotate_cases, annotate_red
        out += annotate_cases.cases() + annotate_red.cases()
    if "sign" in suites:
        from gen import sign_cases
        out += sign_cases.cases()
    if "pdfua" in suites:
        from gen import pdfua_cases
        out += pdfua_cases.cases()
    if "tagging" in suites:
        from gen import tagging_all
        out += tagging_all.cases()
    if "structure" in suites:
        from gen import structure_cases
        out += structure_cases.cases()
    if "hyphenation" in suites:
        from gen import hyph_cases
        out += hyph_cases.cases()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", action="append", choices=SUITES)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--witness", action="store_true")
    a = ap.parse_args()
    suites = a.suite or SUITES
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
        print(f"witness: {len([s for s in specs if s.id in common.WITNESS])} files read by qpdf, {bad} disagree")
        try:
            import pypdfium2
        except ImportError:
            print("pdfium witness: NOT RUN (needs pypdfium2: run with $KIT_CACHE/venv/bin/python)")
            bad += 1
        else:
            n = bad3 = 0
            for s in specs:
                w = common.PDFIUM.get(s.id)
                if not w:
                    continue
                n += 1
                try:
                    doc = pypdfium2.PdfDocument(w["pdf"])
                    pages = len(doc)
                    doc.close()
                except Exception as e:  # noqa: BLE001
                    pages = f"failed: {e}"
                if pages != w["pages"]:
                    bad3 += 1
                    print(f"PDFIUM DISAGREES {s.id}: pages {pages}, truth {w['pages']}")
            print(f"pdfium witness: {n} files opened, page counts compared, {bad3} disagree")
            bad += bad3
        if "model" in suites:
            from gen import model_witness
            n = bad4 = 0
            for s in specs:
                if s.suite != "model" or "input.pdf" not in s.files:
                    continue
                n += 1
                try:
                    probs = model_witness.check(s.files["input.pdf"], s.args["view"], s.expect["model"], s.id)
                except Exception as e:  # noqa: BLE001
                    probs = [f"witness failed: {e}"]
                if probs:
                    bad4 += 1
                    print(f"MODEL WITNESS DISAGREES {s.id}")
                    for p in probs[:4]:
                        print("   ", p)
            print(f"model witness: {n} files read by qpdf and pdfium, {bad4} disagree")
            bad += bad4
        if "filters" in suites:
            try:
                from gen import ccitt_witness, filter_ccitt
                import pypdfium2, PIL  # noqa: F401
            except ImportError:
                print("ccitt witness: NOT RUN (needs pypdfium2 and Pillow: run with $KIT_CACHE/venv/bin/python)")
                bad += 1
            else:
                n = bad2 = 0
                for cid, entry in filter_ccitt.CCITT_WITNESS.items():
                    if entry["unwitnessed"] or entry["prefix"] is not None:
                        continue
                    n += 1
                    probs = ccitt_witness.check(entry)
                    if probs:
                        bad2 += 1
                        print(f"CCITT WITNESS DISAGREES {cid}")
                        for p in probs[:3]:
                            print("   ", p)
                print(f"ccitt witness: {n} pictures decoded by pdfium (and libtiff where it has the mode), {bad2} disagree")
                bad += bad2
        if "extract" in suites:
            from gen import extract_witness
            bad += extract_witness.run()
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
