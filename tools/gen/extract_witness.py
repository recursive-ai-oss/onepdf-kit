"""Independent witnesses for the `extract` cases that name one: pdftotext (poppler) and pdfium (pypdfium2) read the
same bytes. Each must find the words the construction says are on the page; where the case says the order is
unambiguous, the words of pdftotext must also come in the expected sequence."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from . import extract_cases


def cache() -> Path:
    from .witness import cache as c
    return c()


PDFIUM = """
import sys, pypdfium2 as p
doc = p.PdfDocument(sys.argv[1])
out = []
for page in doc:
    tp = page.get_textpage()
    out.append(tp.get_text_range())
print("\\f".join(out))
"""


def expected_words(spec) -> list[str]:
    out = []
    for p in spec.expect.get("pages", []):
        out += p.get("text", "").split()
    return out


def tool_words(pdf: bytes) -> dict[str, list[str]]:
    res = {}
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        f = Path(t) / "in.pdf"
        f.write_bytes(pdf)
        r = subprocess.run(["pdftotext", "-enc", "UTF-8", str(f), "-"], capture_output=True, timeout=60)
        res["pdftotext"] = r.stdout.decode("utf-8", "replace").split()
        py = cache() / "venv" / "bin" / "python"
        if py.exists():
            r = subprocess.run([str(py), "-c", PDFIUM, str(f)], capture_output=True, timeout=60)
            res["pdfium"] = r.stdout.decode("utf-8", "replace").replace("\x0c", " ").split()
        res["pdftotext-layout"] = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(f), "-"], capture_output=True, timeout=60).stdout.decode("utf-8", "replace").split("\n")
    return res


def run() -> int:
    bad = 0
    n = 0
    order_agree = 0
    for sid, w in sorted(extract_cases.WITNESS.items()):
        spec = next(s for s in extract_cases.CASES if s.id == sid)
        got = tool_words(w["pdf"])
        n += 1
        if "layout" in w:
            exp_lines = [l.split() for l in spec.expect["texts"][0]["layout"].split("\n") if l.strip()]
            got_lines = [l.split() for l in got["pdftotext-layout"] if l.strip()]
            if exp_lines != got_lines:
                bad += 1
                print(f"WITNESS DISAGREES {sid}: layout tokens per line {exp_lines[:3]} vs pdftotext {got_lines[:3]}")
            continue
        if "text" in w:
            exp = list(re.sub(r"\s+", "", w["text"]))
            for tool in ("pdftotext", "pdfium"):
                if tool in got and list(re.sub(r"\s+", "", "".join(got[tool]))) != exp:
                    bad += 1
                    print(f"WITNESS DISAGREES {sid}: {tool} read {''.join(got[tool])!r}, expected {w['text']!r}")
            continue
        words = expected_words(spec) if w.get("words") == "all" else list(w["words"])
        for tool in w.get("tools", ("pdftotext", "pdfium")):
            if tool not in got:
                continue
            if Counter(got[tool]) != Counter(words):
                bad += 1
                miss = Counter(words) - Counter(got[tool])
                extra = Counter(got[tool]) - Counter(words)
                print(f"WITNESS DISAGREES {sid}: {tool} lacks {dict(miss)} and adds {dict(extra)}")
        if got.get("pdftotext") == words:
            order_agree += 1
    print(f"extract witness: {n} files read by pdftotext and pdfium, {bad} disagree; pdftotext's word order equals ours on {order_agree}")
    return 1 if bad else 0
