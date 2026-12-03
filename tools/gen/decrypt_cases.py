"""Decryption cases: our plaintext files encrypted by a writer built from ISO 32000-2 7.6 (docs/suite-decrypt.md).

`crypto.py` implements the standard security handler (Algorithms 1 to 6, 2.A, 2.B, 8 to 10, 13) from the clauses.
Every file here is also read by qpdf with the passwords the case uses (`build.py --witness`), which is what proves the
writer; the expectation is the plaintext document, because the generator holds it.
"""

from __future__ import annotations

import hashlib
import struct
import zlib

from . import common, crypto
from .casegen import Spec
from .common import tags, WITNESS
from .pdfb import Doc, N, S, Ref, D, Rl, ser, stream_truth
from .repair_cases import strip

R_ENC = "ISO 32000-2 7.6.1 (encryption: general), 7.6.2 (the standard security handler)"
R_ALG = "ISO 32000-2 7.6.4 (standard security handler: Algorithms 1 to 13)"
R_CF = "ISO 32000-2 7.6.6 (crypt filters)"
R_PERM = "ISO 32000-2 7.6.4.2 (Table 22: user access permissions)"
R_AES = "ISO 32000-2 7.6.3 (general encryption algorithm), 7.6.4.3.2 (Algorithm 2.B)"

DEC_PROV = {
    "generator": "tools/gen/decrypt_cases.py with tools/gen/crypto.py: a plaintext document encrypted by the clauses of ISO 32000-2 7.6; "
                 "the expected objects are the plaintext",
    "witness": "qpdf 12.3.2 decrypts every file to the same objects with the case's password, and --show-encryption agrees on revision, key length, "
               "permissions and methods (build.py --witness)",
}

PERM_BITS = {"print": 4, "modify": 8, "copy": 16, "annotate": 32, "fill_forms": 256, "accessibility": 512, "assemble": 1024, "print_high": 2048}
P_NONE = -3904            # bits 7, 8 and 13 to 32 set, every permission bit clear (Table 22)
P_ALL = -4
ID0 = bytes.fromhex("5a1f0c3d9e8b7a6f5e4d3c2b1a090807")
ID1 = bytes.fromhex("0102030405060708090a0b0c0d0e0f10")
XMP = (b'<?xpacket begin="\xef\xbb\xbf" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
       b'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">'
       b'<dc:title><rdf:Alt><rdf:li xml:lang="x-default">Clear metadata</rdf:li></rdf:Alt></dc:title></rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?>')
CONTENT = b"BT /F1 12 Tf 72 700 Td (Encrypted page text) Tj ET\n" * 4
BINARY = bytes((i * 7 + 3) % 256 for i in range(300))
EMBEDDED = b"An embedded file: plain text that is encrypted with the document.\n" * 3


def pdfdoc_perm(p: int, *flags: str) -> int:
    for f in flags:
        p |= PERM_BITS[f]
    return p


class EDoc(Doc):
    """A document whose strings and streams are encrypted as they are written; the truth stays the plaintext."""

    def __init__(self, h: crypto.Handler, version: str = "1.7", eff: str | None = None, stream_methods: dict | None = None):
        super().__init__(version)
        self.h = h
        self.eff = eff                       # method for embedded file streams without a crypt filter of their own
        self.plain_objects: set[int] = set()
        # The method of the one named crypt filter the Encrypt dictionary defines.
        cf = h.stm if h.stm != "Identity" else (h.str if h.str != "Identity" else ("AESV3" if h.v == 5 else "AESV2"))
        self.named = {"Identity": "Identity", "StdCF": cf}   # crypt filter name -> method
        if stream_methods:
            self.named.update(stream_methods)

    def _enc(self, v, num, gen):
        if isinstance(v, list):
            return [self._enc(x, num, gen) for x in v]
        if isinstance(v, dict):
            (kind, body), = v.items()
            if kind == "string":
                return {"string": self.h.encrypt(bytes.fromhex(body), num, gen, self.h.str).hex()}
            if kind == "dict":
                return {"dict": {k: self._enc(x, num, gen) for k, x in body.items()}}
        return v

    def put(self, num, gen, value, body=None, sep=b"\n"):
        if body is None and value is not None and num not in self.plain_objects:
            body = ser(self._enc(value, num, gen))
        return super().put(num, gen, value, body=body, sep=sep)

    def stream_method(self, dict_body: dict, crypt_name: str | None) -> str:
        if crypt_name is not None:
            return self.named[crypt_name]
        if dict_body.get("Type") == N("Metadata") and not self.h.encrypt_metadata:
            return "Identity"
        if dict_body.get("Type") == N("EmbeddedFile") and self.eff is not None:
            return self.named[self.eff] if self.eff in self.named else self.eff
        return self.h.stm

    def put_stream(self, num, gen, dict_body, raw, decoded=None, filters=None, undecoded=None, length=None, crypt_name=None, **kw):
        method = self.stream_method(dict_body, crypt_name)
        enc_raw = self.h.encrypt(raw, num, gen, method)
        plain_decoded = raw if decoded is None else decoded
        enc_dict = {k: self._enc(v, num, gen) for k, v in dict_body.items()}
        off = super().put_stream(num, gen, enc_dict, enc_raw, plain_decoded, filters, undecoded, length=length, **kw)
        # The truth is what a reader makes of the stream after decryption: the plaintext bytes, with the dictionary as written.
        written = {**{k: v for k, v in dict_body.items() if v is not None}, "Length": len(enc_raw) if length is None else length}
        self.cur[num]["value"] = stream_truth(written, raw, plain_decoded, filters or [], undecoded)
        return off


