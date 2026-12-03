#!/usr/bin/env python3
"""The feature-to-suite map: validation, API coverage and totals.

    features.py              check docs/coverage.md against docs/api/ and suites/, print the totals
    features.py --write      also rewrite the summary block at the top of docs/coverage.md
    features.py --check-api  only check that every public type and member in docs/api/ is named by a row
    features.py --results F  also count the rows that have a passing case in a results file

Exit status is 0 when there are no problems. The file format is described at the top of docs/coverage.md.
Standard library only.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "coverage.md"
API = ROOT / "docs" / "api"
SUITES_DIR = ROOT / "suites"

STATUSES = ("covered", "partial", "unmapped", "api-shape-only")
SUITES = {
    "syntax", "filters", "repair", "decrypt", "model", "extract", "interpret", "write", "pages", "forms",
    "create", "fonts", "annotate", "sign", "pdfa", "convert", "pdfua", "tagging", "structure", "layout",
    "barcode", "hyphenation", "safety", "-",
}
WITNESSES = {
    "spec", "construction", "readback", "invariant", "recorder", "qpdf", "mutool", "pdfium", "pdftotext",
    "openssl", "verapdf", "harfbuzz", "-",
}
BEGIN, END = "<!-- totals:begin -->", "<!-- totals:end -->"
# Members every type has through the language, not through the library's API.
IGNORED_MEMBERS = {"Equals", "GetHashCode", "ToString", "Deconstruct", "PrintMembers", "EqualityContract", "GetType"}
DELEGATE_MEMBERS = {"Invoke", "BeginInvoke", "EndInvoke"}


def parse_rows(text: str | None = None) -> list[dict]:
    """Rows of the tables whose header starts with `| id |`; other tables (the totals) are skipped."""
    text = DOC.read_text("utf-8") if text is None else text
    rows, area, in_rows = [], None, False
    for ln in text.splitlines():
        if ln.startswith("## "):
            area, in_rows = ln[3:].strip(), False
            continue
        if not ln.startswith("|"):
            in_rows = False
            continue
        cells = [c.strip() for c in ln.strip()[1:-1].split("|")]
        if cells[0] == "id":
            in_rows = True
            continue
        if not in_rows or area is None or set(cells[0]) <= {"-", ":"}:
            continue
        if len(cells) != 7:
            rows.append({"id": cells[0], "area": area, "bad": f"{len(cells)} cells instead of 7"})
            continue
        rid, feature, api, suite, witness, status, cases = cells
        rows.append({"id": rid, "area": area, "feature": feature, "api": re.findall(r"`([^`]+)`", api),
                     "suite": suite, "witness": witness, "status": status, "cases": cases})
    return rows


def area_key(area: str) -> str:
    return area.split(":")[0].strip()


# ---- API listings -------------------------------------------------------------------------------------------------

def simple(name: str) -> str:
    return name.rsplit(".", 1)[-1].split("`")[0]


def member_name(line: str) -> str | None:
    """The member name of one listing line (two leading spaces removed), or None for constructors."""
    kind, _, rest = line.partition(" ")
    if kind == "C":
        return None
    if kind == "V":
        return rest.split(" ")[0]
    if rest.startswith("static "):
        rest = rest[len("static "):]
    if kind == "M":
        sig = rest.split(" ", 1)[1]
        name = sig.split("(")[0]
        return re.sub(r"<.*>$", "", name)
    # P, F, E: "<type> <name>[ index] [{ accessors }]"
    name = rest.split(" ", 2)[1]
    return name.split("[")[0]


def api_types() -> dict[str, dict]:
    """Simple type name -> {"kind": ..., "members": set}. The listings of packages that share a type are merged."""
    out: dict[str, dict] = {}
    for p in sorted(API.glob("*.txt")):
        cur = None
        for ln in p.read_text("utf-8").splitlines():
            if ln.startswith("T "):
                parts = ln.split()
                cur = out.setdefault(simple(parts[-1]), {"kind": " ".join(parts[1:-1]), "members": set()})
            elif cur is not None and ln.startswith("  "):
                n = member_name(ln.strip())
                if n and "$" not in n and n not in IGNORED_MEMBERS and not (cur["kind"] == "delegate" and n in DELEGATE_MEMBERS):
                    cur["members"].add(n)
    return out


def named(rows: list[dict]) -> tuple[set[str], set[tuple[str, str]], set[str]]:
    types, explicit, wild = set(), set(), set()
    for r in rows:
        for tok in r.get("api", []):
            parts = re.sub(r"<[^>]*>", "", tok).split(".")
            types.add(parts[0])
            if len(parts) >= 2:
                if parts[1] == "*":
                    wild.add(parts[0])
                else:
                    explicit.add((parts[0], parts[1]))
    return types, explicit, wild


def check_api(rows: list[dict]) -> list[str]:
    types = api_types()
    if not types:
        return [f"no API listings under {API}"]
    problems = []
    n_types, explicit, wild = named(rows)
    for t in sorted(types):
        if t not in n_types:
            problems.append(f"public type {t} is named by no row")
            continue
        if t in wild:
            continue
        for m in sorted(types[t]["members"]):
            if (t, m) not in explicit:
                problems.append(f"public member {t}.{m} is named by no row")
    # A token that names a member the type does not have is a typo in the map.
    for r in rows:
        for tok in r.get("api", []):
            parts = re.sub(r"<[^>]*>", "", tok).split(".")
            if parts[0] not in types:
                problems.append(f"{r['id']}: `{tok}` names no public type")
            elif len(parts) >= 2 and parts[1] != "*" and parts[1] not in types[parts[0]]["members"]:
                problems.append(f"{r['id']}: `{tok}` names no public member of {parts[0]}")
    return problems


# ---- cases -------------------------------------------------------------------------------------------------------------

def load_cases() -> tuple[dict[str, dict], list[str]]:
    cases, problems = {}, []
    if not SUITES_DIR.is_dir():
        return cases, problems
    for p in sorted(SUITES_DIR.rglob("case.json")):
        try:
            meta = json.loads(p.read_text("utf-8"))
            cid = meta["id"]
        except (ValueError, KeyError) as e:
            problems.append(f"{p.relative_to(ROOT)}: unreadable case ({e})")
            continue
        if cid in cases:
            problems.append(f"duplicate case id {cid}")
        cases[cid] = {"suite": meta.get("suite"), "tags": meta.get("tags", [])}
    return cases, problems


def patterns(row: dict) -> list[str]:
    if row["status"] == "api-shape-only":
        return []
    return [p.strip() for p in row["cases"].split(",") if p.strip()]


def check_rows(rows: list[dict]) -> list[str]:
    problems = []
    ids = [r["id"] for r in rows]
    for i in sorted({i for i in ids if ids.count(i) > 1}):
        problems.append(f"row id {i} appears twice")
    for r in rows:
        if "bad" in r:
            problems.append(f"{r['id']}: {r['bad']}")
            continue
        rid = r["id"]
        if not re.fullmatch(r"[a-z0-9]+(\.[a-z0-9]+(-[a-z0-9]+)*)+", rid):
            problems.append(f"{rid}: row ids are <area>.<feature>[.<option>] in lower case")
        if not rid.startswith(area_key(r["area"]) + "."):
            problems.append(f"{rid}: id does not start with its area {area_key(r['area'])!r}")
        if r["status"] not in STATUSES:
            problems.append(f"{rid}: unknown status {r['status']!r}")
        if r["suite"] not in SUITES:
            problems.append(f"{rid}: unknown suite {r['suite']!r}")
        if (r["suite"] == "-") != (r["status"] == "api-shape-only"):
            problems.append(f"{rid}: a dash suite goes with api-shape-only, and only with it")
        for w in r["witness"].split("+"):
            if w.strip() not in WITNESSES:
                problems.append(f"{rid}: unknown witness {w.strip()!r}")
        if (r["witness"] == "-") != (r["status"] == "api-shape-only"):
            problems.append(f"{rid}: a dash witness goes with api-shape-only, and only with it")
        if not r["api"]:
            problems.append(f"{rid}: names no API")
        if not r["feature"]:
            problems.append(f"{rid}: no feature text")
        if r["status"] == "api-shape-only" and len(r["cases"]) < 20:
            problems.append(f"{rid}: api-shape-only needs its reason in the last column")
    return problems


def check_cases(rows: list[dict]) -> list[str]:
    cases, problems = load_cases()
    by_id = {r["id"]: r for r in rows}
    tagged: dict[str, set] = {}
    for cid, c in cases.items():
        for t in c["tags"]:
            if t.startswith("feature:"):
                f = t[len("feature:"):]
                tagged.setdefault(f, set()).add(cid)
    for f in sorted(tagged):
        if f not in by_id:
            problems.append(f"cases are tagged feature:{f}, which is no row")
    for r in rows:
        if "bad" in r:
            continue
        matched: set = set()
        for p in patterns(r):
            m = {c for c in cases if fnmatch.fnmatchcase(c, p)}
            if not m:
                problems.append(f"{r['id']}: pattern {p!r} matches no case")
            matched |= m
        if r["status"] in ("covered", "partial") and not matched:
            problems.append(f"{r['id']}: {r['status']} with no cases")
        if r["status"] == "unmapped" and matched:
            outside = {c for c in matched if cases[c]["suite"] != "safety"}
            if outside:
                problems.append(f"{r['id']}: unmapped but lists cases outside the safety suite")
        if matched != tagged.get(r["id"], set()):
            diff = sorted(matched ^ tagged.get(r["id"], set()))
            problems.append(f"{r['id']}: case tags and patterns disagree, e.g. {diff[0]}")
    return problems


# ---- totals ------------------------------------------------------------------------------------------------------------

def tally(rows: list[dict], key) -> list[tuple]:
    groups: dict[str, dict] = {}
    for r in rows:
        if "bad" in r:
            continue
        g = groups.setdefault(key(r), dict.fromkeys(STATUSES, 0))
        g[r["status"]] = g.get(r["status"], 0) + 1
    out = [(name, sum(g.values()), *(g[s] for s in STATUSES)) for name, g in groups.items()]
    out.append(("**total**", sum(x[1] for x in out), *(sum(x[2 + i] for x in out) for i in range(len(STATUSES)))))
    return out


def table(title: str, rows: list[tuple]) -> str:
    head = f"| {title} | Rows | " + " | ".join(STATUSES) + " |\n|---|---:|" + "---:|" * len(STATUSES)
    body = "\n".join(f"| {n} | " + " | ".join(str(v) for v in rest) + " |" for n, *rest in rows)
    return f"{head}\n{body}"


def render_totals(rows: list[dict]) -> str:
    by_area = tally(rows, lambda r: area_key(r["area"]))
    by_suite = tally(rows, lambda r: r["suite"])
    return table("Area", by_area) + "\n\n" + table("Suite", by_suite)


def totals_block(text: str) -> tuple[int, int]:
    return text.index(BEGIN) + len(BEGIN), text.index(END)


def write_totals(rows: list[dict]) -> bool:
    text = DOC.read_text("utf-8")
    a, b = totals_block(text)
    new = text[:a] + "\n" + render_totals(rows) + "\n" + text[b:]
    if new != text:
        DOC.write_text(new, encoding="utf-8")
    return new != text


def totals_current(rows: list[dict]) -> bool:
    text = DOC.read_text("utf-8")
    a, b = totals_block(text)
    return text[a:b].strip() == render_totals(rows).strip()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write", action="store_true", help="rewrite the totals block in docs/coverage.md")
    ap.add_argument("--check-api", action="store_true", help="only check that every public type and member is named")
    ap.add_argument("--results", help="a results file: also count passing cases per row")
    args = ap.parse_args(argv)
    rows = parse_rows()
    if args.check_api:
        problems = check_api(rows)
        types = api_types()
        print(f"{len(types)} public types and {sum(len(t['members']) for t in types.values())} members in docs/api/; "
              f"{len(rows)} rows; {len(problems)} problems")
        for p in problems:
            print("problem:", p)
        return 1 if problems else 0
    problems = check_rows(rows) + check_api(rows) + check_cases(rows)
    if args.write:
        write_totals(rows)
    print(render_totals(rows))
    types = api_types()
    print(f"\n{len(rows)} rows; {len(types)} public types and {sum(len(t['members']) for t in types.values())} members in docs/api/")
    if args.results:
        res = json.loads(Path(args.results).read_text("utf-8"))
        feats = res.get("features", {})
        done = sum(1 for r in rows if feats.get(r["id"], {}).get("pass"))
        print(f"{done} rows have a passing case in {args.results}")
    if not totals_current(rows):
        problems.append("the totals block in docs/coverage.md is out of date (run features.py --write)")
    for p in problems:
        print("problem:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
