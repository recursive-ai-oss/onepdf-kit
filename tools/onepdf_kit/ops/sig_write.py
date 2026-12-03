"""`sig_write`: a script of signing steps, then every output read back (docs/suite-sign.md).

Request: `input` is the document, `args.steps` the calls (`sign`, `dts`, `placeholder`, `fill`), each naming certificates of
suites/sign/pki. The answer carries one file per step that wrote one, the per-step reports and the refusals. The kit reads each
file with qpdf, parses its signature dictionaries itself, verifies the CMS with `openssl cms -verify` and `openssl ts -verify`,
and runs the library's own verifier over it when the case asks.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import re

from .. import readback, sigjudge
from ..cases import b64, read_ref


def request(case):
    op = case.operation
    args = copy.deepcopy(op.get("args", {}))
    payload = {"input": b64(read_ref(case.base, op["input"]))}
    if op.get("inputs"):
        payload["inputs"] = {k: b64(read_ref(case.base, v)) for k, v in op["inputs"].items()}
    sigjudge.attach_pki(args, payload)
    return payload, args


def execute(case, adapter, payload, args):
    resp = adapter.run(case.id, case.op, payload, args)
    if resp.get("status") != "ok":
        return resp
    outs = [base64.b64decode(o) for o in resp.get("outputs", [])]
    resp["_outputs"] = outs
    resp["_readback"] = {}
    for i, e in enumerate(case.expect.get("steps", [])):
        rb = (e or {}).get("readback")
        if rb is None or "output" not in resp["steps"][i]:
            continue
        a = {"mode": "verify", "verify": rb.get("options", {})}
        p = {"input": b64(outs[resp["steps"][i]["output"]])}
        sigjudge.attach_pki(a, p)
        resp["_readback"][i] = adapter.run(f"{case.id}#readback{i}", "sig_read", p, a)
    return resp


# -- reading the output ------------------------------------------------------------------------------------------

def _s(v):
    if isinstance(v, str):
        if v.startswith("u:"):
            return v[2:]
        if v.startswith("b:"):
            return bytes.fromhex(v[2:]).decode("latin-1")
    return v


def _num(v):
    return v if isinstance(v, (int, float)) else None


def signatures(pdf: bytes):
    """Every signature dictionary of the file as read by qpdf: [(object number, dict, field widget dict or None)]."""
    r = readback.Reading(pdf)
    out = []
    for (n, g), ent in sorted(r.objs.items()):
        v = ent.get("value")
        if isinstance(v, dict) and "/ByteRange" in v:
            field = None
            for (_, _), e2 in r.objs.items():
                v2 = e2.get("value")
                if isinstance(v2, dict) and v2.get("/V") == f"{n} {g} R" and v2.get("/FT") == "/Sig":
                    field = v2
            out.append((n, v, field, r))
    return out


def _rawcontents(pdf: bytes, rng):
    return sigjudge.contents_of(pdf, rng)


def _check_cms(pdf: bytes, rng, want: dict, who: str) -> str | None:
    der = sigjudge.trim_der(sigjudge.contents_of(pdf, rng))
    text = sigjudge.cms_text(der)
    a, b, c, d = rng
    covered = pdf[a:a + b] + pdf[c:c + d]
    if want.get("verifies", True):
        if not sigjudge.cms_verifies(pdf, rng):
            return f"{who}: openssl cms -verify rejects the signature"
    if want.get("trusted"):
        if not sigjudge.cms_verifies(pdf, rng, str(sigjudge.PKI / "root.pem")):
            return f"{who}: openssl does not trust the chain to the root"
    for needle in want.get("text", []):
        if needle not in text:
            return f"{who}: the CMS does not contain {needle!r}"
    for needle in want.get("text_not", []):
        if needle in text:
            return f"{who}: the CMS contains {needle!r}"
    if "message_digest_of" in want:
        md = want["message_digest_of"]
        vals = sigjudge.signed_attr_values(der, sigjudge.OID_MESSAGE_DIGEST)
        if vals != [hashlib.new(md, covered).digest()]:
            return f"{who}: messageDigest is not the {md} of the signed bytes"
    if "certs" in want:
        got = sigjudge.cms_certs(der)
        if got != want["certs"]:
            return f"{who}: embedded certificates {got}, expected {want['certs']}"
    if want.get("timestamp"):
        toks = sigjudge.unsigned_attr_values(der, bytes.fromhex("060b2a864886f70d010910020e"))
        if len(toks) != 1:
            return f"{who}: {len(toks)} signature time-stamp attributes"
        md = want["timestamp"].get("hash", "sha256")
        imprint = hashlib.new(md, sigjudge.signature_value(der)).hexdigest()
        r = sigjudge.openssl(["ts", "-verify", "-digest", imprint, f"-{md}", "-in", "t.tk", "-token_in", "-CAfile",
                              str(sigjudge.PKI / "root.pem"), "-untrusted", str(sigjudge.PKI / "inter.pem")], {"t.tk": toks[0]})
        if r.returncode:
            return f"{who}: openssl ts -verify rejects the embedded token over the signature value: {r.stderr.decode()[:150]}"
    if want.get("timestamp") is False:
        if sigjudge.unsigned_attr_values(der, bytes.fromhex("060b2a864886f70d010910020e")):
            return f"{who}: has a time-stamp it should not have"
    return None


def _hex_in(text: str) -> str:
    return re.sub(r"[^0-9a-f]", "", text.lower())


def _check_sig(pdf: bytes, want: dict, which: int = -1) -> str | None:
    sigs = signatures(pdf)
    if not sigs:
        return "no signature dictionary in the output"
    n, v, field, r = sigs[which]
    who = f"signature object {n}"
    for key, pdfkey in (("sub_filter", "/SubFilter"), ("filter", "/Filter"), ("type", "/Type")):
        if key in want:
            got = v.get(pdfkey)
            got = got[1:] if isinstance(got, str) and got.startswith("/") else got
            if got != want[key]:
                return f"{who}: {pdfkey} is {got!r}, expected {want[key]!r}"
    for key, pdfkey in (("name", "/Name"), ("reason", "/Reason"), ("location", "/Location"), ("contact", "/ContactInfo"), ("m", "/M")):
        if key in want:
            got = _s(v.get(pdfkey))
            if key == "m" and isinstance(got, str):
                got = re.sub(r"(Z|\+00'00'?|\+00'?)$", "Z", got)
            if got != want[key]:
                return f"{who}: {pdfkey} is {got!r}, expected {want[key]!r}"
    if want.get("no_name"):
        if "/Name" in v:
            return f"{who}: /Name is present"
    br = v.get("/ByteRange")
    if not (isinstance(br, list) and len(br) == 4 and br[0] == 0):
        return f"{who}: /ByteRange is {br!r}"
    rng = tuple(br)
    if sigjudge.contents_of(pdf, rng) is None:
        return f"{who}: /ByteRange does not leave exactly the /Contents string out: {br}"
    if rng[2] + rng[3] > len(pdf) or pdf[rng[2] + rng[3]:].strip(b"\r\n \t"):
        return f"{who}: the signed range does not end at the end of the file"
    if want.get("range_ends_at_revision", True) and not pdf[:rng[2] + rng[3]].rstrip().endswith(b"%%EOF"):
        return f"{who}: the signed range does not end at a %%EOF"
    if "field_name" in want:
        got = _s(field.get("/T")) if field else None
        if got != want["field_name"]:
            return f"{who}: the signature field is {got!r}, expected {want['field_name']!r}"
    if "certify" in want:
        ref = v.get("/Reference")
        got = None
        if isinstance(ref, list) and ref:
            d = r.deref(ref[0])
            tp = r.deref(d.get("/TransformParams")) if isinstance(d, dict) else None
            if isinstance(d, dict) and d.get("/TransformMethod") == "/DocMDP" and isinstance(tp, dict):
                got = tp.get("/P")
        perms = r.at("Root/Perms/DocMDP") if want["certify"] is not None else None
        if got != want["certify"]:
            return f"{who}: DocMDP /P is {got!r}, expected {want['certify']!r}"
        if want["certify"] is not None and perms != f"{n} 0 R":
            return f"{who}: catalog /Perms /DocMDP does not point at the signature"
    if "lock" in want:
        lk = r.deref(field.get("/Lock")) if field else None
        if want["lock"] is None:
            if lk is not None:
                return f"{who}: unexpected /Lock {lk!r}"
        else:
            if not isinstance(lk, dict):
                return f"{who}: no /Lock dictionary on the field"
            got = {"action": lk.get("/Action", "")[1:].lower(), "fields": [_s(x) for x in (lk.get("/Fields") or [])],
                   "permission": lk.get("/P")}
            for k, val in want["lock"].items():
                if got.get(k) != val:
                    return f"{who}: lock {k} is {got.get(k)!r}, expected {val!r}"
    if "visible" in want and field is not None:
        rect = field.get("/Rect") or [0, 0, 0, 0]
        vis = rect[2] - rect[0] > 0 and rect[3] - rect[1] > 0
        if vis != want["visible"]:
            return f"{who}: widget rectangle {rect} is {'visible' if vis else 'empty'}, expected {'visible' if want['visible'] else 'invisible'}"
        if want["visible"]:
            ap = r.deref((r.deref(field.get("/AP")) or {}).get("/N"))
            if not (isinstance(ap, dict) and "__stream__" in ap):
                return f"{who}: a visible signature without a normal appearance stream"
    if "rect" in want and field is not None:
        rect = [round(x, 3) for x in field.get("/Rect")]
        if rect != want["rect"]:
            return f"{who}: /Rect is {rect}, expected {want['rect']}"
    if "page" in want and field is not None:
        pages = r.pages()
        if want["page"] >= len(pages) or field.get("/P") != pages[want["page"]]["ref"]:
            return f"{who}: the widget's /P is {field.get('/P')!r}, expected page {want['page']}"
    if want.get("no_reason") and "/Reason" in v:
        return f"{who}: /Reason is present"
    if "ap" in want and field is not None:
        why = _check_ap(r, field, want["ap"], who)
        if why:
            return why
    if "cms" in want:
        why = _check_cms(pdf, rng, want["cms"], who)
        if why:
            return why
    if "token_digest" in want:
        md = want["token_digest"]
        a, b, c, d = rng
        covered = pdf[a:a + b] + pdf[c:c + d]
        tok = sigjudge.trim_der(sigjudge.contents_of(pdf, rng))
        r2 = sigjudge.openssl(["ts", "-verify", "-digest", hashlib.new(md, covered).hexdigest(), f"-{md}", "-in", "t.tk", "-token_in",
                               "-CAfile", str(sigjudge.PKI / "root.pem"), "-untrusted", str(sigjudge.PKI / "inter.pem")], {"t.tk": tok})
        if r2.returncode:
            return f"{who}: openssl ts -verify rejects the document time-stamp: {r2.stderr.decode()[:150]}"
    if "contents_padding" in want:
        a, b, c, d = rng
        raw = pdf[a + b + 1:c - 1]
        der_hex = sigjudge.trim_der(bytes.fromhex(raw.decode())).hex().encode()
        pad = raw[len(der_hex):]
        if (pad.strip(b"0") != b"") or len(raw) != 2 * want["contents_padding"]:
            return f"{who}: /Contents holds {len(raw) // 2} bytes, padding {pad[:20]!r}, expected capacity {want['contents_padding']}"
    return None


def _walk_images(r, res, depth=0) -> bool:
    """Whether an appearance's resources hold an image XObject, looking through nested forms."""
    res = r.dict_of(res)
    xo = r.dict_of(res.get("/XObject")) if res else None
    for ref in (xo or {}).values():
        d = r.dict_of(ref)
        if not isinstance(d, dict):
            continue
        if d.get("/Subtype") == "/Image":
            return True
        if depth < 4 and d.get("/Subtype") == "/Form" and _walk_images(r, d.get("/Resources"), depth + 1):
            return True
    return False


