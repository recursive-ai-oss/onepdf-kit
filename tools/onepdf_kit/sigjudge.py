"""Shared pieces of the signature operations (docs/suite-sign.md): the named PKI files a request carries, partial
comparison of a report against an expectation, and witnesses that read a signed file without the library under test."""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path

from .cases import ROOT, b64

PKI = ROOT / "suites" / "sign" / "pki"


def attach_pki(args, payload: dict) -> None:
    """Every string in `args` that names a file of the test PKI (`rsa` -> rsa.pem, rsa.p12) travels as an input."""
    found: set[str] = set()

    def walk(v):
        if isinstance(v, str):
            found.add(v)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)

    walk(args)
    if "tsa" in repr(args):
        found.update(("tsa", "inter", "root"))
    inputs = payload.setdefault("inputs", {})
    for name in sorted(found):
        for ext in ("pem", "p12"):
            p = PKI / f"{name}.{ext}"
            if re.fullmatch(r"[a-z0-9-]+", name) and p.is_file():
                inputs[f"{name}.{ext}"] = b64(p.read_bytes())


def subset(exp, act, path: str = "") -> str | None:
    """None when every key the expectation states holds in the answer (lists compare element by element)."""
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            return f"{path}: expected an object, got {act!r}"[:300]
        for k, v in exp.items():
            if k.endswith("_contains") or k.endswith("_contain"):
                base = k[: k.rindex("_contain")]
                text = " ".join(act.get(base) or []) if isinstance(act.get(base), list) else str(act.get(base))
                for needle in v:
                    if needle.lower() not in text.lower():
                        return f"{path}/{base}: {needle!r} not in {text[:200]!r}"
                continue
            if k == "changes_are":
                got = sorted((c["category"], c["allowed"]) for c in act.get("changes", []))
                want = sorted((c[0], c[1]) for c in v)
                if got != want:
                    return f"{path}/changes: {got}, expected {want}"
                continue
            if k == "disallowed_any":
                got = any(not c["allowed"] for c in act.get("changes", []))
                if got != v:
                    return f"{path}/changes: disallowed change present={got}, expected {v}: {act.get('changes')}"[:400]
                continue
            if k == "categories_include":
                got = {c["category"] for c in act.get("changes", [])}
                if not set(v) <= got:
                    return f"{path}/changes: categories {sorted(got)}, expected to include {v}"
                continue
            if k == "no_changes":
                if v and act.get("changes"):
                    return f"{path}/changes: {act['changes']}"[:300]
                continue
            if k not in act:
                return f"{path}/{k}: missing in the answer"
            why = subset(v, act[k], f"{path}/{k}")
            if why:
                return why
        return None
    if isinstance(exp, list):
        if not isinstance(act, list) or len(exp) != len(act):
            return f"{path}: expected {len(exp)} items, got {act!r}"[:300]
        for i, (a, b) in enumerate(zip(exp, act)):
            why = subset(a, b, f"{path}[{i}]")
            if why:
                return why
        return None
    if isinstance(exp, str) and exp.startswith("!"):
        return None if act != exp[1:] else f"{path}: is {act!r}, expected anything else"
    return None if exp == act else f"{path}: {act!r}, expected {exp!r}"


def byte_ranges(pdf: bytes) -> list[tuple[int, int, int, int]]:
    out = []
    for m in re.finditer(rb"/ByteRange\s*\[\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*\]", pdf):
        out.append(tuple(int(x) for x in m.groups()))
    return out


def contents_of(pdf: bytes, rng) -> bytes | None:
    a, b, c, d = rng
    gap = pdf[a + b:c]
    if gap[:1] != b"<" or gap[-1:] != b">":
        return None
    try:
        return bytes.fromhex(gap[1:-1].decode("ascii"))
    except ValueError:
        return None


def openssl(args: list[str], data: dict[str, bytes] | None = None) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        for k, v in (data or {}).items():
            (Path(t) / k).write_bytes(v)
        return subprocess.run(["openssl", *args], capture_output=True, cwd=t)


