"""Cases of the `sign` suite, writing side: signing, document time-stamps and two-phase signing (docs/suite-sign.md).

Each case is a script of steps over a document we built. The kit reads every output back itself: qpdf --check, the signature
dictionary parsed from qpdf's reading, `openssl cms -verify` over the byte range (and with the test root as the only trust
anchor), `openssl ts -verify` for time-stamps, and the library's own verifier over its output.
"""

from __future__ import annotations

from . import sign_fixtures as F
from .casegen import Spec
from .common import tags
from .pdfcrypt import Crypt
from .write_docs import pages_doc

PROV = {"generator": "tools/gen/sign_cases_write.py (inputs built byte by byte; the expectation states what a signing call must leave)",
        "witness": "openssl 3.6.2 (cms -verify, ts -verify, ts -query -text); qpdf 12.3.2 (--check, --json); the library's own VerifySignatures over its output"}
R12 = "ISO 32000-2 12.8 (digital signatures)"
R121 = "ISO 32000-2 12.8.1 (byte range signatures)"
PADES = "ETSI EN 319 142-1 6.3 (PAdES baseline B-B)"
AT = "2024-06-01T12:00:00Z"
VT = "2024-06-02T00:00:00Z"
RB = {"options": {"anchors": ["root"], "validation_time": VT},
      "expect": {"is_valid": True, "integrity": "valid", "signature_check": "valid", "chain": "trusted", "byte_range": "valid"}}
CHAIN = ["inter", "root"]


def fx(name: str) -> bytes:
    return (F.DATA / f"{name}.pdf").read_bytes()


def unsigned() -> bytes:
    f = F.File()
    f.revision(F.base_objects())
    return bytes(f.buf)


def two_pages() -> bytes:
    o = F.base_objects()
    o[2] = b"<</Type/Pages/Kids[3 0 R 30 0 R]/Count 2>>"
    o[30] = b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>"
    f = F.File()
    f.revision(o)
    return bytes(f.buf)


def no_pages() -> bytes:
    f = F.File()
    f.revision({1: b"<</Type/Catalog/Pages 2 0 R>>", 2: b"<</Type/Pages/Kids[]/Count 0>>", 8: b"<</Title(No pages)>>"})
    return bytes(f.buf)


def with_empty_field() -> bytes:
    f = F.File(unsigned())
    ann, fld, _ = F.lists_of(bytes(f.buf))
    f.revision({20: b"<</Type/Annot/Subtype/Widget/FT/Sig/T(Approval)/Rect[0 0 0 0]/F 132/P 3 0 R>>", 3: F.page(ann + b" 20 0 R"),
                6: F.acroform(fld + b" 20 0 R", 3)})
    return bytes(f.buf)


def encrypted() -> bytes:
    return pages_doc(1, version="1.6", crypt=Crypt(4)).pdf


def mk(cid, rows, pdf, steps, expects, refs, inputs=None) -> Spec:
    rows = [rows] if isinstance(rows, str) else rows
    extra = {}
    files = {"input.pdf": pdf}
    if inputs:
        extra["inputs"] = {}
        for name, data in inputs.items():
            files[f"{name}.pdf"] = data
            extra["inputs"][name] = {"file": f"{name}.pdf"}
    return Spec(id=f"own:sign/{cid}", suite="sign", refs=refs, expect={"steps": expects}, args={"steps": steps}, op="sig_write", files=files,
                tags=tags(*rows), requires=["sig_write"], provenance=dict(PROV), operation_extra=extra)


def sign(p12="rsa", chain=CHAIN, **opts) -> dict:
    opts.setdefault("field_name", "Approval")
    opts.setdefault("signing_time", AT)
    return {"do": "sign", "credential": {"p12": p12, "chain": list(chain)}, "options": opts}


def good(sig: dict | None = None, rb=RB, **more) -> dict:
    e = {"output": {"sig": sig or {}}, "readback": rb}
    e["output"]["sig"].setdefault("field_name", "Approval")
    e.update(more)
    return e


