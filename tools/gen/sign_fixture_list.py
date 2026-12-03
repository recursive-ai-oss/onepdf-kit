"""The stored signed fixtures: name -> bytes (see sign_fixtures.py)."""

from __future__ import annotations

from . import sign_fixtures as F


def build_all() -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    m = F.make_signed
    # Algorithms: each is a detached CMS over the byte range, made by openssl.
    out["rsa-sha256"] = m()
    out["rsa-sha1"] = m(md="sha1")
    out["rsa-sha384"] = m(md="sha384")
    out["rsa-sha512"] = m(md="sha512")
    out["rsa-sha224"] = m(md="sha224")
    out["pss-sha256"] = m(pss=True)
    out["pss-sha384"] = m(pss=True, md="sha384")
    out["pss-sha512"] = m(pss=True, md="sha512")
    out["ec256-sha256"] = m(who="ec256")
    out["ec384-sha384"] = m(who="ec384", md="sha384")
    out["ec521-sha512"] = m(who="ec521", md="sha512")
    out["ec256-sha1"] = m(who="ec256", md="sha1")
    # Sub-filters.
    out["cades"] = m(cades=True)
    out["cades-ec"] = m(cades=True, who="ec256")
    out["sha1-legacy"] = m(legacy="sha1", subfilter="adbe.pkcs7.sha1")
    out["x509-legacy"] = m(legacy="x509", subfilter="adbe.x509.rsa_sha1")
    # Signers and chains.
    out["leaf-only"] = m(extra=())
    for who in ("expired", "self", "rsa-r2", "rsa-badsig", "revoked", "rsa1024", "ku-nonrep", "ku-keyenc", "ku-none", "eku-tls",
                "eku-codesign", "eku-any", "eku-adobe", "eku-docsign"):
        extra = {"self": (), "rsa-r2": ("root2",)}.get(who, ("inter",))
        at = F.T2019 if who == "expired" else F.T2024
        out[f"signer-{who}"] = m(who=who, extra=extra, at=at)
    out["signer-notyet"] = m(who="notyet", at=F.T2090)
    # Time-stamps (RFC 3161 token as the signature time-stamp attribute).
    out["ts-cades"] = m(cades=True, ts="tsa")
    out["ts-pkcs7"] = m(ts="tsa")
    out["ts-sha512"] = m(cades=True, ts="tsa", ts_md="sha512")
    out["ts-expired-signer"] = m(who="expired", cades=True, ts="tsa-old", at=F.T2019)
    out["ts-untrusted-tsa"] = m(cades=True, ts="tsa-r2")
    out["ts-bad-purpose"] = m(cades=True, ts="tsa-bad")
    # Certification and locks.
    for p in (1, 2, 3):
        out[f"certify-{p}"] = m(certify=p)
    out["lock-all"] = m(lock=b"/Lock<</Type/SigFieldLock/Action/All>>")
    out["lock-include"] = m(lock=b"/Lock<</Type/SigFieldLock/Action/Include/Fields[(Name)]>>")
    out["lock-exclude"] = m(lock=b"/Lock<</Type/SigFieldLock/Action/Exclude/Fields[(Name)]>>")
    out["lock-fieldmdp"] = m(fieldmdp=b"<</Type/SigRef/TransformMethod/FieldMDP/TransformParams<</Type/TransformParams/Action/Include/Fields[(Name)]/V/1.2>>>>")
    out["lock-p1"] = m(lock=b"/Lock<</Type/SigFieldLock/Action/Include/Fields[(City)]/P 1>>", certify=2)
    out["lock-p3"] = m(lock=b"/Lock<</Type/SigFieldLock/Action/Include/Fields[(City)]/P 3>>", certify=2)
    out["metadata"] = m(reason="Approved by the board", location="Paris", contact="sign@example.org")
    for p in (1, 2):
        out[f"certify-{p}-second-signature"] = m(base=out[f"certify-{p}"], nums=(13, 14), field_name="Signature2", who="ec256")
    # Two signatures, and a document time-stamp after one.
    first = m()
    out["two-signatures"] = m(base=first, nums=(13, 14), field_name="Signature2", who="ec256")
    out["doc-timestamp"] = F.add_doc_timestamp(first)
    out["doc-timestamp-wrong"] = F.add_doc_timestamp(first, wrong_imprint=True)
    out["certified-then-timestamp"] = F.add_doc_timestamp(m(certify=1))
    return out
