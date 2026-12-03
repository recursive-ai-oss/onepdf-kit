"""The canonical object form (docs/canonical-json.md) and its comparison.

The same shapes are written by the generator (what a file contains, by construction), by the recorder that
reads a qpdf dump, and by every adapter (what a library reports), so one comparison judges all three.
"""

from __future__ import annotations

import base64
import hashlib

REAL_REL = 1e-9


def name_text(raw: bytes) -> str:
    """A name's canonical text: bytes outside 0x21-0x7E, delimiters and `#` as `#XX` (upper-case hex)."""
    out = []
    for b in raw:
        if b < 0x21 or b > 0x7E or chr(b) in "()<>[]{}/%#":
            out.append(f"#{b:02X}")
        else:
            out.append(chr(b))
    return "".join(out)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def reals_equal(a: float, b: float) -> bool:
    return a == b or abs(a - b) <= REAL_REL * max(1.0, abs(a), abs(b))


def differ(exp, act, path: str = "$") -> str | None:
    """The first difference between two canonical values, or None. Types are strict: 1 is not {"real": 1.0}."""
    if exp is None or isinstance(exp, bool) or isinstance(exp, int):
        if type(exp) is not type(act) or exp != act:
            return f"{path}: expected {show(exp)}, got {show(act)}"
        return None
    if isinstance(exp, list):
        if not isinstance(act, list):
            return f"{path}: expected an array, got {show(act)}"
        if len(exp) != len(act):
            return f"{path}: expected {len(exp)} items, got {len(act)}: {show(act)}"
        for i, (x, y) in enumerate(zip(exp, act)):
            d = differ(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if not isinstance(exp, dict) or not isinstance(act, dict):
        return f"{path}: expected {show(exp)}, got {show(act)}"
    if len(exp) == 1:
        kind = next(iter(exp))
        if kind == "real":
            if set(act) != {"real"} or not isinstance(act["real"], (int, float)) or isinstance(act["real"], bool):
                return f"{path}: expected {show(exp)}, got {show(act)}"
            return None if reals_equal(float(exp["real"]), float(act["real"])) else f"{path}: expected {show(exp)}, got {show(act)}"
        if kind in ("string", "name", "ref"):
            return None if exp == act else f"{path}: expected {show(exp)}, got {show(act)}"
        if kind == "dict":
            return differ_map(exp["dict"], act.get("dict") if set(act) == {"dict"} else None, path)
        if kind == "stream":
            return differ_stream(exp["stream"], act.get("stream") if set(act) == {"stream"} else None, path)
    return f"{path}: not a canonical value: {show(exp)}"


def differ_map(exp: dict, act, path: str) -> str | None:
    if not isinstance(act, dict):
        return f"{path}: expected a dictionary, got {show(act)}"
    for k in sorted(set(exp) | set(act)):
        if k not in act:
            return f"{path}/{k}: missing, expected {show(exp[k])}"
        if k not in exp:
            return f"{path}/{k}: unexpected {show(act[k])}"
        d = differ(exp[k], act[k], f"{path}/{k}")
        if d:
            return d
    return None


def differ_stream(exp: dict, act, path: str) -> str | None:
    if not isinstance(act, dict):
        return f"{path}: expected a stream, got {show(act)}"
    d = differ_map(exp["dict"], act.get("dict"), path + "/dict")
    if d:
        return d
    for part in ("raw", "decoded"):
        if part not in exp:
            continue
        e, a = exp[part], act.get(part)
        if not isinstance(a, dict):
            return f"{path}/{part}: expected {show(e)}, got {show(a)}"
        if "error" in e or "error" in a:
            if e.get("error") != a.get("error"):
                return f"{path}/{part}: expected {show(e)}, got {show(_strip(a))}"
            continue
        if e["length"] != a.get("length") or e["sha256"] != a.get("sha256"):
            return f"{path}/{part}: expected length {e['length']} sha256 {e['sha256'][:12]}, got length {a.get('length')} sha256 {str(a.get('sha256'))[:12]}" + _data_hint(e, a)
    for key in ("filters", "undecoded_filter"):
        if key in exp and exp[key] != act.get(key):
            return f"{path}/{key}: expected {show(exp[key])}, got {show(act.get(key))}"
    return None


def _strip(a: dict) -> dict:
    return {k: v for k, v in a.items() if k != "data"}


def _data_hint(e: dict, a: dict) -> str:
    """When the adapter sent the decoded bytes and the case carries them, say where they first differ."""
    if "data" in a and "data" in e:
        x, y = base64.b64decode(e["data"]), base64.b64decode(a["data"])
        i = next((i for i in range(min(len(x), len(y))) if x[i] != y[i]), min(len(x), len(y)))
        return f" (first difference at byte {i}: expected {x[i:i+8].hex()}, got {y[i:i+8].hex()})"
    return ""


def show(v, limit: int = 240) -> str:
    import json
    s = json.dumps(v, ensure_ascii=False, sort_keys=True)
    return s if len(s) <= limit else s[:limit] + "..."
