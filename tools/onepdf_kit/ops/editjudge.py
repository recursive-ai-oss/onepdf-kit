"""Judging the operations that edit a document and answer with the saved file (`form_edit`, `annot_edit`).

`execute` sends the case's steps (and a second time when the case asks for determinism); `judge` compares the steps'
outcomes and what independent readers (editread.py) find in the saved bytes with the case's expectation. The
expectation's keys are listed in docs/suite-forms.md and docs/suite-annotate.md; a key a case does not list is not
judged by it.
"""

from __future__ import annotations

import base64
import re

from .. import editread
from ..cases import CaseError, b64, read_ref

ABS = 1e-3          # numbers in written files carry four decimals


def request(case):
    op = case.operation
    payload = {"input": b64(read_ref(case.base, op["input"]))} if "input" in op else {}
    return payload, dict(op.get("args", {}))


def execute(case, adapter, payload, args):
    resp = adapter.run(case.id, case.op, payload, args)
    if resp.get("status") == "ok" and case.expect.get("output", {}).get("deterministic") and "output" in resp:
        again = adapter.run(case.id, case.op, payload, args)
        resp["_again"] = again.get("output") if again.get("status") == "ok" else None
    return resp


# The keys an expectation may use, so that a misspelt key fails when the case loads instead of judging nothing.
EXPECT_KEYS = {"status", "category", "steps", "is_redacted", "save_error", "output"}
OUTPUT_KEYS = {"check", "prefix", "deterministic", "fields", "field_names", "acroform", "widgets", "pages", "catalog", "objects", "info", "names",
               "images", "pixels", "positions", "signatures", "text", "bytes_absent", "bytes_present"}
FIELD_KEYS = {"present", "value", "values_equal_array", "as", "i", "rv", "raw_v_hex", "dv", "has_key", "aa_kept"}
WIDGET_KEYS = {"ap", "state_streams", "as", "text", "text_contains", "min_text_ops", "text_empty", "content_contains", "content_absent", "content_regex",
               "bbox_fits", "mk", "da", "da_contains", "da_regex", "da_own", "ap_unchanged", "ap_changed", "rect"}
PAGE_KEYS = {"annot_count", "annot_subtypes", "annots", "content", "xobjects"}
ANNOT_KEYS = {"subtype", "number", "rect", "rect_contains", "quad_points", "c", "rd", "ic", "ca", "contents", "t", "nm", "m", "overlay_text", "f", "sy", "open",
              "popup_index", "parent_index", "p", "p_page", "ap_number", "ap"}
AP_KEYS = {"bbox_equals_rect", "bbox_within_rect", "coords_in_bbox", "contains", "absent", "regex", "blend", "ca"}
CONTENT_KEYS = {"starts_with", "ends_with", "contains", "absent", "regex", "cm", "tf_at_most", "q_balanced"}
IMAGE_KEYS = {"page", "index", "gone", "remaining", "of", "bpc", "blank_cells", "blank", "base_hex", "filter"}


def _unknown(where: str, keys, allowed) -> str | None:
    bad = sorted(set(keys) - allowed)
    return f"{where}: unknown key {bad[0]!r}" if bad else None


def check(case):
    args = case.operation.get("args", {})
    if not isinstance(args.get("steps"), list):
        raise CaseError(f"{case.where}: args.steps must be a list")
    exp = case.expect
    if exp.get("status") == "ok" and "steps" in exp and len(exp["steps"]) != len(args["steps"]):
        raise CaseError(f"{case.where}: {len(args['steps'])} steps, {len(exp['steps'])} expected outcomes")
    problems = [_unknown("expect", exp, EXPECT_KEYS)]
    out = exp.get("output") or {}
    problems.append(_unknown("output", out, OUTPUT_KEYS))
    for name, spec in (out.get("fields") or {}).items():
        problems.append(_unknown(f"fields.{name}", spec, FIELD_KEYS))
    for name, specs in (out.get("widgets") or {}).items():
        for sp in specs:
            problems.append(_unknown(f"widgets.{name}", sp, WIDGET_KEYS))
    pages = out.get("pages") or []
    for pg in (pages.get("each", []) if isinstance(pages, dict) else pages):
        if pg is None:
            continue
        problems.append(_unknown("pages", pg, PAGE_KEYS))
        problems.append(_unknown("pages.content", pg.get("content", {}), CONTENT_KEYS))
        for a in pg.get("annots", []):
            if a:
                problems.append(_unknown("pages.annots", a, ANNOT_KEYS))
                problems.append(_unknown("pages.annots.ap", a.get("ap", {}), AP_KEYS))
    for im in out.get("images") or []:
        problems.append(_unknown("images", im, IMAGE_KEYS))
    problems = [p for p in problems if p]
    if problems:
        raise CaseError(f"{case.where}: {problems[0]}")


# -- comparing ---------------------------------------------------------------------------------------------

def show(v, limit: int = 200) -> str:
    s = repr(v)
    return s if len(s) <= limit else s[: limit - 3] + "..."


