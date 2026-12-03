"""Cases of the `sign` suite, reading side: listing, signed bytes and verification (docs/suite-sign.md).

The inputs are the stored fixtures of tools/gen/data/sign (signed by openssl, see sign_make.py) and files derived from them by
plain byte edits and unsigned incremental updates, so each case knows exactly what is in its input. Expectations are stated
from the clauses in `refs`; the kit checks the cryptography itself with `openssl cms -verify` as a witness.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import sign_fixtures as F
from . import sign_cases_write
from .casegen import Spec
from .common import tags

DATA = Path(__file__).resolve().parent / "data" / "sign"
PROV = {"generator": "tools/gen/sign_cases.py over the fixtures of tools/gen/data/sign (tools/gen/sign_make.py)",
        "witness": "openssl 3.6.2 (cms -verify, ts -verify): signatures made with the throwaway PKI in suites/sign/pki; qpdf 12.3.2 reads the files"}
R12 = "ISO 32000-2 12.8 (digital signatures)"
R121 = "ISO 32000-2 12.8.1 (byte range signatures)"
R122 = "ISO 32000-2 12.8.2.2 (DocMDP)"
RCMS = "RFC 5652 (CMS)"
RTS = "RFC 3161 (time-stamp protocol)"
VT = "2024-06-02T00:00:00Z"            # a moment after every fixture was signed and while the PKI is valid
SIGNED_AT = "2024-06-01T12:00:00Z"

_fx: dict[str, bytes] = {}


def fx(name: str) -> bytes:
    if name not in _fx:
        _fx[name] = (DATA / f"{name}.pdf").read_bytes()
    return _fx[name]


def mk(cid: str, rows, pdf: bytes | None, args: dict, expect: dict, refs, op="sig_read", extra: dict | None = None) -> Spec:
    rows = [rows] if isinstance(rows, str) else rows
    return Spec(id=f"own:sign/{cid}", suite="sign", refs=refs, expect=expect, args=args, op=op,
                files={"input.pdf": pdf} if pdf is not None else {}, tags=tags(*rows), requires=[op], provenance=dict(PROV),
                operation_extra=extra or {})


def V(**kw) -> dict:
    """Verification options: the test root as the only anchor and a validation time inside every fixture's validity."""
    o = {"anchors": ["root"], "validation_time": VT}
    o.update(kw)
    return {k: v for k, v in o.items() if v is not None}


def verify(cid, rows, pdf, sigs, refs, options=None, top=None, witness=None, via=None) -> Spec:
    opts = V() if options is None else options
    if via:
        opts = dict(opts, via=via)
    exp = {"has_signatures": True, "signatures": sigs}
    exp.update(top or {})
    if witness:
        exp["witness"] = witness
    return mk(cid, rows, pdf, {"mode": "verify", "verify": opts}, exp, refs)


GOOD = {"byte_range": "valid", "integrity": "valid", "signature_check": "valid", "chain": "trusted", "key_usage": "valid",
        "is_valid": True}


def ok(**kw) -> dict:
    return {**GOOD, **kw}


def cases() -> list[Spec]:
    out: list[Spec] = []
    A = out.append
    base = fx("rsa-sha256")
    # -- list --------------------------------------------------------------------------------------------------------
    for name, rows in (("rsa-sha256", "sign.list"),):
        pdf = fx(name)
        rng = re.search(rb"/ByteRange\[(\d+) +(\d+) +(\d+) +(\d+) *\]", pdf)
        br = [int(x) for x in rng.groups()]
        A(mk("list/approval", ["sign.list", "sign.signeddata"], pdf, {"mode": "list"},
             {"signatures": [{"field_name": "Signature1", "name": "Kit Signer", "sub_filter": "adbe.pkcs7.detached", "filter": "Adobe.PPKLite",
                              "kind": "signature", "byte_range": br, "certification_level": None, "field_lock": None,
                              "covered_revision": 1, "has_later_revisions": False, "signing_time": SIGNED_AT, "reason": None,
                              "location": None, "contact": None}],
              "field_signatures": [{"field": "Signature1", "signed": True, "signature_field_name": "Signature1"},],
              "signed_data": [0], "open_read": "input"},
             [R12, R121, "docs/signatures.md (listing)"]))
    meta = fx("metadata")
    A(mk("list/descriptive-entries", "sign.list", meta, {"mode": "list"},
         {"signatures": [{"reason": "Approved by the board", "location": "Paris", "contact": "sign@example.org", "name": "Kit Signer"}]},
         [R12, "ISO 32000-2 12.8.1 Table 255 (/Reason, /Location, /ContactInfo, /Name)"]))
    A(mk("list/certification-level", "sign.list", fx("certify-2"), {"mode": "list"},
         {"signatures": [{"certification_level": 2}]}, [R122]))
    A(mk("list/certification-level-1", "sign.list", fx("certify-1"), {"mode": "list"}, {"signatures": [{"certification_level": 1}]}, [R122]))
    A(mk("list/lock-include", "sign.list", fx("lock-include"), {"mode": "list"},
         {"signatures": [{"field_lock": {"action": "include", "fields": ["Name"]}}]}, ["ISO 32000-2 12.7.5.5 (signature field lock dictionary)"]))
    A(mk("list/lock-exclude", "sign.list", fx("lock-exclude"), {"mode": "list"},
         {"signatures": [{"field_lock": {"action": "exclude", "fields": ["Name"]}}]}, ["ISO 32000-2 12.7.5.5 (signature field lock dictionary)"]))
    A(mk("list/lock-all-with-permission", "sign.list", fx("lock-p1"), {"mode": "list"},
         {"signatures": [{"field_lock": {"action": "include", "fields": ["City"], "permission": 1}}]}, ["ISO 32000-2 12.7.5.5 (signature field lock dictionary, /P)"]))
    A(mk("list/lock-from-fieldmdp", "sign.list", fx("lock-fieldmdp"), {"mode": "list"},
         {"signatures": [{"field_lock": {"action": "include", "fields": ["Name"]}}]}, ["ISO 32000-2 12.8.2.4 (FieldMDP)"]))
    two = fx("two-signatures")
    A(mk("list/two-signatures-in-file-order", ["sign.list", "sign.signeddata"], two, {"mode": "list"},
         {"signatures": [{"field_name": "Signature1", "covered_revision": 1, "has_later_revisions": True},
                         {"field_name": "Signature2", "covered_revision": 2, "has_later_revisions": False}],
          "signed_data": [0, 1], "open_read": "input"}, [R12, R121]))
    A(mk("list/document-timestamp", ["sign.list", "sign.verify.subfilters"], fx("doc-timestamp"), {"mode": "list"},
         {"signatures": [{"kind": "signature"}, {"kind": "document_timestamp", "field_name": "Timestamp1", "sub_filter": "ETSI.RFC3161"}]},
         ["ISO 32000-2 12.8.5 (document time-stamp dictionaries)"]))
    A(mk("list/unsigned", "sign.list", _unsigned(), {"mode": "list"}, {"signatures": [], "field_signatures": []}, [R12]))
    empty = _with_empty_field()
    A(mk("list/empty-signature-field", "sign.list", empty, {"mode": "list"},
         {"signatures": [], "field_signatures": [{"field": "Approval", "signed": False, "signature_field_name": None}]},
         ["ISO 32000-2 12.7.5.5 (signature fields)"]))
    A(mk("list/signed-data-unusable-range", "sign.signeddata", _patch_range(base, lambda s, e, rest: f"[0 {s} {e + 50} {rest}]"),
         {"mode": "list"}, {"signatures": [{"signed_data": None}]}, [R121]))
    allc = out + _verify_cases() + _change_cases() + _attack_cases() + sign_cases_write.cases()
    valid_rows = {"integrity/content-changed", "integrity/signature-value-changed", "chain/untrusted-root", "chain/expired", "keyusage/key-encipherment-only",
                  "timestamp/authority-without-timestamping-purpose", "timestamp/untrusted-authority", "changes/approval/page-content",
                  "revocation/revoked", "alg/sha224-unsupported", "valid/weak-algorithm-is-a-warning", "valid/unchecked-revocation-is-a-warning",
                  "valid/everything-checked"}
    for sp in allc:
        if sp.id.split(":", 1)[1].split("/", 1)[1] in valid_rows and "feature:sign.verify.valid" not in sp.tags:
            sp.tags.append("feature:sign.verify.valid")
    return allc


