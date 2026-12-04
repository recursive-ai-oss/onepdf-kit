#!/usr/bin/env python3
"""Joins the results files of several runs of one adapter (each over different suites) into one file that
`bin/kit parity --a-file/--b-file` and `bin/kit features --results` read.

    tools/node/merge_results.py OUT.json IN.json [IN.json ...]

The runs must be of the same adapter and version and must not share a suite.
"""
import json
import sys


def merge(files: list[dict]) -> dict:
    first = files[0]
    out = {"format": first["format"], "adapter": first["adapter"], "suites": [], "started": min(f["started"] for f in files),
           "seconds": 0.0, "counts": {}, "features": {}, "cases": [], "measurements": [], "witness_retries": [], "unsupported": []}
    for f in files:
        a, b = f["adapter"], first["adapter"]
        if (a.get("name"), a.get("version")) != (b.get("name"), b.get("version")):
            raise SystemExit(f"results of {a.get('name')} {a.get('version')} cannot join {b.get('name')} {b.get('version')}")
        dup = set(f["suites"]) & set(out["suites"])
        if dup:
            raise SystemExit(f"suite(s) in two runs: {sorted(dup)}")
        out["suites"] += f["suites"]
        out["seconds"] = round(out["seconds"] + f.get("seconds", 0), 1)
        out["counts"].update(f["counts"])
        for k, row in f.get("features", {}).items():
            r = out["features"].setdefault(k, {})
            for st, n in row.items():
                r[st] = r.get(st, 0) + n
        out["cases"] += f["cases"]
        out["measurements"] += f.get("measurements", [])
        out["witness_retries"] += f.get("witness_retries", [])
        out["unsupported"] += f.get("unsupported", [])
    out["suites"].sort()
    return out


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    merged = merge([json.load(open(p, encoding="utf-8")) for p in sys.argv[2:]])
    with open(sys.argv[1], "w", encoding="utf-8") as fh:
        json.dump(merged, fh, indent=1)
    print("suites:", " ".join(merged["suites"]))
