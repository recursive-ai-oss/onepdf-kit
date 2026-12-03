"""Fills the `cases` and `status` cells of the `extract` rows of docs/coverage.md from the tags the generated cases carry.

    python3 tools/gen/extract_map.py          rewrite the cells
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.dont_write_bytecode = True
from gen import casegen, extract_cases  # noqa: E402

DOC = casegen.KIT / "docs" / "coverage.md"
# Rows whose cases do not judge everything the row names: stay partial, with the gap in docs/suite-extract.md.
PARTIAL: set[str] = set()


def patterns(ids: list[str], everything: dict[str, list[str]]) -> str:
    """A directory wildcard when every case of the directory is in the row, otherwise the case ids."""
    by_dir = defaultdict(list)
    for i in ids:
        by_dir[i.rsplit("/", 1)[0]].append(i)
    out = []
    for d, members in sorted(by_dir.items()):
        if len(members) == len(everything[d]):
            out.append(d + "/*")
        else:
            out += sorted(members)
    return ", ".join(out)


def main() -> int:
    specs = extract_cases.cases()
    rows = defaultdict(list)
    everything = defaultdict(list)
    for s in specs:
        everything[s.id.rsplit("/", 1)[0]].append(s.id)
        for t in s.tags:
            rows[t[len("feature:"):]].append(s.id)
    lines = DOC.read_text("utf-8").splitlines()
    out = []
    for ln in lines:
        m = re.match(r"\| (extract\.[a-z0-9.]+) \|", ln)
        if m and m.group(1) in rows:
            cells = [c.strip() for c in ln.strip()[1:-1].split("|")]
            rid = m.group(1)
            cells[5] = "partial" if rid in PARTIAL else "covered"
            cells[6] = patterns(sorted(rows[rid]), everything)
            ln = "| " + " | ".join(cells) + " |"
        out.append(ln)
    DOC.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{len(rows)} rows filled")
    return 0


if __name__ == "__main__":
    sys.exit(main())