# -- derived inputs -------------------------------------------------------------------------------------------------

def _unsigned() -> bytes:
    f = F.File()
    f.revision(F.base_objects())
    return bytes(f.buf)


def _with_empty_field() -> bytes:
    f = F.File(_unsigned())
    ann, fld, _ = F.lists_of(bytes(f.buf))
    f.revision({20: b"<</Type/Annot/Subtype/Widget/FT/Sig/T(Approval)/Rect[0 0 0 0]/F 132/P 3 0 R>>",
                3: F.page(ann + b" 20 0 R"), 6: F.acroform(fld + b" 20 0 R", 3)})
    return bytes(f.buf)


def _range(pdf: bytes, which: int = -1):
    ms = list(re.finditer(rb"/ByteRange\[(\d+) +(\d+) +(\d+) +(\d+) *\]", pdf))
    m = ms[which]
    return m, [int(x) for x in m.groups()]


def _patch_range(pdf: bytes, fn, which: int = -1) -> bytes:
    """Replace the numbers of a /ByteRange in place (same width), fn(start, end, rest) giving the new array text."""
    m, (_, s, e, rest) = _range(pdf, which)
    new = fn(s, e, rest).encode()
    width = m.end() - m.start() - len(b"/ByteRange")
    assert len(new) <= width, (new, width)
    return pdf[:m.start() + len(b"/ByteRange")] + new.ljust(width) + pdf[m.end():]


def _flip(pdf: bytes, pos: int) -> bytes:
    return pdf[:pos] + bytes([pdf[pos] ^ 0x01]) + pdf[pos + 1:]


def _sigvalue_pos(pdf: bytes, which: int = -1) -> int:
    """Offset in the file of a byte inside the signature value of the CMS (hex digit pair), for damaging it."""
    m, (_, s, e, _) = _range(pdf, which)
    der = bytes.fromhex(pdf[s + 1:e - 1].decode())
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from onepdf_kit import sigjudge
    d = sigjudge.trim_der(der)
    sv = sigjudge.signature_value(d)
    at = d.index(sv) + len(sv) // 2
    return s + 1 + 2 * at


# -- verification -----------------------------------------------------------------------------------------------------

