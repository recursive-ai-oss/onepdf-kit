"""The independent witness: qpdf (and, for CCITT, a pdfium render) read the same bytes and must agree with the
generator's truth before a case is accepted. qpdf is run as a black box: `--json=2` for the objects and
`--json-stream-data=inline` with `--decode-level` none and all for stored and decoded stream bytes."""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from onepdf_kit.canon import name_text, sha256  # noqa: E402

KIT = Path(__file__).resolve().parents[2]


def cache() -> Path:
    return Path(os.environ.get("KIT_CACHE") or KIT / "out" / "cache")


def qpdf_path() -> str:
    return str(cache() / "tools" / "qpdf" / "qpdf")


PDFDOC_HIGH = {0x80: "\u2022", 0x81: "\u2020", 0x82: "\u2021", 0x83: "\u2026", 0x84: "\u2014", 0x85: "\u2013",
               0x86: "\u0192", 0x87: "\u2044", 0x88: "\u2039", 0x89: "\u203a", 0x8A: "\u2212", 0x8B: "\u2030",
               0x8C: "\u201e", 0x8D: "\u201c", 0x8E: "\u201d", 0x8F: "\u2018", 0x90: "\u2019", 0x91: "\u201a",
               0x92: "\u2122", 0x93: "\ufb01", 0x94: "\ufb02", 0x95: "\u0141", 0x96: "\u0152", 0x97: "\u0160",
               0x98: "\u0178", 0x99: "\u017d", 0x9A: "\u0131", 0x9B: "\u0142", 0x9C: "\u0153", 0x9D: "\u0161",
               0x9E: "\u017e", 0xA0: "\u20ac"}


def text_of(raw: bytes) -> str | None:
    """A PDF text string (ISO 32000-2 7.9.2.2) as text, or None when some byte has no meaning in it."""
    if raw[:2] == b"\xfe\xff":
        return raw[2:].decode("utf-16-be", "replace")
    if raw[:2] == b"\xff\xfe":
        return raw[2:].decode("utf-16-le", "replace")
    if raw[:3] == b"\xef\xbb\xbf":
        return raw[3:].decode("utf-8", "replace")
    out = []
    for b in raw:
        if b in PDFDOC_HIGH:
            out.append(PDFDOC_HIGH[b])
        elif 0x18 <= b <= 0x1F:
            out.append("\u02d8\u02c7\u02c6\u02d9\u02dd\u02db\u02da\u02dc"[b - 0x18])
        elif b in (0x7F, 0x9F, 0xAD):
            return None
        else:
            out.append(chr(b))
    return "".join(out)


def run_qpdf(pdf: bytes, level: str, password: str | None = None) -> dict:
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        p = Path(t) / "in.pdf"
        p.write_bytes(pdf)
        cmd = [qpdf_path(), "--json=2", "--json-key=qpdf", "--json-stream-data=inline", f"--decode-level={level}", "--warning-exit-0"]
        if password is not None:
            cmd.append(f"--password={password}")
        r = subprocess.run(cmd + [str(p)], capture_output=True)
        if r.returncode not in (0, 3):
            raise RuntimeError(f"qpdf failed ({r.returncode}): {r.stderr.decode('utf-8', 'replace')[:300]}")
        # qpdf writes a real as it was read (`+123.6`, `.5`, `-.5`), which is not JSON.
        text = re.sub(rb'(?m)^(\s*"value": |\s+)([+-]?)(\.\d)', lambda m: m.group(1) + (b"-" if m.group(2) == b"-" else b"") + b"0" + m.group(3), r.stdout)
        text = re.sub(rb'(?m)^(\s*"value": |\s+)\+(?=\d)', rb"\1", text)
        text = re.sub(rb'(?m)^(\s*"value": |\s+)(-?)0+(?=\d)', rb"\1\2", text)
        try:
            return json.loads(text)
        except ValueError as e:
            raise RuntimeError(f"qpdf output is not JSON: {e}") from None


def parse_name(s: str) -> bytes:
    return re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes([int(m.group(1), 16)]), s.encode("utf-8"))


