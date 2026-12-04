"""`inspect`: open a PDF with options and report what the library reads and repaired (docs/suite-repair.md,
docs/suite-decrypt.md, docs/suite-limits.md).

Request: the file as `input`; `args`:

| Arg | Meaning |
|---|---|
| `open` | `strict`, `password`, `limits` (`max_objects`, `max_nesting_depth`, ... `unrestricted`) |
| `probe` | `[first, last]`: report the objects in that range, as `dump` does |
| `resolve` | `[{"object": n, "key": "K"}]`: follow the reference stored under /K of object n and report the value reached |
| `catalog`, `pages`, `metadata`, `limits` | `true`: also report the catalog, the pages and lost pages, the XMP size, the effective limits |
| `interpret` | `{"page": 0, "generate_appearances": true}`: drive the page through a counting device |

Encryption data and diagnostics are always reported when the library has them. The judge reads only what the
expectation names, so one case states exactly what it is about.
"""

from __future__ import annotations

from .. import canon
from ..cases import b64, read_ref, CaseError
from . import dump

SEVERITY = {"info": 0, "warning": 1, "error": 2}
REAL_TOL = 1e-6


def request(case):
    op = case.operation
    if "input" not in op:
        raise CaseError(f"{case.where}: an inspect needs an input")
    args = dict(op.get("args", {}))
    probe = args.get("probe")
    if probe is not None and not (isinstance(probe, list) and len(probe) == 2 and all(isinstance(x, int) for x in probe) and 0 <= probe[0] <= probe[1] <= 1_000_000):
        raise CaseError(f"{case.where}: args.probe must be [first, last]")
    return {"input": b64(read_ref(case.base, op["input"]))}, args


def _without_length(objs: list, numbers: list) -> list:
    out = []
    for o in objs:
        v = o.get("value") if isinstance(o, dict) else None
        s = v.get("stream") if isinstance(v, dict) else None
        if s is not None and o["number"] in numbers:
            o = {**o, "value": {"stream": {**s, "dict": {k: v for k, v in s["dict"].items() if k != "Length"}}}}
        out.append(o)
    return out


def _near(a, b) -> bool:
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and abs(a - b) <= REAL_TOL * max(1.0, abs(a), abs(b))


def _list_near(exp, act, path) -> str | None:
    if not isinstance(act, list) or len(act) != len(exp) or not all(_near(x, y) for x, y in zip(exp, act)):
        return f"{path}: expected {exp}, got {act}"
    return None


def _diagnostics(exp: dict, act) -> str | None:
    if not isinstance(act, list):
        return "diagnostics: missing from the answer"
    for d in act:
        if d.get("severity") not in SEVERITY or not isinstance(d.get("message"), str):
            return f"diagnostics: malformed entry {d!r}"
        if d.get("offset") is not None and not (isinstance(d["offset"], int) and d["offset"] >= 0):
            return f"diagnostics: offset {d['offset']!r} is not a position: {d['message'][:120]}"
    if "max_severity" in exp:
        top = max((SEVERITY[d["severity"]] for d in act), default=-1)
        if top > SEVERITY[exp["max_severity"]]:
            bad = next(d for d in act if SEVERITY[d["severity"]] > SEVERITY[exp["max_severity"]])
            return f"diagnostics: expected nothing above {exp['max_severity']}, got {bad['severity']}: {bad['message'][:160]}"
    # Each wanted entry is matched by a later diagnostic than the one before it: repairs are reported in file order.
    pos = 0
    for want in exp.get("has", []):
        found = None
        for i in range(pos, len(act)):
            d = act[i]
            if d["severity"] != want["severity"]:
                continue
            if "object" in want and d.get("object") != want["object"]:
                continue
            if "within" in want:
                lo, hi = want["within"]
                if not isinstance(d.get("offset"), int) or not lo <= d["offset"] <= hi:
                    continue
            found = i
            break
        if found is None:
            seen = [(d["severity"], d.get("object"), d.get("offset")) for d in act][:12]
            return f"diagnostics: no {want['severity']} diagnostic matching {want} (in order); the library reported {seen}"
        pos = found + 1
    if "min_count" in exp and len(act) < exp["min_count"]:
        return f"diagnostics: expected at least {exp['min_count']}, got {len(act)}"
    return None