def _check_ap(r, field, want, who) -> str | None:
    ap = r.deref((r.deref(field.get("/AP")) or {}).get("/N"))
    if not (isinstance(ap, dict) and "__stream__" in ap):
        return f"{who}: no normal appearance stream"
    content = (r.stream_bytes(ap) or b"").decode("latin-1")
    for needle in want.get("contains", []):
        if needle not in content:
            return f"{who}: the appearance does not show {needle!r}"
    for rx in want.get("regex", []):
        if not re.search(rx, content):
            return f"{who}: the appearance has no match for {rx!r}"
    for rx in want.get("not_regex", []):
        if re.search(rx, content):
            return f"{who}: the appearance matches {rx!r}"
    if "image" in want:
        has = _walk_images(r, ap["__stream__"]["dict"].get("/Resources"))
        if has != want["image"]:
            return f"{who}: appearance has an image: {has}, expected {want['image']}"
    return None


def judge(case, resp):
    if resp.get("status") != "ok":
        return f"the library refused the request: {resp.get('category')}: {resp.get('message', '')[:200]}"
    exp = case.expect
    steps = resp["steps"]
    want_steps = exp["steps"]
    if len(steps) != len(want_steps):
        return f"{len(steps)} steps ran, the case has {len(want_steps)}"
    failures = {f["step"]: f for f in resp.get("failures", [])}
    outs = resp.get("_outputs", [])
    prev = read_ref(case.base, case.operation["input"])
    for i, (st, e) in enumerate(zip(steps, want_steps)):
        f = failures.get(i)
        if "failure" in e:
            if f is None:
                return f"step {i}: succeeded, expected the refusal {e['failure']!r}"
            if f["kind"] != e["failure"]:
                return f"step {i}: refused as {f['kind']!r} ({f['message'][:120]}), expected {e['failure']!r}"
            if "required_bytes_min" in e and f["required_bytes"] < e["required_bytes_min"]:
                return f"step {i}: RequiredBytes {f['required_bytes']}, expected at least {e['required_bytes_min']}"
            if "output" in st:
                return f"step {i}: refused but also wrote a file"
            continue
        if f is not None:
            return f"step {i}: refused as {f['kind']!r}: {f['message'][:200]}"
        why = _judge_step(case, i, st, e, outs, prev, resp)
        if why:
            return f"step {i}: {why}"
        if "output" in st:
            prev = outs[st["output"]]
    return None