def _verify_cases() -> list[Spec]:
    out: list[Spec] = []
    A = out.append
    CMS = {"openssl_cms": [True]}
    # report
    A(verify("report/all-valid", "sign.verify.report", fx("rsa-sha256"), [ok()], [R12, "docs/signatures.md (report)"],
             top={"all_valid": True, "summary_contains": ["1 valid"]}, witness={**CMS, "openssl_trust": [True]}))
    tam = _flip(fx("two-signatures"), _range(fx("two-signatures"), 1)[0].start() - 300)
    A(verify("report/one-of-two-invalid", "sign.verify.report", tam, [{"field_name": "Signature1"}, {"field_name": "Signature2"}], [R12],
             top={"all_valid": False}))
    A(verify("report/two-valid", "sign.verify.report", fx("two-signatures"),
             [ok(field_name="Signature1", has_later_revisions=True, coverage="earlier_revision_allowed_changes"),
              ok(field_name="Signature2", has_later_revisions=False, coverage="whole_document")], [R12],
             top={"all_valid": True}))
    A(verify("report/via-signature", "sign.verify.report", fx("rsa-sha256"), [ok(field_name="Signature1")], [R12], via="signature"))
    A(mk("report/none", "sign.verify.report", _unsigned(), {"mode": "verify", "verify": V()}, {"has_signatures": False, "signatures": []}, [R12]))
    # integrity
    base = fx("rsa-sha256")
    content_at = base.index(b"Signed document") + 2
    A(verify("integrity/valid", "sign.verify.integrity", base, [ok()], [R121, RCMS], witness={"openssl_cms": [True]}))
    A(verify("integrity/content-changed", "sign.verify.integrity", _flip(base, content_at),
             [{"integrity": "invalid", "signature_check": "valid", "is_valid": False, "byte_range": "valid"}], [R121, RCMS],
             witness={"openssl_cms": [False]}))
    A(verify("integrity/signature-value-changed", "sign.verify.integrity", _flip(base, _sigvalue_pos(base)),
             [{"integrity": "valid", "signature_check": "invalid", "is_valid": False}], [RCMS], witness={"openssl_cms": [False]}))
    A(verify("integrity/header-changed", "sign.verify.integrity", _flip(base, 7), [{"integrity": "invalid", "is_valid": False}], [R121],
             witness={"openssl_cms": [False]}))
    # algorithms
    algs = [("rsa-sha256", "256", "rsa", False, "alg/rsa-sha256"), ("rsa-sha384", "384", "rsa", False, "alg/rsa-sha384"),
            ("rsa-sha512", "512", "rsa", False, "alg/rsa-sha512"), ("pss-sha256", "256", "pss", False, "alg/pss-sha256"),
            ("pss-sha384", "384", "pss", False, "alg/pss-sha384"), ("pss-sha512", "512", "pss", False, "alg/pss-sha512"),
            ("ec256-sha256", "256", "ecdsa", False, "alg/ecdsa-p256-sha256"), ("ec384-sha384", "384", "ecdsa", False, "alg/ecdsa-p384-sha384"),
            ("ec521-sha512", "512", "ecdsa", False, "alg/ecdsa-p521-sha512")]
    for name, bits, kind, weak, cid in algs:
        sa = {"rsa": ["rsa"], "pss": ["pss"], "ecdsa": ["ec"]}[kind]
        A(verify(cid, "sign.verify.algorithms", fx(name), [ok(uses_weak_algorithm=False, digest_algorithm_contains=[bits],
                                                          signature_algorithm_contains=sa)],
                 [RCMS, "RFC 8017 (RSASSA-PKCS1-v1_5, RSASSA-PSS)", "FIPS 186-4 (ECDSA)"], witness={"openssl_cms": [True]}))
    A(verify("alg/rsa-sha1-weak", "sign.verify.algorithms", fx("rsa-sha1"),
             [{"integrity": "valid", "signature_check": "valid", "uses_weak_algorithm": True, "digest_algorithm_contains": ["1"]}], [RCMS],
             witness={"openssl_cms": [True]}))
    A(verify("alg/ecdsa-sha1-weak", "sign.verify.algorithms", fx("ec256-sha1"),
             [{"integrity": "valid", "signature_check": "valid", "uses_weak_algorithm": True}], [RCMS], witness={"openssl_cms": [True]}))
    A(verify("alg/rsa-1024-key-weak", "sign.verify.algorithms", fx("signer-rsa1024"), [{"uses_weak_algorithm": True, "signature_check": "valid"}],
             ["docs/signatures.md (RSA keys below 2048 bits are flagged weak)"], witness={"openssl_cms": [True]}))
    A(verify("alg/sha224-unsupported", "sign.verify.algorithms", fx("rsa-sha224"),
             [{"integrity": "not_checked", "is_valid": False, "warnings_contain": ["224"]}], ["docs/signatures.md (SHA-224 is reported unsupported)"],
             witness={"openssl_cms": [True]}))
    A(verify("valid/weak-algorithm-is-a-warning", "sign.verify.valid", fx("rsa-sha1"),
             [ok(uses_weak_algorithm=True, warnings_contain=["weak"])], ["docs/signatures.md (a weak algorithm is a warning, not a failure)"]))
    A(verify("valid/unchecked-revocation-is-a-warning", "sign.verify.valid", base, [ok(revocation="not_checked", warnings_contain=["revocation"])],
             ["docs/signatures.md (unchecked revocation is a warning)"]))
    A(verify("valid/everything-checked", "sign.verify.valid", fx("ts-cades"),
             [ok(revocation="good", timestamp={"is_valid": True}, coverage="whole_document", warnings=[])], ["docs/signatures.md (IsValid)"],
             options=V(revocation={"default": "good"})))
    # sub-filters
    A(verify("subfilter/cades", "sign.verify.subfilters", fx("cades"), [ok(claimed_signing_time=SIGNED_AT)], ["ETSI EN 319 142-1 6.3", RCMS],
             witness={"openssl_cms": [True]}))
    A(verify("subfilter/cades-ecdsa", "sign.verify.subfilters", fx("cades-ec"), [ok()], ["ETSI EN 319 142-1 6.3"], witness={"openssl_cms": [True]}))
    A(verify("subfilter/pkcs7-detached", "sign.verify.subfilters", fx("rsa-sha256"), [ok()], [R12]))
    A(verify("subfilter/pkcs7-sha1", "sign.verify.subfilters", fx("sha1-legacy"),
             [{"integrity": "valid", "uses_weak_algorithm": True, "signature_check": "valid", "byte_range": "valid"}],
             ["ISO 32000-1 12.8.3.2 (PKCS#1 and adbe.pkcs7.sha1: the digest of the byte range is the signed content)"]))
    A(verify("subfilter/x509-rsa-sha1", "sign.verify.subfilters", fx("x509-legacy"),
             [{"integrity": "not_checked", "is_valid": False, "uses_weak_algorithm": True}],
             ["docs/signatures.md (adbe.x509.rsa_sha1 is reported unsupported and weak)"]))
    # chain
    A(verify("chain/trusted", "sign.verify.chain", base, [ok(chain_elements=[{"subject": "Kit Signer rsa"}, {"subject": "Kit Test Intermediate"},
                                                                       {"subject": "Kit Test Root"}])],
             ["RFC 5280 6 (path validation)"], witness={"openssl_trust": [True]}))
    A(verify("chain/untrusted-root", "sign.verify.chain", fx("signer-rsa-r2"), [{"chain": "untrusted_root", "is_valid": False, "integrity": "valid",
                                                                                "signature_check": "valid"}], ["RFC 5280 6"],
             witness={"openssl_trust": [False]}))
    A(verify("chain/self-signed", "sign.verify.chain", fx("signer-self"), [{"chain": "untrusted_root", "is_valid": False}], ["RFC 5280 6"],
             options=V(validation_time="2024-06-02T00:00:00Z"), witness={"openssl_trust": [False]}))
    A(verify("chain/expired", "sign.verify.chain", fx("signer-expired"), [{"chain": "expired", "is_valid": False, "integrity": "valid"}],
             ["RFC 5280 4.1.2.5 (validity)"], options=V(validation_time="2024-06-02T00:00:00Z")))
    A(verify("chain/not-yet-valid", "sign.verify.chain", fx("signer-notyet"), [{"chain": "not_yet_valid", "is_valid": False}],
             ["RFC 5280 4.1.2.5 (validity)"], options=V(validation_time="2024-06-02T00:00:00Z")))
    A(verify("chain/incomplete", "sign.verify.chain", fx("leaf-only"), [{"chain": "incomplete", "is_valid": False, "integrity": "valid"}],
             ["RFC 5280 6 (the intermediate is not available)"]))
    A(verify("chain/revoked", "sign.verify.chain", fx("signer-revoked"), [{"chain": "revoked", "is_valid": False, "revocation": "revoked"}],
             ["RFC 5280 5 (CRL)", "RFC 6960 (OCSP)"], options=V(revocation={"default": "good", "revoked": ["revoked"]})))
    A(verify("chain/invalid-issuer-signature", "sign.verify.chain", fx("signer-rsa-badsig"), [{"chain": "invalid", "is_valid": False}],
             ["RFC 5280 6.1.3 (the signature of a certificate is verified)"]))
    A(verify("chain/signer-certificate", "sign.verify.chain", base, [{"signer": "Kit Signer rsa"}], ["docs/signatures.md (the signer certificate of the result)"]))
    A(verify("chain/elements-problems", "sign.verify.chain", fx("signer-expired"), [{"chain_elements": [{"subject": "Kit Signer expired", "problems": 1}, {"subject": "Kit Test Intermediate", "problems": 0},
                                                 {"subject": "Kit Test Root", "problems": 0}]}],
             ["RFC 5280 6"], options=V(validation_time=VT)))
    A(verify("extra-certificates/complete-the-chain", "sign.verify.extracerts", fx("leaf-only"), [ok()], ["RFC 5280 6"],
             options=V(extra=["inter"])))
    A(verify("extra-certificates/without-them-incomplete", "sign.verify.extracerts", fx("leaf-only"), [{"chain": "incomplete", "is_valid": False}],
             ["RFC 5280 6"], options=V(extra=[])))
    A(verify("system-store/off-by-default-no-anchors", "sign.verify.systemstore", base, [{"chain": "!trusted", "is_valid": False}],
             ["docs/signatures.md (without anchors and without the option no chain is trusted)"], options={"validation_time": VT}))
    A(verify("system-store/on-test-root-not-in-store", "sign.verify.systemstore", base, [{"chain": "!trusted", "is_valid": False}],
             ["docs/signatures.md (the system store only by explicit option)"], options={"validation_time": VT, "system_store": True}))
    A(verify("system-store/anchors-still-used-with-store", "sign.verify.systemstore", base, [ok()], ["docs/signatures.md"],
             options=V(system_store=True)))
    # time
    A(verify("time/explicit", "sign.verify.time", base, [ok(validation_time=VT, validation_time_source="explicit")], ["docs/signatures.md (time)"]))
    A(verify("time/claimed-signing-time", "sign.verify.time", base,
             [ok(validation_time=SIGNED_AT, validation_time_source="signing_time", claimed_signing_time=SIGNED_AT)], ["docs/signatures.md (time)"],
             options={"anchors": ["root"]}))
    A(verify("time/cades-claimed-from-m", "sign.verify.time", fx("cades"),
             [ok(validation_time=SIGNED_AT, validation_time_source="signing_time", claimed_signing_time=SIGNED_AT)], ["ETSI EN 319 142-1 6.3 (the time is /M)"],
             options={"anchors": ["root"]}))
    A(verify("time/timestamp-first", "sign.verify.time", fx("ts-cades"),
             [ok(validation_time=SIGNED_AT, validation_time_source="timestamp", timestamp={"is_valid": True, "time": SIGNED_AT})],
             [RTS, "docs/signatures.md (time)"], options={"anchors": ["root"]}))
    A(verify("time/timestamp-validates-expired-signer", "sign.verify.time", fx("ts-expired-signer"),
             [ok(validation_time="2019-06-01T12:00:00Z", validation_time_source="timestamp")], [RTS, "docs/signatures.md (time)"],
             options={"anchors": ["root"]}))
    A(verify("time/now-policy-ignores-timestamp", "sign.verify.time", fx("ts-expired-signer"),
             [{"chain": "expired", "validation_time_source": "now", "is_valid": False}], ["docs/signatures.md (TimePolicy.Now forces now)"],
             options={"anchors": ["root"], "time_policy": "now"}))
    A(verify("time/explicit-wins-over-timestamp", "sign.verify.time", fx("ts-expired-signer"),
             [{"chain": "expired", "validation_time_source": "explicit"}], ["docs/signatures.md (time)"], options=V()))
    A(verify("time/before-validity", "sign.verify.time", base, [{"chain": "not_yet_valid", "is_valid": False}], ["RFC 5280 4.1.2.5"],
             options=V(validation_time="2019-06-01T00:00:00Z")))
    # key usage
    for who, good, cid in (("ku-nonrep", True, "non-repudiation-only"), ("ku-none", True, "no-extension"), ("ku-keyenc", False, "key-encipherment-only"),
                           ("eku-tls", False, "eku-server-auth-only"), ("eku-codesign", False, "eku-code-signing-only"),
                           ("eku-any", True, "eku-any"), ("eku-adobe", True, "eku-adobe-pdf-signing"), ("eku-docsign", True, "eku-document-signing")):
        exp = ok() if good else {"key_usage": "invalid", "is_valid": False, "integrity": "valid", "signature_check": "valid"}
        A(verify(f"keyusage/{cid}", "sign.verify.keyusage", fx(f"signer-{who}"), [exp], ["RFC 5280 4.2.1.3, 4.2.1.12", "docs/signatures.md (RequireSigningKeyUsage)"]))
    A(verify("keyusage/not-required", "sign.verify.keyusage", fx("signer-ku-keyenc"), [{"key_usage": "invalid", "is_valid": True, "warnings_contain": ["usage"]}],
             ["docs/signatures.md (with it off the problem stays in KeyUsage and the warnings)"], options=V(require_key_usage=False)))
    A(verify("keyusage/eku-not-required", "sign.verify.keyusage", fx("signer-eku-tls"), [{"key_usage": "invalid", "is_valid": True}],
             ["docs/signatures.md"], options=V(require_key_usage=False)))
    # revocation
    A(verify("revocation/not-checked", "sign.verify.revocation", base, [ok(revocation="not_checked", warnings_contain=["revocation"])],
             ["docs/signatures.md (revocation only from a callback)"]))
    A(verify("revocation/good", "sign.verify.revocation", base, [ok(revocation="good")], ["RFC 6960 (OCSP good)"], options=V(revocation={"default": "good"})))
    A(verify("revocation/revoked", "sign.verify.revocation", fx("signer-revoked"), [{"revocation": "revoked", "is_valid": False}],
             ["RFC 5280 5.3.1 (CRL reason keyCompromise)", "RFC 6960 (OCSP revoked)"], options=V(revocation={"default": "good", "revoked": ["revoked"]})))
    A(verify("revocation/unknown", "sign.verify.revocation", base, [{"revocation": "unknown"}], ["RFC 6960 (OCSP unknown)"],
             options=V(revocation={"default": "unknown"})))
    A(verify("revocation/callback-says-good-for-unrevoked-leaf-only", "sign.verify.revocation", fx("signer-revoked"), [{"revocation": "good"}],
             ["docs/signatures.md (the callback decides; the library does not read CRLs)"], options=V(revocation={"default": "good"})))
    # timestamp
    A(verify("timestamp/valid", "sign.verify.timestamp", fx("ts-cades"),
             [ok(timestamp={"imprint": "valid", "signature": "valid", "chain": "trusted", "is_valid": True, "time": SIGNED_AT, "signer": "Kit Signer tsa"})],
             [RTS, "ETSI EN 319 122-1 (signature time-stamp attribute)"]))
    A(verify("timestamp/on-pkcs7-signature", "sign.verify.timestamp", fx("ts-pkcs7"), [ok(timestamp={"is_valid": True})], [RTS]))
    A(verify("timestamp/sha512-imprint", "sign.verify.timestamp", fx("ts-sha512"), [ok(timestamp={"imprint": "valid", "is_valid": True})], [RTS]))
    A(verify("timestamp/untrusted-authority", "sign.verify.timestamp", fx("ts-untrusted-tsa"),
             [{"chain": "trusted", "timestamp": {"imprint": "valid", "signature": "valid", "chain": "untrusted_root", "is_valid": False}, "is_valid": False}],
             [RTS, "RFC 5280 6", "docs/signatures.md (IsValid requires any time-stamp to be valid)"]))
    A(verify("timestamp/authority-without-timestamping-purpose", "sign.verify.timestamp", fx("ts-bad-purpose"),
             [{"timestamp": {"is_valid": False}, "is_valid": False}], ["RFC 3161 2.3 (the extended key usage must be id-kp-timeStamping)"]))
    A(verify("timestamp/absent", "sign.verify.timestamp", base, [ok(timestamp=None)], [RTS]))
    A(verify("timestamp/document-timestamp-valid", ["sign.verify.timestamp", "sign.verify.subfilters"], fx("doc-timestamp"),
             [ok(), {"kind": "document_timestamp", "byte_range": "valid", "integrity": "valid", "chain": "trusted", "is_valid": True}],
             ["ISO 32000-2 12.8.5", RTS]))
    A(verify("timestamp/document-timestamp-wrong-imprint", "sign.verify.timestamp", fx("doc-timestamp-wrong"),
             [{"is_valid": True}, {"kind": "document_timestamp", "integrity": "invalid", "is_valid": False}], ["ISO 32000-2 12.8.5", RTS]))
    return out