def to_canon(v):
    """A qpdf JSON value as a canonical value; text strings stay as {"string_text": ...} (qpdf shows them decoded)."""
    if v is None or isinstance(v, bool) or isinstance(v, int):
        return v
    if isinstance(v, float):
        return {"real": v}
    if isinstance(v, list):
        return [to_canon(x) for x in v]
    if isinstance(v, dict):
        if "stream" in v:
            raise ValueError("stream inside a value")
        return {"dict": {name_text(parse_name(k[1:])): to_canon(x) for k, x in v.items() if x is not None}}
    if isinstance(v, str):
        m = re.fullmatch(r"(\d+) (\d+) R", v)
        if m:
            return {"ref": [int(m.group(1)), int(m.group(2))]}
        if v.startswith("/"):
            return {"name": name_text(parse_name(v[1:]))}
        if v.startswith("b:"):
            return {"string": v[2:].lower()}
        if v.startswith("u:"):
            return {"string_text": v[2:]}
    raise ValueError(f"unknown qpdf value {v!r}")


def objects_of(pdf: bytes, password: str | None = None) -> dict:
    """number -> {"generation", "value"} for every object qpdf reports, streams with raw and decoded digests."""
    raw = run_qpdf(pdf, "none", password)["qpdf"]
    dec = run_qpdf(pdf, "all", password)["qpdf"]
    out = {}
    for key, ent in raw[1].items():
        m = re.fullmatch(r"obj:(\d+) (\d+) R", key)
        if not m:
            continue
        num, gen = int(m.group(1)), int(m.group(2))
        if "value" in ent:
            val = to_canon(ent["value"])
            if val is None:
                continue
        else:
            st = ent["stream"]
            d = to_canon(st["dict"])["dict"]
            rawb = base64.b64decode(st["data"])
            dst = dec[1][key]["stream"]
            decb = base64.b64decode(dst["data"])
            # With decoding on, qpdf drops /Filter and /DecodeParms from the dictionary when it decoded everything; the
            # stored dictionary comes from the first run, the decoded bytes from the second.
            val = {"stream": {"dict": d, "raw": {"length": len(rawb), "sha256": sha256(rawb)},
                              "decoded": {"length": len(decb), "sha256": sha256(decb)},
                              "decoded_dict": to_canon(dst["dict"])["dict"]}}
        out[num] = {"generation": gen, "value": val}
    return out


def loose_equal(exp, act) -> bool:
    """Equality for a witness comparison: numbers by value (qpdf does not keep the int/real spelling), strings by
    their text when qpdf shows text, and a stream dictionary without /Length (qpdf rewrites it)."""
    if isinstance(exp, bool) or isinstance(act, bool):
        return exp is act
    if isinstance(exp, dict) and "real" in exp and len(exp) == 1:
        e = exp["real"]
        return (isinstance(act, int) and not isinstance(act, bool) and act == e) or \
            (isinstance(act, dict) and set(act) == {"real"} and abs(act["real"] - e) <= 1e-9 * max(1, abs(e)))
    if isinstance(exp, int) and isinstance(act, dict) and set(act) == {"real"}:
        return act["real"] == exp
    if isinstance(exp, dict) and set(exp) == {"string"} and isinstance(act, dict) and set(act) == {"string_text"}:
        t = text_of(bytes.fromhex(exp["string"]))
        return t == act["string_text"]
    if isinstance(exp, dict) and isinstance(act, dict):
        if set(exp) == {"dict"} and set(act) == {"dict"}:
            return exp["dict"].keys() == act["dict"].keys() and all(loose_equal(exp["dict"][k], act["dict"][k]) for k in exp["dict"])
        return exp.keys() == act.keys() and all(loose_equal(exp[k], act[k]) for k in exp)
    if isinstance(exp, list) and isinstance(act, list):
        return len(exp) == len(act) and all(loose_equal(a, b) for a, b in zip(exp, act))
    return exp == act


def strip_dangling(v, present: set):  # present: {(number, generation)}
    """qpdf shows a dictionary entry that points at a missing object as absent and an array item as null (ISO 32000-2
    7.3.10: such a reference reads as the null object)."""
    if isinstance(v, list):
        return [None if (isinstance(x, dict) and set(x) == {"ref"} and tuple(x["ref"]) not in present) else strip_dangling(x, present) for x in v]
    if isinstance(v, dict):
        if set(v) == {"dict"}:
            return {"dict": {k: strip_dangling(x, present) for k, x in v["dict"].items()
                             if not (isinstance(x, dict) and set(x) == {"ref"} and tuple(x["ref"]) not in present)}}
        if set(v) == {"stream"}:
            s = dict(v["stream"])
            s["dict"] = strip_dangling({"dict": s["dict"]}, present)["dict"]
            return {"stream": s}
    return v