def make_handler(kind: str, **kw) -> crypto.Handler:
    spec = {
        "rc4-40": dict(v=1, r=2, key_bits=40),
        "rc4-128": dict(v=2, r=3, key_bits=128),
        "v4-rc4": dict(v=4, r=4, key_bits=128, stm_method="RC4", str_method="RC4"),
        "aes-128": dict(v=4, r=4, key_bits=128, stm_method="AESV2", str_method="AESV2"),
        "aes-256-r5": dict(v=5, r=5, key_bits=256),
        "aes-256-r6": dict(v=5, r=6, key_bits=256),
    }[kind]
    spec = {**spec, **kw}
    spec.setdefault("p", P_ALL)
    spec.setdefault("id0", ID0)
    return crypto.Handler(**spec)


def encrypt_entries(h: crypto.Handler, *, eff: str | None = None, stm: str | None = None, strf: str | None = None, cf_names: dict | None = None) -> dict:
    """The Encrypt dictionary's entries for the handler, in the kit's canonical form."""
    e: dict = {"Filter": N("Standard"), "V": h.v, "R": h.r, "O": S(h.o), "U": S(h.u), "P": h.p}
    if h.v >= 2:
        e["Length"] = h.key_bits
    if h.v >= 4:
        def cfm(method):
            return {"RC4": "V2", "AESV2": "AESV2", "AESV3": "AESV3"}[method]
        name_to_method = {"StdCF": h.stm if h.stm != "Identity" else (h.str if h.str != "Identity" else "AESV2" if h.v == 4 else "AESV3")}
        cf = {n: D(CFM=N(cfm(m)), AuthEvent=N("DocOpen"), Length=(32 if m == "AESV3" else 16)) for n, m in name_to_method.items()}
        e["CF"] = D(**cf)
        e["StmF"] = N("Identity" if h.stm == "Identity" else "StdCF")
        e["StrF"] = N("Identity" if h.str == "Identity" else "StdCF")
        if eff:
            e["EFF"] = N(eff)
        if not h.encrypt_metadata:
            e["EncryptMetadata"] = False
    if h.v == 5:
        e.update({"OE": S(h.oe), "UE": S(h.ue), "Perms": S(h.perms)})
    return e