def _change_cases() -> list[Spec]:
    return []


def _attack_cases() -> list[Spec]:
    out = []
    base = fx("rsa-sha256")
    refs = [R121, "ISO 32000-2 12.8.1 (/ByteRange and /Contents are direct objects)", "docs/signatures.md (known attacks)"]
    rng = {
        "not-from-zero": (lambda s, e, r: f"[1 {s} {e} {r}]", "does_not_start_at_zero"),
        "negative": (lambda s, e, r: f"[0 -{s} {e} {r}]", "malformed"),
        "real-numbers": (lambda s, e, r: f"[0 {s}.5 {e} {r}]", "!valid"),
        "three-numbers": (lambda s, e, r: f"[0 {s} {e}]", "malformed"),
        "five-numbers": (lambda s, e, r: f"[0 {s} {e} {r} 0]", "malformed"),
        "six-numbers-two-gaps": (lambda s, e, r: f"[0 {s} {e} 10 {e + 10} {r - 10}]", "malformed"),
        "empty": (lambda s, e, r: "[]", "!valid"),
        "all-zero": (lambda s, e, r: "[0 0 0 0]", "!valid"),
        "null": (lambda s, e, r: "null", "!valid"),
        "name-instead-of-array": (lambda s, e, r: "/None", "!valid"),
        "second-range-overlaps-first": (lambda s, e, r: f"[0 {s} {s - 10} {r + 10 + (e - s)}]", "overlap_or_gap"),
        "gap-larger-than-contents": (lambda s, e, r: f"[0 {s} {e + 4} {r - 4}]", "!valid"),
        "gap-shifted": (lambda s, e, r: f"[0 {s + 2} {e + 2} {r - 2}]", "!valid"),
        "second-range-past-the-file": (lambda s, e, r: f"[0 {s} {e} {r + 100}]", "outside_file"),
        "second-range-short-of-the-end": (lambda s, e, r: f"[0 {s} {e} {r - 8}]", "!valid"),
        "first-range-short": (lambda s, e, r: f"[0 {s - 4} {e} {r}]", "!valid"),
    }
    for name, (fn, status) in rng.items():
        pdf = _patch_range(base, fn)
        out.append(verify(f"attack/byte-range/{name}", ["sign.verify.byterange", "sign.verify.attacks"], pdf,
                          [{"byte_range": status, "is_valid": False}], refs))
    miss = base.replace(b"/ByteRange[", b"/ByteRangX[", 1)
    out.append(verify("attack/byte-range/absent", ["sign.verify.byterange", "sign.verify.attacks"], miss,
                      [{"byte_range": "missing", "is_valid": False}], refs))
    # Indirect /ByteRange: correct values, but the specification requires a direct array.
    m, (_, s, e, r) = _range(base)
    # The leading space keeps the key name /ByteRange (ISO 32000-2 7.3.5: a name ends at a delimiter or white space).
    ind = _patch_range(base, lambda s_, e_, r_: " 99 0 R")
    ind = F.append_update(ind, {99: f"[0 {s} {e} {r}]".encode()})
    out.append(verify("attack/byte-range/indirect", ["sign.verify.byterange", "sign.verify.attacks"], ind,
                      [{"byte_range": "malformed", "is_valid": False}], refs))
    # An indirect /ByteRange whose object does not exist: still not a direct array, so malformed.
    gone = _patch_range(base, lambda s_, e_, r_: " 999 0 R")
    out.append(verify("attack/byte-range/indirect-missing-object", ["sign.verify.byterange", "sign.verify.attacks"], gone,
                      [{"byte_range": "malformed", "is_valid": False}], refs))
    # /Contents damaged.
    zero = base[:s + 1] + b"0" * (e - s - 2) + base[e - 1:]
    out.append(verify("attack/contents/all-zero", ["sign.verify.byterange", "sign.verify.attacks"], zero,
                      [{"is_valid": False, "signature_check": "!valid", "integrity": "!valid"}], refs))
    cut = base[:s + 1 + 40] + b"0" * (e - s - 2 - 40) + base[e - 1:]
    out.append(verify("attack/contents/truncated-cms", ["sign.verify.attacks"], cut, [{"is_valid": False, "signature_check": "!valid"}], refs))
    ci = base.replace(b"/Contents<", b"/Contents 98 0 R/Xcontent<", 1)
    out.append(verify("attack/contents/indirect-reference", ["sign.verify.byterange", "sign.verify.attacks"], ci,
                      [{"is_valid": False}], refs))
    wrongtype = base.replace(b"/Contents<", b"/Contents[<", 1)
    out.append(verify("attack/contents/not-a-string", ["sign.verify.byterange", "sign.verify.attacks"], wrongtype, [{"is_valid": False}], refs))
    # Incremental saving and the new-root attack.
    obj = b"5 0 obj\n<</Type/Font/Subtype/Type1/BaseFont/Courier>>\nendobj\n".replace(b"\\n", b"\n")
    out.append(verify("attack/incremental/objects-after-eof-without-table", ["sign.verify.attacks", "sign.verify.changes"], base + b"\n" + obj,
                      [{"is_valid": False, "disallowed_any": True}], refs, witness={"openssl_cms": [True]}))
    out.append(verify("attack/incremental/trailer-only-after-eof", "sign.verify.attacks", base + b"trailer\n<</Root 1 0 R>>\n",
                      [{"is_valid": False}], refs, witness={"openssl_cms": [True]}))
    upd = F.append_update(base, CHANGES["fill-field"][0](base))
    bad = upd[:upd.rindex(b"startxref")] + b"startxref\n999999\n%%EOF\n"
    out.append(verify("attack/incremental/update-with-bad-startxref", "sign.verify.attacks", bad, [{"is_valid": False}], refs,
                      witness={"openssl_cms": [True]}))
    cat2 = F.catalog(F.lists_of(base)[2])
    nr = F.append_update(base, {27: cat2})
    nr = nr[:nr.rindex(b"/Root 1 0 R")] + b"/Root 27 0 R" + nr[nr.rindex(b"/Root 1 0 R") + len(b"/Root 1 0 R"):]
    out.append(verify("attack/incremental/new-root-same-content", "sign.verify.attacks", nr, [{"is_valid": False, "disallowed_any": True}], refs,
                      witness={"openssl_cms": [True]}))
    nr2 = F.append_update(base, {28: b"<</Type/Catalog/Pages 2 0 R>>"})
    nr2 = nr2[:nr2.rindex(b"/Root 1 0 R")] + b"/Root 28 0 R" + nr2[nr2.rindex(b"/Root 1 0 R") + len(b"/Root 1 0 R"):]
    out.append(mk("attack/incremental/new-root-without-form", "sign.verify.attacks", nr2, {"mode": "verify", "verify": V()},
                  {"has_signatures": False, "all_valid": False, "signatures": []}, refs + ["docs/signatures.md (signatures are read from the newest catalog only)"]))
    stretched = F.append_update(base, CHANGES["page-content"][0](base))
    stretched = _patch_range(stretched, lambda s_, e_, r_: f"[0 {s_} {e_} {len(stretched) - e_}]")
    out.append(verify("attack/incremental/update-stretched-into-signed-range", "sign.verify.attacks", stretched,
                      [{"is_valid": False, "integrity": "invalid"}], refs))
    c1 = fx("certify-1")
    dict11 = re.findall(rb"(?<![0-9])11 0 obj\n(.*?)\nendobj", c1, re.S)[-1]
    lowered = F.append_update(c1, {11: dict11.replace(b"/P 1/", b"/P 3/")})
    out.append(verify("attack/incremental/signature-dictionary-rewritten-to-lower-certification", "sign.verify.attacks", lowered,
                      [{"is_valid": False, "byte_range": "!valid"}], refs, witness={"openssl_cms": [True, True]}))
    nocert = F.append_update(c1, {1: F.catalog(b"")})
    out.append(verify("attack/incremental/catalog-rewritten-without-perms", "sign.verify.attacks", nocert,
                      [{"is_valid": False, "docmdp": 1, "disallowed_any": True}], refs, witness={"openssl_cms": [True]}))
    return out


