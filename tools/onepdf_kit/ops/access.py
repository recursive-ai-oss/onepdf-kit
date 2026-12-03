"""Operation `access`: the container accessors of the object model.

Request: the file as `input`; `args.queries`, a list answered in order. A query is
`{"at": [...], "call": ..., "key" or "index": ..., "default": ..., "revision": n}`.

`at` names the object: an object number, `"trailer"` or `"catalog"`, then dictionary keys (strings) and array
indexes (integers), each followed through the resolving getter (`{"dictionary": key}` follows `GetDictionary`, which
yields a stream's dictionary for a stream); a stream's dictionary answers for the stream.
`revision` takes the object, trailer or catalog as of that revision (oldest is 0).

Calls on a dictionary (or a stream's dictionary): `get` (resolved value), `item` (the indexer), `raw` (the stored
object, a reference left as it is), `int`, `real`, `bool` (with `default`), `name`, `string`, `array`, `dict`,
`stream`, `has` (the key is present, even with a null value), `keys` and `entries` (in the order read), `count`.
On an array: `get`, `item`, `raw`, `int`, `real`, `name`, `count`, `items`. On either: `identity` (the object's
reference, the number of the object stream it came from and its source offset; -1 where there is none). `resolve`
takes a `ref` instead of `at`.

Answers: `answers`, one per query: a canonical value (docs/canonical-json.md); an integer for `int` and `count`; a real
(`{"real": x}`) for `real`; `{"name": ...}` or null for `name`; a boolean for `bool` and `has`; a list of names for
`keys`; a list of `[name, value]` for `entries`; a list of values for `items`; `{"ref", "container", "offset"}` for
`identity`. Judging is exact for every answer (reals within the kit's tolerance).
"""

from __future__ import annotations

from .. import canon
from ..cases import b64, read_ref, CaseError

CALLS = {"get", "item", "raw", "int", "real", "bool", "name", "string", "array", "dict", "stream", "has", "keys",
         "entries", "count", "items", "identity", "resolve"}


def request(case):
    op = case.operation
    if "input" not in op:
        raise CaseError(f"{case.where}: an access needs an input")
    return {"input": b64(read_ref(case.base, op["input"]))}, dict(op.get("args", {}))


def check(case):
    qs = case.operation.get("args", {}).get("queries")
    exp = case.expect.get("answers") if case.expect.get("status") == "ok" else None
    if not isinstance(qs, list) or not qs:
        raise CaseError(f"{case.where}: args.queries must be a list")
    for q in qs:
        if q.get("call") not in CALLS:
            raise CaseError(f"{case.where}: unknown call {q.get('call')!r}")
    if exp is not None and len(exp) != len(qs):
        raise CaseError(f"{case.where}: {len(qs)} queries, {len(exp)} expected answers")


def judge(case, resp) -> str | None:
    exp = case.expect
    if exp["status"] == "error":
        return None if resp["status"] == "error" and resp["error"]["category"] == exp["category"] else f"expected error {exp['category']!r}"
    if resp["status"] == "error":
        return f"the library refused the file ({resp['error']['category']}): {resp['error'].get('message', '')[:300]}"
    got = resp.get("answers")
    qs = case.operation["args"]["queries"]
    if not isinstance(got, list) or len(got) != len(exp["answers"]):
        return f"expected {len(exp['answers'])} answers, got {got!r}"
    for i, (q, e, a) in enumerate(zip(qs, exp["answers"], got)):
        where = f"query {i} ({q['call']} {q.get('key', q.get('index', ''))} at {q.get('at')})"
        call = q["call"]
        if call == "keys":
            if e != a:
                return f"{where}: expected keys {e!r}, got {a!r}"
        elif call == "entries":
            if not isinstance(a, list) or len(a) != len(e):
                return f"{where}: expected {len(e)} entries {[x[0] for x in e]}, got {[x[0] for x in a] if isinstance(a, list) else a!r}"
            for j, (ee, aa) in enumerate(zip(e, a)):
                if ee[0] != aa[0]:
                    return f"{where}: entry {j} is {aa[0]!r}, expected {ee[0]!r} (order of the file)"
                d = canon.differ(ee[1], aa[1], f"{where} entry {ee[0]}")
                if d:
                    return d
        elif call == "items":
            if not isinstance(a, list) or len(a) != len(e):
                return f"{where}: expected {len(e)} items, got {a!r}"
            for j, (ee, aa) in enumerate(zip(e, a)):
                d = canon.differ(ee, aa, f"{where} item {j}")
                if d:
                    return d
        elif call in ("int", "count", "bool", "has"):
            if e != a or type(e) is not type(a):
                return f"{where}: expected {e!r}, got {a!r}"
        elif call == "identity":
            if e != a:
                return f"{where}: expected {e!r}, got {a!r}"
        else:
            d = canon.differ(e, a, where)
            if d:
                return d
    return None
