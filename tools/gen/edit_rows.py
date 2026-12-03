#!/usr/bin/env python3
"""Rewrites the `status` and `cases` cells of the forms.*, annotate.* and model.language rows of docs/coverage.md from the
generated cases' tags (a pattern per directory where a whole directory carries the row, case ids otherwise)."""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.dont_write_bytecode = True
from gen import build, edit_common  # noqa: E402

specs = build.all_specs(["forms", "annotate"])
ids = [s.id for s in specs]
by_row = {}
for s in specs:
    for t in s.tags:
        by_row.setdefault(t[len("feature:"):], []).append(s.id)
pats = edit_common.compress(ids, by_row)
doc = ROOT / "docs" / "coverage.md"
out = []
for ln in doc.read_text("utf-8").splitlines():
    cells = [c.strip() for c in ln.strip()[1:-1].split("|")] if ln.startswith("|") else []
    if len(cells) == 7 and cells[0] in pats:
        extra = ""
        if cells[0] == "model.language":
            extra = cells[6] + ", "
        cells[5], cells[6] = "covered", extra + pats[cells[0]]
        ln = "| " + " | ".join(cells) + " |"
    out.append(ln)
doc.write_text("\n".join(out) + "\n", "utf-8")
missing = [r for r in re.findall(r"^\| ((?:forms|annotate)\.[\w.-]+) ", doc.read_text(), re.M) if r not in pats]
print("rows without cases:", missing)
