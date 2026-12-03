"""Signed base documents for the `sign` suite, made with openssl (tools/gen/sign_make.py runs `make`).

Everything here is built from bytes: a small document (an unsigned text field, a second field, a text annotation), then
signing revisions whose `/Contents` is a detached CMS made by `openssl cms -sign` over the byte range of ISO 32000-2
12.8.1. A clock shim (tools/gen/fake_time.c) fixes the signing and time-stamp times, so a fixture can be signed in 2019
or 2024 whatever the date today is. `append_update` adds a plain incremental update with no signing, which is what the
case generator needs to build the "changes after signing" and attack files from a stored fixture without any key.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
PKI = KIT / "suites" / "sign" / "pki"
DATA = Path(__file__).resolve().parent / "data" / "sign"
SHIM = Path(os.environ.get("KIT_FAKE_TIME", "")) if os.environ.get("KIT_FAKE_TIME") else Path(os.environ.get("TMPDIR", "/tmp")) / "fake_time.so"
T2024 = 1717243200          # 2024-06-01T12:00:00Z
T2019 = 1559390400          # 2019-06-01T12:00:00Z
T2090 = 3822854400          # 2090-06-01T12:00:00Z
RESERVE = 5000              # bytes of /Contents unless a fixture says otherwise

# -- DER ----------------------------------------------------------------------------------------------------------


def tlv(tag: int, body: bytes) -> bytes:
    n = len(body)
    if n < 0x80:
        ln = bytes([n])
    else:
        b = n.to_bytes((n.bit_length() + 7) // 8, "big")
        ln = bytes([0x80 | len(b)]) + b
    return bytes([tag]) + ln + body


def read(buf: bytes, off: int = 0):
    """(tag, content start, content end) of the element at `off`."""
    tag, first = buf[off], buf[off + 1]
    if first < 0x80:
        return tag, off + 2, off + 2 + first
    k = first & 0x7F
    n = int.from_bytes(buf[off + 2:off + 2 + k], "big")
    return tag, off + 2 + k, off + 2 + k + n


def children(buf: bytes, start: int, end: int):
    out, p = [], start
    while p < end:
        tag, cs, ce = read(buf, p)
        out.append((tag, p, cs, ce))
        p = ce
    return out


def _signer_info(cms: bytes):
    _, cs, ce = read(cms, 0)
    a0 = children(cms, cs, ce)[1]
    _, sds, sde = read(cms, a0[2])
    si_set = children(cms, sds, sde)[-1]
    si = children(cms, si_set[2], si_set[3])[0]
    return cs, a0, sds, si_set, si


def add_unsigned_attr(cms: bytes, oid_der: bytes, value: bytes) -> bytes:
    """Append an unsigned attribute to the first SignerInfo of a CMS SignedData (RFC 5652 5.3)."""
    cs, a0, sds, si_set, si = _signer_info(cms)
    attr = tlv(0x30, oid_der + tlv(0x31, value))
    new_si = tlv(0x30, cms[si[2]:si[3]] + tlv(0xA1, attr))
    new_sd = tlv(0x30, cms[sds:si_set[1]] + tlv(0x31, new_si))
    return tlv(0x30, cms[cs:a0[1]] + tlv(0xA0, new_sd))


def signature_value(cms: bytes) -> bytes:
    _, _, _, _, si = _signer_info(cms)
    last = children(cms, si[2], si[3])[-1]
    assert last[0] == 0x04
    return cms[last[2]:last[3]]


OID_TS_ATTR = bytes.fromhex("060b2a864886f70d010910020e")      # id-aa-signatureTimeStampToken

# -- openssl ------------------------------------------------------------------------------------------------------


def run(args, env_time: int | None = None) -> bytes:
    env = dict(os.environ)
    if env_time is not None:
        env["FAKE_TIME"] = str(env_time)
        env["LD_PRELOAD"] = str(SHIM)
    r = subprocess.run([str(a) for a in args], capture_output=True, env=env)
    if r.returncode:
        raise SystemExit(f"{' '.join(map(str, args))}\n{r.stderr.decode()[-500:]}")
    return r.stdout


_cache: dict = {}


def leaf_files(name: str) -> tuple[Path, Path]:
    """The certificate and private key of a PKI leaf as PEM files in a temporary directory."""
    if name not in _cache:
        d = Path(tempfile.mkdtemp(dir=os.environ.get("TMPDIR")))
        crt, key = d / "c.pem", d / "k.pem"
        crt.write_bytes(run(["openssl", "pkcs12", "-in", PKI / f"{name}.p12", "-passin", "pass:kit", "-nokeys", "-clcerts"]))
        key.write_bytes(run(["openssl", "pkcs12", "-in", PKI / f"{name}.p12", "-passin", "pass:kit", "-nocerts", "-nodes"]))
        _cache[name] = (crt, key)
    return _cache[name]


def cms_sign(content: bytes, who: str, md="sha256", pss=False, cades=False, signing_time=True, extra=(), nodetach=False,
             at=T2024, econtent: str | None = None) -> bytes:
    crt, key = leaf_files(who)
    d = crt.parent
    (d / "content.bin").write_bytes(content)
    args = ["openssl", "cms", "-sign", "-binary", "-in", d / "content.bin", "-signer", crt, "-inkey", key,
            "-outform", "DER", "-md", md, "-nosmimecap"]
    if not signing_time:
        args.append("-no_signing_time")
    if cades:
        args.append("-cades")
    if pss:
        args += ["-keyopt", "rsa_padding_mode:pss", "-keyopt", "rsa_pss_saltlen:-1"]
    if nodetach:
        args.append("-nodetach")
    if econtent:
        args += ["-econtent_type", econtent]
    if extra:
        bundle = d / "extra.pem"
        bundle.write_bytes(b"".join((PKI / f"{e}.pem").read_bytes() for e in extra))
        args += ["-certfile", bundle]
    return run(args, at)


def ts_token(imprint: bytes, md="sha256", tsa="tsa", at=T2024, nonce=True) -> bytes:
    """An RFC 3161 token (a CMS SignedData holding a TSTInfo) from `openssl ts` for a message imprint."""
    crt, key = leaf_files(tsa)
    d = crt.parent
    (d / "serial").write_text("0001\n")
    (d / "tsa.cnf").write_text(f"[tsa]\ndefault_tsa = t\n[t]\nserial = {d}/serial\ncrypto_device = builtin\nsigner_digest = sha256\n"
                               "default_policy = 1.2.3.4.1\nother_policies = 1.2.3.4.1\ndigests = sha1, sha256, sha384, sha512\n"
                               "accuracy = secs:1\nordering = no\ntsa_name = no\ness_cert_id_chain = no\ness_cert_id_alg = sha256\n")
    (d / "chain.pem").write_bytes((PKI / ("root2.pem" if tsa == "tsa-r2" else "inter.pem")).read_bytes()
                                    + (b"" if tsa == "tsa-r2" else (PKI / "root.pem").read_bytes()))
    q = ["openssl", "ts", "-query", "-digest", imprint.hex(), f"-{md}", "-cert", "-out", d / "q.tsq"]
    if not nonce:
        q.insert(2, "-no_nonce")
    run(q, at)
    run(["openssl", "ts", "-reply", "-queryfile", d / "q.tsq", "-signer", crt, "-inkey", key, "-chain", d / "chain.pem",
         "-config", d / "tsa.cnf", "-token_out", "-out", d / "t.tk"], at)
    return (d / "t.tk").read_bytes()


_HASH_OID = {"sha1": "06052b0e03021a", "sha256": "0609608648016503040201", "sha384": "0609608648016503040202",
             "sha512": "0609608648016503040203"}


def ts_token_manual(imprint: bytes, md: str, tsa: str, at: int) -> bytes:
    """A token whose TSTInfo we write ourselves and have the named certificate sign: `openssl ts` refuses a signer without
    the time-stamping purpose, and the verifier must be shown such a token."""
    algid = tlv(0x30, bytes.fromhex(_HASH_OID[md]) + b"\x05\x00")
    gen = time.strftime("%Y%m%d%H%M%SZ", time.gmtime(at)).encode()
    tst = tlv(0x30, tlv(0x02, b"\x01") + bytes.fromhex("06032a0301") + tlv(0x30, algid + tlv(0x04, imprint)) + tlv(0x02, b"\x01")
              + tlv(0x18, gen))
    return cms_sign(tst, tsa, nodetach=True, signing_time=False, extra=("inter", "root"), at=at,
                    econtent="1.2.840.113549.1.9.16.1.4")


# -- the document -------------------------------------------------------------------------------------------------

def pdfdate(t: int) -> str:
    return time.strftime("D:%Y%m%d%H%M%SZ", time.gmtime(t))


def page(annots: bytes) -> bytes:
    return (b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>/Annots["
            + annots + b"]>>")


def acroform(fields: bytes, sigflags: int | None = None) -> bytes:
    return b"<</Fields[" + fields + b"]" + (b"/SigFlags %d" % sigflags if sigflags is not None else b"") + b"/DA(/F1 0 Tf 0 g)>>"


def catalog(perms: bytes = b"") -> bytes:
    return b"<</Type/Catalog/Pages 2 0 R/AcroForm 6 0 R" + perms + b">>"


def base_objects() -> dict[int, bytes]:
    c = b"BT /F1 12 Tf 20 150 Td (Signed document) Tj ET"
    return {
        1: catalog(),
        2: b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        3: page(b"7 0 R 9 0 R 10 0 R"),
        4: b"<</Length %d>>\nstream\n" % len(c) + c + b"\nendstream",
        5: b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
        6: acroform(b"7 0 R 10 0 R"),
        7: b"<</Type/Annot/Subtype/Widget/FT/Tx/T(Name)/V(Alice)/Rect[20 100 120 120]/F 4/P 3 0 R>>",
        8: b"<</Title(Signed fixture)>>",
        9: b"<</Type/Annot/Subtype/Text/Rect[150 150 170 170]/Contents(Note)/F 4/P 3 0 R>>",
        10: b"<</Type/Annot/Subtype/Widget/FT/Tx/T(City)/V(Paris)/Rect[20 60 120 80]/F 4/P 3 0 R>>",
    }


class File:
    """A PDF being built revision by revision from object bodies."""

    def __init__(self, buf: bytes | None = None):
        self.buf = bytearray(buf if buf is not None else b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
        self.last_xref: int | None = None
        self.size = 0
        if buf is not None:
            self.last_xref = int(re.findall(rb"startxref\s+(\d+)", buf)[-1])
            self.size = int(re.findall(rb"/Size (\d+)", buf)[-1])

    def revision(self, objs: dict[int, bytes], free: tuple = (), root=1, info=8) -> None:
        offs = {}
        for n in sorted(objs):
            offs[n] = len(self.buf)
            self.buf += b"%d 0 obj\n" % n + objs[n] + b"\nendobj\n"
        self.size = max(self.size, max(list(objs) + list(free)) + 1)
        x = len(self.buf)
        ent = {n: b"%010d 00000 n \n" % o for n, o in offs.items()}
        for n in free:
            ent[n] = b"0000000000 00001 f \n"
        out = b"xref\n"
        if self.last_xref is None:
            out += b"0 1\n0000000000 65535 f \n"
        runs: list[list[int]] = []
        for n in sorted(ent):
            if runs and n == runs[-1][-1] + 1:
                runs[-1].append(n)
            else:
                runs.append([n])
        for r in runs:
            out += b"%d %d\n" % (r[0], len(r)) + b"".join(ent[n] for n in r)
        prev = b"/Prev %d" % self.last_xref if self.last_xref is not None else b""
        out += (b"trailer\n<</Size %d/Root %d 0 R/Info %d 0 R%s/ID[<00112233445566778899AABBCCDDEEFF><00112233445566778899AABBCCDDEEFF>]>>\n"
                % (self.size, root, info, prev))
        out += b"startxref\n%d\n%%%%EOF\n" % x
        self.buf += out
        self.last_xref = x


def append_update(pdf: bytes, objs: dict[int, bytes], free: tuple = ()) -> bytes:
    """A plain incremental update of a file written here: the given objects, a new table, a trailer with /Prev."""
    f = File(pdf)
    f.revision(objs, free)
    return bytes(f.buf)


# -- signing --------------------------------------------------------------------------------------------------------

PLACE = b"[0 %-10d %-10d %-10d]" % (0, 0, 0)


def sig_dict(subfilter: str, reserve: int, *, name="Kit Signer", reason=None, location=None, contact=None, when: int = T2024,
             reference: bytes = b"", doc_ts: bool = False) -> bytes:
    d = b"<<" + (b"/Type/DocTimeStamp" if doc_ts else b"/Type/Sig") + b"/Filter/Adobe.PPKLite/SubFilter/" + subfilter.encode()
    d += b"/ByteRange" + PLACE + b"/Contents<" + b"0" * (2 * reserve) + b">"
    if not doc_ts:
        d += b"/M(" + pdfdate(when).encode() + b")"
        for k, v in (("Name", name), ("Reason", reason), ("Location", location), ("ContactInfo", contact)):
            if v:
                d += b"/" + k.encode() + b"(" + v.encode() + b")"
    return d + reference + b">>"


def patch_signature(f: File, make_cms, reserve: int) -> None:
    """Fill the newest signature's /ByteRange and /Contents (the hole is cut out of the bytes the CMS covers)."""
    buf = f.buf
    start = buf.rindex(b"/Contents<") + len(b"/Contents")
    end = start + 1 + 2 * reserve + 1
    br = b"[%d %-10d %-10d %-10d]" % (0, start, end, len(buf) - end)
    j = buf.rindex(PLACE)
    assert len(br) == len(PLACE)
    buf[j:j + len(br)] = br
    cms = make_cms(bytes(buf[:start]) + bytes(buf[end:]))
    assert len(cms) <= reserve, (len(cms), reserve)
    buf[start + 1:start + 1 + 2 * len(cms)] = cms.hex().upper().encode()