def _judge_step(case, i, st, e, outs, prev, resp) -> str | None:
    from .. import sigjudge as sj
    if "result" in e:
        why = sj.subset(e["result"], st.get("result") or {}, "result")
        if why:
            return why
    if e.get("report_used_fits"):
        r_ = st.get("result") or {}
        if not (0 < r_.get("contents_used", 0) <= r_.get("contents_capacity", 0)):
            return f"contents used {r_.get('contents_used')} of {r_.get('contents_capacity')}"
    if e.get("signed_length_is_file"):
        rng = sj.byte_ranges(outs[st["output"]])[-1]
        if (st.get("result") or {}).get("signed_length") != rng[2] + rng[3]:
            return f"SignedLength {(st.get('result') or {}).get('signed_length')} is not the end of the signed range {rng[2] + rng[3]}"
    for k, v in e.get("report", {}).items():
        if st.get(k) != v:
            return f"{k} is {st.get(k)!r}, expected {v!r}"
    if "output" not in st:
        return None if "output" not in e else "no file written"
    pdf = outs[st["output"]]
    o = e.get("output", {})
    if o.get("clean", True):
        rc, text = readback.qpdf_check(pdf)
        if rc != 0:
            return f"qpdf --check: {text.strip()[:200]}"
    if o.get("prefix_of_previous", True) and not pdf.startswith(prev):
        return "the earlier bytes are not an exact prefix of the output"
    if "sig" in o:
        why = _check_sig(pdf, o["sig"], o.get("which", -1))
        if why:
            return why
    if "signature_count" in o and len(sj.byte_ranges(pdf)) != o["signature_count"]:
        return f"{len(sj.byte_ranges(pdf))} signatures, expected {o['signature_count']}"
    if "all_verify" in o:
        got = [sj.cms_verifies(pdf, r) for r in sj.byte_ranges(pdf)]
        if got != o["all_verify"]:
            return f"signatures verify as {got}, expected {o['all_verify']}"
    if "fields" in o:
        r = readback.Reading(pdf)
        names = sorted(_s(v.get("/T")) for (_, _), ent in r.objs.items() for v in [ent.get("value")]
                       if isinstance(v, dict) and v.get("/FT") == "/Sig")
        if names != sorted(o["fields"]):
            return f"signature fields {names}, expected {sorted(o['fields'])}"
    if "catalog_has" in o:
        r = readback.Reading(pdf)
        for path, want in o["catalog_has"].items():
            got = r.at(path)
            if (got is not None) != want:
                return f"catalog path {path}: present={got is not None}, expected {want}"
    if "same_pages_text" in o:
        a, b = readback.pdftotext_pages(prev), readback.pdftotext_pages(pdf)
        if a is not None and a != b:
            return "the text of the pages changed"
    if "timestamp_request" in e:
        why = _check_ts_request(st, e["timestamp_request"], pdf)
        if why:
            return why
    if "sign_request" in e:
        why = _check_sign_request(st, e["sign_request"], pdf)
        if why:
            return why
    if "readback" in e:
        rb = resp["_readback"].get(i)
        if rb is None or rb.get("status") != "ok":
            return f"the library could not read its own output back: {rb}"
        why = sj.subset(e["readback"].get("expect", {}), rb["signatures"][-1] if rb.get("signatures") else {}, "readback")
        if why:
            return why
    if "hole" in e:
        why = _check_hole(st, e["hole"], pdf, prev)
        if why:
            return why
    if "hole_digest_equals_placeholder" in e:
        want = resp["steps"][e["hole_digest_equals_placeholder"]].get("digest")
        if st.get("hole_digest") != want:
            return f"ComputeDigest {st.get('hole_digest')} differs from the placeholder's digest {want}"
    if o.get("changed_only_in_hole"):
        sig = signatures(pdf)[-1]
        br = sig[1]["/ByteRange"]
        hs, he = br[1], br[2]
        if len(pdf) != len(prev) or pdf[:hs + 1] != prev[:hs + 1] or pdf[he - 1:] != prev[he - 1:]:
            return "bytes outside the /Contents hole changed"
        raw = pdf[hs + 1:he - 1]
        if raw != raw.upper():
            return "the filled hole is not upper-case hex"
        der = sigjudge.trim_der(bytes.fromhex(raw.decode()))
        if raw[2 * len(der):].strip(b"0"):
            return "the hole is not zero-padded after the CMS"
    return None


