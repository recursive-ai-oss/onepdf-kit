"""veraPDF as a witness: does a file conform to a PDF/A or PDF/UA profile, and which rules does it break?

    from onepdf_kit import verapdf
    report = verapdf.validate(pdf_bytes, "2b")      # flavours: 2a 2b 2u 3a 3b 3u ua1 ua2 (and 1a 1b 4 4e 4f)
    report.compliant                                # True when veraPDF calls the file compliant
    report.clauses()                                # {"6.2.11.4.1", ...}: every clause with at least one failed check
    report.failed("6.2.4.3")                        # the failed rules whose clause equals or starts with that clause
    report.summary()                                # one line for a failure message
    verapdf.version()                               # "1.28.2"

The tool is the pinned release that `tools/fetch-tools.sh` installs under `$KIT_CACHE/tools/verapdf` (it needs a Java
runtime; the command is `verapdf`). `VERAPDF` may name another launcher. Results are a pure function of the file's bytes,
the flavour and the tool version, so they are cached on disk under `$KIT_CACHE/verapdf-results` and a rerun costs nothing.
Nothing here reads veraPDF's source: only its command line and its published XML report.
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

from . import readback
from .cases import ROOT

PINNED = "1.28.2"
FLAVOURS = {"1a", "1b", "2a", "2b", "2u", "3a", "3b", "3u", "4", "4e", "4f", "ua1", "ua2"}


# One exception for every missing witness tool, so judges catch the same type for qpdf and veraPDF.
ToolMissing = readback.ToolMissing


class ReportError(RuntimeError):
    """veraPDF produced no usable report for a file (a PARSE failure, a crash, an unfinished job). The runner fails the case with this text."""


class WrongPassword(ReportError):
    """veraPDF 1.28.2 refused an AES-256 (R6) file as having an unknown or wrong password. The files are valid (qpdf and
    the libraries open them with the empty user password); the tool rejects about 2 % of them, so the runner asks for the
    output again (docs/running.md)."""


@dataclass
class Rule:
    clause: str
    test: int
    failed_checks: int
    description: str
    message: str = ""


@dataclass
class Report:
    compliant: bool
    profile: str
    rules: list = field(default_factory=list)

    def clauses(self) -> set:
        return {r.clause for r in self.rules}

    def failed(self, clause: str) -> list:
        return [r for r in self.rules if r.clause == clause or r.clause.startswith(clause + ".")]

    def summary(self, limit: int = 4) -> str:
        if self.compliant:
            return f"{self.profile}: compliant"
        parts = [f"{r.clause}#{r.test} {r.message or r.description}"[:140] for r in self.rules[:limit]]
        more = f" (+{len(self.rules) - limit} more rules)" if len(self.rules) > limit else ""
        return f"{self.profile}: not compliant: " + "; ".join(parts) + more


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
    """Validate `pdf` against the profile of `flavour`; raises ToolMissing without the tool and ReportError when the tool gives no usable report."""
    if flavour not in FLAVOURS:
        raise ValueError(f"unknown veraPDF flavour {flavour!r}")
    key = hashlib.sha256(pdf).hexdigest() + "-" + flavour
    if key in _MEMO:
        return _MEMO[key]
    ver = version()
    store = cache_dir() / "verapdf-results" / ver
    cached = store / (key + ".xml")
    xml = ""
    if cached.exists():
        xml = cached.read_text(encoding="utf-8")
        if "<validationReport" not in xml:
            # An entry written by an older run that stored a failure report: discard it and ask the tool again.
            cached.unlink(missing_ok=True)
            xml = ""
    if not xml:
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
            p = Path(t) / "in.pdf"
            p.write_bytes(pdf)
            r = subprocess.run([launcher(), "--format", "xml", "--flavour", flavour, "--maxfailuresdisplayed", "3", str(p)],
                               capture_output=True, timeout=300)
        xml = r.stdout.decode("utf-8", "replace")
        if "<validationReport" not in xml:
            if _wrong_password(xml) and _is_r6(pdf):
                raise WrongPassword("veraPDF reports an unknown or wrong password for an AES-256 (R6) file")
            raise ReportError(f"veraPDF gave no report ({r.returncode}): {(r.stderr or r.stdout)[:200]!r}")
        store.mkdir(parents=True, exist_ok=True)
        tmp = cached.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(xml, encoding="utf-8")
        os.replace(tmp, cached)
    rep = parse(xml)
    _MEMO[key] = rep
    return rep


def _wrong_password(xml: str) -> bool:
    low = xml.lower()
    return "password" in low and "encrypted" in low


def _is_r6(pdf: bytes) -> bool:
    """The standard handler's /Encrypt dictionary (never inside an object stream) names revision 6."""
    i = pdf.rfind(b"/Standard")
    if i < 0:
        return False
    return re.search(rb"/R\s*6(?![0-9])", pdf[max(0, i - 400):i + 600]) is not None


def parse(xml: str) -> Report:
    root = ET.fromstring(xml)
    vr = root.find(".//validationReport")
    if vr is None:
        raise ReportError("veraPDF report has no validationReport element (the tool could not parse the file)")
    if vr.get("jobEndStatus") not in (None, "normal"):
        raise ReportError(f"veraPDF could not process the file: {vr.get('jobEndStatus')}")
    rep = Report(vr.get("isCompliant") == "true", vr.get("profileName", ""))
    for rule in vr.iter("rule"):
        if rule.get("status") != "failed":
            continue
        msg = rule.find("check/errorMessage")
        rep.rules.append(Rule(rule.get("clause", ""), int(rule.get("testNumber", "0")), int(rule.get("failedChecks", "0")),
                              (rule.findtext("description") or "").strip(), (msg.text or "").strip() if msg is not None else ""))
    return rep


# -- clause checks ----------------------------------------------------------------------------------------------
# A case may not ask whether a whole file conforms; it names clauses and says whether each must be failed or passed
# (for example ISO 14289-1 7.21.4.1, every font program embedded, and 7.21.5, advance widths agree with /Widths).

def path() -> str:
    return launcher()


def failed_clauses(pdf: bytes, flavour: str = "ua1") -> dict[str, int]:
    """Clause number -> failed checks, for the validation profile `flavour` (`ua1`, `2b`, ...)."""
    got: dict[str, int] = {}
    for r in validate(pdf, flavour).rules:
        got[r.clause] = got.get(r.clause, 0) + (r.failed_checks or 1)
    return got


def judge(spec: dict, pdf: bytes) -> str | None:
    """`{flavour?, absent: [clause], present: [clause]}`: the clauses the file must pass and those it must fail."""
    flavour = spec.get("flavour", "ua1")
    got = failed_clauses(pdf, flavour)
    for c in spec.get("absent", []):
        if c in got:
            return f"veraPDF ({flavour}): clause {c} fails {got[c]} check(s), expected none"
    for c in spec.get("present", []):
        if c not in got:
            return f"veraPDF ({flavour}): clause {c} passes, expected it to fail"
    return None
