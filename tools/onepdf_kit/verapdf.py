"""veraPDF as a black-box witness: which clauses of a profile a file fails.

The pinned version is installed by tools/fetch-tools.sh under `<cache>/tools/verapdf`. The cases do not ask whether a whole file
conforms (the files here are small documents with no tagging); they name clauses and say whether each must be failed or passed:
ISO 14289-1 7.21.4.1 (every font program embedded) and 7.21.5 (the program's advance widths agree with `/Widths`).
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from . import readback


def path() -> str:
    p = readback.cache_dir() / "tools" / "verapdf" / "verapdf"
    if not p.exists():
        raise readback.ToolMissing("veraPDF is not installed: run tools/fetch-tools.sh (docs/running.md)")
    return str(p)


def failed_clauses(pdf: bytes, flavour: str = "ua1") -> dict[str, int]:
    """Clause number -> failed checks, for the validation profile `flavour` (`ua1`, `2b`, ...)."""
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "a.pdf"
        f.write_bytes(pdf)
        out = subprocess.run([path(), "--flavour", flavour, "--format", "json", str(f)], capture_output=True, timeout=300).stdout
    try:
        doc = json.loads(out.decode("utf-8", "replace"))
        jobs = doc["report"]["jobs"]
        result = jobs[0]["validationResult"]
        rules = result[0]["details"]["ruleSummaries"] if isinstance(result, list) else result["details"]["ruleSummaries"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise readback.ToolMissing("veraPDF gave no report for the file")
    got: dict[str, int] = {}
    for r in rules:
        if r.get("ruleStatus", "FAILED") == "FAILED":
            got[r["clause"]] = got.get(r["clause"], 0) + r.get("failedChecks", 1)
    return got


def judge(spec: dict, pdf: bytes) -> str | None:
    """`{flavour?, absent: [clause], present: [clause]}`: the clauses the file must pass and those it must fail."""
    got = failed_clauses(pdf, spec.get("flavour", "ua1"))
    for c in spec.get("absent", []):
        if c in got:
            return f"veraPDF ({spec.get('flavour', 'ua1')}): clause {c} fails {got[c]} check(s), expected none"
    for c in spec.get("present", []):
        if c not in got:
            return f"veraPDF ({spec.get('flavour', 'ua1')}): clause {c} passes, expected it to fail"
    return None