def lists_of(pdf: bytes) -> tuple[bytes, bytes, bytes]:
    """(page /Annots, form /Fields, catalog /Perms-or-empty) as of the newest revision of a fixture."""
    def newest(n: int) -> bytes:
        return re.findall(rb"(?<![0-9])%d 0 obj\n(.*?)\nendobj" % n, pdf, re.S)[-1]
    ann = re.search(rb"/Annots\[([^\]]*)\]", newest(3)).group(1)
    fld = re.search(rb"/Fields\[([^\]]*)\]", newest(6)).group(1)
    cat = newest(1)
    m = re.search(rb"/Perms<<[^>]*>>", cat)
    return ann, fld, m.group(0) if m else b""


def sign_revision(f: File, n_sig: int, n_field: int, *, field_name: str, make_cms, subfilter="adbe.pkcs7.detached",
                  reserve=RESERVE, certify: int | None = None, lock: bytes = b"", fieldmdp: bytes = b"", doc_ts=False, **kw) -> None:
    ann, fld, perms = lists_of(bytes(f.buf))
    reference = b""
    if certify is not None:
        reference = (b"/Reference[<</Type/SigRef/TransformMethod/DocMDP/TransformParams<</Type/TransformParams/P %d/V/1.2>>>>]"
                     % certify)
        perms = b"/Perms<</DocMDP %d 0 R>>" % n_sig
    if fieldmdp:
        reference = b"/Reference[" + fieldmdp + b"]"
    objs = {
        n_sig: sig_dict(subfilter, reserve, reference=reference, doc_ts=doc_ts, **kw),
        n_field: (b"<</Type/Annot/Subtype/Widget/FT/Sig/T(" + field_name.encode() + b")/Rect[0 0 0 0]/F 132/P 3 0 R/V %d 0 R" % n_sig
                  + lock + b">>"),
        1: catalog(perms),
        3: page(ann + b" %d 0 R" % n_field),
        6: acroform(fld + b" %d 0 R" % n_field, 3),
    }
    f.revision(objs)
    patch_signature(f, make_cms, reserve)