def partial(exp, act, path: str) -> str | None:
    """Every key the expectation lists must be equal; numbers agree within 1e-3; lists element by element."""
    if isinstance(exp, dict) and set(exp) == {"min"}:
        return None if isinstance(act, (int, float)) and not isinstance(act, bool) and act >= exp["min"] else f"{path}: expected at least {exp['min']}, got {show(act)}"
    if isinstance(exp, dict) and set(exp) == {"in"}:
        return None if act in exp["in"] else f"{path}: expected one of {show(exp['in'])}, got {show(act)}"
    if isinstance(exp, dict) and set(exp) == {"nonempty"}:
        return None if act else f"{path}: expected something, got {show(act)}"
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            return f"{path}: expected an object, got {show(act)}"
        for k, v in exp.items():
            if isinstance(v, dict) and set(v) == {"in"}:
                if act.get(k) not in v["in"]:
                    return f"{path}.{k}: expected one of {show(v['in'])}, got {show(act.get(k))}"
                continue
            if v is None:
                if act.get(k) is not None:
                    return f"{path}.{k}: expected nothing, got {show(act[k])}"
                continue
            if k not in act or act[k] is None:
                return f"{path}.{k}: missing, expected {show(v)}"
            d = partial(v, act[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(exp, list):
        if not isinstance(act, list) or len(exp) != len(act):
            return f"{path}: expected {show(exp)}, got {show(act)}"
        for i, (x, y) in enumerate(zip(exp, act)):
            d = partial(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if isinstance(exp, bool) or isinstance(act, bool):
        return None if exp is act else f"{path}: expected {show(exp)}, got {show(act)}"
    if isinstance(exp, (int, float)) and isinstance(act, (int, float)):
        return None if abs(exp - act) <= ABS else f"{path}: expected {exp}, got {act}"
    return None if exp == act else f"{path}: expected {show(exp)}, got {show(act)}"


def norm(s: str) -> str:
    return " ".join(s.split())


# -- the judge ---------------------------------------------------------------------------------------------

def judge(case, resp):
    exp = case.expect
    if exp["status"] == "error":
        return None if resp["status"] == "error" and resp["error"]["category"] == exp["category"] else \
            f"expected error {exp['category']!r}, got {resp.get('status')} {show(resp.get('error'))}"
    if resp["status"] == "error":
        return f"the library refused the file ({resp['error']['category']}): {resp['error'].get('message', '')[:300]}"
    steps = resp.get("steps")
    if not isinstance(steps, list):
        return "answer has no steps"
    args_steps = case.operation["args"]["steps"]
    if len(steps) != len(args_steps):
        return f"{len(steps)} step answers for {len(args_steps)} steps"
    for i, (e, a) in enumerate(zip(exp.get("steps", [None] * len(steps)), steps)):
        name = f"step {i} ({a.get('do')})"
        if e is None:
            if "error" in a:
                return f"{name}: the library refused it: {show(a['error'])}"
            continue
        d = partial(e, a, name)
        if d:
            return d
    if "is_redacted" in exp and resp.get("is_redacted") != exp["is_redacted"]:
        return f"IsRedacted is {resp.get('is_redacted')!r}, expected {exp['is_redacted']!r}"
    if "save_error" in exp:
        d = partial(exp["save_error"], resp.get("save_error"), "save_error") if resp.get("save_error") else "the save did not fail"
        return d
    if resp.get("save_error"):
        return f"the save failed: {show(resp['save_error'])}"
    want = exp.get("output")
    if want is None:
        return None
    if "output" not in resp:
        return "the answer has no output"
    out = base64.b64decode(resp["output"])
    original = read_ref(case.base, case.operation["input"]) if "input" in case.operation else b""
    try:
        return judge_output(case, want, out, original, resp)
    except editread.ToolMissing as e:
        return f"a witness tool is missing: {e}"
    except (IndexError, KeyError, RuntimeError, ValueError, TypeError, AttributeError) as e:
        return f"the kit could not read the saved file: {type(e).__name__}: {e}"


def judge_output(case, want, out: bytes, original: bytes, resp) -> str | None:
    if want.get("deterministic"):
        if resp.get("_again") is None or base64.b64decode(resp["_again"]) != out:
            return "the same steps gave different bytes the second time"
    if want.get("prefix"):
        if not out.startswith(original):
            return "an incremental save must keep the original bytes as its prefix (ISO 32000-2 7.5.6)"
        if len(out) == len(original):
            return "the incremental save appended nothing"
    if want.get("check", True):
        code, text = editread.qpdf_check(out)
        if code not in (0, 3):
            return f"qpdf --check rejects the saved file ({code}): {text[-300:]}"
        if code == 3 and want.get("check") != "warnings":
            return f"qpdf --check warns about the saved file: {text[-300:]}"
    rd = editread.Reading(out)
    from . import editsections
    for key in ("fields", "field_names", "acroform", "widgets", "pages", "catalog", "objects", "info", "names", "images", "pixels", "positions", "signatures"):
        if key in want:
            why = getattr(editsections, "section_" + key)(rd, want[key], out, original)
            if why:
                return f"{key}: {why}"
    if "text" in want:
        why = editsections.section_text(want["text"], out)
        if why:
            return f"text: {why}"
    if "bytes_absent" in want:
        why = editsections.section_bytes_absent(rd, want["bytes_absent"], out)
        if why:
            return f"bytes_absent: {why}"
    if "bytes_present" in want:
        why = editsections.section_bytes_present(rd, want["bytes_present"], out)
        if why:
            return f"bytes_present: {why}"
    return None
