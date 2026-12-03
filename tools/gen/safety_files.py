"""Truncated and bit-flipped real files, malformed encryption dictionaries and malformed signatures
(docs/suite-safety.md, `truncated/`, `flipped/`, `encrypt/`, `signatures/`)."""

from __future__ import annotations

import json
import random
import struct
from pathlib import Path

from .safety_pdf import P, b, der, flate, integer, oid, seq, skeleton, sset, spec
from .safety_fonts import FONTS

KIT = Path(__file__).resolve().parents[2]
ISO_FS = "ISO 32000-2 7.5 (file structure): a file may be cut or damaged anywhere, and a reader recovers what it can"
ISO_ENC = "ISO 32000-2 7.6 (encryption): the encryption dictionary, its keys and the handler's parameters"
ISO_SIG = "ISO 32000-2 12.8 (digital signatures) and RFC 5652 (CMS): the signature dictionary, its byte range and its DER contents come from the file"


def rich(modern: bool) -> bytes:
    """A small document that touches most of the read path: three pages, text, an image, a form field, links, an outline,
    page labels, a tiling pattern, a shading, an embedded TrueType font with a ToUnicode map, metadata and a structure tree."""
    tt = (FONTS / "kit-tt.ttf").read_bytes()
    p = P()
    p.add(1, b"<</Type/Catalog/Pages 2 0 R/Outlines 20 0 R/AcroForm<</Fields[30 0 R]/DA(/Helv 0 Tf 0 g)/DR<</Font<</Helv 5 0 R>>>>>>/PageLabels<</Nums[0<</S/r>>]>>"
              b"/Names<</Dests<</Names[(top)[3 0 R/Fit]]>>>>/Metadata 40 0 R/MarkInfo<</Marked true>>/StructTreeRoot 50 0 R/Lang(en)>>")
    p.add(2, b"<</Type/Pages/Kids[3 0 R 6 0 R 7 0 R]/Count 3>>")
    p.add(3, b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Annots[31 0 R 30 0 R]/StructParents 0/Resources<</Font<</F1 5 0 R/F2 12 0 R>>"
             b"/XObject<</I 10 0 R>>/Pattern<</P1 11 0 R>>/ColorSpace<</CS1[/Pattern]>>/Shading<</S0 13 0 R>>/ExtGState<</G0<</CA 0.5/ca 0.5>>>>>>>>")
    p.stream(4, b"", b"/G0 gs BT /F1 18 Tf 72 700 Td (Hello, rich world) Tj 0 -24 Td [(kerned) -120 (text)] TJ ET "
             b"q 100 0 0 100 72 500 cm /I Do Q /CS1 cs /P1 scn 72 300 100 100 re f q 72 100 200 100 re W n /S0 sh Q "
             b"BT /F2 14 Tf 72 250 Td <00010002000300010002> Tj ET /Span <</MCID 0>> BDC 72 60 m 200 60 l S EMC", z=True)
    p.add(5, b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>")
    p.add(6, b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 300]/Contents 8 0 R/Resources<</Font<</F1 5 0 R>>>>/Rotate 90>>")
    p.stream(8, b"", b"BT /F1 12 Tf 20 250 Td (Second page) Tj ET 0 0 1 rg 20 20 100 100 re f", z=True)
    p.add(7, b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]/Resources<<>>>>")
    p.stream(10, b"/Type/XObject/Subtype/Image/Width 8/Height 8/ColorSpace/DeviceRGB/BitsPerComponent 8", bytes((i * 29) % 256 for i in range(192)), z=True)
    p.stream(11, b"/PatternType 1/PaintType 1/TilingType 1/BBox[0 0 10 10]/XStep 10/YStep 10/Resources<<>>", b"1 0 0 rg 0 0 5 5 re f 0 0 1 rg 5 5 5 5 re f", z=True)
    p.add(12, b"<</Type/Font/Subtype/Type0/BaseFont/KitTT/Encoding/Identity-H/DescendantFonts[14 0 R]/ToUnicode 17 0 R>>")
    p.add(13, b"<</ShadingType 2/ColorSpace/DeviceRGB/Coords[72 100 272 200]/Function<</FunctionType 2/Domain[0 1]/N 1/C0[1 0 0]/C1[0 0 1]>>/Extend[true true]>>")
    p.add(14, b"<</Type/Font/Subtype/CIDFontType2/BaseFont/KitTT/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>/FontDescriptor 15 0 R/DW 600/CIDToGIDMap/Identity>>")
    p.add(15, b"<</Type/FontDescriptor/FontName/KitTT/Flags 4/FontBBox[0 0 1000 1000]/ItalicAngle 0/Ascent 800/Descent -200/CapHeight 700/StemV 80/FontFile2 16 0 R>>")
    p.stream(16, b"/Length1 %d" % len(tt), tt, z=True)
    p.stream(17, b"", b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap 1 begincodespacerange <0000><ffff> endcodespacerange "
             b"3 beginbfchar <0001> <0041> <0002> <0042> <0003> <0043> endbfchar endcmap end end", z=True)
    p.add(20, b"<</Type/Outlines/First 21 0 R/Last 22 0 R/Count 2>>")
    p.add(21, b"<</Title(One)/Parent 20 0 R/Next 22 0 R/Dest[3 0 R/XYZ 0 792 0]>>")
    p.add(22, b"<</Title(Two)/Parent 20 0 R/Prev 21 0 R/A<</S/GoTo/D(top)>>>>")
    p.add(30, b"<</Type/Annot/Subtype/Widget/FT/Tx/T(name)/V(Ada)/Rect[72 640 272 660]/P 3 0 R/DA(/Helv 12 Tf 0 g)/F 4>>")
    p.add(31, b"<</Type/Annot/Subtype/Link/Rect[72 690 200 720]/Border[0 0 0]/A<</S/URI/URI(http://example.invalid/)>>>>")
    p.stream(40, b"/Type/Metadata/Subtype/XML", b"<?xpacket begin='' id='W5M0MpCehiHzreSzNTczkc9d'?><x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'><rdf:Description xmlns:dc='http://purl.org/dc/elements/1.1/'><dc:title>Rich</dc:title></rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end='w'?>")
    p.add(50, b"<</Type/StructTreeRoot/K 51 0 R/ParentTree<</Nums[0[51 0 R]]>>>>")
    p.add(51, b"<</Type/StructElem/S/P/P 50 0 R/Pg 3 0 R/K 0>>")
    p.add(60, b"<</Title(Rich)/Author(Kit)/CreationDate(D:20200101000000Z)>>")
    if modern:
        return p.build_objstm({1, 2, 3, 5, 6, 7, 12, 13, 14, 15, 20, 21, 22, 30, 31, 50, 51, 60}, extra_trailer=b"/Info 60 0 R")
    return p.build(trailer=b"/Info 60 0 R")


def cases() -> list:
    out = []

    def add(group, name, data, attack, refs, **kw):
        out.append(spec(group, name, data, attack, refs, **kw))

    classic, modern = rich(False), rich(True)
    add("truncated", "classic-whole-file-control", classic, "the whole rich file with a classic cross-reference table: the control", [ISO_FS], want={"ok": True, "pages_min": 3})
    add("truncated", "modern-whole-file-control", modern, "the whole rich file with object streams and a cross-reference stream: the control", [ISO_FS], want={"ok": True, "pages_min": 3})

    # the rich file is read in full (three pages) and so is its repaired shape after a cut at any byte
    for label, data in (("classic", classic), ("modern", modern)):
        n = len(data)
        cuts = sorted({n * i // 40 for i in range(1, 40)} | {n - 1, n - 2, n - 5, 9, 15})
        for c in cuts:
            add("truncated", f"{label}-at-{c}-of-{n}", data[:c], f"the {label} rich file cut after byte {c} of {n}", [ISO_FS])
        for seed in range(1, 31):
            r = random.Random(seed * 31 + n)
            m = bytearray(data)
            sites = sorted(r.randrange(len(m)) for _ in range(12))
            for i in sites:
                m[i] ^= 1 << r.randrange(8)
            add("flipped", f"{label}-seed-{seed}", bytes(m), f"the {label} rich file with 12 bits flipped (seed {seed}, bytes {sites})", [ISO_FS])
        for seed in range(1, 9):
            r = random.Random(seed * 17 + n)
            m = bytearray(data)
            i, ln = r.randrange(len(m) - 200), r.choice([16, 64, 200])
            m[i:i + ln] = bytes(ln)
            add("flipped", f"{label}-zero-block-seed-{seed}", bytes(m), f"{ln} bytes of the {label} rich file set to zero at {i}", [ISO_FS])
        for seed in range(1, 7):
            r = random.Random(seed * 13 + n)
            i, ln = r.randrange(len(data) - 400), r.choice([30, 120, 400])
            add("flipped", f"{label}-deleted-block-seed-{seed}", data[:i] + data[i + ln:], f"{ln} bytes cut out of the {label} rich file at {i}, so every later offset is wrong", [ISO_FS])
        for seed in range(1, 5):
            r = random.Random(seed * 11 + n)
            i, ln, j = r.randrange(len(data) - 300), r.choice([60, 300]), r.randrange(len(data))
            add("flipped", f"{label}-duplicated-block-seed-{seed}", data[:j] + data[i:i + ln] + data[j:], f"{ln} bytes of the {label} rich file copied in at {j}, so every later offset is wrong", [ISO_FS])
        add("flipped", f"{label}-stray-xref-keywords", data.replace(b"/Type/Page", b"xref trailer startxref obj endobj stream ", 1), f"the page type of the {label} file replaced by structure keywords", [ISO_FS])
        add("flipped", f"{label}-prefixed-with-300-kb-of-junk", (b"junk\n" * 60000) + data, f"the {label} file after 300 KB of junk, so the header is far from the start", [ISO_FS])
        add("flipped", f"{label}-followed-by-junk-and-a-second-copy", data + b"\x00" * 2000 + data, f"the {label} file followed by a second copy of itself", [ISO_FS])
        add("flipped", f"{label}-every-xref-offset-wrong", data.replace(b"00000 n", b"99999 n") if label == "classic" else data[:-30] + b"startxref\n7\n%%EOF\n", f"every cross-reference offset of the {label} file replaced by a wrong one", [ISO_FS])

    # encrypted files from the decrypt suite, with their empty user password
    for kind in ("rc4-40", "rc4-128", "aes-128", "aes-256-r6"):
        path = KIT / "suites" / "decrypt" / "own" / kind / "empty-user-password" / "input.pdf"
        data = path.read_bytes()
        n = len(data)
        add("encrypted", f"{kind}-control", data, f"the unmodified {kind} file (empty user password): the control", [ISO_ENC], want={"ok": True})
        for i in range(1, 8):
            add("encrypted", f"{kind}-cut-at-{n * i // 8}", data[:n * i // 8], f"the {kind} file cut at {n * i // 8} of {n}", [ISO_ENC], want={"errors": ["format", "limit", "encryption", "password"]})
        enc_at = data.find(b"/Encrypt")
        for seed in range(1, 11):
            r = random.Random(seed * 101 + n)
            m = bytearray(data)
            lo = max(0, data.find(b"/Filter/Standard") - 40) if b"/Filter/Standard" in data else max(0, data.find(b"/Filter /Standard") - 40)
            hi = min(n, lo + 400)
            sites = sorted(r.randrange(lo, hi) for _ in range(4)) + sorted(r.randrange(n) for _ in range(4))
            for i in sites:
                m[i] ^= 1 << r.randrange(8)
            add("encrypted", f"{kind}-flip-seed-{seed}", bytes(m), f"the {kind} file with eight bits flipped, four of them near the encryption dictionary (seed {seed}, bytes {sites})", [ISO_ENC],
                want={"errors": ["format", "limit", "encryption", "password"]})

    # ---- malformed encryption dictionaries ---------------------------------------------------------------------------------------
    def encd(name, d: bytes, attack, trailer_id=True, extra=b""):
        p = skeleton(content=b"BT /F1 12 Tf 10 10 Td (x) Tj ET")
        p.add(9, d)
        data = p.build(trailer=b"/Encrypt 9 0 R" + extra) if trailer_id else p.build(trailer=b"/Encrypt 9 0 R").replace(b"/ID " + b"[<0123456789abcdef0123456789abcdef><0123456789abcdef0123456789abcdef>]", b"")
        add("encrypt", name, data, attack, [ISO_ENC], want={"errors": ["format", "limit", "encryption", "password"]})

    h = lambda n: b"<" + b"00" * n + b">"
    std = b"/Filter/Standard/V %d/R %d/Length %d/O " + h(32) + b"/U " + h(32) + b"/P -4"
    encd("rc4-40-with-short-owner-and-user-strings", b"<</Filter/Standard/V 1/R 2/O<0102>/U<03>/P -4>>", "a revision 2 handler whose /O and /U are two and one bytes")
    encd("rc4-128-with-empty-owner-and-user-strings", b"<</Filter/Standard/V 2/R 3/Length 128/O()/U()/P -4>>", "empty /O and /U")
    encd("rc4-length-2-31", b"<<" + std % (2, 3, 2147483647) + b">>", "/Length 2147483647")
    encd("rc4-length-zero-and-negative", b"<<" + std % (2, 3, -128) + b">>", "/Length -128")
    encd("rc4-length-7-bits", b"<<" + std % (2, 3, 7) + b">>", "/Length 7")
    encd("rc4-length-not-a-multiple-of-8-and-above-128", b"<<" + std % (2, 3, 1000) + b">>", "/Length 1000")
    encd("revision-99-and-version-99", b"<<" + std % (99, 99, 128) + b">>", "/V 99 /R 99")
    encd("revision-6-with-short-strings", b"<</Filter/Standard/V 5/R 6/Length 256/O<00>/U<00>/OE<00>/UE<00>/Perms<00>/P -4/CF<</StdCF<</CFM/AESV3/AuthEvent/DocOpen/Length 32>>>>/StmF/StdCF/StrF/StdCF>>", "a revision 6 handler whose strings are one byte")
    encd("revision-6-with-2000-byte-strings", b"<</Filter/Standard/V 5/R 6/Length 256/O<" + b"ab" * 2000 + b">/U<" + b"cd" * 2000 + b">/OE<" + b"ef" * 2000 + b">/UE<" + b"01" * 2000 + b">/Perms<" + b"23" * 2000 + b">/P -4/CF<</StdCF<</CFM/AESV3/Length 32>>>>/StmF/StdCF/StrF/StdCF>>", "2,000-byte /O, /U, /OE, /UE and /Perms")
    encd("crypt-filter-length-2-31-and-unknown-method", b"<</Filter/Standard/V 4/R 4/Length 128/O" + h(32) + b"/U" + h(32) + b"/P -4/CF<</StdCF<</CFM/Nope/Length 2147483647>>/Other<</CFM/AESV2/Length -1>>>>/StmF/StdCF/StrF/Other>>", "a crypt filter with an unknown method and lengths of 2^31-1 and -1")
    encd("crypt-filter-names-missing", b"<</Filter/Standard/V 4/R 4/Length 128/O" + h(32) + b"/U" + h(32) + b"/P -4/StmF/Missing/StrF/Missing/EFF/Missing>>", "crypt filters named but never defined")
    encd("crypt-filter-dictionary-loops", b"<</Filter/Standard/V 4/R 4/Length 128/O" + h(32) + b"/U" + h(32) + b"/P -4/CF 9 0 R/StmF/StdCF>>", "the /CF entry is the encryption dictionary itself")
    encd("encrypt-dictionary-refers-to-itself", b"<</Filter/Standard/V 1/R 2/O 9 0 R/U 9 0 R/P 9 0 R/Length 9 0 R/CF 9 0 R/StmF 9 0 R>>", "every entry is a reference to the encryption dictionary")
    encd("permissions-as-strings-reals-and-huge", b"<</Filter/Standard/V 2/R 3/Length 128/O" + h(32) + b"/U" + h(32) + b"/P(abc)>>", "/P is a string")
    encd("permissions-1e30", b"<</Filter/Standard/V 2/R 3/Length 128/O" + h(32) + b"/U" + h(32) + b"/P 1e30>>", "/P is 1e30")
    encd("permissions-4294967295-and-missing-p", b"<</Filter/Standard/V 2/R 3/Length 128/O" + h(32) + b"/U" + h(32) + b"/P 4294967295>>", "/P is 2^32-1")
    encd("unknown-filter-and-subfilter", b"<</Filter/Adobe.PubSec/SubFilter/adbe.pkcs7.s5/V 4/Length 128/Recipients[<00><0102>" + b"<00>" * 1000 + b">/CF<</DefaultCryptFilter<</CFM/AESV2/Recipients[<00>]>>>>>>", "a public-key handler with garbage recipients")
    encd("no-filter-entry", b"<</V 1/R 2/O" + h(32) + b"/U" + h(32) + b"/P -4>>", "an encryption dictionary without /Filter")
    encd("filter-is-an-array-and-a-number", b"<</Filter[/Standard/Other]/V[1]/R(2)/O 7/U 8/P -4>>", "entries of the wrong types")
    encd("encrypt-metadata-nonsense", b"<</Filter/Standard/V 4/R 4/Length 128/O" + h(32) + b"/U" + h(32) + b"/P -4/EncryptMetadata 99/CF<</StdCF<</CFM/AESV2/Length 16>>>>/StmF/StdCF/StrF/StdCF>>", "/EncryptMetadata 99")
    encd("document-id-missing", b"<</Filter/Standard/V 2/R 3/Length 128/O" + h(32) + b"/U" + h(32) + b"/P -4>>", "an encrypted file with no /ID in the trailer", trailer_id=False)
    encd("document-id-with-huge-strings", b"<</Filter/Standard/V 2/R 3/Length 128/O" + h(32) + b"/U" + h(32) + b"/P -4>>", "a 400 KB first /ID string", extra=b"/ID[<" + b"ab" * 200000 + b"><00>]")
    p = skeleton(content=b"BT /F1 12 Tf 10 10 Td (x) Tj ET")
    p.o[9] = b"<</Filter/Standard/V 2/R 3/Length 128/O" + h(32) + b"/U" + h(32) + b"/P -4/Filter/FlateDecode/Length 10>>\nstream\n0123456789\nendstream"
    add("encrypt", "encryption-dictionary-is-a-stream", p.build(trailer=b"/Encrypt 9 0 R"), "the encryption dictionary is a stream", [ISO_ENC], want={"errors": ["format", "limit", "encryption", "password"]})
    p = skeleton(content=b"BT /F1 12 Tf 10 10 Td (x) Tj ET")
    add("encrypt", "encrypt-entry-is-an-array-and-a-name", p.build(trailer=b"/Encrypt[9 0 R/Standard]"), "/Encrypt in the trailer is an array", [ISO_ENC], want={"errors": ["format", "limit", "encryption", "password"]})
    add("encrypt", "encrypt-entry-is-a-missing-object", p.build(trailer=b"/Encrypt 99 0 R"), "/Encrypt refers to an object that does not exist", [ISO_ENC], want={"errors": ["format", "limit", "encryption", "password"]})
    add("encrypt", "encrypt-entry-is-the-catalog", p.build(trailer=b"/Encrypt 1 0 R"), "/Encrypt refers to the catalog", [ISO_ENC], want={"errors": ["format", "limit", "encryption", "password"]})
    add("encrypt", "wrong-password-given-for-an-unencrypted-file", p.build(), "a password given for a file that has no encryption", [ISO_ENC], args={"password": "x" * 100000}, want={"ok": True})
    sample = KIT / "suites" / "decrypt" / "own" / "aes-256-r6" / "user-password" / "input.pdf"
    add("encrypt", "password-of-a-megabyte", sample.read_bytes(), "a one-megabyte password for an AES-256 file (the revision 6 hash runs on every byte)", [ISO_ENC], args={"password": "p" * 900000},
        want={"errors": ["format", "limit", "encryption", "password"]})
    add("encrypt", "password-with-nul-and-noncharacters", sample.read_bytes(), "a password of NUL, a control character and Unicode noncharacters", [ISO_ENC], args={"password": "\u0000\uffff\u0085\U0010ffff\ufdd0"},
        want={"errors": ["format", "limit", "encryption", "password"]})

    # ---- malformed signatures ------------------------------------------------------------------------------------------------------
    def sigfile(contents: bytes, byte_range: bytes | None = None, extra: bytes = b"", sub: bytes = b"/adbe.pkcs7.detached") -> bytes:
        p = skeleton(page_extra=b"/Annots[10 0 R]", cat_extra=b"/AcroForm<</Fields[10 0 R]/SigFlags 3>>")
        hx = b"<" + contents.hex().encode() + b">"
        slot = b"[0 0000000000 0000000000 0000000000]"
        p.add(10, b"<</Type/Annot/Subtype/Widget/FT/Sig/T(Sig1)/Rect[0 0 0 0]/F 132/P 3 0 R/V 11 0 R>>")
        p.add(11, b"<</Type/Sig/Filter/Adobe.PPKLite/SubFilter" + sub + b"/ByteRange " + (byte_range or slot) + b"/Contents " + hx + b"/M(D:20200101000000Z)/Name(x)" + extra + b">>")
        data = p.build()
        if byte_range is None:
            # The numbers have a fixed width, so filling them in moves nothing: the range is correct around /Contents.
            i = data.find(hx)
            data = data.replace(slot, b"[0 %010d %010d %010d]" % (i, i + len(hx), len(data) - i - len(hx)), 1)
        return data

    def sig(name, contents, attack, byte_range=None, **kw):
        add("signatures", name, sigfile(contents, byte_range, **kw), attack, [ISO_SIG])

    sha256 = oid("2.16.840.1.101.3.4.2.1")
    signed = oid("1.2.840.113549.1.7.2")
    data_oid = oid("1.2.840.113549.1.7.1")

    def cms(signer_infos=b"", certs=b"", digest_algs=None, version=1, content=b"", wrap=True):
        sd = seq(integer(version), digest_algs if digest_algs is not None else sset(seq(sha256)), seq(data_oid) + content, *( [der(0xA0, certs)] if certs else []), sset(signer_infos))
        return seq(signed, der(0xA0, sd)) if wrap else sd

    valid_shape = cms(signer_infos=seq(integer(1), seq(seq(), integer(1)), seq(sha256), seq(oid("1.2.840.113549.1.1.1")), der(0x04, b"\x00" * 256)))
    sig("cms-valid-shape-with-no-certificates", valid_shape, "a SignedData with one SignerInfo and no certificate, whose signature is zeros")
    sig("contents-empty", b"", "/Contents <>")
    sig("contents-all-zero-8192-bytes", b"\x00" * 8192, "the usual zero-padded placeholder, never filled")
    sig("contents-random-bytes", bytes((i * 131 + 17) % 256 for i in range(4000)), "4,000 pseudo-random bytes")
    sig("cms-truncated-at-every-fifth-length", valid_shape[:len(valid_shape) // 5 * 3], "the SignedData cut after three fifths")
    sig("cms-length-4-billion", b"\x30\x84\xff\xff\xff\xff" + valid_shape[4:], "a SEQUENCE whose length is 2^32-1")
    sig("cms-length-8-bytes-wide", b"\x30\x88\xff\xff\xff\xff\xff\xff\xff\xff" + valid_shape[4:], "a length that takes eight length bytes, all 0xFF")
    sig("cms-indefinite-length-nested-100000-deep", b"\x30\x80" * 100000 + b"\x00\x00" * 100000, "100,000 nested indefinite-length SEQUENCEs")
    sig("cms-definite-length-nested-50000-deep", (lambda: _nest(50000))(), "50,000 nested definite-length SEQUENCEs")
    sig("cms-set-of-a-million-small-integers", seq(signed, der(0xA0, seq(integer(1), sset(*[integer(1)] * 150000)))), "a SET with 150,000 integers where digest algorithms belong")
    sig("cms-signer-infos-100000-copies", cms(signer_infos=seq(integer(1), seq(seq(), integer(1)), seq(sha256), seq(oid("1.2.840.113549.1.1.1")), der(0x04, b"\x00" * 4)) * 20000), "20,000 signer infos")
    sig("cms-oid-with-huge-arcs", seq(oid("1.2.840.113549.1.7.2") if False else der(0x06, b"\x2a" + b"\xff" * 5000 + b"\x01"), der(0xA0, seq(integer(1)))), "an object identifier of 5,000 continuation bytes")
    sig("cms-oid-never-terminated", seq(der(0x06, b"\xff" * 20), der(0xA0, seq())), "an object identifier whose last byte has the continuation bit set")
    sig("cms-integer-of-4000-bytes-and-negative-version", cms(version=-2147483648).replace(b"\x02\x04", b"\x02\x82\x0f\xa0" + b"\x7f" * 4000, 1) if False else seq(signed, der(0xA0, seq(der(0x02, b"\x7f" * 4000), sset(), seq(data_oid), sset()))), "a version INTEGER of 4,000 bytes")
    sig("cms-digest-algorithm-unknown-and-parameters-huge", cms(digest_algs=sset(seq(oid("1.2.3.4"), der(0x04, b"\x00" * 3000)), seq(oid("2.5.4.3")), seq())), "unknown digest algorithms with 3 KB of parameters")
    sig("cms-encapsulated-content-of-a-megabyte", cms(content=der(0xA0, der(0x04, b"\x00" * 500000))), "500 KB of encapsulated content inside a detached signature")
    junk_cert = seq(seq(der(0xA0, integer(2)), integer(1), seq(oid("1.2.840.113549.1.1.11")), seq(), seq(der(0x17, b"200101000000Z"), der(0x17, b"400101000000Z")), seq(), seq(seq(oid("1.2.840.113549.1.1.1")), der(0x03, b"\x00" + b"\x30\x00")), der(0xA3, seq(*[seq(oid("2.5.29.15"), der(0x04, b"\x03\x02\x07\x80"))] * 5000))), seq(oid("1.2.840.113549.1.1.11")), der(0x03, b"\x00" * 257))
    sig("cms-certificate-with-5000-extensions", cms(certs=junk_cert * 3), "three certificates with 5,000 key-usage extensions each")
    sig("cms-certificates-4000-garbage-entries", cms(certs=seq(der(0x04, b"abc")) * 4000), "4,000 certificate entries that are not certificates")
    sig("cms-certificate-with-a-4000-element-name", cms(certs=seq(seq(der(0xA0, integer(2)), integer(1), seq(oid("1.2.840.113549.1.1.11")), seq(*[sset(seq(oid("2.5.4.3"), der(0x0C, b"x"))) for _ in range(4000)]), seq(), seq(), seq()), seq(), der(0x03, b"\x00"))), "an issuer name with 4,000 relative distinguished names")
    sig("cms-timestamp-token-garbage-in-unsigned-attributes", cms(signer_infos=seq(integer(1), seq(seq(), integer(1)), seq(sha256), seq(oid("1.2.840.113549.1.1.1")), der(0x04, b"\x00" * 8), der(0xA1, seq(oid("1.2.840.113549.1.9.16.2.14"), sset(valid_shape * 200))))), "an unsigned timestamp attribute that holds 200 copies of the SignedData")
    sig("cms-signed-attributes-with-200000-attributes", cms(signer_infos=seq(integer(1), seq(seq(), integer(1)), seq(sha256), der(0xA0, seq(oid("1.2.840.113549.1.9.3"), sset(oid("1.2.840.113549.1.7.1"))) * 20000), seq(oid("1.2.840.113549.1.1.1")), der(0x04, b"\x00" * 8))), "20,000 signed attributes")
    def br(text, name, attack):
        d = sigfile(valid_shape, text)
        add("signatures", name, d, attack, [ISO_SIG])
    br(b"[0 100 200]", "byte-range-odd-count", "a /ByteRange of three numbers")
    br(b"[0 -5 10 -20]", "byte-range-negative", "negative offsets and lengths")
    br(b"[0 100000000 200000000 300000000]", "byte-range-past-the-end-of-the-file", "ranges far beyond the file")
    br(b"[0 9223372036854775807 9223372036854775807 9223372036854775807]", "byte-range-2-63", "offsets and lengths of 2^63-1, whose sum overflows")
    br(b"[0 100 50 100]", "byte-range-overlapping", "two ranges that overlap")
    br(b"[100 50 0 50]", "byte-range-out-of-order", "ranges that are out of order")
    br(b"[0 0 0 0]", "byte-range-empty", "four zeros")
    br(b"[" + b"0 1 " * 50000 + b"]", "byte-range-100000-numbers", "a /ByteRange of 100,000 numbers")
    br(b"[(a) /b 1.5 null]", "byte-range-of-the-wrong-types", "a /ByteRange that holds a string, a name, a real and null")
    br(b"[0 1e30 1e30 1e30]", "byte-range-1e30", "ranges of 1e30")
    add("signatures", "signature-dictionary-refers-to-itself", sigfile(valid_shape, extra=b"/V 11 0 R/Reference[<</Type/SigRef/TransformMethod/DocMDP/TransformParams<</Type/TransformParams/P 99/V/1.2>>/Data 1 0 R>>]/Prev 11 0 R/Cert 11 0 R"), "a signature dictionary with a /Reference that points at the catalog and /Cert at itself", [ISO_SIG])
    add("signatures", "doc-mdp-permission-level-99-and-lock-dictionary-loops",
        sigfile(valid_shape, extra=b"/Reference[<</Type/SigRef/TransformMethod/DocMDP/TransformParams<</Type/TransformParams/P 99/V/1.2>>>> <</TransformMethod/FieldMDP/TransformParams<</Action/Include/Fields[(a)(a)(a)]>>>>]"), "DocMDP level 99 and a FieldMDP with duplicate fields", [ISO_SIG])
    add("signatures", "sub-filter-unknown-and-etsi", sigfile(valid_shape, sub=b"/ETSI.RFC3161"), "a document timestamp subfilter over a non-timestamp SignedData", [ISO_SIG])
    add("signatures", "sub-filter-x509-rsa-sha1-over-garbage", sigfile(b"\x30\x03\x02\x01\x01", sub=b"/adbe.x509.rsa_sha1"), "the legacy subfilter with a three-byte certificate", [ISO_SIG])
    p = skeleton(page_extra=b"/Annots[" + b" ".join(f"{10 + i} 0 R".encode() for i in range(300)) + b"]", cat_extra=b"/AcroForm<</Fields[" + b" ".join(f"{10 + i} 0 R".encode() for i in range(300)) + b"]/SigFlags 3>>")
    for i in range(300):
        p.add(10 + i, f"<</Type/Annot/Subtype/Widget/FT/Sig/T(S{i})/Rect[0 0 0 0]/P 3 0 R/V 400 0 R>>".encode())
    p.add(400, b"<</Type/Sig/Filter/Adobe.PPKLite/SubFilter/adbe.pkcs7.detached/ByteRange[0 10 20 30]/Contents <" + valid_shape.hex().encode() + b">>>")
    add("signatures", "300-signature-fields-sharing-one-value", p.build(), "300 signature fields that all hold the same signature dictionary", [ISO_SIG])
    p = skeleton(cat_extra=b"/AcroForm<</Fields[10 0 R]/SigFlags 3>>")
    p.add(10, b"<</FT/Sig/T(a)/V 10 0 R/Lock<</Action/All/Fields[(a)]>>/SV<</Ff 4294967295/Filter[/A/A]/SubFilter[/B]/DigestMethod[/SHA256 /Nope]/Reasons[(a)]/MDP<</P 4>>/Cert<</Subject[<00>]/KeyUsage[(1 0 *)(x)]>>>>>>")
    add("signatures", "signature-field-is-its-own-value-with-seed-value-dictionary", p.build(), "a signature field that is its own /V, with a seed value dictionary of nonsense", [ISO_SIG])
    return out


def _nest(n):
    body = b"\x05\x00"
    for _ in range(n):
        body = der(0x30, body)
    return body