def _check_ts_request(st, want, pdf) -> str | None:
    reqs = st.get("timestamp_requests", [])
    if len(reqs) != want.get("count", 1):
        return f"{len(reqs)} time-stamp requests, expected {want.get('count', 1)}"
    q = reqs[0]
    r = sigjudge.openssl(["ts", "-query", "-in", "q.tsq", "-text"], {"q.tsq": bytes.fromhex(q["der"])})
    text = r.stdout.decode()
    if r.returncode:
        return f"the request DER is not a TimeStampReq: {r.stderr.decode()[:100]}"
    if want.get("hash") and want["hash"] not in text.lower():
        return f"the request does not use {want['hash']}"
    if "Certificate required: yes" not in text:
        return "the request does not ask for the certificate (certReq)"
    if not q["nonce"]:
        return "the request carries no nonce"
    if "Nonce:" not in text:
        return "the request DER has no nonce"
    # The imprint is the hash of the signature value (RFC 3161 and EN 319 122-1) or of the covered bytes for a document stamp.
    md = want.get("hash", "sha256")
    if "of" in want:
        which = want["of"]
        sig = signatures(pdf)[-1]
        rng = tuple(sig[1]["/ByteRange"])
        if which == "signature_value":
            der = sigjudge.trim_der(sigjudge.contents_of(pdf, rng))
            data = sigjudge.signature_value(der)
        else:
            a, b, c, d = rng
            data = pdf[a:a + b] + pdf[c:c + d]
        if q["imprint"] != hashlib.new(md, data).hexdigest():
            return f"the request imprint is not the {md} of the {which}"
    return None


