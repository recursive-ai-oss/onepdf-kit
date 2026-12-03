"""More decryption cases: key lengths, permissions, metadata, crypt filters, password encoding, damaged handlers."""

from __future__ import annotations

import unicodedata

from . import crypto
from .casegen import Spec
from .decrypt_cases import (EDoc, make_handler, build, case, encrypt_entries, PERM_BITS, P_NONE, P_ALL, XMP, R_ENC, R_ALG, R_CF, R_PERM, R_AES,
                            BINARY, EMBEDDED, ID0, ID1)
from .pdfb import N, S, Ref, D, Rl, ser


CAT_KEY = ["encryption", "password"]   # damage that only shows as a key that opens nothing


def cases() -> list[Spec]:
    out: list[Spec] = []
    add = out.append
    META = {"present": True, "bytes": len(XMP)}

    # ---- decrypt.rc4-128: key lengths 40 to 128 in steps of 8 --------------------------------------------------------
    for bits in (40, 48, 56, 64, 72, 80, 96, 104, 112, 128):
        h = make_handler("rc4-128", key_bits=bits, user_pw=b"user", owner_pw=b"owner")
        d, data, _ = build(h)
        add(case(f"own:decrypt/rc4-128/key-length-{bits}", d, data, h, ["decrypt.rc4-128", "decrypt.info"], [R_ENC, R_ALG + " (Algorithm 2: the key is the first n bytes of the digest)"], password="user",
                 encryption={"cipher": "rc4"}))
    # Revision 3 with a 40-bit key, and revision 2 given a password in 8 bits.
    # ---- decrypt.permissions: the bits as data -----------------------------------------------------------------------
    flags = sorted(PERM_BITS)
    for kind, nm in (("rc4-128", "rc4-128"), ("aes-256-r6", "aes-256-r6")):
        row = "decrypt.rc4-128" if kind == "rc4-128" else "decrypt.aes-256.r6"
        for label, p in [("none", P_NONE), ("all", P_ALL)] + [(f"only-{f.replace('_', '-')}", P_NONE | PERM_BITS[f]) for f in flags]:
            h = make_handler(kind, p=p, user_pw=b"user", owner_pw=b"owner")
            d, data, _ = build(h)
            add(case(f"own:decrypt/permissions/{nm}-{label}", d, data, h, ["decrypt.permissions", "decrypt.info", row], [R_PERM, "ISO 32000-2 7.6.4.2 (the /P entry is a signed 32-bit integer)"], password="user", witness=label != "only-print-high"))
    # The owner password gives owner access, and the flags are still only reported.
    h = make_handler("aes-128", p=P_NONE, user_pw=b"user", owner_pw=b"owner")
    d, data, _ = build(h)
    add(case("own:decrypt/permissions/owner-access-with-no-flags-set", d, data, h, ["decrypt.permissions", "decrypt.password.owner"], [R_PERM, "onepdf-csharp docs: permissions are reported, never enforced"],
             password="owner", access="owner"))
    # A P value written as an unsigned 32-bit number in the file (a common writer habit) reads as the same bits.
    h = make_handler("rc4-128", p=P_NONE | 4 | 2048, user_pw=b"user")
    d, data, ent = build(h)
    unsigned = (P_NONE | 4 | 2048) & 0xFFFFFFFF
    data2 = data.replace(b"/P %d" % h.p, b"/P %d" % unsigned)
    assert data2 != data
    d2 = d
    for e in d2.revisions[-1]["objects"]:
        if e["number"] == 13:
            e["value"]["dict"]["P"] = unsigned
    add(case("own:decrypt/permissions/p-written-as-unsigned", d2, data2, h, ["decrypt.permissions", "decrypt.info"], [R_PERM + ": a reader takes the low 32 bits (qpdf and every viewer accept the unsigned spelling)"],
             password="user", witness=False, encryption={"raw_permissions": h.p}))

    # ---- decrypt.metadata ----------------------------------------------------------------------------------------------
    for kind, row in (("v4-rc4", "decrypt.rc4-128"), ("aes-128", "decrypt.aes-128"), ("aes-256-r6", "decrypt.aes-256.r6"), ("aes-256-r5", "decrypt.aes-256.r5")):
        h = make_handler(kind, encrypt_metadata=False, user_pw=b"user")
        d, data, _ = build(h)
        add(case(f"own:decrypt/metadata/{kind}-clear", d, data, h, ["decrypt.metadata", row, "decrypt.info"], [R_ENC + ": /EncryptMetadata false leaves the document-level metadata stream clear (Table 20)"],
                 password="user", metadata=META, encryption={"encrypt_metadata": False}))
        h = make_handler(kind, encrypt_metadata=True, user_pw=b"user")
        d, data, _ = build(h)
        add(case(f"own:decrypt/metadata/{kind}-encrypted", d, data, h, ["decrypt.metadata", row], [R_ENC + ": metadata streams are encrypted like every other stream when /EncryptMetadata is true"],
                 password="user", metadata=META, encryption={"encrypt_metadata": True}))
    # Metadata clear and an explicit Identity crypt filter on the stream, as the standard recommends.
    h = make_handler("aes-128", encrypt_metadata=False, user_pw=b"user")

    def explicit_identity(d):
        d.put_stream(20, 0, {"Type": N("Metadata"), "Subtype": N("XML"), "Filter": [N("Crypt")], "DecodeParms": [D(Type=N("CryptFilterDecodeParms"), Name=N("Identity"))]},
                     XMP, XMP, ["Crypt"], crypt_name="Identity")
    d, data, _ = build(h, extra=explicit_identity)
    add(case("own:decrypt/metadata/clear-with-explicit-identity-filter", d, data, h, ["decrypt.metadata", "filters.crypt"], [R_CF + ": the Identity crypt filter leaves a stream as stored"], password="user"))

    # ---- decrypt.cryptfilters and filters.crypt ---------------------------------------------------------------------------
    cf_rows = ["decrypt.cryptfilters", "decrypt.aes-128"]
    for label, kw, why in (("stream-filter-identity", dict(stm_method="Identity"), "/StmF /Identity leaves streams clear while /StrF encrypts strings"),
                           ("string-filter-identity", dict(str_method="Identity"), "/StrF /Identity leaves strings clear while /StmF encrypts streams")):
        h = make_handler("aes-128", user_pw=b"user", **kw)
        d, data, _ = build(h)
        add(case(f"own:decrypt/crypt-filters/{label}", d, data, h, cf_rows, [R_CF + ": " + why], password="user"))
    for kind, row in (("aes-256-r6", "decrypt.aes-256.r6"), ("v4-rc4", "decrypt.rc4-128")):
        for label, kw in (("stream-filter-identity", dict(stm_method="Identity")), ("string-filter-identity", dict(str_method="Identity"))):
            h = make_handler(kind, user_pw=b"user", **kw)
            d, data, _ = build(h)
            add(case(f"own:decrypt/crypt-filters/{kind}-{label}", d, data, h, ["decrypt.cryptfilters", row], [R_CF], password="user", encryption={"key_bits": None}))
    # EFF: embedded file streams use their own crypt filter.
    h = make_handler("aes-128", user_pw=b"user")
    d, data, _ = build(h, eff="Identity")
    add(case("own:decrypt/crypt-filters/eff-identity-leaves-embedded-files-clear", d, data, h, cf_rows, [R_CF + ": /EFF names the crypt filter for embedded file streams"], password="user", wskip=(9,)))
    h = make_handler("aes-128", user_pw=b"user", stm_method="Identity")
    d, data, _ = build(h, eff="StdCF")
    add(case("own:decrypt/crypt-filters/eff-stdcf-encrypts-embedded-files-only", d, data, h, cf_rows, [R_CF + ": /EFF names the crypt filter for embedded file streams"], password="user", wskip=(9,), encryption={"key_bits": None}))
    h = make_handler("aes-256-r6", user_pw=b"user")
    d, data, _ = build(h, eff="Identity")
    add(case("own:decrypt/crypt-filters/eff-identity-r6", d, data, h, ["decrypt.cryptfilters", "decrypt.aes-256.r6"], [R_CF], password="user", wskip=(9,), encryption={"key_bits": None}))

    payload = b"stream data of a crypt-filter case " * 6

    def crypt_streams(d):
        d.put_stream(20, 0, {"Filter": N("Crypt"), "DecodeParms": D(Type=N("CryptFilterDecodeParms"), Name=N("Identity"))}, payload, payload, ["Crypt"], crypt_name="Identity")
        d.put_stream(21, 0, {"Filter": N("Crypt"), "DecodeParms": D(Type=N("CryptFilterDecodeParms"), Name=N("StdCF"))}, payload, payload, ["Crypt"], crypt_name="StdCF")
        d.put_stream(22, 0, {"Filter": N("Crypt")}, payload, payload, ["Crypt"], crypt_name="Identity")
        import zlib
        z = zlib.compress(payload)
        d.put_stream(23, 0, {"Filter": [N("Crypt"), N("FlateDecode")], "DecodeParms": [D(Name=N("Identity")), None]}, z, payload, ["Crypt", "FlateDecode"], crypt_name="Identity")

    for kind, row in (("aes-128", "decrypt.aes-128"), ("v4-rc4", "decrypt.rc4-128"), ("aes-256-r6", "decrypt.aes-256.r6")):
        h = make_handler(kind, user_pw=b"user")
        d, data, _ = build(h, extra=crypt_streams)
        add(case(f"own:decrypt/crypt-filters/per-stream-crypt-filter-{kind}", d, data, h, ["decrypt.cryptfilters", "filters.crypt", row],
                 [R_CF + ": a stream's own /Crypt filter names the handler; Identity (also the default name) leaves the data as stored", "ISO 32000-2 7.4.10 (Crypt filter)"], password="user", wskip=(22,)))

    # ---- decrypt.password.encoding -------------------------------------------------------------------------------------------
    for pw_text, label in (("p\u00e4ssw\u00f6rd", "latin-1-umlauts"), ("caf\u00e9", "latin-1-accent")):
        h = make_handler("rc4-128", user_pw=pw_text.encode("latin-1"), owner_pw=b"owner")
        d, data, _ = build(h)
        add(case(f"own:decrypt/password-encoding/rc4-128-{label}", d, data, h, ["decrypt.password.encoding", "decrypt.rc4-128"], [R_ALG + " (Algorithm 2: the password is PDFDocEncoding, which equals Latin-1 for these characters)"],
                 password=pw_text))
        h = make_handler("aes-128", user_pw=pw_text.encode("latin-1"), owner_pw=b"owner")
        d, data, _ = build(h)
        add(case(f"own:decrypt/password-encoding/aes-128-{label}", d, data, h, ["decrypt.password.encoding", "decrypt.aes-128"], [R_ALG], password=pw_text))
    for pw_text, label in (("p\u00e4ssw\u00f6rd", "umlauts"), ("\u30d1\u30b9\u30ef\u30fc\u30c9", "japanese"), ("\U0001f512key", "outside-the-bmp")):
        for kind, row in (("aes-256-r6", "decrypt.aes-256.r6"), ("aes-256-r5", "decrypt.aes-256.r5")):
            h = make_handler(kind, user_pw=pw_text.encode("utf-8"), owner_pw=b"owner")
            d, data, _ = build(h)
            add(case(f"own:decrypt/password-encoding/{kind}-utf8-{label}", d, data, h, ["decrypt.password.encoding", row], [R_AES + ": the password is UTF-8"], password=pw_text))
    # A password longer than 32 bytes counts only for its first 32 bytes before revision 5 (Algorithm 2 step a).
    long_pw = "a" * 32
    h = make_handler("rc4-128", user_pw=(long_pw + "tail-that-is-ignored").encode(), owner_pw=b"owner")
    d, data, _ = build(h)
    add(case("own:decrypt/password-encoding/rc4-128-only-32-bytes-count", d, data, h, ["decrypt.password.encoding", "decrypt.rc4-128"], [R_ALG + " (Algorithm 2 step a: pad or truncate to 32 bytes)"], password=long_pw + "other-tail"))
    # From revision 5 on, 127 bytes of UTF-8 count (Algorithm 2.A).
    for kind, row in (("aes-256-r6", "decrypt.aes-256.r6"), ("aes-256-r5", "decrypt.aes-256.r5")):
        pw = "k" * 127
        h = make_handler(kind, user_pw=(pw + "tail").encode(), owner_pw=b"owner")
        d, data, _ = build(h)
        add(case(f"own:decrypt/password-encoding/{kind}-only-127-bytes-count", d, data, h, ["decrypt.password.encoding", row], [R_AES + ": the password is truncated to 127 bytes"], password=pw + "different"))
        # 126 bytes of ASCII and a two-byte character: the character is cut, because the 127-byte cut falls inside it.
        pw = "k" * 126 + "\u00e9"
        h = make_handler(kind, user_pw=pw.encode("utf-8")[:127], owner_pw=b"owner")
        d, data, _ = build(h)
        add(case(f"own:decrypt/password-encoding/{kind}-cut-inside-a-character", d, data, h, ["decrypt.password.encoding", row], [R_AES + ": 127 bytes of the UTF-8 form, which may end inside a character"], password=pw))

    # ---- other file shapes -----------------------------------------------------------------------------------------------------------
    for kind, row in (("rc4-128", "decrypt.rc4-128"), ("aes-256-r6", "decrypt.aes-256.r6")):
        h = make_handler(kind, user_pw=b"user")
        d, data, _ = build(h, revisions=2)
        add(case(f"own:decrypt/revisions/{kind}-update-encrypted-with-the-same-key", d, data, h, [row, "decrypt.info"], [R_ENC + ": an incremental update keeps the Encrypt dictionary and the key"], password="user"))
    # ---- decrypt.damaged -------------------------------------------------------------------------------------------------------------------
    def damaged(label, kind, mutate, category="encryption", refs=None, password="user", rows=("decrypt.damaged", "open.error.encryption")):
        h = make_handler(kind, user_pw=b"user", owner_pw=b"owner")
        d, data, ent = build(h, mutate_entries=mutate)
        add(case(f"own:decrypt/damaged/{label}", d, data, h, list(rows), refs or [R_ENC + ": the Encrypt dictionary is malformed"], password=password, status="error", category=category))

    def drop(*keys):
        def f(e):
            return {k: v for k, v in e.items() if k not in keys}
        return f

    def setv(**kv):
        def f(e):
            e = dict(e)
            e.update(kv)
            return e
        return f

    def cut(key, n):
        def f(e):
            e = dict(e)
            raw = bytes.fromhex(e[key]["string"])
            e[key] = S(raw[:n])
            return e
        return f

    damaged("r3-o-half-length", "rc4-128", cut("O", 16), category=CAT_KEY)
    damaged("r3-u-half-length", "rc4-128", cut("U", 16), category=CAT_KEY)
    damaged("r3-o-missing", "rc4-128", drop("O"))
    damaged("r3-u-missing", "rc4-128", drop("U"))
    damaged("r3-r-missing", "rc4-128", drop("R"))
    damaged("unknown-filter-name", "rc4-128", setv(Filter=N("Foo")))
    damaged("unknown-version-9", "rc4-128", setv(V=9))
    damaged("unknown-revision-9", "rc4-128", setv(R=9))
    damaged("unknown-revision-7", "aes-256-r6", setv(R=7))
    damaged("revision-1", "rc4-128", setv(R=1))
    damaged("r6-u-half-length", "aes-256-r6", cut("U", 24), category=CAT_KEY)
    damaged("r6-o-half-length-owner-password", "aes-256-r6", cut("O", 24), password="owner", category=CAT_KEY)
    damaged("r6-ue-missing", "aes-256-r6", drop("UE"))
    damaged("r6-oe-missing-owner-password", "aes-256-r6", drop("OE"), password="owner", category=CAT_KEY)
    damaged("r6-ue-half-length", "aes-256-r6", cut("UE", 16))
    damaged("r6-oe-half-length-owner-password", "aes-256-r6", cut("OE", 16), password="owner", category=CAT_KEY)
    damaged("r5-ue-missing", "aes-256-r5", drop("UE"))
    damaged("r5-u-half-length", "aes-256-r5", cut("U", 24), category=CAT_KEY)
    damaged("v5-with-revision-4", "aes-256-r6", setv(R=4))
    # ---- TryOpen with a password ------------------------------------------------------------------------------------
    from .decrypt_cases import DEC_PROV
    from .common import tags
    R_TRY = "ISO 32000-2 7.6.4.3 (authenticating the user password): a wrong password does not open the file"
    for kind in ("rc4-128", "aes-128", "aes-256-r6"):
        h = make_handler(kind, user_pw=b"user", owner_pw=b"owner")
        d, data, _ = build(h)
        for label, pw, exp in (("wrong-password", "nope", {"status": "ok", "opened": False, "category": "password"}), ("missing-password", None, {"status": "ok", "opened": False, "category": "password"}),
                               ("user-password", "user", {"status": "ok", "opened": True}), ("owner-password", "owner", {"status": "ok", "opened": True})):
            a = {"source": "bytes"}
            if pw is not None:
                a["password"] = pw
            add(Spec(id=f"own:decrypt/try-open/{kind}-{label}", suite="decrypt", refs=[R_TRY], expect=exp, args=a, op="try_open", files={"input.pdf": data},
                     tags=tags("open.tryopen", "open.error.password", "open.password"), requires=["try_open"], provenance=dict(DEC_PROV)))
    h = make_handler("aes-128", user_pw=b"user")
    d, data, _ = build(h, mutate_entries=lambda e: {k: v for k, v in e.items() if k != "CF"} | {"Filter": N("Foo")})
    add(Spec(id="own:decrypt/try-open/unknown-handler", suite="decrypt", refs=[R_ENC], expect={"status": "ok", "opened": False, "category": "encryption"}, args={"source": "bytes", "password": "user"},
             op="try_open", files={"input.pdf": data}, tags=tags("open.tryopen", "open.error.encryption"), requires=["try_open"], provenance=dict(DEC_PROV)))

    # ---- /Perms: a disagreement is data, not a refusal ------------------------------------------------------------------
    for kind, row in (("aes-256-r6", "decrypt.aes-256.r6"), ("aes-256-r5", "decrypt.aes-256.r5")):
        h = make_handler(kind, user_pw=b"user")
        d, data, _ = build(h, mutate_entries=lambda e: {**e, "Perms": S(bytes(range(16)))})
        add(case(f"own:decrypt/perms/{kind}-garbage", d, data, h, ["decrypt.info", row], [R_AES + " (Algorithm 13: /Perms is checked against /P; the file is still readable)", "onepdf-csharp PdfEncryptionInfo.PermsEntryValid"],
                 password="user", encryption={"perms_valid": False}))
        h = make_handler(kind, user_pw=b"user")
        d, data, _ = build(h, mutate_entries=lambda e: {**e, "P": -1852})
        add(case(f"own:decrypt/perms/{kind}-disagrees-with-p", d, data, h, ["decrypt.info", row], [R_AES + " (Algorithm 13)"], password="user",
                 encryption={"perms_valid": False, "raw_permissions": -1852}, perms=False, extra_expect={"permissions": {k: bool(-1852 & b) for k, b in PERM_BITS.items()}}))
    return out