def build(h: crypto.Handler, *, xref="table", objstm=False, eff=None, encrypt_direct=False, version=None, gen_of_info=0, extra=None,
          revisions=1, no_id=False, named_extra: dict | None = None, mutate_entries=None) -> tuple[EDoc, bytes, dict]:
    """The standard document, encrypted. Returns the document (with its plaintext truth), the bytes and the Encrypt entries."""
    ver = version or ("2.0" if h.r == 6 else "1.7")
    d = EDoc(h, ver, eff=eff)
    ent = encrypt_entries(h, eff=eff)
    if mutate_entries:
        ent = mutate_entries(ent)
    if named_extra:
        ent = {**ent, **named_extra}
    d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2), Metadata=Ref(8)))
    d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3)], Count=1))
    d.put(3, 0, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 612, 792], Resources=D(), Contents=Ref(4)))
    flate = zlib.compress(CONTENT, 6)
    d.put_stream(4, 0, {"Filter": N("FlateDecode")}, flate, CONTENT, ["FlateDecode"])
    d.put(5, gen_of_info, D(Title=S("Encrypted title".encode()), Author=S(b"Zo\xeb Caf\xe9"), Keywords=[S(b"one"), S(b"two"), D(Deep=S(b"nested"))]))
    d.put(6, 0, D(Text=S(b"plain string"), List=[S(b"x"), S(b"yz"), 12, N("Nm")], Inner=D(Bin=S(bytes(range(40))), Num=Rl(1.5))))
    d.put_stream(7, 0, {"Subtype": N("Form")}, BINARY)
    d.put_stream(8, 0, {"Type": N("Metadata"), "Subtype": N("XML")}, XMP)
    d.put_stream(9, 0, {"Type": N("EmbeddedFile")}, EMBEDDED)
    if objstm:
        d.put_objstm(10, [(11, D(InStream=S(b"never encrypted twice"), N=1), None), (12, [S(b"abc"), 2], None)])
    if not encrypt_direct:
        d.plain_objects.add(13)
        d.put(13, 0, D(**ent))
    if extra:
        extra(d)
    ident = None if no_id else [S(ID0), S(ID1)]
    tr_extra = {"Encrypt": D(**ent)} if encrypt_direct else {"Encrypt": Ref(13)}
    if xref == "stream":
        d.xref_stream(14, info=5, ident=ident, extra=tr_extra)
    else:
        d.xref_table(info=5, ident=ident, extra=tr_extra)
        if revisions == 2:
            d.put(30, 0, D(Added=S(b"second revision"), Arr=[S(b"a")]))
            d.put(5, 0, D(Title=S(b"Updated title")))
            d.put_stream(31, 0, {}, b"stream of the second revision")
            d.xref_table(info=5, ident=ident, extra=tr_extra)
    return d, d.finish(), ent


def case(cid, d: EDoc, data: bytes, h: crypto.Handler, rows, refs, *, password=None, access="user", status="ok", category=None, strict=False,
         encryption=None, perms=True, objects=True, witness=True, extra_expect=None, args=None, drop=(), metadata=None, requires=(), wskip=()) -> Spec:
    a: dict = {}
    open_ = {}
    if password is not None:
        open_["password"] = password
    if open_:
        a["open"] = open_
    a.update(args or {})
    if status == "error":
        ex = {"status": "error", "category": category}
        spec = Spec(id=cid, suite="decrypt", refs=refs, expect=ex, args=a, op="inspect", files={"input.pdf": data}, tags=tags(*rows),
                    requires=["inspect"], provenance=dict(DEC_PROV))
        return spec
    hi = max(d.cur) + 3
    a["probe"] = [1, hi]
    last = d.revisions[-1]
    objs = strip(last["objects"], drop)
    ex = {"status": "ok", "encrypted": True, "objects": objs, "trailer": {"Root": Ref(1), "ID": [S(ID0), S(ID1)]} if "ID" in last["trailer"] else {"Root": Ref(1)}}
    ex["access"] = access
    if perms:
        ex["permissions"] = {k: bool(h.p & b) for k, b in PERM_BITS.items()}
    enc = {"version": h.v, "revision": h.r, "key_bits": h.key_bits if h.v >= 2 else 40, "encrypt_metadata": h.encrypt_metadata, "raw_permissions": h.p}
    if h.r >= 5:
        enc["perms_valid"] = True
    enc.update(encryption or {})
    enc = {k: v for k, v in enc.items() if v is not None}
    ex["encryption"] = enc
    if metadata is not None:
        a["metadata"] = True
        ex["metadata"] = metadata
    if extra_expect:
        ex.update(extra_expect)
    caps = ["inspect"] + (["inspect:metadata"] if a.get("metadata") else [])
    spec = Spec(id=cid, suite="decrypt", refs=refs, expect=ex, args=a, op="inspect", files={"input.pdf": data}, tags=tags(*rows), requires=caps, provenance=dict(DEC_PROV))
    if witness:
        WITNESS[cid] = {"pdf": data, "objects": [e for e in last["objects"] if e["number"] not in drop and e["number"] not in wskip], "probe": (1, hi), "password": password or "", "skip": wskip,
                        "encryption": {"revision": h.r, "p": (encryption or {}).get("raw_permissions", h.p), "v": h.v}}
    return spec


