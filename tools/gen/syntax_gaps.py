"""Syntax cases that finish rows the first cases left open: 19-byte table entries, a header at the end of the 1024-byte
window, the version a catalog raises, names whose bytes are not UTF-8, and object-stream entries with a wrong index."""

from __future__ import annotations

from .common import from_doc, Doc, N, S, Ref, D, base_doc
from .pdfb import Rl, Dm
from .syntax_lexical import lex_doc

R_TABLE = "ISO 32000-2 7.5.4 (cross-reference table)"
R_HEADER = "ISO 32000-2 7.5.2 (file header)"
R_VERSION = "ISO 32000-1 7.7.2, Table 28 (document catalog, /Version) and ISO 32000-2 Table 29: the catalog's version is the document's when it is later than the header's"
R_OBJSTM = "ISO 32000-2 7.5.8.3 (object streams in cross-reference streams): a type 2 entry gives the stream and the index of the object in it"
ID = [S(bytes(range(16))), S(bytes(range(16, 32)))]


def catalog_doc(header: str, catalog_version, pages_extra=None) -> Doc:
    d = Doc(header)
    cat = D(Type=N("Catalog"), Pages=Ref(2))
    if catalog_version is not None:
        cat["dict"]["Version"] = catalog_version
    d.put(1, 0, cat)
    d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3)], Count=1))
    d.put(3, 0, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 200, 200], Resources=D()))
    return d


def cases() -> list:
    out = []
    add = out.append

    # -- table entries one byte short: a lone line feed or carriage return ends the entry (ISO 32000-2 7.5.4 asks for 20 bytes) ---
    for name, eol in (("lf", b"\n"), ("cr", b"\r")):
        d = Doc("1.7")
        base_doc(d)
        d.put(5, 0, D(Producer=S(b"nineteen bytes")))
        d.xref_table(info=5, entry_eol=eol)
        add(from_doc(f"own:syntax/xref-table/entry-19-bytes-{name}", d, [R_TABLE + ": an entry is 20 bytes with a two-character end-of-line; a reader takes an entry ending in one character as well"],
                     ["xref.table"]))

    # -- the header's place: %PDF- may start anywhere in the first 1024 bytes ----------------------------------------------------
    for relative in (False, True):
        junk_len = 1016                     # "%PDF-1.7" occupies bytes 1016 to 1023, the last that count
        junk = (b"JUNK" * 300)[:junk_len - 1] + b"\n"
        d = Doc("1.7", header=junk + b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
        if relative:
            d.bias = junk_len
        base_doc(d)
        d.put(5, 0, D(Producer=S(b"header at byte 1016")))
        d.xref_table(info=5)
        name = "junk-1016-bytes-" + ("offsets-from-header" if relative else "absolute-offsets")
        sp = from_doc(f"own:syntax/header/{name}", d, [R_HEADER + ": the header, version included, is looked for in the first 1024 bytes"], ["xref.header"])
        sp.expect["version"] = "1.7"
        add(sp)

    # -- the version: the header's, raised by the catalog's /Version when that is higher -----------------------------------------
    for name, header, cat, want in (("catalog-raises-header", "1.4", N("1.7"), "1.7"), ("catalog-raises-to-2-0", "1.7", N("2.0"), "2.0"),
                                    ("catalog-lower-than-header-is-ignored", "1.7", N("1.4"), "1.7"), ("catalog-equal-to-header", "1.5", N("1.5"), "1.5"),
                                    ("header-2-0-over-catalog", "2.0", N("1.7"), "2.0")):
        d = catalog_doc(header, cat)
        d.xref_table()
        add(from_doc(f"own:syntax/header/version-{name}", d, [R_VERSION], ["xref.version"], version=want))
    # A catalog in an object stream, and a catalog replaced by an update.
    d = Doc("1.5")
    d.put_objstm(4, [(1, D(Type=N("Catalog"), Pages=Ref(2), Version=N("1.7")), None), (2, D(Type=N("Pages"), Kids=[Ref(3)], Count=1), None),
                     (3, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 200, 200], Resources=D()), None)])
    d.xref_stream(5)
    add(from_doc("own:syntax/header/version-catalog-in-object-stream", d, [R_VERSION], ["xref.version"], version="1.7"))
    d = catalog_doc("1.4", None)
    d.xref_table()
    d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2), Version=N("1.6")))
    d.xref_table()
    add(from_doc("own:syntax/header/version-raised-by-an-update", d, [R_VERSION, "ISO 32000-2 7.5.6: the newest catalog is the document's"], ["xref.version"], version="1.6"))

    # -- names with bytes that are not UTF-8 ----------------------------------------------------------------------------------
    items = [(b"/#E9", b"\xe9"), (b"/\xe9", b"\xe9"), (b"/#FF", b"\xff"), (b"/A#80B", b"A\x80B"), (b"/#C3", b"\xc3"), (b"/#E2#82", b"\xe2\x82"),
             (b"/#C3#A9", b"\xc3\xa9"), (b"/#E2#82#AC", b"\xe2\x82\xac"), (b"/\xc3\xa9", b"\xc3\xa9"), (b"/Caf#E9", b"Caf\xe9")]

    def canon_name(raw: bytes) -> str:
        try:
            raw.decode("utf-8")
            keep = raw
        except UnicodeDecodeError:
            keep = raw.decode("latin-1").encode("utf-8")
        return "".join(chr(b) if 0x21 <= b <= 0x7E and chr(b) not in "()<>[]{}/%#" else f"#{b:02X}" for b in keep)

    d = lex_doc([(b, N(canon_name(v))) for b, v in items])
    add(from_doc("own:syntax/name/bytes-that-are-not-utf-8-read-as-latin-1", d,
                 ["ISO 32000-2 7.3.5 (name objects): a name is a sequence of bytes, UTF-8 where it is text",
                  "the family's rule for names: bytes that are not valid UTF-8 are read as Latin-1; a name that is valid UTF-8 keeps its bytes"],
                 ["cos.name"], witness=False,
                 provenance={"generator": "tools/gen (the family rule is written in the object model's documentation of names)",
                             "witness": "none for the Latin-1 reading: qpdf keeps the raw bytes (a binary name), which is the same sequence when the name is valid UTF-8; the generator holds both readings"}))

    # -- object-stream entries whose index is wrong: the object is found by number (ISO 32000-2 7.5.7) ----------------------------
    d = Doc("1.5")
    d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
    d.put_objstm(4, [(2, D(Type=N("Pages"), Kids=[Ref(3)], Count=1), None),
                     (3, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 200, 200], Resources=D()), None),
                     (6, D(Title=S(b"third member")), None), (7, D(Title=S(b"fourth member")), None)])
    d.dirty[6] = ("c", 4, 0)     # really index 2: names the first member
    d.dirty[7] = ("c", 4, 9)     # really index 3: beyond the stream's last member
    d.xref_stream(5)
    add(from_doc("own:syntax/objstm/entry-index-wrong-found-by-number", d, [R_OBJSTM + "; the object stream lists the object numbers it holds, so an object whose index is wrong is found by its number"],
                 ["xref.objstm"]))
    return out