def cms(**kw) -> dict:
    kw.setdefault("verifies", True)
    return kw


def cases() -> list[Spec]:
    out: list[Spec] = []
    A = out.append
    U = unsigned()
    # -- profiles ---------------------------------------------------------------------------------------------------
    A(mk("sign/pades-b-b", ["sign.sign.pades", "sign.sign.keys", "sign.sign.hash", "sign.sign.time"], U, [sign()],
         [good({"sub_filter": "ETSI.CAdES.detached", "filter": "Adobe.PPKLite", "type": "Sig", "m": "D:20240601120000Z",
                "cms": cms(trusted=True, text=["id-smime-aa-signingCertificateV2", "messageDigest", "sha256"], text_not=["signingTime", "timeStampToken"],
                           message_digest_of="sha256", timestamp=False)},
               result={"has_timestamp": False, "field_name": "Approval"}, signed_length_is_file=True)],
         [PADES, "RFC 5652 5.3", R121]))
    A(mk("sign/pkcs7-detached", ["sign.sign.subfilter", "sign.sign.time"], U, [sign(format="pkcs7")],
         [good({"sub_filter": "adbe.pkcs7.detached", "cms": cms(trusted=True, text=["signingTime", "Jun  1 12:00:00 2024", "messageDigest"],
                                                                 text_not=["signingCertificateV2"], message_digest_of="sha256")})],
         ["ISO 32000-2 12.8.3.3 (adbe.pkcs7.detached)", "RFC 5652 11.3 (signing-time)"]))
    for h in ("sha384", "sha512"):
        A(mk(f"sign/hash-{h}", "sign.sign.hash", U, [sign(hash=h)],
             [good({"cms": cms(trusted=True, text=[h], message_digest_of=h)})], ["RFC 5754 (SHA-2 in CMS)"]))
    for who, text, cid in (("rsa", ["rsaEncryption"], "rsa-pkcs1"), ("ec256", ["ecdsa-with-SHA256"], "ecdsa-p256"),
                           ("ec384", ["ecdsa-with-SHA384"], "ecdsa-p384"), ("ec521", ["ecdsa-with-SHA512"], "ecdsa-p521")):
        h = {"ec384": "sha384", "ec521": "sha512"}.get(who, "sha256")
        A(mk(f"sign/key-{cid}", "sign.sign.keys", U, [sign(who, hash=h)],
             [good({"cms": cms(trusted=True, text=text, message_digest_of=h)})], ["RFC 5754 (ECDSA and RSA signature algorithms in CMS)", "RFC 8017"]))
    A(mk("sign/key-rsa-pss", "sign.sign.keys", U, [sign(rsa_padding="pss")], [good({"cms": cms(trusted=True, text=["rsassaPss"])})],
         ["RFC 4056 (RSASSA-PSS in CMS)", "RFC 8017 8.1"]))
    A(mk("sign/key-rsa-pss-sha384", "sign.sign.keys", U, [sign(rsa_padding="pss", hash="sha384")],
         [good({"cms": cms(trusted=True, text=["rsassaPss", "sha384"])})], ["RFC 4056", "RFC 8017 8.1"]))
    A(mk("sign/chain-embedded", "sign.sign.keys", U, [sign()], [good({"cms": cms(trusted=True, certs=["Kit Signer rsa", "Kit Test Intermediate", "Kit Test Root"])})],
         ["RFC 5652 5.1 (the certificates field)"]))
    A(mk("sign/chain-not-embedded", "sign.sign.keys", U, [sign(chain=[])], [good({"cms": cms(certs=["Kit Signer rsa"])},
                                                                                  rb={"options": {"anchors": ["root"], "extra": ["inter"], "validation_time": VT},
                                                                                      "expect": RB["expect"]})],
         ["RFC 5652 5.1"]))
    # -- external signer ----------------------------------------------------------------------------------------------
    def ext(mode="ok", who="rsa", **opts) -> dict:
        opts.setdefault("field_name", "Approval")
        opts.setdefault("signing_time", AT)
        return {"do": "sign", "credential": {"external": {"who": who, "mode": mode}, "chain": CHAIN}, "options": opts}
    A(mk("external/rsa-pkcs1", "sign.sign.external", U, [ext()],
         [good({"cms": cms(trusted=True)}, sign_request={"key_type": "rsa", "rsa_padding": "pkcs1", "hash_algorithm": "sha256"})],
         ["docs/signatures.md (external signers)", "RFC 5652 5.4 (the signature is over the DER signed attributes)"]))
    A(mk("external/rsa-pss", "sign.sign.external", U, [ext(rsa_padding="pss", hash="sha384")],
         [good({"cms": cms(trusted=True, text=["rsassaPss"])}, sign_request={"key_type": "rsa", "rsa_padding": "pss", "hash_algorithm": "sha384"})],
         ["docs/signatures.md (external signers)", "RFC 4056"]))
    A(mk("external/ecdsa-der", "sign.sign.external", U, [ext(who="ec256")],
         [good({"cms": cms(trusted=True, text=["ecdsa-with-SHA256"])}, sign_request={"key_type": "ecdsa", "hash_algorithm": "sha256"})],
         ["docs/signatures.md (external signers)", "RFC 3279 2.2.3"]))
    A(mk("external/ecdsa-p1363", "sign.sign.external", U, [ext(mode="p1363", who="ec256")], [good({"cms": cms(trusted=True)})],
         ["docs/signatures.md (ECDSA: DER or IEEE P1363)"]))
    for mode in ("wrong", "garbage"):
        A(mk(f"external/refused-{mode}", ["sign.sign.external", "sign.sign.errors"], U, [ext(mode=mode)], [{"failure": "signer_failed"}],
             ["docs/signatures.md (the value is checked with the certificate's public key and a wrong one is refused)"]))
    # -- time-stamps --------------------------------------------------------------------------------------------------
    tsa = {"mode": "ok"}

    def ts_step(mode="ok", **opts) -> dict:
        s = sign(**opts)
        s["tsa"] = {"mode": mode}
        return s
    A(mk("timestamp/b-t", ["sign.sign.timestamp", "sign.sign.pades"], U, [ts_step()],
         [good({"cms": cms(trusted=True, text=["id-smime-aa-timeStampToken"], timestamp={"hash": "sha256"})},
               result={"has_timestamp": True}, timestamp_request={"hash": "sha256", "of": "signature_value"},
               rb={"options": {"anchors": ["root"], "validation_time": VT},
                   "expect": {**RB["expect"], "timestamp": {"imprint": "valid", "signature": "valid", "chain": "trusted", "is_valid": True}}})],
         ["RFC 3161", "ETSI EN 319 142-1 6.3 (PAdES baseline B-T)", "ETSI EN 319 122-1 (signature time-stamp attribute)"]))
    A(mk("timestamp/bare-token-accepted", "sign.sign.timestamp", U, [ts_step("bare")], [good({"cms": cms(trusted=True, timestamp={"hash": "sha256"})},
                                                                                               result={"has_timestamp": True})], ["RFC 3161"]))
    A(mk("timestamp/on-pkcs7", "sign.sign.timestamp", U, [ts_step(format="pkcs7")], [good({"cms": cms(trusted=True, timestamp={"hash": "sha256"})})], ["RFC 3161"]))
    A(mk("timestamp/sha384-request", "sign.sign.timestamp", U, [ts_step(hash="sha384")],
         [good({"cms": cms(trusted=True, timestamp={"hash": "sha384"})}, timestamp_request={"hash": "sha384", "of": "signature_value"})], ["RFC 3161"]))
    for mode in ("rejected", "garbage", "no_nonce", "wrong_imprint"):
        A(mk(f"timestamp/refused-{mode}", ["sign.sign.timestamp", "sign.sign.errors"], U, [ts_step(mode)], [{"failure": "timestamp_rejected"}],
             ["RFC 3161 2.4.2 (status, imprint and nonce are checked)", "docs/signatures.md (Time-stamps)"]))
    # -- document time-stamps -----------------------------------------------------------------------------------------
    def dts(mode="ok", **opts) -> dict:
        return {"do": "dts", "options": opts, "tsa": {"mode": mode}}
    dts_sig = {"sub_filter": "ETSI.RFC3161", "type": "DocTimeStamp", "no_name": True, "token_digest": "sha256", "field_name": "Timestamp1"}
    A(mk("dts/basic", "sign.sign.dts", U, [dts()], [{"output": {"sig": dts_sig}, "timestamp_request": {"hash": "sha256", "of": "covered"},
                                                    "readback": {"options": {"anchors": ["root"], "validation_time": VT},
                                                                 "expect": {"kind": "document_timestamp", "is_valid": True, "integrity": "valid"}}}],
         ["ISO 32000-2 12.8.5 (document time-stamp dictionaries)", "RFC 3161"]))
    A(mk("dts/field-name", "sign.sign.dts.field", U, [dts(field_name="Stamp")], [{"output": {"sig": {**dts_sig, "field_name": "Stamp"}}}],
         ["ISO 32000-2 12.8.5"]))
    for h in ("sha384", "sha512"):
        A(mk(f"dts/hash-{h}", "sign.sign.dts.hash", U, [dts(hash=h)], [{"output": {"sig": {**dts_sig, "token_digest": h}},
                                                                        "timestamp_request": {"hash": h, "of": "covered"}}], ["RFC 3161"]))
    A(mk("dts/reserve", "sign.sign.dts.reserve", U, [dts(contents_reserve=9000)], [{"output": {"sig": {**dts_sig, "contents_padding": 9000}}}],
         ["docs/signatures.md (space for /Contents)"]))
    A(mk("dts/page", "sign.sign.dts.page", two_pages(), [dts(page_index=1)], [{"output": {"sig": {**dts_sig, "page": 1}}}],
         ["ISO 32000-2 12.8.5", "ISO 32000-2 12.5.6.19 (widget annotations)"]))
    A(mk("dts/after-signature-keeps-it-valid", "sign.sign.dts", U, [sign(), dts()],
         [good(), {"output": {"sig": dts_sig, "all_verify": [True, False], "signature_count": 2}, "readback": {
             "options": {"anchors": ["root"], "validation_time": VT}, "expect": {"kind": "document_timestamp", "is_valid": True}}}],
         ["ISO 32000-2 12.8.5", "ISO 32000-2 12.8.2.2.2 Table 257"]))
    c1 = fx("certify-1")
    A(mk("dts/allowed-after-certification-p1", "sign.sign.dts", c1, [dts()], [{"output": {"sig": dts_sig, "signature_count": 2}}],
         ["ISO 32000-2 12.8.2.2.2 Table 257 (a document time-stamp update is not a change)"]))
    A(mk("dts/refused-timestamp", ["sign.sign.dts", "sign.sign.errors"], U, [dts("rejected")], [{"failure": "timestamp_rejected"}], ["RFC 3161"]))
    A(mk("dts/no-page", ["sign.sign.dts", "sign.sign.errors"], no_pages(), [dts()], [{"failure": "no_page"}], ["docs/signatures.md (documents with no pages)"]))
    # -- dictionary entries -----------------------------------------------------------------------------------------
    A(mk("entries/signer-name", "sign.sign.signername", U, [sign(signer_name="Ada Lovelace")],
         [good({"name": "Ada Lovelace", "cms": cms(trusted=True)})], ["ISO 32000-2 12.8.1 Table 255 (/Name)"]))
    A(mk("entries/signer-name-default", "sign.sign.signername", U, [sign()], [good({"name": "Kit Signer rsa"})],
         ["docs/signatures.md (the name comes from the certificate)"]))
    A(mk("entries/reason", "sign.sign.reason", U, [sign(reason="I approve")], [good({"reason": "I approve"})], ["ISO 32000-2 12.8.1 Table 255 (/Reason)"]))
    A(mk("entries/location", "sign.sign.location", U, [sign(location="Paris")], [good({"location": "Paris"})], ["ISO 32000-2 12.8.1 Table 255 (/Location)"]))
    A(mk("entries/contact", "sign.sign.contact", U, [sign(contact="sign@example.org")], [good({"contact": "sign@example.org"})],
         ["ISO 32000-2 12.8.1 Table 255 (/ContactInfo)"]))
    A(mk("entries/signing-time-is-m-and-attribute", "sign.sign.time", U, [sign(format="pkcs7", signing_time="2023-03-04T05:06:07Z")],
         [good({"m": "D:20230304050607Z", "cms": cms(text=["Mar  4 05:06:07 2023"])})], ["ISO 32000-2 12.8.1 Table 255 (/M)", "RFC 5652 11.3"]))
    A(mk("entries/reason-absent-when-not-set", "sign.sign.reason", U, [sign()], [good({"no_reason": True})], ["ISO 32000-2 12.8.1 Table 255"]))
    A(mk("entries/field-new", "sign.sign.fieldname", U, [sign(field_name="Fresh")], [good({"field_name": "Fresh"}) | {"output": {"sig": {"field_name": "Fresh"}, "fields": ["Fresh"]}}],
         ["ISO 32000-2 12.7.5.5 (signature fields)"]))
    A(mk("entries/field-existing-empty", "sign.sign.fieldname", with_empty_field(), [sign(field_name="Approval")],
         [{"output": {"sig": {"field_name": "Approval"}, "fields": ["Approval"]}, "readback": RB}], ["ISO 32000-2 12.7.5.5 (an empty signature field gets its value)"]))
    # -- certification and locks ------------------------------------------------------------------------------------
    for p in (1, 2, 3):
        A(mk(f"certify/level-{p}", "sign.sign.certify", U, [sign(certify=p)],
             [good({"certify": p}, rb={"options": RB["options"], "expect": {**RB["expect"], "docmdp": p}}) | {"output": {"sig": {"certify": p, "field_name": "Approval"}, "catalog_has": {"Root/Perms/DocMDP": True}}}],
             ["ISO 32000-2 12.8.2.2 (DocMDP)"]))
    A(mk("certify/not-first", ["sign.sign.certify", "sign.sign.errors"], U, [sign(), sign(field_name="Second", certify=2)],
         [good(), {"failure": "certification_not_first"}], ["ISO 32000-2 12.8.2.2 (only the first signature may certify)"]))
    A(mk("certify/p1-refuses-another-signature", ["sign.sign.certify", "sign.sign.errors"], c1, [sign(field_name="Second")],
         [{"failure": "certification_forbids_changes"}], ["ISO 32000-2 12.8.2.2.2 Table 257"]))
    A(mk("certify/p1-allowed-when-breaking-is-opted-in", "sign.sign.certify", c1, [sign(field_name="Second", allow_breaking=True)],
         [{"output": {"sig": {"field_name": "Second"}, "all_verify": [True, True]}}], ["docs/signatures.md (AllowBreakingCertification)"]))
    for p in (2, 3):
        A(mk(f"certify/p{p}-allows-signing", "sign.sign.certify", fx(f"certify-{p}"), [sign(field_name="Second")],
             [{"output": {"sig": {"field_name": "Second"}, "all_verify": [True, True]}}], ["ISO 32000-2 12.8.2.2.2 Table 257"]))
    for name, lock, want in (("all", {"action": "all"}, {"action": "all"}),
                             ("include", {"action": "include", "fields": ["Name", "City"]}, {"action": "include", "fields": ["Name", "City"]}),
                             ("exclude", {"action": "exclude", "fields": ["City"], "permission": 2}, {"action": "exclude", "fields": ["City"], "permission": 2})):
        A(mk(f"lock/{name}", "sign.sign.locks", U, [sign(lock=lock)], [good({"lock": want})], ["ISO 32000-2 12.7.5.5 (signature field lock dictionary)"]))
    A(mk("lock/absent", "sign.sign.locks", U, [sign()], [good({"lock": None})], ["ISO 32000-2 12.7.5.5"]))
    # -- visible signatures -------------------------------------------------------------------------------------------
    vis = {"rect": [50, 50, 150, 100]}
    A(mk("visible/rectangle", "sign.sign.visible.rect", U, [sign(**vis)], [good({"visible": True, "rect": [50, 50, 150, 100]})],
         ["ISO 32000-2 12.5.5 (appearance streams)", "ISO 32000-2 12.7.5.5"]))
    A(mk("visible/invisible-without-rectangle", "sign.sign.visible.rect", U, [sign()], [good({"visible": False})], ["ISO 32000-2 12.7.5.5 (an empty /Rect)"]))
    A(mk("visible/page", "sign.sign.visible.page", two_pages(), [sign(page_index=1, **vis)], [good({"visible": True, "page": 1})],
         ["ISO 32000-2 12.5.6.19 (the widget's /P)"]))
    A(mk("visible/page-default-first", "sign.sign.visible.page", two_pages(), [sign(**vis)], [good({"visible": True, "page": 0})], ["ISO 32000-2 12.5.6.19"]))
    A(mk("visible/lines", "sign.sign.visible.lines", U, [sign(appearance={"lines": ["Signed by Ada", "On the first of June"]}, **vis)],
         [good({"visible": True, "ap": {"contains": ["Signed by Ada", "On the first of June"]}})], ["ISO 32000-2 12.5.5"]))
    A(mk("visible/default-lines", "sign.sign.visible.lines", U, [sign(reason="Because", location="Paris", appearance={}, **vis)],
         [good({"visible": True, "ap": {"contains": ["Because", "Paris"]}})], ["docs/signatures.md (default lines: signer name, date, reason, location)"]))
    A(mk("visible/font-size", "sign.sign.visible.fontsize", U, [sign(appearance={"lines": ["Sized"], "font_size": 7}, **vis)],
         [good({"visible": True, "ap": {"regex": [r"\b7(\.0+)? Tf"]}})], ["ISO 32000-2 9.3.1 (Tf)"]))
    A(mk("visible/border", "sign.sign.visible.border", U, [sign(appearance={"lines": ["Framed"], "border": True}, **vis)],
         [good({"visible": True, "ap": {"regex": [r"\bre\b", r"\bS\b"]}})], ["ISO 32000-2 8.5.3 (path painting)"]))
    A(mk("visible/no-border", "sign.sign.visible.border", U, [sign(appearance={"lines": ["Plain"], "border": False}, **vis)],
         [good({"visible": True, "ap": {"not_regex": [r"\bS\b"]}})], ["ISO 32000-2 8.5.3"]))
    A(mk("visible/image", "sign.sign.visible.image", U, [sign(appearance={"lines": ["With image"], "image": True}, **vis)],
         [good({"visible": True, "ap": {"image": True}})], ["ISO 32000-2 8.9 (images)"]))
    # -- contents reserve -----------------------------------------------------------------------------------------------
    A(mk("reserve/explicit", "sign.sign.reserve", U, [sign(contents_reserve=9000)],
         [good({"cms": cms(trusted=True), "contents_padding": 9000}, result={"contents_capacity": 9000}, report_used_fits=True)],
         ["docs/signatures.md (space for /Contents)"]))
    A(mk("reserve/too-small", ["sign.sign.reserve", "sign.sign.errors"], U, [sign(contents_reserve=100)], [{"failure": "contents_too_small", "required_bytes_min": 101}],
         ["docs/signatures.md (ContentsTooSmall carries RequiredBytes)"]))
    A(mk("reserve/default-fits-with-timestamp", "sign.sign.reserve", U, [ts_step()], [good({"cms": cms(trusted=True)}, report_used_fits=True)],
         ["docs/signatures.md (the default reserve estimate)"]))
    # -- refusals -----------------------------------------------------------------------------------------------------
    nokey = {"do": "sign", "credential": {"cert": "rsa", "chain": []}, "options": {"field_name": "Approval"}}
    A(mk("errors/no-private-key", "sign.sign.errors", U, [nokey], [{"failure": "no_private_key"}], ["docs/signatures.md (credentials)"]))
    A(mk("errors/unsupported-hash", "sign.sign.errors", U, [sign(hash="md5")], [{"failure": "unsupported_algorithm"}], ["docs/signatures.md (RSA and ECDSA with SHA-2)"]))
    A(mk("errors/field-is-not-a-signature-field", "sign.sign.errors", U, [sign(field_name="Name")], [{"failure": "bad_field"}], ["ISO 32000-2 12.7.5.5"]))
    A(mk("errors/field-already-signed", "sign.sign.errors", fx("rsa-sha256"), [sign(field_name="Signature1")], [{"failure": "bad_field"}],
         ["docs/signatures.md (an unsigned signature field, or a new name)"]))
    A(mk("errors/document-used", ["sign.sign.errors", "sign.once"], U, [dict(sign(), twice=True)], [{"failure": "document_used"}],
         ["docs/signatures.md (a second call on the same instance is refused)"]))
    A(mk("errors/no-page", ["sign.sign.errors", "sign.once"], no_pages(), [sign()], [{"failure": "no_page"}], ["docs/signatures.md (documents with no pages)"]))
    A(mk("errors/page-out-of-range", "sign.sign.errors", U, [sign(page_index=5, **vis)], [{"failure": "argument"}], ["docs/signatures.md (PageIndex)"]))
    A(mk("once/existing-field-needs-no-page", "sign.once", _empty_field_no_pages(), [sign(field_name="Approval")], [{"output": {"sig": {"field_name": "Approval"}, "clean": False}}],
         ["docs/signatures.md (signing an existing unsigned field does not need a page)"]))
    A(mk("once/reopen-and-sign-again", "sign.once", U, [sign(), sign(field_name="Second")], [good(), {"output": {"all_verify": [True, True]}}],
         ["docs/signatures.md (to sign more than once, chain the outputs)"]))
    # -- encryption -----------------------------------------------------------------------------------------------------
    A(mk("encrypted/contents-stays-plain", "sign.encrypted", encrypted(), [sign()],
         [{"output": {"sig": {"field_name": "Approval", "cms": cms(trusted=True)}}}], ["ISO 32000-2 7.6.2 (the /Contents of a signature dictionary is not encrypted)"]))
    # -- two-phase ------------------------------------------------------------------------------------------------------
    def ph(reserve=6000, **opts) -> dict:
        opts.setdefault("field_name", "Approval")
        opts.setdefault("signing_time", AT)
        return {"do": "placeholder", "options": opts, "reserve": reserve}

    def fill(target=0, file=0, cms_spec=None, **kw) -> dict:
        d = {"do": "fill", "target": target, "file": file, "cms": cms_spec or {"openssl": "rsa"}}
        d.update(kw)
        return d
    hole = {"hole": {"shape": True}}
    A(mk("twophase/placeholder", "sign.twophase.placeholder", U, [ph()], [{"report": {"field_name": "Approval", "contents_reserve": 6000, "hash_algorithm": "SHA256"},
                                                                         "output": {"sig": {"field_name": "Approval", "sub_filter": "ETSI.CAdES.detached", "filter": "Adobe.PPKLite"}}, **hole}],
         [R121, "docs/signatures.md (two-phase signing)"]))
    for h in ("sha384", "sha512"):
        A(mk(f"twophase/placeholder-{h}", "sign.twophase.placeholder", U, [ph(hash=h)], [{"report": {"hash_algorithm": h.upper()}, **hole}], [R121]))
    A(mk("twophase/fill-cades", "sign.twophase.fill", U, [ph(), fill(file=0, cms_spec={"openssl": "rsa", "cades": True})],
         [{"output": {"sig": {}}, **hole}, {"output": {"sig": {"field_name": "Approval", "cms": cms(trusted=False), "contents_padding": 6000},
                                                       "all_verify": [True], "changed_only_in_hole": True, "prefix_of_previous": False}, "readback": {
             "options": {"anchors": ["root"], "extra": ["inter"], "validation_time": VT}, "expect": {"integrity": "valid", "signature_check": "valid", "chain": "trusted"}}}],
         [R121, "RFC 5652"]))
    A(mk("twophase/fill-by-hole-offsets", "sign.twophase.fill", U, [ph(), fill(via="hole")], [{**hole}, {"output": {"all_verify": [True], "changed_only_in_hole": True, "prefix_of_previous": False}}],
         ["docs/signatures.md (PdfSignatureHole.Fill needs only the file and two numbers)"]))
    A(mk("twophase/digest-of-the-hole", "sign.twophase.fill", U, [ph(hash="sha384"), fill(cms_spec={"openssl": "rsa", "hash": "sha384"})],
         [{**hole}, {"output": {"all_verify": [True], "prefix_of_previous": False}, "hole_digest_equals_placeholder": 0}], [R121]))
    A(mk("twophase/refuse-filled-hole", ["sign.twophase.fill", "sign.sign.errors"], U, [ph(), fill(), dict(fill(file=1), file=1)],
         [{**hole}, {"output": {"all_verify": [True], "prefix_of_previous": False}}, {"failure": "bad_hole"}], ["docs/signatures.md (a hole already filled)"]))
    A(mk("twophase/refuse-wrong-offsets", ["sign.twophase.fill", "sign.sign.errors"], U, [ph(), fill(via="hole", start_delta=3)],
         [{**hole}, {"failure": "bad_hole"}], ["docs/signatures.md (wrong offsets)"]))
    A(mk("twophase/refuse-cms-too-large", ["sign.twophase.fill", "sign.sign.errors"], U, [ph(reserve=300), fill(cms_spec={"size": 600})],
         [{**hole}, {"failure": "contents_too_small", "required_bytes_min": 600}], ["docs/signatures.md (ContentsTooSmall carries RequiredBytes)"]))
    for sf, ext_ in (("adbe.pkcs7.detached", False), ("ETSI.CAdES.detached", True), ("my.custom.filter", False)):
        A(mk(f"twophase/sub-filter-{sf.lower().replace('.', '-')}", "sign.twophase.placeholder", U, [ph(sub_filter=sf)],
             [{"output": {"sig": {"sub_filter": sf}, "catalog_has": {"Root/Extensions/ESIC": ext_}}, **hole}],
             ["docs/signatures.md (SubFilter; names starting ETSI. declare /Extensions /ESIC on a first signature)", "ETSI EN 319 142-1 5.6"]))
    A(mk("twophase/same-field-handling-as-sign", "sign.twophase.placeholder", U, [ph(certify=2, lock={"action": "include", "fields": ["Name"]}, rect=[50, 50, 150, 100])],
         [{"output": {"sig": {"certify": 2, "lock": {"action": "include", "fields": ["Name"]}, "visible": True}}, **hole}], ["docs/signatures.md (two-phase signing)"]))
    A(mk("twophase/refuse-p1-certified", ["sign.twophase.placeholder", "sign.sign.errors"], c1, [ph(field_name="Second")], [{"failure": "certification_forbids_changes"}],
         ["docs/signatures.md (certification guard)"]))
    A(mk("twophase/refuse-no-page", ["sign.twophase.placeholder", "sign.sign.errors"], no_pages(), [ph()], [{"failure": "no_page"}], ["docs/signatures.md (documents with no pages)"]))
    return out


def _empty_field_no_pages() -> bytes:
    f = F.File()
    f.revision({1: b"<</Type/Catalog/Pages 2 0 R/AcroForm 6 0 R>>", 2: b"<</Type/Pages/Kids[]/Count 0>>",
                6: b"<</Fields[20 0 R]/SigFlags 3>>", 20: b"<</Type/Annot/Subtype/Widget/FT/Sig/T(Approval)/Rect[0 0 0 0]/F 132>>", 8: b"<</Title(x)>>"})
    return bytes(f.buf)
