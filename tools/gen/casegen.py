"""Writing generated cases to suites/ and checking that what is committed is what the generator makes."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]


@dataclass
class Spec:
    id: str                      # `own:syntax/xref-table/basic`
    suite: str
    refs: list
    expect: dict
    args: dict = field(default_factory=dict)
    op: str = "dump"
    files: dict = field(default_factory=dict)       # name -> bytes; `input.pdf` is the operation's input
    tags: list = field(default_factory=list)
    requires: list = field(default_factory=list)
    provenance: dict = field(default_factory=dict)
    origin: str = "own"
    isolate: bool = False
    operation_extra: dict = field(default_factory=dict)

    def directory(self) -> str:
        # `own:syntax/header/x` lives in suites/syntax/own/header/x
        rest = self.id.split(":", 1)[1].split("/", 1)[1]
        return f"{self.origin}/{rest}"


def case_json(s: Spec) -> str:
    operation = {"type": s.op, **s.operation_extra}
    if "input.pdf" in s.files:
        operation["input"] = {"file": "input.pdf"}
    if s.args:
        operation["args"] = s.args
    doc = {"id": s.id, "suite": s.suite, "origin": s.origin, "refs": s.refs, "tags": s.tags,
           "requires": s.requires or [s.op], "provenance": s.provenance, "operation": operation, "expect": s.expect}
    if s.isolate:
        doc["isolate"] = True
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def write_all(specs: list[Spec], root: Path) -> None:
    seen = set()
    for s in specs:
        if s.id in seen:
            raise SystemExit(f"duplicate case id {s.id}")
        seen.add(s.id)
        d = root / "suites" / s.suite / s.directory()
        d.mkdir(parents=True, exist_ok=True)
        (d / "case.json").write_text(case_json(s), encoding="utf-8")
        for name, data in s.files.items():
            (d / name).write_bytes(data)
        for p in d.iterdir():
            if p.name not in s.files and p.name != "case.json":
                raise SystemExit(f"stray file {p}")


def check(specs: list[Spec], suites: list[str], subdirs: dict[str, str]) -> int:
    """Regenerate into a scratch directory and compare with the committed `own` trees; print the differences."""
    with tempfile.TemporaryDirectory(dir=__import__("os").environ.get("TMPDIR")) as t:
        root = Path(t)
        write_all(specs, root)
        differ = 0
        for suite in suites:
            sub = subdirs[suite]
            a, b = root / "suites" / suite / sub, KIT / "suites" / suite / sub
            fa = {p.relative_to(a).as_posix(): p.read_bytes() for p in a.rglob("*") if p.is_file()} if a.is_dir() else {}
            fb = {p.relative_to(b).as_posix(): p.read_bytes() for p in b.rglob("*") if p.is_file()} if b.is_dir() else {}
            for name in sorted(set(fa) | set(fb)):
                if fa.get(name) != fb.get(name):
                    differ += 1
                    if differ <= 20:
                        print(f"differs: suites/{suite}/{sub}/{name}")
            print(f"{suite}: {len(fa)} files generated, {len(fb)} committed")
        print(f"{differ} differ")
        return 1 if differ else 0


def replace_tree(suite: str, sub: str) -> None:
    d = KIT / "suites" / suite / sub
    if d.exists():
        shutil.rmtree(d)