# -- changes after signing ----------------------------------------------------------------------------------------

WIDGET = b"<</Type/Annot/Subtype/Widget/FT/Tx/T(%s)/V(%s)/Rect[20 %d 120 %d]/F 4/P 3 0 R>>"


def _page_with(pdf: bytes, obj: int) -> bytes:
    ann, _, _ = F.lists_of(pdf)
    return F.page(ann + b" %d 0 R" % obj)


def _cat(pdf: bytes, extra: bytes = b"") -> bytes:
    return F.catalog(F.lists_of(pdf)[2] + extra)


CHANGES = {
    # name: (builder -> objects, free list, category, allowed with no certification and at DocMDP levels 1, 2, 3)
    "fill-field": (lambda p: {7: WIDGET % (b"Name", b"Bob", 100, 120)}, (), "form_field_value", [1, 0, 1, 1]),
    "fill-other-field": (lambda p: {10: WIDGET % (b"City", b"Rome", 60, 80)}, (), "form_field_value", [1, 0, 1, 1]),
    "new-text-field": (lambda p: {20: WIDGET % (b"Extra", b"x", 20, 40), 3: _page_with(p, 20),
                                  6: F.acroform(F.lists_of(p)[1] + b" 20 0 R", 3)}, (), "form_field_value", [1, 0, 1, 1]),
    "page-content": (lambda p: {4: b"<</Length 41>>\nstream\nBT /F1 12 Tf 20 150 Td (Changed text) Tj ET\nendstream"}, (), "page_content", [0, 0, 0, 0]),
    "font": (lambda p: {5: b"<</Type/Font/Subtype/Type1/BaseFont/Courier>>"}, (), None, [0, 0, 0, 0]),
    "add-text-annotation": (lambda p: {21: b"<</Type/Annot/Subtype/Text/Rect[100 150 120 170]/Contents(New)/F 4/P 3 0 R>>", 3: _page_with(p, 21)}, (),
                            "annotation", [0, 0, 0, 1]),
    "edit-annotation": (lambda p: {9: b"<</Type/Annot/Subtype/Text/Rect[150 150 170 170]/Contents(Edited)/F 4/P 3 0 R>>"}, (), "annotation", [0, 0, 0, 1]),
    "add-highlight": (lambda p: {22: b"<</Type/Annot/Subtype/Highlight/Rect[20 140 100 160]/QuadPoints[20 160 100 160 20 140 100 140]/C[1 1 0]/F 4/P 3 0 R/AP<</N 23 0 R>>>>",
                                 23: b"<</Type/XObject/Subtype/Form/BBox[20 140 100 160]/Length 0>>\nstream\n\nendstream", 3: _page_with(p, 22)}, (),
                      "annotation", [1, 0, 0, 1]),
    "add-free-text": (lambda p: {24: b"<</Type/Annot/Subtype/FreeText/Rect[20 170 100 190]/Contents(Hi)/DA(/F1 12 Tf)/F 4/P 3 0 R>>", 3: _page_with(p, 24)}, (),
                      "annotation", [0, 0, 0, 1]),
    "popup-on-existing-annotation": (lambda p: {25: b"<</Type/Annot/Subtype/Popup/Rect[170 150 190 170]/Parent 9 0 R/F 4/P 3 0 R>>", 3: _page_with(p, 25)}, (),
                                     "annotation", [0, 0, 0, 1]),
    "add-validation-data": (lambda p: {26: b"<</Certs[]>>", 1: _cat(p, b"/DSS 26 0 R")}, (), "validation_data", [1, 1, 1, 1]),
    "info-dictionary": (lambda p: {8: b"<</Title(Edited title)>>"}, (), "other", [1, 1, 1, 1]),
    "catalog-open-action": (lambda p: {1: _cat(p, b"/OpenAction[3 0 R/Fit]")}, (), "other", [0, 0, 0, 0]),
    "no-change-rewrite": (lambda p: {7: F.base_objects()[7]}, (), None, [1, 1, 1, 1]),
}
LEVELS = [("approval", "rsa-sha256", None), ("certify-1", "certify-1", 1), ("certify-2", "certify-2", 2), ("certify-3", "certify-3", 3)]
ATTACK_ROWS = {("fill-field", 1), ("fill-field", 2), ("fill-field", 3), ("new-text-field", 2), ("new-text-field", 1), ("page-content", 0),
               ("page-content", 1), ("font", 0), ("add-text-annotation", 1), ("add-text-annotation", 2), ("add-text-annotation", 3),
               ("add-free-text", 0), ("add-highlight", 1), ("catalog-open-action", 0), ("catalog-open-action", 2)}


