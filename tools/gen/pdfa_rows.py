#!/usr/bin/env python3
"""Rewrites the `status` and `cases` cells of the pdfa.* and convert.* rows of docs/coverage.md from the cases' tags (a pattern per
directory where a whole directory carries the row, case ids otherwise)."""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.dont_write_bytecode = True
from gen import edit_common  # noqa: E402

ids, by_row = [], {}
for suite in ("pdfa", "convert"):
    for p in sorted((ROOT / "suites" / suite).rglob("case.json")):
        c = json.loads(p.read_text("utf-8"))
        ids.append(c["id"])
        for t in c.get("tags", []):
            if t.startswith("feature:"):
                by_row.setdefault(t[len("feature:"):], []).append(c["id"])
pats = edit_common.compress(ids, by_row)
doc = ROOT / "docs" / "coverage.md"
out = []
for ln in doc.read_text("utf-8").splitlines():
    cells = [c.strip() for c in ln.strip()[1:-1].split("|")] if ln.startswith("|") else []
    if len(cells) == 7 and cells[0] in pats:
        cells[5], cells[6] = "covered", pats[cells[0]]
        ln = "| " + " | ".join(cells) + " |"
    out.append(ln)
doc.write_text("\n".join(out) + "\n", "utf-8")
rows = re.findall(r"^\| ((?:pdfa|convert)\.[\w.-]+) .*\| (\w[\w-]*) \|", doc.read_text(), re.M)
print("rows without cases:", [r for r, _ in rows if r not in pats and _ != "api-shape-only"])