def _check_sign_request(st, want, pdf) -> str | None:
    reqs = st.get("sign_requests", [])
    if len(reqs) != 1:
        return f"{len(reqs)} calls of the external signer"
    q = reqs[0]
    for k in ("key_type", "rsa_padding", "hash_algorithm"):
        if k in want and q[k].lower() != want[k]:
            return f"the signer was asked for {k} {q[k]!r}, expected {want[k]!r}"
    sig = signatures(pdf)[-1]
    der = sigjudge.trim_der(sigjudge.contents_of(pdf, tuple(sig[1]["/ByteRange"])))
    attrs = sigjudge.signed_attrs_der(der)
    md = q["hash_algorithm"].lower().replace("-", "")
    if attrs is None or hashlib.new(md, attrs).hexdigest() != q["hash"]:
        return "the hash given to the signer is not the digest of the DER signed attributes"
    return None


def _check_hole(st, want, pdf, prev) -> str | None:
    """The placeholder's report against the file: `<` at the start, `>` just before the end, a hole of 2*reserve+2 bytes of zeros,
    /ByteRange cutting out exactly it, SignedLength the whole file, and Digest the hash of everything but the hole."""
    hs, he, res = st["hole_start"], st["hole_end"], st["contents_reserve"]
    if pdf[hs:hs + 1] != b"<" or pdf[he - 1:he] != b">":
        return f"the hole {hs}..{he} is not `<`...`>`: {pdf[hs:hs + 1]!r} {pdf[he - 1:he]!r}"
    if he - hs != 2 * res + 2:
        return f"the hole is {he - hs} bytes, expected {2 * res + 2} for a reserve of {res}"
    if pdf[hs + 1:he - 1].strip(b"0"):
        return "the hole is not all zeros"
    if sigjudge.byte_ranges(pdf)[-1] != (0, hs, he, len(pdf) - he):
        return f"/ByteRange is {sigjudge.byte_ranges(pdf)[-1]}, expected {(0, hs, he, len(pdf) - he)}"
    if st["signed_length"] != len(pdf):
        return f"SignedLength {st['signed_length']} is not the file length {len(pdf)}"
    md = st["hash_algorithm"].lower()
    if hashlib.new(md, pdf[:hs] + pdf[he:]).hexdigest() != st["digest"]:
        return "Digest is not the hash of the file without the hole"
    return None
