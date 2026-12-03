"""`sig_read`: list, read the signed bytes of, or verify the signatures of a document (docs/suite-sign.md).

Request: `input` the document; `args.mode` is `list` or `verify`; `args.verify` holds the options (anchors, extra certificates,
time, revocation answers, ...), naming certificates of suites/sign/pki. The answer is a report in the canonical signature form;
the kit judges it against the expectation the case states, and against openssl where the case lists witnesses.
"""

from __future__ import annotations

import copy

from .. import sigjudge
from ..cases import b64, read_ref


def request(case):
    op = case.operation
    args = copy.deepcopy(op.get("args", {}))
    payload = {"input": b64(read_ref(case.base, op["input"]))}
    sigjudge.attach_pki(args, payload)
    return payload, args


def judge(case, resp):
    if resp.get("status") != "ok":
        return f"the library refused: {resp.get('category')}: {resp.get('message', '')[:200]}"
    exp = case.expect
    pdf = read_ref(case.base, case.operation["input"])
    why = sigjudge.subset({k: v for k, v in exp.items() if k not in ("witness", "signed_data", "open_read")},
                          resp, "")
    if why:
        return why
    ranges = sigjudge.byte_ranges(pdf)
    if case.operation.get("args", {}).get("mode") == "list" and len(ranges) == len(resp.get("signatures", [])):
        # /Contents is the raw string of the file: the DER and its zero padding (docs/suite-sign.md).
        import hashlib
        for sig, rng in zip(resp["signatures"], ranges):
            raw = sigjudge.contents_of(pdf, rng)
            got = sig.get("contents") or {}
            if raw is None:
                continue
            if got.get("length") != len(raw) or got.get("sha256") != hashlib.sha256(raw).hexdigest():
                return f"{sig['field_name']}: Contents is {got}, the file holds {None if raw is None else len(raw)} bytes"
    if "signed_data" in exp:
        # The signed bytes are the two ranges of ISO 32000-2 12.8.1 (or nothing when the range is unusable).
        import hashlib
        for sig, want in zip(resp["signatures"], exp["signed_data"]):
            if want is None:
                if sig.get("signed_data") is not None:
                    return f"{sig['field_name']}: signed data given for an unusable range"
                continue
            a, b, c, d = ranges[want]
            data = pdf[a:a + b] + pdf[c:c + d]
            got = sig.get("signed_data") or {}
            if got.get("length") != len(data) or got.get("sha256") != hashlib.sha256(data).hexdigest():
                return f"{sig['field_name']}: signed data is {got}, the ranges are {len(data)} bytes"
    if exp.get("open_read") == "input":
        import hashlib
        got = resp["open_read"]
        if got["length"] != len(pdf) or got["sha256"] != hashlib.sha256(pdf).hexdigest():
            return f"OpenRead is {got}, the input is {len(pdf)} bytes"
    w = exp.get("witness")
    if w:
        # The independent reading: openssl verifies signature and digest of each range, as the case says.
        want = w.get("openssl_cms")
        if want is not None:
            got = [sigjudge.cms_verifies(pdf, r) for r in ranges]
            if got != want:
                return f"openssl cms -verify gives {got}, the case states {want}"
        trust = w.get("openssl_trust")
        if trust is not None:
            ca = str(sigjudge.PKI / "root.pem")
            got = [sigjudge.cms_verifies(pdf, r, ca) for r in ranges]
            if got != trust:
                return f"openssl cms -verify -CAfile root gives {got}, the case states {trust}"
    return None
