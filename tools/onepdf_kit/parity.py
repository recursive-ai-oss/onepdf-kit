"""`bin/kit parity`: every case adapter B passes that adapter A does not (docs/running.md).

A results file lists the cases that did not pass; a passing case is every other case of the suites the run
covered. `compare` takes the two results and the case ids of each suite, so it needs no adapter and no case files.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import cases as cases_mod


class ParityError(Exception):
    pass


def load_results(path: Path) -> dict:
    try:
        res = json.loads(Path(path).read_text("utf-8"))
    except (OSError, ValueError) as e:
        raise ParityError(f"cannot read results {path}: {e}") from None
    if not str(res.get("format", "")).startswith("onepdf-kit-results/"):
        raise ParityError(f"{path} is not a results file")
    return res


def not_passing(res: dict) -> dict[str, dict]:
    """Case id -> {status, suite, ...} for every case of the run that is not a pass."""
    out = {c["id"]: dict(c) for c in res.get("cases", [])}
    for u in res.get("unsupported", []):
        if "cases" not in u:
            raise ParityError("the results file lists unsupported cases by count only; run the adapter again")
        for cid in u["cases"]:
            out[cid] = {"id": cid, "suite": u["suite"], "status": "unsupported", "detail": u.get("reason", "")}
    return out


def compare(a: dict, b: dict, ids_by_suite: dict[str, list[str]]) -> dict:
    """The cases B passes and A does not, over the suites both runs covered.

    Returns `{suites, recorded, unrecorded, counts}`: `recorded` are A's deviations (with category and reason),
    `unrecorded` are A's failures, unsupported cases, crashes and stale entries; `counts` per suite give how many
    cases B passes, how many of those A passes, and the two kinds of difference."""
    suites = [s for s in b.get("suites", []) if s in a.get("suites", [])]
    na, nb = not_passing(a), not_passing(b)
    recorded, unrecorded, counts = [], [], {}
    for s in suites:
        row = counts[s] = {"b_passes": 0, "a_passes": 0, "recorded": 0, "unrecorded": 0}
        for cid in ids_by_suite.get(s, []):
            if cid in nb:
                continue
            row["b_passes"] += 1
            entry = na.get(cid)
            if entry is None:
                row["a_passes"] += 1
            elif entry["status"] == "deviation":
                row["recorded"] += 1
                recorded.append({"id": cid, "suite": s, "category": entry.get("category", ""), "reason": entry.get("reason", "")})
            else:
                row["unrecorded"] += 1
                unrecorded.append({"id": cid, "suite": s, "status": entry["status"], "detail": entry.get("detail", "")})
    return {"suites": suites, "recorded": recorded, "unrecorded": unrecorded, "counts": counts}


def case_ids(suites: list[str]) -> dict[str, list[str]]:
    return {s: [c.id for c in cases_mod.load_suite(s)] for s in suites}


def render(name_a: str, name_b: str, r: dict) -> str:
    out = [f"# {name_b} passes, {name_a} does not", ""]
    out += ["| Suite | B passes | A passes too | A deviation | A unrecorded |", "|---|---:|---:|---:|---:|"]
    for s, c in r["counts"].items():
        out.append(f"| {s} | {c['b_passes']} | {c['a_passes']} | {c['recorded']} | {c['unrecorded']} |")
    out += ["", f"A = {name_a}, B = {name_b}.", ""]
    if r["recorded"]:
        out += [f"## Recorded deviations of {name_a} ({len(r['recorded'])})", ""]
        out += [f"- `{e['id']}` ({e['category']}): {e['reason']}" for e in r["recorded"]]
        out.append("")
    if r["unrecorded"]:
        out += [f"## Not passed by {name_a} and not recorded ({len(r['unrecorded'])})", ""]
        out += [f"- `{e['id']}` ({e['status']}): {e['detail'][:300]}" for e in r["unrecorded"]]
        out.append("")
    if not r["recorded"] and not r["unrecorded"]:
        out.append(f"{name_a} passes every case {name_b} passes.")
    return "\n".join(out)