def cms_verifies(pdf: bytes, rng, cafile: str | None = None) -> bool:
    """`openssl cms -verify` over the covered bytes of one signature (signature and digest; trust only with `cafile`)."""
    a, b, c, d = rng
    der = contents_of(pdf, rng)
    if der is None or a != 0 or c + d > len(pdf):
        return False
    args = ["cms", "-verify", "-binary", "-inform", "DER", "-in", "s.der", "-content", "c.bin", "-out", os.devnull]
    args += ["-noverify"] if cafile is None else ["-CAfile", cafile]
    return openssl(args, {"s.der": der, "c.bin": pdf[a:a + b] + pdf[c:c + d]}).returncode == 0


def cms_text(der: bytes) -> str:
    """`openssl cms -cmsout -print`: the structure of a CMS as text (algorithms, attributes, certificates)."""
    r = openssl(["cms", "-cmsout", "-print", "-inform", "DER", "-in", "s.der"], {"s.der": der})
    return r.stdout.decode("utf-8", "replace")


# -- a small DER reader: enough to take a CMS apart without trusting the library under test -------------------------

def der_read(buf: bytes, off: int = 0):
    """(tag, content start, content end) of the element at `off`."""
    tag, first = buf[off], buf[off + 1]
    if first < 0x80:
        return tag, off + 2, off + 2 + first
    k = first & 0x7F
    n = int.from_bytes(buf[off + 2:off + 2 + k], "big")
    return tag, off + 2 + k, off + 2 + k + n


def der_children(buf: bytes, start: int, end: int):
    out, p = [], start
    while p < end:
        tag, cs, ce = der_read(buf, p)
        out.append((tag, p, cs, ce))
        p = ce
    return out


def trim_der(contents: bytes) -> bytes:
    """The DER value at the start of /Contents without the zero padding that follows it."""
    _, _, end = der_read(contents, 0)
    return contents[:end]


def signer_info(cms: bytes):
    """The children of the first SignerInfo: [(tag, start, content start, end)]."""
    _, cs, ce = der_read(cms, 0)
    a0 = der_children(cms, cs, ce)[1]
    _, sds, sde = der_read(cms, a0[2])
    si_set = der_children(cms, sds, sde)[-1]
    si = der_children(cms, si_set[2], si_set[3])[0]
    return der_children(cms, si[2], si[3])


def signed_attrs_der(cms: bytes) -> bytes | None:
    """The signed attributes as they are signed: re-tagged from [0] to SET (RFC 5652 5.4)."""
    for tag, start, cs, ce in signer_info(cms):
        if tag == 0xA0:
            return b"\x31" + cms[start + 1:ce]
    return None


def signature_value(cms: bytes) -> bytes:
    kids = [k for k in signer_info(cms) if k[0] == 0x04]
    t, _, cs, ce = kids[-1]
    return cms[cs:ce]


def unsigned_attr_values(cms: bytes, oid_der: bytes) -> list[bytes]:
    out = []
    for tag, start, cs, ce in signer_info(cms):
        if tag == 0xA1:
            for _, astart, acs, ace in der_children(cms, cs, ce):
                kids = der_children(cms, acs, ace)
                if cms[kids[0][1]:kids[0][3]] == oid_der:
                    for _, vs, vcs, vce in der_children(cms, kids[1][2], kids[1][3]):
                        out.append(cms[vs:vce])
    return out


def signed_attr_values(cms: bytes, oid_der: bytes) -> list[bytes]:
    """The contents of the values of one signed attribute of the first SignerInfo."""
    out = []
    for tag, start, cs, ce in signer_info(cms):
        if tag == 0xA0:
            for _, astart, acs, ace in der_children(cms, cs, ce):
                kids = der_children(cms, acs, ace)
                if cms[kids[0][1]:kids[0][3]] == oid_der:
                    for _, vs, vcs, vce in der_children(cms, kids[1][2], kids[1][3]):
                        out.append(cms[vcs:vce])
    return out


OID_MESSAGE_DIGEST = bytes.fromhex("06092a864886f70d010904")


def cms_certs(der: bytes) -> list[str]:
    """The subjects of the certificates in a CMS, in order, by `openssl pkcs7 -print_certs`."""
    r = openssl(["pkcs7", "-inform", "DER", "-in", "s.der", "-print_certs"], {"s.der": der})
    return [ln[len("subject="):].split("CN=")[-1].strip() for ln in r.stdout.decode().splitlines() if ln.startswith("subject=")]
