"""Run one adapter over the cases and judge every answer.

Statuses of a case, a fixed set: `pass`; `fail` (a failure no deviation explains); `deviation` (a failure
the adapter's deviations list records); `unsupported` (the adapter lacks the operation or a capability the
case needs, or declined it, and no deviation records it); `stale` (a deviations entry that no longer matches what happens). A run fails
when any case is `fail`, `stale` or `unsupported`; a deviation entry turns a declined case into a `deviation`.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

from . import cases as cases_mod
from . import deviations as deviations_mod
from . import ops, protocol, verapdf
from .cases import Case

RESULT_FORMAT = "onepdf-kit-results/1"
STATUSES = ("pass", "fail", "deviation", "unsupported", "stale")
PROGRESS_EVERY = 100
# What the kit measured around isolated requests (an operation's `execute` adds `_kit` to the answer): the wall time and
# the peak resident memory of the adapter process. Filled by `judge_case`, reported in the results file.
MEASURED: list[dict] = []
# Cases whose witness report was refused as a wrong password and which were asked for again (`witness_retries` in the results file).
RETRIES: list[dict] = []
WITNESS_RETRIES = 2
_RETRY_PREFIX = "witness failure (veraPDF wrong password): "


def build(manifest: dict, directory: Path) -> None:
    cmd = manifest.get("build")
    if cmd:
        r = subprocess.run(cmd, cwd=directory)
        if r.returncode:
            raise protocol.AdapterError(f"build failed ({cmd}): exit {r.returncode}")


def judge_case(case: Case, adapter: protocol.Adapter, handler, capabilities: set) -> tuple[str, str]:
    """(`pass` | `fail` | `unsupported`, detail)."""
    missing = [c for c in [case.op] + case.requires if c not in capabilities]
    if missing:
        return "unsupported", "adapter lacks " + ", ".join(missing)
    # veraPDF 1.28.2 rejects about 2 % of valid AES-256 (R6) outputs as having an unknown or wrong password, and the
    # output is different every time, so the case asks the adapter for it again, up to WITNESS_RETRIES more times.
    attempts = 0
    while True:
        attempts += 1
        status, why = _judge_once(case, adapter, handler)
        if why is not None and why.startswith(_RETRY_PREFIX) and attempts <= WITNESS_RETRIES:
            continue
        break
    if attempts > 1:
        RETRIES.append({"id": case.id, "attempts": attempts, "outcome": "fail" if status == "fail" else "pass"})
        if status == "fail" and why.startswith(_RETRY_PREFIX):
            why = f"{why} (on all {attempts} attempts)"
    return status, why


def _judge_once(case: Case, adapter: protocol.Adapter, handler) -> tuple[str, str]:
    payload, args = handler.request(case)
    # An operation that must control how its request runs (the safety suite: a fresh process, a time and
    # memory bound) does so in `execute`.
    if hasattr(handler, "execute"):
        resp = handler.execute(case, adapter, payload, args)
    else:
        resp = adapter.run(case.id, case.op, payload, args)
    status = resp.get("status")
    if "_kit" in resp:
        kit = resp["_kit"]
        err = resp.get("error")
        MEASURED.append({"id": case.id, "seconds": round(kit.get("seconds", 0), 3), "peak_mb": round(kit.get("peak_mb", 0), 1),
                         "answer": status if status != "error" or not isinstance(err, dict) else f"error:{err.get('category')}",
                         "max_page_ms": resp.get("max_page_ms")})
    if status == "unsupported":
        return "unsupported", str(resp.get("reason", ""))
    if status == "crash":
        return "fail", f"crash: {resp.get('detail', '')}"[:600]
    try:
        why = handler.judge(case, resp)
    except verapdf.WrongPassword as e:
        why = f"{_RETRY_PREFIX}{e}"
    except verapdf.ReportError as e:
        why = f"witness failure: {e}"
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        why = f"answer is malformed: {type(e).__name__}: {e}"
    return ("fail", why) if why else ("pass", "")


def _judge_isolated(case: Case, manifest: dict, adapter_dir: Path, log: Path | None, handler, capabilities: set) -> tuple[str, str]:
    """A case that asks to be isolated runs in its own adapter process, so earlier requests cannot change its answer."""
    fresh = protocol.Adapter(manifest, adapter_dir, log)
    fresh.start()
    try:
        return judge_case(case, fresh, handler, capabilities)
    finally:
        fresh.close()


def run(adapter_dir: Path, cases: list[Case], suites_run: list[str], full: bool,
        log: Path | None = None, progress: bool = False) -> dict:
    manifest = protocol.load_manifest(adapter_dir)
    handlers = ops.handlers()
    for c in cases:
        if c.op not in handlers:
            raise cases_mod.CaseError(f"{c.id}: no handler for operation {c.op!r}")
    deviations = {e["case"]: e for e in deviations_mod.load(adapter_dir, manifest)}
    build(manifest, adapter_dir)
    adapter = protocol.Adapter(manifest, adapter_dir, log)
    hello = adapter.start()
    capabilities = set(hello.get("capabilities", []))
    counts: dict[str, dict[str, int]] = {}
    features: dict[str, dict[str, int]] = {}
    listed: list[dict] = []
    unsupported: dict[tuple, list[str]] = {}
    started = time.time()
    MEASURED.clear()
    RETRIES.clear()
    try:
        for n, c in enumerate(cases, 1):
            if c.isolate:
                status, detail = _judge_isolated(c, manifest, adapter_dir, log, handlers[c.op], capabilities)
            else:
                status, detail = judge_case(c, adapter, handlers[c.op], capabilities)
            dev = deviations.pop(c.id, None)
            if dev:
                if status in ("fail", "unsupported"):
                    status = "deviation"
                else:
                    status, detail = "stale", f"listed as a deviation but the case is {status}"
            row = counts.setdefault(c.suite, {})
            row[status] = row.get(status, 0) + 1
            for f in c.features():
                fr = features.setdefault(f, {})
                fr[status] = fr.get(status, 0) + 1
            if status == "unsupported":
                key = (c.suite, c.op, detail)
                unsupported.setdefault(key, []).append(c.id)
            elif status != "pass":
                r = {"id": c.id, "suite": c.suite, "op": c.op, "status": status}
                if detail:
                    r["detail"] = detail
                if dev:
                    r["category"], r["reason"] = dev["category"], dev["reason"]
                listed.append(r)
            if progress and n % PROGRESS_EVERY == 0:
                print(f"  {n}/{len(cases)} cases", file=sys.stderr, flush=True)
    finally:
        adapter.close()
    # In a full run, an entry that names no case is stale too.
    for e in deviations.values():
        if full and e["suite"] in suites_run:
            row = counts.setdefault(e["suite"], {})
            row["stale"] = row.get("stale", 0) + 1
            listed.append({"id": e["case"], "suite": e["suite"], "op": "", "status": "stale",
                           "detail": "the deviation names no case"})
    return {
        "format": RESULT_FORMAT,
        "adapter": {k: hello.get(k) for k in ("name", "version", "language", "capabilities", "info")},
        "suites": suites_run,
        "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
        "seconds": round(time.time() - started, 1),
        "counts": counts,
        "features": features,
        "cases": listed,
        "measurements": list(MEASURED),
        "witness_retries": list(RETRIES),
        "unsupported": [{"suite": s, "op": o, "reason": r, "count": len(ids), "cases": ids}
                        for (s, o, r), ids in sorted(unsupported.items())],
    }


def ok(results: dict) -> bool:
    """A run is clean when no case failed, no deviation is stale and no case went unsupported without a
    deviation recording it: declining a case is a result the adapter's list must own, like a failure."""
    return not results["unsupported"] and not any(c["status"] in ("fail", "stale") for c in results["cases"])