def make_signed(who="rsa", md="sha256", pss=False, cades=False, subfilter=None, at=T2024, extra=("inter",), ts: str | None = None,
                certify=None, lock=b"", fieldmdp=b"", legacy=None, reserve=RESERVE, ts_md="sha256", base: bytes | None = None,
                nums=(11, 12), field_name="Signature1", signing_time=None, **kw) -> bytes:
    """One signature in a new revision, on a fresh document or on `base`."""
    if base is None:
        f = File()
        f.revision(base_objects())
    else:
        f = File(base)
    sf = subfilter or ("ETSI.CAdES.detached" if cades else "adbe.pkcs7.detached")
    if ts:
        reserve = max(reserve, 10000)

    def build(covered: bytes) -> bytes:
        if legacy == "x509":      # adbe.x509.rsa_sha1: the value is a bare signature (an OCTET STRING), the certificate is /Cert
            return tlv(0x04, bytes(range(256)))
        if legacy == "sha1":      # adbe.pkcs7.sha1: the signed content is the SHA-1 digest of the ranges
            return cms_sign(hashlib.sha1(covered).digest(), who, md="sha1", extra=extra, nodetach=True, at=at)
        cms = cms_sign(covered, who, md=md, pss=pss, cades=cades, signing_time=(not cades) if signing_time is None else signing_time,
                       extra=extra, at=at)
        if ts:
            imprint = hashlib.new(ts_md, signature_value(cms)).digest()
            tok = (ts_token_manual(imprint, ts_md, ts, at) if ts == "tsa-bad" else ts_token(imprint, md=ts_md, tsa=ts, at=at))
            cms = add_unsigned_attr(cms, OID_TS_ATTR, tok)
        return cms

    sign_revision(f, nums[0], nums[1], field_name=field_name, make_cms=build, subfilter=sf, certify=certify, lock=lock,
                  fieldmdp=fieldmdp, reserve=reserve, when=at, **kw)
    return bytes(f.buf)


def add_doc_timestamp(pdf: bytes, nums=(15, 16), name="Timestamp1", md="sha256", tsa="tsa", at=T2024, wrong_imprint=False) -> bytes:
    f = File(pdf)

    def build(covered):
        return ts_token(hashlib.new(md, b"other" if wrong_imprint else covered).digest(), md=md, tsa=tsa, at=at)

    sign_revision(f, nums[0], nums[1], field_name=name, make_cms=build, subfilter="ETSI.RFC3161", doc_ts=True, reserve=9000)
    return bytes(f.buf)


def make() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    for p in DATA.glob("*.pdf"):
        p.unlink()
    from . import sign_fixture_list
    for name, data in sign_fixture_list.build_all().items():
        (DATA / f"{name}.pdf").write_bytes(data)
    print(f"{len(list(DATA.glob('*.pdf')))} fixtures in {DATA}")
