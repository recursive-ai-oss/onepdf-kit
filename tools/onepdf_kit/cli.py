"""bin/kit: run | check | parity | test | features | deviations."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from . import cases as cases_mod
from . import deviations as deviations_mod
from . import ops, parity, protocol, report, runner
from .cases import ROOT


def _load(suites: list[str] | None):
    names = suites or cases_mod.suite_names()
    out = []
    for s in names:
        out += cases_mod.load_suite(s)
    return names, out


def _out_dir() -> Path:
    return Path(os.environ.get("KIT_OUT") or ROOT / "out")


def select(cs: list, filters: list[str] | None) -> list:
    """Cases whose id contains any of the filter texts (all cases when there are none)."""
    if not filters:
        return cs
    return [c for c in cs if any(f in c.id for f in filters)]


def cmd_check(args) -> int:
    names, cs = _load(args.suite)
    handlers = ops.handlers()
    bad = [c.id for c in cs if c.op not in handlers]
    print(f"{len(cs)} cases in {', '.join(names)}")
    if bad:
        print(f"{len(bad)} cases name an operation with no handler, e.g. {bad[0]}", file=sys.stderr)
        return 1
    for c in cs:  # building every request checks that every file a case names exists
        h = handlers[c.op]
        getattr(h, "check", h.request)(c)
    return 0


def cmd_run(args) -> int:
    adapter_dir = ROOT / "adapters" / args.adapter
    if not adapter_dir.is_dir():
        print(f"no adapter {args.adapter!r}", file=sys.stderr)
        return 2
    manifest = protocol.load_manifest(adapter_dir)
    miss = protocol.missing_env(manifest)
    if miss:
        print(f"SKIPPED, not available: set {', '.join(miss)}")
        return 0
    names, cs = _load(args.suite)
    cs = select(cs, args.filter)
    if not cs:
        print("no case matches", file=sys.stderr)
        return 2
    out_dir = _out_dir()
    (out_dir / "results").mkdir(parents=True, exist_ok=True)
    log = out_dir / "results" / f"{args.adapter}.stderr.log"
    log.write_bytes(b"")
    results = runner.run(adapter_dir, cs, names, full=not args.filter, log=log, progress=True)
    (out_dir / "results" / f"{args.adapter}.json").write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    text = report.render(results)
    (out_dir / "results" / f"{args.adapter}.md").write_text(text, encoding="utf-8")
    print(text)
    return 0 if runner.ok(results) else 1


def cmd_parity(args) -> int:
    a_path = Path(args.a_file) if args.a_file else _out_dir() / "results" / f"{args.adapter}.json"
    b_path = Path(args.b_file) if args.b_file else _out_dir() / "results" / f"{args.against}.json"
    a, b = parity.load_results(a_path), parity.load_results(b_path)
    r = parity.compare(a, b, parity.case_ids(sorted(set(a.get("suites", [])) & set(b.get("suites", [])))))
    print(parity.render(args.adapter, args.against, r))
    return 1 if r["unrecorded"] else 0


def cmd_test(args) -> int:
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT / "tests"))
    res = unittest.TextTestRunner(verbosity=1).run(suite)
    return 0 if res.wasSuccessful() else 1


def cmd_features(rest: list[str]) -> int:
    script = ROOT / "tools" / "features" / "features.py"
    if not script.is_file():
        print("error: tools/features/features.py does not exist in this checkout yet "
              "(the feature map is written separately)", file=sys.stderr)
        return 2
    return subprocess.call([sys.executable, str(script), *rest])


def cmd_deviations(args) -> int:
    """Rewrite an adapter's deviations.json in its canonical layout; with --from-results, first add an
    entry for every case that failed in that run (and drop the stale ones)."""
    adapter_dir = ROOT / "adapters" / args.adapter
    manifest = protocol.load_manifest(adapter_dir)
    name = manifest.get("deviations")
    if not name:
        print(f"{args.adapter} names no deviations file", file=sys.stderr)
        return 2
    path = adapter_dir / name
    entries = {e["case"]: e for e in deviations_mod.load(adapter_dir, manifest)}
    if args.from_results:
        if not args.category or not (args.reason or args.reason_from_detail):
            print("--from-results needs --category and --reason (or --reason-from-detail)", file=sys.stderr)
            return 2
        res = json.loads(Path(args.from_results).read_text("utf-8"))
        for c in res["cases"]:
            if c["status"] == "stale":
                entries.pop(c["id"], None)
            elif c["status"] == "fail":
                reason = ("the library's answer differs: " + c.get("detail", "")) if args.reason_from_detail else args.reason
                entries[c["id"]] = {"case": c["id"], "suite": c["suite"], "category": args.category, "reason": reason}
        for u in res.get("unsupported", []):
            for cid in u.get("cases", []):
                reason = ("the adapter declines: " + u["reason"]) if args.reason_from_detail else args.reason
                entries[cid] = {"case": cid, "suite": u["suite"], "category": args.category, "reason": reason}
    deviations_mod.write(path, list(entries.values()))
    print(f"{path.relative_to(ROOT).as_posix()}: {len(entries)} entries")
    return 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] == "features":  # every argument belongs to the map's own script
        return cmd_features(argv[1:])
    p = argparse.ArgumentParser(prog="kit")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run an adapter over the suites")
    r.add_argument("--adapter", required=True)
    r.add_argument("--suite", action="append", help="suite to run (repeatable; default all)")
    r.add_argument("--filter", action="append", help="only cases whose id contains this text (repeatable; partial run)")
    r.set_defaults(fn=cmd_run)
    c = sub.add_parser("check", help="load every case and build its request")
    c.add_argument("--suite", action="append")
    c.set_defaults(fn=cmd_check)
    q = sub.add_parser("parity", help="the cases one adapter passes that another does not")
    q.add_argument("--adapter", required=True, help="A: the adapter that should pass what B passes")
    q.add_argument("--against", required=True, help="B: the adapter whose passes are the reference set")
    q.add_argument("--a-file", help="A's results file (default $KIT_OUT/results/<adapter>.json)")
    q.add_argument("--b-file", help="B's results file (default $KIT_OUT/results/<against>.json)")
    q.set_defaults(fn=cmd_parity)
    t = sub.add_parser("test", help="the kit's own tests")
    t.set_defaults(fn=cmd_test)
    sub.add_parser("features", help="the feature map (tools/features/features.py), arguments passed through")
    d = sub.add_parser("deviations", help="write an adapter's deviations.json canonically")
    d.add_argument("--adapter", required=True)
    d.add_argument("--from-results", help="a results file: record its failures")
    d.add_argument("--category", choices=sorted(deviations_mod.CATEGORIES))
    d.add_argument("--reason", help="what the library does instead (applies to every recorded failure)")
    d.add_argument("--reason-from-detail", action="store_true", help="use each failure's own detail as its reason")
    d.set_defaults(fn=cmd_deviations)
    args = p.parse_args(argv)
    try:
        return args.fn(args)
    except (parity.ParityError, cases_mod.CaseError, protocol.AdapterError, deviations_mod.DeviationsError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
