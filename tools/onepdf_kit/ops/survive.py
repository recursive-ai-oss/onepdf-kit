"""`survive`: a hostile file in, survival out (docs/suite-safety.md).

The adapter opens the file and runs the whole read path the library offers, then answers with counts only. The kit
starts a fresh adapter process for each case, measures the wall time around the request, samples the process's
resident memory while it runs and stops a process that passes its memory bound by half again, so a bloating
library cannot take the host with it. The kit never compares extracted content here: the file has no ground truth.
"""

from __future__ import annotations

import os
import signal
import threading
import time

from ..cases import b64, read_ref

DEFAULT_ERRORS = ("format", "limit")
CATEGORIES = ("format", "limit", "password", "encryption", "other")
SAMPLE_SECONDS = 0.01
GRACE_SECONDS = 5.0       # the hard stop is the case's time bound plus this, or the manifest's timeout when shorter
PAGE_MS = 10000.0         # no single page may take longer (the family's security design)
COUNTS = ("pages", "pages_run", "text_chars", "display_items", "annotations", "form_fields", "signatures", "nodes")


def check(case):
    op = case.operation
    if "input" not in op:
        raise ValueError(f"{case.id}: the operation lacks 'input'")
    read_ref(case.base, op["input"])
    if case.op != "survive" or "survive" not in case.expect:
        raise ValueError(f"{case.id}: a safety case expects `survive`")
    want = case.expect["survive"]
    bad = [e for k in ("errors", "page_errors") for e in want.get(k, []) if e not in CATEGORIES]
    if bad:
        raise ValueError(f"{case.id}: unknown error categories {bad}")
    limits(case)


def request(case):
    op = case.operation
    return {"input": b64(read_ref(case.base, op["input"]))}, dict(op.get("args", {}))


def limits(case) -> tuple[float, int]:
    lim = case.operation.get("limits", {})
    return float(lim.get("time_ms", 30000)), int(lim.get("memory_mb", 1024))


def _rss_mb(pid: int):
    """Resident set of a process in MiB, or None where /proc is not available."""
    try:
        with open(f"/proc/{pid}/statm", "rb") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / (1 << 20)
    except (OSError, ValueError, IndexError):
        return None


def _peak_mb(pid: int):
    """The kernel's high-water mark of the process's resident set, in MiB."""
    try:
        with open(f"/proc/{pid}/status", "rb") as f:
            for line in f:
                if line.startswith(b"VmHWM:"):
                    return int(line.split()[1]) / 1024
    except (OSError, ValueError):
        pass
    return None


class Meter:
    """Samples one process's resident memory until stopped; kills its process group past `kill_mb`."""

    def __init__(self, pid: int, kill_mb: float):
        self.pid, self.kill_mb = pid, kill_mb
        self.peak = 0.0
        self.sampled = False
        self.killed = False
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._loop, daemon=True)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._t.join()

    def _loop(self):
        while not self._stop.is_set():
            mb = _rss_mb(self.pid)
            if mb is not None:
                self.sampled = True
                self.peak = max(self.peak, mb)
                if mb > self.kill_mb and not self.killed:
                    self.killed = True
                    try:
                        os.killpg(self.pid, signal.SIGKILL)
                    except (ProcessLookupError, PermissionError):
                        pass
            self._stop.wait(SAMPLE_SECONDS)

    def high_water(self) -> float:
        return max(self.peak, _peak_mb(self.pid) or 0.0)


def execute(case, adapter, payload: dict, args: dict) -> dict:
    """Run one request on a fresh adapter process under the case's bounds; the answer gains `_kit`."""
    time_ms, memory_mb = limits(case)
    adapter.kill()
    adapter.start()
    pid = adapter.proc.pid
    manifest_timeout = adapter.timeout
    adapter.timeout = min(manifest_timeout, time_ms / 1000 + GRACE_SECONDS)
    try:
        with Meter(pid, memory_mb * 1.5) as meter:
            t0 = time.perf_counter()
            resp = adapter.run(case.id, case.op, payload, args)
            seconds = time.perf_counter() - t0
            # The high-water mark must be read while the process still exists.
            peak = meter.high_water() if adapter.proc is not None else meter.peak
    finally:
        adapter.timeout = manifest_timeout
    if meter.killed:
        resp = dict(resp, status="crash",
                    detail=f"memory: the adapter passed {memory_mb * 1.5:g} MiB and the kit stopped it (bound {memory_mb} MiB)")
    resp["_kit"] = {"seconds": seconds, "peak_mb": peak, "measured": meter.sampled or peak > 0,
                    "killed_for_memory": meter.killed}
    return resp


def judge(case, resp):
    time_ms, memory_mb = limits(case)
    kit = resp.get("_kit", {})
    want = case.expect["survive"]
    if kit.get("killed_for_memory"):
        return f"memory: the adapter passed {memory_mb * 1.5:g} MiB and the kit stopped it (bound {memory_mb} MiB)"
    if kit.get("peak_mb", 0) > memory_mb:
        return f"memory: peak {kit['peak_mb']:.0f} MiB, bound {memory_mb} MiB"
    if kit.get("seconds", 0) * 1000 > time_ms:
        return f"time: {kit['seconds'] * 1000:.0f} ms, bound {time_ms:g} ms"
    status = resp.get("status")
    allowed = want.get("errors", list(DEFAULT_ERRORS))
    if status == "error":
        err = resp.get("error")
        category = err.get("category") if isinstance(err, dict) else None
        if category not in CATEGORIES:
            return f"the error has no known category: {category!r}"
        if category not in allowed:
            return f"error category {category!r}, the case allows {', '.join(allowed) or 'no error'}"
        if want.get("ok"):
            return f"the case needs the file to open, the library answered error {category!r}"
        return None
    if status != "ok":
        return f"status {status!r}"
    return _judge_ok(want, resp, allowed)


def _judge_ok(want: dict, resp: dict, allowed: list):
    if want.get("ok") is False:
        return "the case allows only an error, the library answered ok"
    for k in COUNTS:
        v = resp.get(k)
        if not isinstance(v, int) or isinstance(v, bool) or v < 0:
            return f"{k} is {v!r}, not a count"
    if resp["pages_run"] > resp["pages"]:
        return f"pages_run {resp['pages_run']} is more than pages {resp['pages']}"
    ms = resp.get("max_page_ms")
    if not isinstance(ms, (int, float)) or isinstance(ms, bool) or ms < 0:
        return f"max_page_ms is {ms!r}"
    bound = float(want.get("page_ms", PAGE_MS))
    if ms > bound:
        return f"a page took {ms:.0f} ms, bound {bound:g} ms"
    errors = resp.get("errors")
    if not isinstance(errors, dict):
        return "errors is not an object"
    page_allowed = want.get("page_errors", allowed)
    for cat, n in errors.items():
        if cat not in CATEGORIES or not isinstance(n, int) or n < 0:
            return f"errors holds {cat!r}: {n!r}"
        if cat not in page_allowed:
            return f"{n} step(s) failed with {cat!r}, the case allows {', '.join(page_allowed) or 'none'}"
    pages_min = want.get("pages_min")
    if pages_min is not None and resp["pages"] < pages_min:
        return f"{resp['pages']} pages, at least {pages_min} expected"
    return None