def _pages(exp, resp) -> str | None:
    if "page_count" in exp and exp["page_count"] != resp.get("page_count"):
        return f"page_count: expected {exp['page_count']}, got {resp.get('page_count')!r}"
    if "pages" in exp:
        got = resp.get("pages")
        if not isinstance(got, list) or len(got) != len(exp["pages"]):
            return f"pages: expected {len(exp['pages'])}, got {len(got) if isinstance(got, list) else got!r}"
        for i, (e, a) in enumerate(zip(exp["pages"], got)):
            for k in ("media_box", "crop_box"):
                if k in e:
                    d = _list_near(e[k], a.get(k), f"pages[{i}].{k}")
                    if d:
                        return d
            if "rotate" in e and e["rotate"] != a.get("rotate"):
                return f"pages[{i}].rotate: expected {e['rotate']}, got {a.get('rotate')!r}"
    if "lost_pages" in exp:
        got = resp.get("lost_pages")
        want = exp["lost_pages"]
        if not isinstance(got, list) or len(got) != len(want):
            return f"lost_pages: expected {want}, got {got!r}"
        for i, (e, a) in enumerate(zip(want, got)):
            for k, v in e.items():
                if a.get(k) != v:
                    return f"lost_pages[{i}].{k}: expected {v!r}, got {a.get(k)!r}"
    for want in exp.get("lost_pages_include", []):
        got = resp.get("lost_pages") or []
        if not any(all(g.get(k) == v for k, v in want.items()) for g in got):
            return f"lost_pages: expected an entry like {want}, got {got!r}"
    return None


def _flat(exp: dict, act, path: str) -> str | None:
    if not isinstance(act, dict):
        return f"{path}: missing from the answer"
    for k, v in exp.items():
        if isinstance(v, dict) and set(v) != {"min"}:
            d = _flat(v, act.get(k), f"{path}.{k}")
            if d:
                return d
        elif isinstance(v, dict) and set(v) == {"min"}:
            if not isinstance(act.get(k), (int, float)) or act[k] < v["min"]:
                return f"{path}.{k}: expected at least {v['min']}, got {act.get(k)!r}"
        elif act.get(k) != v or type(act.get(k)) is not type(v):
            return f"{path}.{k}: expected {v!r}, got {act.get(k)!r}"
    return None


def _interpret(exp: dict, act) -> str | None:
    if not isinstance(act, dict):
        return "interpret: missing from the answer"
    st = exp.get("status")
    if st is not None and act.get("status") not in (st if isinstance(st, list) else [st]):
        return f"interpret.status: expected {st!r}, got {act.get('status')!r}"
    for k in ("fills", "strokes", "glyphs"):
        if k in exp and exp[k] != act.get(k):
            return f"interpret.{k}: expected {exp[k]!r}, got {act.get(k)!r}"
    for k in ("fills", "strokes", "glyphs"):
        if f"{k}_at_most" in exp and act.get(k, 0) > exp[f"{k}_at_most"]:
            return f"interpret.{k}: expected at most {exp[k + '_at_most']}, got {act.get(k)}"
    for k in ("fills", "strokes", "glyphs"):
        if f"{k}_at_least" in exp and act.get(k, 0) < exp[f"{k}_at_least"]:
            return f"interpret.{k}: expected at least {exp[k + '_at_least']}, got {act.get(k)}"
    shadings = act.get("shadings", [])
    if "shadings_min" in exp and len(shadings) < exp["shadings_min"]:
        return f"interpret.shadings: expected at least {exp['shadings_min']} delivered, got {len(shadings)}"
    # A shading whose calculator function ran past its budget may be withheld from the device, or delivered flagged so
    # that the device knows its colours are unreliable; one delivered unflagged would pass wrong colours as right ones.
    if "shadings_flagged" in exp:
        for i, sh in enumerate(shadings):
            if bool(sh.get("function_limit_exceeded")) != exp["shadings_flagged"]:
                return f"interpret.shadings[{i}]: function_limit_exceeded expected {exp['shadings_flagged']}, got {sh.get('function_limit_exceeded')!r}"
    if exp.get("images_status_not") and any(i.get("status") == exp["images_status_not"] for i in act.get("images", [])):
        return f"interpret.images: an image over the bound was decoded: {act.get('images')}"
    if exp.get("images_status_not") and act.get("status") == "ok" and not act.get("images"):
        return "interpret.images: no image was reported"
    if "fill_colors" in exp:
        got = act.get("fill_colors")
        if not isinstance(got, list) or len(got) != len(exp["fill_colors"]):
            return f"interpret.fill_colors: expected {exp['fill_colors']}, got {got!r}"
        for i, (e, a) in enumerate(zip(exp["fill_colors"], got)):
            if not isinstance(a, list) or len(a) != len(e) or any(abs(x - y) > 1e-3 for x, y in zip(e, a)):
                return f"interpret.fill_colors[{i}]: expected {e}, got {a}"
    if "images" in exp:
        got = [(i.get("width"), i.get("height"), i.get("status")) for i in act.get("images", [])]
        want = [(i["width"], i["height"], i["status"]) for i in exp["images"]]
        if got != want:
            return f"interpret.images: expected {want}, got {got}"
    return None