def cases() -> list[Spec]:
    out: list[Spec] = []
    add = out.append
    META = {"present": True, "bytes": len(XMP)}
    KINDS = [("rc4-40", "decrypt.rc4-40"), ("rc4-128", "decrypt.rc4-128"), ("v4-rc4", "decrypt.rc4-128"), ("aes-128", "decrypt.aes-128"),
             ("aes-256-r5", "decrypt.aes-256.r5"), ("aes-256-r6", "decrypt.aes-256.r6")]
    CIPHER = {"rc4-40": "rc4", "rc4-128": "rc4", "v4-rc4": "rc4", "aes-128": "aes128", "aes-256-r5": "aes256", "aes-256-r6": "aes256"}

    def cipher_expect(kind):
        return {"cipher": CIPHER[kind]}

    # ---- every revision, with each password ---------------------------------------------------------------------------
    for kind, row in KINDS:
        base = f"own:decrypt/{kind}"
        h = make_handler(kind, user_pw=b"user", owner_pw=b"owner")
        d, data, _ = build(h)
        common_rows = [row, "open.password"]
        refs = [R_ENC, R_ALG if h.r < 5 else R_AES]
        add(case(f"{base}/user-password", d, data, h, common_rows + ["decrypt.password.user", "decrypt.info", "decrypt.permissions"], refs, password="user", access="user",
                 encryption=cipher_expect(kind), metadata=META))
        add(case(f"{base}/owner-password", d, data, h, common_rows + ["decrypt.password.owner"], refs, password="owner", access="owner"))
        add(case(f"{base}/wrong-password", d, data, h, ["decrypt.password.wrong", "open.error.password", row], refs, password="wrong", status="error", category="password"))
        add(case(f"{base}/missing-password", d, data, h, ["decrypt.password.wrong", "open.error.password", row], refs, password=None, status="error", category="password"))
        add(case(f"{base}/wrong-password-with-the-right-prefix", d, data, h, ["decrypt.password.wrong", "open.error.password"], refs, password="use", status="error", category="password"))
        # An empty user password opens the file with no password at all.
        h0 = make_handler(kind, user_pw=b"", owner_pw=b"owner")
        d0, data0, _ = build(h0)
        add(case(f"{base}/empty-user-password", d0, data0, h0, common_rows + ["decrypt.password.user"], refs, password=None, access="user"))
        add(case(f"{base}/empty-user-password-given-as-empty-string", d0, data0, h0, common_rows, refs, password="", access="user"))
        add(case(f"{base}/empty-user-password-owner-password-given", d0, data0, h0, common_rows + ["decrypt.password.owner"], refs, password="owner", access="owner"))
        # Both passwords the same: the user password is matched first.
        hs = make_handler(kind, user_pw=b"same", owner_pw=b"same")
        ds, datas, _ = build(hs)
        add(case(f"{base}/user-and-owner-password-equal", ds, datas, hs, common_rows + ["decrypt.password.user"], refs, password="same", access="user"))
        # Compressed objects and a cross-reference stream.
        dx, datax, _ = build(h, xref="stream", objstm=True, version="1.7" if h.r != 6 else "2.0")
        add(case(f"{base}/object-stream-and-xref-stream", dx, datax, h, ["decrypt.objstm", row], [R_ENC, "ISO 32000-2 7.5.7 (object streams): strings inside an object stream are not encrypted separately; 7.5.8 (cross-reference streams) are never encrypted"],
                 password="user", drop=(), ))
        dd, datad, _ = build(h, xref="stream", objstm=True, encrypt_direct=True)
        add(case(f"{base}/encrypt-dictionary-direct-in-the-trailer", dd, datad, h, ["decrypt.objstm", "decrypt.info"], [R_ENC + ": the trailer's /Encrypt may be a direct dictionary"], password="user"))
        # Generation numbers other than zero enter the object key (Algorithm 1).
        if h.r < 5:
            dg = EDoc(h, "1.7")
            dg2, datag, _ = build(h, extra=lambda d: d.put(20, 7, D(Gen=S(b"seven"), N=7)))
            add(case(f"{base}/nonzero-generation", dg2, datag, h, [row, "decrypt.objstm"], [R_ALG + " (Algorithm 1: the object and generation numbers are part of the key)"], password="user"))
        # A second revision encrypted with the same key.
        def second(d):
            pass
    from . import decrypt_more
    return out + decrypt_more.cases()