def check(pdf: bytes, truth_objects: list[dict], probe: tuple[int, int], password: str | None = None, skip=()) -> list[str]:
    """Differences between the generator's truth and qpdf's reading (empty when they agree)."""
    got = objects_of(pdf, password)
    problems = []
    want = {e["number"]: e for e in truth_objects}
    for n, e in want.items():
        g = got.get(n)
        if g is None:
            problems.append(f"object {n}: qpdf does not report it")
            continue
        if g["generation"] != e["generation"]:
            problems.append(f"object {n}: generation {g['generation']}, truth {e['generation']}")
        ev, gv = strip_dangling(e["value"], {(k, v["generation"]) for k, v in got.items()}), g["value"]
        if isinstance(ev, dict) and "stream" in ev:
            if "stream" not in gv:
                problems.append(f"object {n}: qpdf sees no stream")
                continue
            es, gs = ev["stream"], gv["stream"]
            ed = {k: v for k, v in es["dict"].items() if k != "Length"}
            gd = {k: v for k, v in gs["dict"].items() if k != "Length"}
            if not loose_equal({"dict": ed}, {"dict": gd}):
                problems.append(f"object {n}: stream dictionary {gd} vs truth {ed}")
            if es["raw"] != gs["raw"]:
                problems.append(f"object {n}: stored bytes {gs['raw']} vs truth {es['raw']}")
            if es.get("undecoded_filter"):
                continue  # qpdf stops at the image filter too, but names it differently
            if es["decoded"] != gs["decoded"]:
                problems.append(f"object {n}: decoded bytes {gs['decoded']} vs truth {es['decoded']}")
        elif not loose_equal(ev, gv):
            problems.append(f"object {n}: value {gv} vs truth {ev}")
    for n, g in got.items():
        if n not in want and n not in skip and probe[0] <= n <= probe[1]:
            v = g["value"]
            if isinstance(v, dict) and "stream" in v and v["stream"]["dict"].get("Type") == {"name": "XRef"}:
                continue
            problems.append(f"object {n}: qpdf reports an object the truth does not have: {str(v)[:100]}")
    return problems


def encryption_of(pdf: bytes, password: str | None) -> dict:
    """What `qpdf --show-encryption` says: revision, permissions value and the methods, as a dictionary of text."""
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        p = Path(t) / "in.pdf"
        p.write_bytes(pdf)
        cmd = [qpdf_path(), "--show-encryption", "--warning-exit-0"] + ([f"--password={password}"] if password is not None else []) + [str(p)]
        r = subprocess.run(cmd, capture_output=True)
    if r.returncode not in (0, 3):
        raise RuntimeError(f"qpdf --show-encryption failed ({r.returncode}): {r.stderr.decode('utf-8', 'replace')[:200]}")
    out = {}
    for line in r.stdout.decode("utf-8", "replace").splitlines():
        if " = " in line:
            k, v = line.split(" = ", 1)
            out[k.strip()] = v.strip()
        elif ": " in line:
            k, v = line.split(": ", 1)
            out[k.strip()] = v.strip()
    return out


# qpdf names the permissions by what they allow; Table 22 bits 3, 4, 5, 6, 9, 10, 11 and 12.
QPDF_PERMISSIONS = {"print low resolution": 4, "modify other": 8, "extract for any purpose": 16, "modify annotations": 32,
                    "modify forms": 256, "extract for accessibility": 512, "modify document assembly": 1024, "print high resolution": 2048}


def check_encryption(pdf: bytes, password: str | None, revision: int, p: int) -> list[str]:
    info = encryption_of(pdf, password)
    problems = []
    if info.get("R") != str(revision):
        problems.append(f"qpdf reads revision {info.get('R')}, truth {revision}")
    if info.get("P") != str(p):
        problems.append(f"qpdf reads P {info.get('P')}, truth {p}")
    for name, bit in QPDF_PERMISSIONS.items():
        want = "allowed" if p & bit else "not allowed"
        if info.get(name) != want:
            problems.append(f"qpdf says '{name}': {info.get(name)!r}, truth {want!r}")
    return problems
