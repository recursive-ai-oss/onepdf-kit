"""`model`: open a PDF and report one view of its document model (docs/suite-model.md).

Request: the file as `input` (a view that needs no file, `rect`, sends none); `args.view` names the view and
the rest of `args` is the view's own parameters. Judging: the answer must contain every field the expectation
lists, equal to it (numbers within 1e-6, lists element by element, a field the expectation sets to null must
be absent); fields the expectation does not list are not judged.
"""

from __future__ import annotations

import math

from ..cases import read_ref, CaseError, b64

VIEWS = {"pages", "catalog", "info", "xmp", "labels", "outline", "named", "annotations", "embedded",
         "javascript", "ocg", "viewerprefs", "form", "rect", "date", "library"}
ERROR_CATEGORIES = {"format", "limit", "password", "encryption", "other"}
ABS_TOL = 1e-6
NO_INPUT = {"rect", "date", "library"}   # views that take no file


def request(case):
    op = case.operation
    args = dict(op.get("args", {}))
    if args.get("view") not in VIEWS:
        raise CaseError(f"{case.where}: args.view must be one of {sorted(VIEWS)}")
    payload = {}
    if args["view"] not in NO_INPUT:
        if "input" not in op:
            raise CaseError(f"{case.where}: a model case needs an input")
        payload["input"] = b64(read_ref(case.base, op["input"]))
    return payload, args


def _show(v) -> str:
    s = repr(v)
    return s if len(s) <= 160 else s[:157] + "..."


def _same(exp, act, path: str) -> str | None:
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            return f"{path}: expected an object, got {_show(act)}"
        for k, v in exp.items():
            if v is None:
                if act.get(k) is not None:
                    return f"{path}/{k}: expected no value, got {_show(act[k])}"
                continue
            if k not in act:
                return f"{path}/{k}: missing, expected {_show(v)}"
            d = _same(v, act[k], f"{path}/{k}")
            if d:
                return d
        return None
    if isinstance(exp, list):
        if not isinstance(act, list):
            return f"{path}: expected an array, got {_show(act)}"
        if len(exp) != len(act):
            return f"{path}: expected {len(exp)} elements, got {len(act)}: {_show(act)}"
        for i, (e, a) in enumerate(zip(exp, act)):
            d = _same(e, a, f"{path}[{i}]")
            if d:
                return d
        return None
    if isinstance(exp, bool) or exp is None or isinstance(exp, str):
        return None if (exp == act and type(exp) is type(act)) else f"{path}: expected {_show(exp)}, got {_show(act)}"
    if isinstance(act, bool) or not isinstance(act, (int, float)):
        return f"{path}: expected {_show(exp)}, got {_show(act)}"
    if math.isclose(exp, act, rel_tol=1e-9, abs_tol=ABS_TOL):
        return None
    return f"{path}: expected {_show(exp)}, got {_show(act)}"


def check(case):
    if case.expect.get("status") == "error" and case.expect.get("category") not in ERROR_CATEGORIES:
        raise CaseError(f"{case.where}: unknown error category")


def judge(case, resp) -> str | None:
    exp = case.expect
    if exp["status"] == "error":
        if resp["status"] != "error":
            return f"expected error {exp['category']!r}, the library answered"
        cat = resp["error"]["category"]
        return None if cat == exp["category"] else f"expected error category {exp['category']!r}, got {cat!r}"
    if resp["status"] == "error":
        return f"the library refused the file ({resp['error']['category']}): {resp['error'].get('message', '')[:300]}"
    if resp["status"] != "ok":
        return f"unexpected status {resp['status']!r}"
    body = {k: v for k, v in resp.items() if k not in ("id", "status")}
    return _same(exp.get("model", {}), body, "model")