def _partial(want: dict, objs) -> str | None:
    """An object the standard defines no reading for: only what the damage cannot reach is judged. `dict` names the keys
    that must keep their value (the other keys are free to be dropped or to hold whatever the library made of the damaged
    token), `string_keys` the keys that, when present, must hold a string, and `array_tail` the last items of an array."""
    n = want["number"]
    found = [o for o in objs if o.get("number") == n] if isinstance(objs, list) else []
    if not found:
        return f"object {n}: missing"
    v = found[0]["value"]
    if "dict" in want:
        if not isinstance(v, dict) or "dict" not in v:
            return f"object {n}: expected a dictionary, got {canon.show(v)}"
        for k, e in want["dict"].items():
            if k not in v["dict"]:
                return f"object {n}/{k}: missing, expected {canon.show(e)} (the damage is in another entry)"
            d = canon.differ(e, v["dict"][k], f"object {n}/{k}")
            if d:
                return d
        for k in want.get("string_keys", []):
            if k in v["dict"] and not (isinstance(v["dict"][k], dict) and set(v["dict"][k]) == {"string"}):
                return f"object {n}/{k}: expected a string, got {canon.show(v['dict'][k])}"
    if "array_tail" in want:
        tail = want["array_tail"]
        if not isinstance(v, list) or len(v) < len(tail):
            return f"object {n}: expected an array ending in {tail}, got {canon.show(v)}"
        d = canon.differ(tail, v[len(v) - len(tail):], f"object {n} tail")
        if d:
            return d
    return None


def judge(case, resp) -> str | None:
    exp = case.expect
    if exp["status"] == "any":
        # The standard fixes no answer; the library must open or refuse cleanly (a crash or a hang fails the run).
        return None
    if exp["status"] == "error":
        if resp["status"] != "error":
            return f"expected error {exp['category']!r}, the library opened the file"
        cat = resp["error"]["category"]
        want = exp["category"] if isinstance(exp["category"], list) else [exp["category"]]
        return None if cat in want else f"expected error category {' or '.join(want)!r}, got {cat!r}: {resp['error'].get('message', '')[:200]}"
    if resp["status"] == "error":
        return f"the library refused the file ({resp['error']['category']}): {resp['error'].get('message', '')[:300]}"
    if resp["status"] != "ok":
        return f"unexpected status {resp['status']!r}"
    if "version" in exp and exp["version"] != resp.get("version"):
        return f"version: expected {exp['version']!r}, got {resp.get('version')!r}"
    if "encrypted" in exp and exp["encrypted"] != resp.get("encrypted"):
        return f"encrypted: expected {exp['encrypted']}, got {resp.get('encrypted')}"
    if "trailer" in exp:
        d = dump._trailer(exp["trailer"], resp.get("trailer"), "trailer")
        if d:
            return d
    if "objects" in exp:
        e_objs, a_objs = exp["objects"], resp.get("objects")
        if exp.get("lenient_length") and isinstance(a_objs, list):
            # A deliberately wrong /Length is repaired in the data, not necessarily in the dictionary: compare without it.
            e_objs, a_objs = _without_length(e_objs, exp["lenient_length"]), _without_length(a_objs, exp["lenient_length"])
        if exp.get("partial") and isinstance(a_objs, list):
            for want in exp["partial"]:
                d = _partial(want, a_objs)
                if d:
                    return d
            gone = {w["number"] for w in exp["partial"]}
            a_objs = [o for o in a_objs if o.get("number") not in gone]
        d = dump._objects(e_objs, a_objs, "objects")
        if d:
            return d
    if "catalog" in exp:
        d = dump._trailer(exp["catalog"], resp.get("catalog"), "catalog")
        if d:
            return d
    d = _pages(exp, resp)
    if d:
        return d
    if "resolved" in exp:
        got = resp.get("resolved")
        if not isinstance(got, list) or len(got) != len(exp["resolved"]):
            return f"resolved: expected {len(exp['resolved'])} answers, got {got!r}"
        for i, (e, a) in enumerate(zip(exp["resolved"], got)):
            d = canon.differ(e["value"], a.get("value"), f"resolved[{i}] (object {e['object']} /{e['key']})")
            if d:
                return d
    for k in ("access", "permissions"):
        if k in exp:
            d = _flat({k: exp[k]}, resp, "$")
            if d:
                return d
    if "encryption" in exp:
        d = _flat(exp["encryption"], resp.get("encryption"), "encryption")
        if d:
            return d
    if "limits" in exp:
        d = _flat(exp["limits"], resp.get("limits"), "limits")
        if d:
            return d
    if "metadata" in exp:
        d = _flat(exp["metadata"], resp.get("metadata"), "metadata")
        if d:
            return d
    if "interpret" in exp:
        d = _interpret(exp["interpret"], resp.get("interpret"))
        if d:
            return d
    if exp.get("interpret", {}).get("diagnostic_if_ok") and resp.get("interpret", {}).get("status") == "ok":
        if not any(x["severity"] in ("warning", "error") for x in resp.get("diagnostics", [])):
            return "interpret: the page was cut short but no warning or error diagnostic says so"
    if "diagnostics" in exp:
        d = _diagnostics(exp["diagnostics"], resp.get("diagnostics"))
        if d:
            return d
    return None
