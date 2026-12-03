"""Operations about opening and reading a document as an object (request shape shared by all of them).

`open_summary`  what the library reports about a document opened from `args.source` (`path`, `bytes`, `stream`,
                `nonseekable`): version, object count, page count, revision count, catalog and trailer.
`try_open`      the non-throwing open: `opened` and, when it failed, the error category.
`open_read`     the bytes of `OpenRead` (after the edit `args.edit` has made), by length and SHA-256.
`source_changed`  open by path, change the file as `args.mutation` says, read a stream: the answer is the stored bytes
                or the error category `source_changed`.
`resolve`       references, dictionary lookups and object lookups, each answered as a canonical value or null.

Each op shares the request: the file as `input`, `args` as documented here. Judging is exact for what the case lists.
"""

from __future__ import annotations

from .. import canon
from ..cases import b64, read_ref, CaseError

SOURCES = {"path", "bytes", "stream", "nonseekable"}


def request(case):
    op = case.operation
    if case.op == "text_string":
        return {"input": ""}, dict(op.get("args", {}))
    if "input" not in op:
        raise CaseError(f"{case.where}: {case.op} needs an input")
    args = dict(op.get("args", {}))
    if args.get("source", "bytes") not in SOURCES:
        raise CaseError(f"{case.where}: unknown source {args['source']!r}")
    return {"input": b64(read_ref(case.base, op["input"]))}, args


def _error(exp, resp) -> str | None:
    if exp["status"] == "error":
        if resp["status"] != "error":
            return f"expected error {exp['category']!r}, the library succeeded"
        got = resp["error"]["category"]
        return None if got == exp["category"] else f"expected error {exp['category']!r}, got {got!r}: {resp['error'].get('message', '')[:200]}"
    if resp["status"] == "error":
        return f"the library refused the file ({resp['error']['category']}): {resp['error'].get('message', '')[:300]}"
    return None


def judge(case, resp) -> str | None:
    exp = case.expect
    why = _error(exp, resp)
    if why or exp["status"] == "error":
        return why
    op = case.op
    if op == "open_summary":
        for key in ("version", "object_count", "page_count", "revisions"):
            if key in exp and exp[key] != resp.get(key):
                return f"{key}: expected {exp[key]!r}, got {resp.get(key)!r}"
        for key in ("catalog", "trailer"):
            if key in exp:
                d = canon.differ({"dict_subset": exp[key]} if key == "trailer" else {"dict": exp[key]}, {"dict": resp.get(key)}, key)
                if d:
                    return d
    elif op == "try_open":
        if exp["opened"] != resp.get("opened"):
            return f"opened: expected {exp['opened']}, got {resp.get('opened')} ({resp.get('error')})"
        if not exp["opened"] and exp.get("category") != (resp.get("error") or {}).get("category"):
            return f"error category: expected {exp.get('category')!r}, got {(resp.get('error') or {}).get('category')!r}"
        # Where the error was found: -1 when the library does not know (the damage is in no object, or at no offset).
        for key in ("object_number", "offset"):
            got = (resp.get("error") or {}).get(key)
            if not exp["opened"] and key in exp and exp[key] != got:
                return f"error {key}: expected {exp[key]!r}, got {got!r}"
    elif op == "open_read":
        for key in ("length", "sha256"):
            if exp[key] != resp.get(key):
                return f"{key}: expected {exp[key]!r}, got {resp.get(key)!r}"
    elif op == "source_changed":
        for key in ("length", "sha256"):
            if key in exp and exp[key] != resp.get(key):
                return f"{key}: expected {exp[key]!r}, got {resp.get(key)!r} (the library returned bytes after the file changed)"
    elif op == "resolve":
        for key in ("resolved", "got", "objects"):
            if key in exp:
                got = resp.get(key)
                if not isinstance(got, list) or len(got) != len(exp[key]):
                    return f"{key}: expected {len(exp[key])} answers, got {got!r}"
                for i, (e, a) in enumerate(zip(exp[key], got)):
                    d = canon.differ(e, a, f"{key}[{i}]")
                    if d:
                        return d
    elif op == "text_string":
        if "text" in exp and exp["text"] != resp.get("text"):
            return f"text: expected {exp['text']!r}, got {resp.get('text')!r}"
        if "round_trip" in exp:
            try:
                t = canon.text_decode(bytes.fromhex(resp["hex"]))
            except (KeyError, ValueError):
                return "no hex bytes in the answer"
            if t != exp["round_trip"]:
                return f"encoded {resp['hex']} reads back as {t!r}, expected {exp['round_trip']!r}"
    return None
