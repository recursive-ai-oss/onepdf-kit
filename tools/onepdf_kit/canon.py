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
    if isinstance(exp, dict) and set(exp) == {"any_of"}:
        # The standard allows several readings (a key given twice): any listed value passes.
        if any(differ(alt, act, path) is None for alt in exp["any_of"]):
            return None
        return f"{path}: expected one of {show(exp['any_of'])}, got {show(act)}"
    if not isinstance(exp, dict) or not isinstance(act, dict):
        return f"{path}: expected {show(exp)}, got {show(act)}"
    if len(exp) == 1:
        kind = next(iter(exp))
        if kind == "any_of":
            # The standard allows several readings (a key given twice): any listed value passes.
            if any(differ(alt, act, path) is None for alt in exp["any_of"]):
                return None
            return f"{path}: expected one of {show(exp['any_of'])}, got {show(act)}"
        if kind == "dict_subset":
            # Only the listed keys are judged: the rest of the dictionary is a repair detail.
            if not (isinstance(act, dict) and set(act) == {"dict"}):
                return f"{path}: expected a dictionary, got {show(act)}"
            for k, v in exp["dict_subset"].items():
                if k not in act["dict"]:
                    return f"{path}/{k}: missing, expected {show(v)}"
                d = differ(v, act["dict"][k], f"{path}/{k}")
                if d:
                    return d
            return None
        if kind == "real":
            if set(act) != {"real"} or not isinstance(act["real"], (int, float)) or isinstance(act["real"], bool):
                return f"{path}: expected {show(exp)}, got {show(act)}"
            return None if reals_equal(float(exp["real"]), float(act["real"])) else f"{path}: expected {show(exp)}, got {show(act)}"
        if kind == "string_text":
            # A string compared by its text-string reading (7.9.2.2), for bytes qpdf shows only as text.
            if not (isinstance(act, dict) and set(act) == {"string"}):
                return f"{path}: expected text {show(exp)}, got {show(act)}"
            t = text_decode(bytes.fromhex(act["string"]))
            return None if t == exp["string_text"] else f"{path}: expected text {show(exp)}, got {show(t)}"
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
    ad = act.get("dict")
    if "Length" not in exp["dict"] and isinstance(ad, dict):
        # qpdf's JSON leaves /Length out of a stream dictionary; a case recorded from it does not judge /Length
        # (the stored byte count is judged by `raw`).
        ad = {k: v for k, v in ad.items() if k != "Length"}
    d = differ_map(exp["dict"], ad, path + "/dict")
    if d:
        return d
    if "decoded_prefix" in exp:
        # Only the first bytes are judged (after damage the standard does not say what follows); the adapter sends the
        # decoded bytes when the case lists the object in `data_for`.
        e, a = exp["decoded_prefix"], (act.get("decoded") or {})
        if "error" in a:
            return f"{path}/decoded: the library gave an error ({a['error']}), expected the first {e['length']} bytes"
        if "data" not in a:
            return f"{path}/decoded: the adapter sent no data for the prefix check"
        got = base64.b64decode(a["data"])
        if len(got) < e["length"] or sha256(got[:e["length"]]) != e["sha256"]:
            return f"{path}/decoded: the first {e['length']} bytes differ (got {len(got)} bytes)"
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


# -- text strings (ISO 32000-2 7.9.2.2, Annex D.2) -----------------------------------------------------------
_PDFDOC_80 = "\u2022\u2020\u2021\u2026\u2014\u2013\u0192\u2044\u2039\u203a\u2212\u2030\u201e\u201c\u201d\u2018\u2019\u201a\u2122\ufb01\ufb02\u0141\u0152\u0160\u0178\u017d\u0131\u0142\u0153\u0161\u017e"
_PDFDOC_18 = "\u02d8\u02c7\u02c6\u02d9\u02dd\u02db\u02da\u02dc"


def text_decode(raw: bytes) -> str | None:
    """A text string as text: UTF-16BE or UTF-16LE with a byte-order mark (language escapes removed), UTF-8 with a
    byte-order mark, otherwise PDFDocEncoding. None when a byte has no meaning in PDFDocEncoding or the data is
    not valid in its encoding."""
    import re
    try:
        if raw[:2] in (b"\xfe\xff", b"\xff\xfe"):
            t = raw[2:].decode("utf-16-be" if raw[:2] == b"\xfe\xff" else "utf-16-le")
            return re.sub("\x1b[^\x1b]*\x1b", "", t)
        if raw[:3] == b"\xef\xbb\xbf":
            return raw[3:].decode("utf-8")
    except UnicodeDecodeError:
        return None
    out = []
    for b in raw:
        if 0x18 <= b <= 0x1F:
            out.append(_PDFDOC_18[b - 0x18])
        elif 0x80 <= b <= 0x9E:
            out.append(_PDFDOC_80[b - 0x80])
        elif b == 0xA0:
            out.append("\u20ac")
        elif b in (0x7F, 0x9F, 0xAD) or b < 0x18 and b not in (9, 10, 13):
            return None
        else:
            out.append(chr(b))
    return "".join(out)