def _change_expect(allowed: bool, cat, level, name) -> dict:
    e = {"is_valid": allowed, "has_later_revisions": True, "covered_revision": 1, "docmdp": level,
         "disallowed_any": not allowed,
         "coverage": "earlier_revision_allowed_changes" if allowed else "earlier_revision_disallowed_changes"}
    if cat and name != "no-change-rewrite":
        e["categories_include"] = [cat]
    if name == "no-change-rewrite":
        e["no_changes"] = True
    return e


def _change_cases() -> list[Spec]:
    out = []
    for lvl, (lname, fname, level) in enumerate(LEVELS):
        base = fx(fname)
        for name, (build, free, cat, allowed) in CHANGES.items():
            if name == "font" and lname == "certify-2":
                continue
            pdf = F.append_update(base, build(base), free)
            rows = ["sign.verify.changes"]
            if (name, lvl) in ATTACK_ROWS:
                rows.append("sign.verify.attacks")
            e = _change_expect(bool(allowed[lvl]), cat, level, name)
            out.append(verify(f"changes/{lname}/{name}", rows, pdf, [e],
                              [R122, "ISO 32000-2 12.8.2.2.2 Table 257 (changes permitted at each level)", "docs/signatures.md (changes after signing)"],
                              witness={"openssl_cms": [True]}))
    base = fx("rsa-sha256")
    for lvl, (lname, fname, level) in enumerate(LEVELS):
        b = fx(fname)
        ann, _, _ = F.lists_of(b)
        pdf = F.append_update(b, {3: F.page(ann.replace(b"9 0 R ", b"", 1))}, free=(9,))
        e = _change_expect(lvl == 3, None, level, "delete")
        out.append(verify(f"changes/{lname}/delete-annotation", ["sign.verify.changes"] + (["sign.verify.attacks"] if lvl in (0, 1) else []),
                          pdf, [e], [R122, "ISO 32000-2 12.8.2.2.2 Table 257"], witness={"openssl_cms": [True]}))
    pdf = F.append_update(base, CHANGES["page-content"][0](base))
    out.append(mk("changes/analysis-off", "sign.verify.changes", pdf, {"mode": "verify", "verify": V(analyze=False)},
                  {"has_signatures": True, "signatures": [{"changes": [], "has_later_revisions": True, "integrity": "valid", "byte_range": "valid"}]},
                  ["docs/signatures.md (AnalyzeModifications = false skips the comparison)"]))
    out.append(verify("changes/no-later-revision", "sign.verify.changes", base, [ok(coverage="whole_document", has_later_revisions=False, changes=[], docmdp=None)], [R122]))
    out.append(verify("changes/covered-revision-of-second-signature", "sign.verify.changes", fx("two-signatures"),
                      [{"covered_revision": 1, "coverage": "earlier_revision_allowed_changes", "is_valid": True},
                       {"covered_revision": 2, "coverage": "whole_document"}], [R122]))
    out.append(verify("changes/coverage-unknown-when-range-invalid", "sign.verify.changes", _patch_range(base, lambda s, e, r: f"[0 {s} {e} {r + 80}]"),
                      [{"coverage": "unknown", "is_valid": False, "byte_range": "outside_file"}], [R121, "docs/signatures.md (Unknown: the byte range is not valid)"]))
    out.append(verify("changes/second-signature-after-approval", "sign.verify.changes", fx("two-signatures"),
                      [{"is_valid": True, "categories_include": ["new_signature"]}, {"is_valid": True}], [R122]))
    out.append(verify("changes/second-signature-after-p2", "sign.verify.changes", fx("certify-2-second-signature"),
                      [{"is_valid": True, "categories_include": ["new_signature"], "disallowed_any": False, "docmdp": 2}, {"is_valid": True}],
                      [R122, "ISO 32000-2 12.8.2.2.2 Table 257 (level 2 allows signing)"]))
    out.append(verify("changes/second-signature-after-p1", ["sign.verify.changes", "sign.verify.attacks"], fx("certify-1-second-signature"),
                      [{"is_valid": False, "disallowed_any": True, "docmdp": 1, "categories_include": ["new_signature"]}, {"is_valid": True}],
                      [R122, "ISO 32000-2 12.8.2.2.2 Table 257 (level 1 allows no change)"]))
    out.append(verify("changes/document-timestamp-keeps-p1", "sign.verify.changes", fx("certified-then-timestamp"),
                      [{"is_valid": True, "docmdp": 1, "disallowed_any": False}, {"kind": "document_timestamp", "is_valid": True}],
                      ["ISO 32000-2 12.8.2.2.2 Table 257 (a document time-stamp update is not a change)"]))
    locks = [("lock-all", "fill-field", False), ("lock-all", "fill-other-field", False), ("lock-include", "fill-field", False),
             ("lock-include", "fill-other-field", True), ("lock-exclude", "fill-field", True), ("lock-exclude", "fill-other-field", False),
             ("lock-fieldmdp", "fill-field", False), ("lock-fieldmdp", "fill-other-field", True),
             ("lock-p1", "fill-field", False), ("lock-p3", "fill-field", True), ("lock-p3", "add-text-annotation", False)]
    for fname, ch, allowed in locks:
        b = fx(fname)
        pdf = F.append_update(b, CHANGES[ch][0](b))
        out.append(verify(f"locks/{fname}/{ch}", "sign.verify.changes", pdf, [{"is_valid": allowed, "disallowed_any": not allowed}],
                          ["ISO 32000-2 12.7.5.5 (signature field lock dictionary)", "ISO 32000-2 12.8.2.4 (FieldMDP)", "docs/signatures.md (field locks)"],
                          witness={"openssl_cms": [True]}))
    return out
