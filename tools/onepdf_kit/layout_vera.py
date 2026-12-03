"""veraPDF as the witness for the layout suite's PDF/A and PDF/UA claims: `validate(pdf, "ua1")` returns a report.

The tool is the pinned release `tools/fetch-tools.sh` installs under `$KIT_CACHE/tools/verapdf` (it needs a Java runtime);
`VERAPDF` may name another launcher. Results are a pure function of the bytes, the flavour and the tool version, so they
are cached under `$KIT_CACHE/verapdf-results/<version>`. Only the command line and the published XML report are used.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from .cases import ROOT

FLAVOURS = {"1a", "1b", "2a", "2b", "2u", "3a", "3b", "3u", "4", "ua1", "ua2"}


class ToolMissing(Exception):
    pass


@dataclass
class Report:
    compliant: bool
    profile: str
    rules: list = field(default_factory=list)   # (clause, test number, message)

    def summary(self, limit: int = 4) -> str:
        if self.compliant:
            return f"{self.profile}: compliant"
        parts = [f"{c}#{t} {m}"[:140] for c, t, m in self.rules[:limit]]
        return f"{self.profile}: not compliant: " + "; ".join(parts) + (f" (+{len(self.rules) - limit} more)" if len(self.rules) > limit else "")


def cache_dir() -> Path:
    return Path(os.environ.get("KIT_CACHE") or ROOT / "out" / "cache")


def launcher() -> str:
    env = os.environ.get("VERAPDF")
    if env:
        return env
    p = cache_dir() / "tools" / "verapdf" / "verapdf"
    if p.exists():
        return str(p)
    raise ToolMissing("veraPDF is not installed: run tools/fetch-tools.sh (docs/running.md)")


_VERSION: list = []


def version() -> str:
    if not _VERSION:
        r = subprocess.run([launcher(), "--version"], capture_output=True, text=True)
        m = re.search(r"veraPDF (\d+\.\d+\.\d+)", r.stdout)
        _VERSION.append(m.group(1) if m else "unknown")
    return _VERSION[0]


_MEMO: dict = {}


def validate(pdf: bytes, flavour: str) -> Report:
    if flavour not in FLAVOURS:
        raise ValueError(f"unknown veraPDF flavour {flavour!r}")
    key = hashlib.sha256(pdf).hexdigest() + "-" + flavour
    if key in _MEMO:
        return _MEMO[key]
    store = cache_dir() / "verapdf-results" / version()
    cached = store / (key + ".xml")
    if cached.exists():
        xml = cached.read_text(encoding="utf-8")
    else:
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
            p = Path(t) / "in.pdf"
            p.write_bytes(pdf)
            r = subprocess.run([launcher(), "--format", "xml", "--flavour", flavour, "--maxfailuresdisplayed", "3", str(p)],
                               capture_output=True, timeout=300)
        xml = r.stdout.decode("utf-8", "replace")
        if "<validationReport" not in xml:
            raise RuntimeError(f"veraPDF gave no report ({r.returncode}): {(r.stderr or r.stdout)[:200]!r}")
        store.mkdir(parents=True, exist_ok=True)
        tmp = cached.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(xml, encoding="utf-8")
        os.replace(tmp, cached)
    vr = ET.fromstring(xml).find(".//validationReport")
    if vr is None or vr.get("jobEndStatus") not in (None, "normal"):
        raise RuntimeError("veraPDF could not process the file")
    rep = Report(vr.get("isCompliant") == "true", vr.get("profileName", ""))
    for rule in vr.iter("rule"):
        if rule.get("status") == "failed":
            msg = rule.find("check/errorMessage")
            rep.rules.append((rule.get("clause", ""), int(rule.get("testNumber", "0")), (msg.text or "").strip() if msg is not None else (rule.findtext("description") or "").strip()))
    _MEMO[key] = rep
    return rep
