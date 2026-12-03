"""Loading cases from suites/.

A case is a directory holding `case.json` and the files it names (docs/case-format.md). Inputs and
expected bytes are read in binary and never normalised.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUITES = ROOT / "suites"

ORIGINS = {"spec", "reference", "collection", "bug", "fuzz", "own"}


class CaseError(Exception):
    pass


@dataclass(slots=True)
class Case:
    id: str
    suite: str
    origin: str
    op: str
    # The operation object of case.json with every file reference still in place; handlers resolve them.
    operation: dict
    expect: dict
    base: Path
    refs: list = field(default_factory=list)
    tags: list = field(default_factory=list)
    requires: list = field(default_factory=list)
    provenance: dict = field(default_factory=dict)
    where: str = ""
    # Serve this case from a fresh adapter process (docs/case-format.md).
    isolate: bool = False

    def features(self) -> list[str]:
        return [t[len("feature:"):] for t in self.tags if t.startswith("feature:")]


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def read_ref(base: Path, spec) -> bytes:
    """Bytes of a file reference: `{"file": name}` is relative to the case directory (`..` allowed, but
    never out of the kit), `{"path": name}` is relative to the kit's root."""
    if not isinstance(spec, dict) or len(spec) != 1 or next(iter(spec)) not in ("file", "path"):
        raise CaseError(f"{base}: expected {{\"file\": ...}} or {{\"path\": ...}}, got {spec!r}")
    kind, name = next(iter(spec.items()))
    p = ((base if kind == "file" else ROOT) / name).resolve()
    if ROOT not in p.parents:
        raise CaseError(f"{base}: {name!r} leaves the kit")
    try:
        return p.read_bytes()
    except OSError as e:
        raise CaseError(f"{base}: cannot read {name!r}: {e.strerror}") from None


def load_case_dir(path: Path) -> Case:
    try:
        meta = json.loads((path / "case.json").read_text("utf-8"))
    except ValueError as e:
        raise CaseError(f"{path}: case.json is not JSON: {e}") from None
    for key in ("id", "suite", "origin", "refs", "operation", "expect", "provenance"):
        if key not in meta:
            raise CaseError(f"{path}: case.json lacks {key!r}")
    if meta["origin"] not in ORIGINS:
        raise CaseError(f"{path}: unknown origin {meta['origin']!r}")
    if not meta["refs"]:
        raise CaseError(f"{path}: refs is empty")
    return Case(
        id=meta["id"], suite=meta["suite"], origin=meta["origin"], op=meta["operation"]["type"],
        operation=meta["operation"], expect=meta["expect"], base=path, refs=meta["refs"],
        tags=meta.get("tags", []), requires=meta.get("requires", []), provenance=meta["provenance"],
        where=path.relative_to(ROOT).as_posix(), isolate=bool(meta.get("isolate", False)))


def load_suite(name: str, root: Path = SUITES) -> list[Case]:
    base = root / name
    if not base.is_dir():
        raise CaseError(f"no suite {name!r} under {root}")
    cases = [load_case_dir(p.parent) for p in sorted(base.rglob("case.json"))]
    seen: dict[str, str] = {}
    for c in cases:
        if c.suite != name:
            raise CaseError(f"{c.where}: suite {c.suite!r} is not the directory's suite {name!r}")
        if c.id in seen:
            raise CaseError(f"duplicate case id {c.id!r} ({seen[c.id]} and {c.where})")
        seen[c.id] = c.where
    cases.sort(key=lambda c: c.id)
    return cases


def suite_names(root: Path = SUITES) -> list[str]:
    return sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
