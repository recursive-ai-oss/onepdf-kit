"""`dump`: open a PDF and report its objects in the canonical form (docs/canonical-json.md).

Request: the file as `input`; `args`: `probe` [first, last] (the object numbers to look up, inclusive),
`revisions` (true: also report every revision and the objects as of each), `open` (`strict`, `password`).

Judging (docs/suite-syntax.md): the objects listed in the expectation must be exactly the objects present in
the probe range, apart from cross-reference streams, which are bookkeeping and judged only when listed.
"""

from __future__ import annotations

from .. import canon
from ..cases import read_ref, CaseError

ERROR_CATEGORIES = {"format", "limit", "password", "encryption", "other"}


def request(case):
    op = case.operation
    if "input" not in op:
        raise CaseError(f"{case.where}: a dump needs an input")
    args = dict(op.get("args", {}))
    probe = args.get("probe")
    if not (isinstance(probe, list) and len(probe) == 2 and all(isinstance(x, int) for x in probe) and 0 <= probe[0] <= probe[1] <= 1_000_000):
        raise CaseError(f"{case.where}: args.probe must be [first, last]")
    from ..cases import b64
    return {"input": b64(read_ref(case.base, op["input"]))}, args


def _is_xref_stream(entry) -> bool:
    v = entry.get("value", {})
    if not isinstance(v, dict) or "stream" not in v:
        return False
    return v["stream"]["dict"].get("Type") == {"name": "XRef"}


def _objects(exp_list, act_list, where: str) -> str | None:
    if not isinstance(act_list, list):
        return f"{where}: objects missing"
    act = {}
    for e in act_list:
        key = (e["number"], e["generation"])
        if e["number"] in {k[0] for k in act}:
            return f"{where}: object {e['number']} reported twice"
        act[key] = e
    # Cross-reference streams are bookkeeping: a library may leave out those of earlier sections or read them differently.
    exp = {(e["number"], e["generation"]): e for e in exp_list if not _is_xref_stream(e)}
    exp_numbers = {k[0] for k in exp}
    for key, e in exp.items():
        a = act.get(key)
        if a is None:
            other = [k for k in act if k[0] == key[0]]
            if other:
                return f"{where}: object {key[0]} has generation {other[0][1]}, expected {key[1]}"
            return f"{where}: object {key[0]} {key[1]} is missing"
        d = canon.differ(e["value"], a["value"], f"{where}/{key[0]} {key[1]}")
        if d:
            return d
        for pos in ("offset", "container"):
            if pos in e and e[pos] != a.get(pos):
                return f"{where}/{key[0]} {key[1]}: {pos} expected {e[pos]}, got {a.get(pos)}"
    for key, a in act.items():
        if key[0] not in exp_numbers and not _is_xref_stream(a):
            return f"{where}: unexpected object {key[0]} {key[1]}: {canon.show(a['value'])}"
    return None


def _trailer(exp: dict, act, where: str) -> str | None:
    if not isinstance(act, dict):
        return f"{where}: trailer missing"
    for k, v in exp.items():
        if k not in act:
            return f"{where}/{k}: missing, expected {canon.show(v)}"
        d = canon.differ(v, act[k], f"{where}/{k}")
        if d:
            return d
    return None


def judge(case, resp) -> str | None:
    exp = case.expect
    if exp["status"] == "error":
        if resp["status"] != "error":
            return f"expected error {exp['category']!r}, the library opened the file"
        cat = resp["error"]["category"]
        return None if cat == exp["category"] else f"expected error category {exp['category']!r}, got {cat!r}: {resp['error'].get('message', '')[:200]}"
    if resp["status"] == "error":
        return f"the library refused the file ({resp['error']['category']}): {resp['error'].get('message', '')[:300]}"
    if resp["status"] != "ok":
        return f"unexpected status {resp['status']!r}"
    if "version" in exp and exp["version"] != resp.get("version"):
        return f"version: expected {exp['version']!r}, got {resp.get('version')!r}"
    if "encrypted" in exp and exp["encrypted"] != resp.get("encrypted"):
        return f"encrypted: expected {exp['encrypted']}, got {resp.get('encrypted')}"
    if "trailer" in exp:
        d = _trailer(exp["trailer"], resp.get("trailer"), "trailer")
        if d:
            return d
    if "objects" in exp:
        d = _objects(exp["objects"], resp.get("objects"), "objects")
        if d:
            return d
    if "revisions" in exp:
        got = resp.get("revisions")
        if not isinstance(got, list) or len(got) != len(exp["revisions"]):
            return f"revisions: expected {len(exp['revisions'])}, got {len(got) if isinstance(got, list) else got!r}"
        for i, (e, a) in enumerate(zip(exp["revisions"], got)):
            if "end_offset" in e and a.get("end_offset") not in (e["end_offset"], e["end_offset"] + e.get("eol_after_eof", 1)):
                return f"revisions[{i}].end_offset: expected {e['end_offset']} (just past %%EOF) or {e['end_offset'] + e.get('eol_after_eof', 1)} (past its line end), got {a.get('end_offset')!r}"
            for key in ("xref_offset", "xref_stream", "page_count"):
                if key in e and e[key] != a.get(key):
                    return f"revisions[{i}].{key}: expected {e[key]!r}, got {a.get(key)!r}"
            if "trailer" in e:
                d = _trailer(e["trailer"], a.get("trailer"), f"revisions[{i}]/trailer")
                if d:
                    return d
            if "objects" in e:
                d = _objects(e["objects"], a.get("objects"), f"revisions[{i}]/objects")
                if d:
                    return d
    return None
