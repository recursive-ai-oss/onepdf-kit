"""Cases about opening a document: the sources it can come from, the non-throwing open, the original bytes, a file that
changes under the reader, text strings, references that lead nowhere, duplicate keys, external streams, junk before the
header and linearized files. Operations `open_summary`, `try_open`, `open_read`, `source_changed`, `text_string`,
`resolve` and `dump` (docs/suite-syntax.md)."""

from __future__ import annotations

import hashlib

from . import common
from .casegen import Spec
from .common import Doc, N, S, Ref, D, base_doc, from_doc, tags, tsub, PROV
from .pdfb import Rl, Dm, ser, stream_truth

R_OPEN = "ISO 32000-2 7.5 (file structure): the same bytes give the same document whatever they are read from"
R_TRY = "ISO 32000-2 7.5.5 (file trailer): a PDF file needs a trailer whose /Root is the document catalog"
R_TEXT = "ISO 32000-2 7.9.2.2 (text string type) and Annex D.2 (PDFDocEncoding)"
R_REF = "ISO 32000-2 7.3.10 (indirect objects): a reference to an object that does not exist is the null object"
R_LIN = "ISO 32000-2 Annex F (linearized PDF): a linearized file is a valid PDF file"
SOURCES = ("path", "bytes", "stream", "nonseekable")


def spec(cid, op, data, expect, rows, refs, args=None, requires=None, prov=None, name="input.pdf"):
    files = {name: data} if data is not None else {}
    return Spec(id=cid, suite="syntax", refs=refs, expect=expect, args=args or {}, op=op, files=files, tags=tags(*rows),
                requires=requires or [op], provenance=prov or dict(PROV))


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def info_doc(version="1.7", objstm=False) -> Doc:
    d = Doc(version)
    if objstm:
        d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
        d.put_objstm(4, [(2, D(Type=N("Pages"), Kids=[Ref(3)], Count=1), None),
                         (3, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 200, 200], Resources=D()), None),
                         (5, D(Producer=S(b"kit"), Title=S(b"Synthetic")), None)])
        d.xref_stream(6, info=5, ident=[S(b"0123456789abcdef"), S(b"fedcba9876543210")])
    else:
        base_doc(d)
        d.put(5, 0, D(Producer=S(b"kit"), Title=S(b"Synthetic")))
        d.xref_table(info=5, ident=[S(b"0123456789abcdef"), S(b"fedcba9876543210")])
    return d


def summary_expect(d: Doc) -> dict:
    last = d.revisions[-1]
    cat = d.cur[1]["value"]["dict"]
    return {"status": "ok", "version": d.version, "object_count": d.max_num + 1, "page_count": last["page_count"],
            "revisions": len(d.revisions), "catalog": cat, "trailer": tsub(last["trailer"])}


def cases() -> list:
    out = []
    add = out.append

    # -- the same document from every source -------------------------------------------------------------------------
    for kind, objstm in (("table", False), ("objstm", True)):
        d = info_doc("1.5" if objstm else "1.7", objstm)
        data = d.finish()
        for src in SOURCES:
            add(spec(f"own:syntax/open/{src}-{kind}", "open_summary", data, summary_expect(d), ["open.path", "open.bytes", "open.stream"],
                     [R_OPEN], {"source": src}, requires=["open_summary", f"open_summary:{src}"]))
    d = Doc("1.7")
    base_doc(d)
    d.xref_table()
    d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3), Ref(5)], Count=2))
    d.put(5, 0, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 10, 10], Resources=D()))
    d.xref_table(page_count=2)
    for src in SOURCES:
        add(spec(f"own:syntax/open/{src}-two-revisions", "open_summary", d.finish(), summary_expect(d), ["open.path", "open.bytes", "open.stream"],
                 [R_OPEN, "ISO 32000-2 7.5.6 (incremental updates)"], {"source": src}, requires=["open_summary", f"open_summary:{src}"]))

    # -- the numbers a summary reports: page count by walking /Pages (7.7.3), object count, trailer of each section kind --------
    R_TREE = "ISO 32000-2 7.7.3 (page tree): the pages are the leaves of the tree, whatever its depth and shape"
    R_SIZE = "ISO 32000-2 7.5.4 and 7.5.8.3: the cross-reference data names every object number the file holds"

    def page(n, parent):
        return D(Type=N("Page"), Parent=Ref(parent), MediaBox=[0, 0, 10, 10], Resources=D())

    def summary_case(cid, d, rows, refs, witness_pages):
        data = d.finish()
        last = d.revisions[-1]
        c = spec(cid, "open_summary", data, summary_expect(d), rows, refs, {"source": "path"}, requires=["open_summary", "open_summary:path"])
        common.WITNESS[cid] = {"pdf": data, "objects": [e for e in last["objects"]], "probe": (1, d.max_num + 1)}
        if witness_pages:      # PDFium refuses a document with no pages; qpdf reads the objects of that one
            common.PDFIUM[cid] = {"pdf": data, "pages": witness_pages}
        add(c)

    # A tree three levels deep, a leaf beside inner nodes, and an inner node with no leaves at all.
    d = Doc("1.7")
    d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
    d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3), Ref(6), Ref(7), Ref(10)], Count=5))
    d.put(3, 0, D(Type=N("Pages"), Parent=Ref(2), Kids=[Ref(4), Ref(5)], Count=2))
    d.put(4, 0, page(4, 3))
    d.put(5, 0, page(5, 3))
    d.put(6, 0, page(6, 2))
    d.put(7, 0, D(Type=N("Pages"), Parent=Ref(2), Kids=[Ref(8)], Count=2))
    d.put(8, 0, D(Type=N("Pages"), Parent=Ref(7), Kids=[Ref(9), Ref(11)], Count=2))
    d.put(9, 0, page(9, 8))
    d.put(10, 0, D(Type=N("Pages"), Parent=Ref(2), Kids=[], Count=0))
    d.put(11, 0, page(11, 8))
    d.xref_table(page_count=5)
    summary_case("own:syntax/open/page-count-nested-tree", d, ["open.path"], [R_TREE], 5)

    d = Doc("1.7")
    d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
    d.put(2, 0, D(Type=N("Pages"), Kids=[], Count=0))
    d.xref_table(page_count=0)
    summary_case("own:syntax/open/page-count-no-pages", d, ["open.path"], [R_TREE], 0)

    d = Doc("1.7")
    d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
    d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3 + i) for i in range(150)], Count=150))
    for i in range(150):
        d.put(3 + i, 0, page(3 + i, 2))
    d.xref_table(page_count=150)
    summary_case("own:syntax/open/page-count-150-flat", d, ["open.path"], [R_TREE], 150)

    # The object count is one more than the highest number the cross-reference data holds: a table with a gap, a number
    # that only an object stream holds, and a hybrid file whose update names a higher number.
    d = Doc("1.7")
    base_doc(d)
    d.put(40, 0, D(Far=True))
    d.xref_table()
    summary_case("own:syntax/open/object-count-after-a-gap", d, ["open.path"], [R_SIZE], 1)

    d = Doc("1.5")
    d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
    d.put_objstm(4, [(2, D(Type=N("Pages"), Kids=[Ref(3)], Count=1), None),
                     (3, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 10, 10], Resources=D()), None),
                     (25, D(Highest=True), None)])
    d.xref_stream(5)
    summary_case("own:syntax/open/object-count-highest-in-object-stream", d, ["open.path"], [R_SIZE], 1)

    d = Doc("1.5")
    base_doc(d)
    d.put(5, 0, D(Producer=S(b"plain object")))
    d.put_objstm(6, [(7, D(Hidden=True), None), (8, D(Hidden=True, Pi=Rl(3.5)), None)], hidden=True)
    d.xref_table(info=5, ident=[S(b"0123456789abcdef"), S(b"fedcba9876543210")])
    d.put(10, 0, D(Updated=S(b"in the update table")))
    # The update's stream is numbered below the highest object: whether a table-less stream counts as "known" is then moot.
    d.hybrid(9, info=5, ident=[S(b"0123456789abcdef"), S(b"fedcba9876543210")])
    summary_case("own:syntax/open/hybrid-file", d, ["open.path"], [R_SIZE, "ISO 32000-2 7.5.8.4 (hybrid-reference files)"], 1)

    # -- TryOpen ----------------------------------------------------------------------------------------------------------
    d = info_doc()
    for src in SOURCES:
        add(spec(f"own:syntax/try-open/valid-{src}", "try_open", d.finish(), {"status": "ok", "opened": True}, ["open.tryopen"], [R_TRY],
                 {"source": src}, requires=["try_open", f"try_open:{src}"]))
    for name, data in (("not-a-pdf", b"plain text, not a PDF\n"), ("empty", b""), ("header-only", b"%PDF-1.7\n")):
        add(spec(f"own:syntax/try-open/{name}", "try_open", data, {"status": "ok", "opened": False, "category": "format", "object_number": -1, "offset": -1}, ["open.tryopen", "open.error.format"],
                 [R_TRY + "; the error names no object or offset (-1) when the damage is in no object"], {"source": "bytes"}))
    # Well-formed objects and table, but no object is a catalog and the trailer names none.
    d = Doc("1.7")
    d.put(1, 0, D(Type=N("Pages"), Kids=[], Count=0))
    d.put(2, 0, D(Note=S(b"no catalog anywhere in this file")))
    d.xref_table(root=1)
    data = d.finish().replace(b"/Root 1 0 R", b"/Foo  1 0 R")
    add(spec("own:syntax/try-open/no-catalog", "try_open", data, {"status": "ok", "opened": False, "category": "format", "object_number": -1, "offset": -1},
             ["open.tryopen", "open.error.format"], [R_TRY + " (7.5.5, Table 15: Root is required); the error names no object or offset (-1)"], {"source": "bytes"}))
    d = Doc("1.7")
    base_doc(d)
    for n in range(5, 15):
        d.put(n, 0, n)
    d.xref_table()
    add(spec("own:syntax/try-open/limit-max-objects", "try_open", d.finish(), {"status": "ok", "opened": False, "category": "limit"},
             ["open.tryopen", "open.error.limit"], ["A bound the caller sets (a limit on the number of objects) is checked before the work: the open fails with the limit error"],
             {"source": "bytes", "limits": {"MaxObjects": 8}}, requires=["try_open", "try_open:limits"]))
    add(spec("own:syntax/try-open/limit-not-reached", "try_open", d.finish(), {"status": "ok", "opened": True},
             ["open.tryopen", "open.error.limit"], ["The same file under a limit it does not reach opens"],
             {"source": "bytes", "limits": {"MaxObjects": 100}}, requires=["try_open", "try_open:limits"]))

    # -- OpenRead -----------------------------------------------------------------------------------------------------------
    d = Doc("1.7")
    base_doc(d)
    d.put(5, 0, D(Producer=S(b"kit")))
    d.xref_table(info=5)
    data = d.finish()
    for edit, extra in (("none", {}), ("set_info", {}), ("remove_object", {"object": 5}), ("set_object", {"object": 5})):
        add(spec(f"own:syntax/open-read/{edit.replace('_', '-')}", "open_read", data, {"status": "ok", "length": len(data), "sha256": sha(data)},
                 ["open.openread"], ["The original source bytes are what OpenRead yields, whatever edits the mutable view has made"],
                 dict({"edit": edit}, **extra), requires=["open_read", "open_read:edit"] if edit != "none" else ["open_read"]))

    # -- a file that changes while it is open ----------------------------------------------------------------------------
    d = Doc("1.7")
    base_doc(d)
    pad = bytes((i * 37 + 5) % 251 for i in range(150_000))
    d.put_stream(5, 0, {}, pad)
    d.xref_table()
    data = d.finish()
    raw_sha, raw_len = sha(pad), len(pad)
    add(spec("own:syntax/source-changed/unchanged-control", "source_changed", data, {"status": "ok", "length": raw_len, "sha256": raw_sha},
             ["open.error.sourcechanged"], ["A file that is not touched reads as it was"], {"mutation": "none", "object": 5}))
    for m in ("truncate", "append", "shorten-by-one"):
        add(spec(f"own:syntax/source-changed/{m}", "source_changed", data, {"status": "error", "category": "source_changed"}, ["open.error.sourcechanged"],
                 ["A file opened by path whose length changed since open raises the source-changed error instead of returning other bytes (PdfSourceChangedException: Open, 'a file or seekable stream whose length changed since open throws')"],
                 {"mutation": m, "object": 5}))

    # -- text strings -----------------------------------------------------------------------------------------------------------
    def dec(name, raw: bytes, text: str, note=""):
        add(spec(f"own:syntax/text-string/decode-{name}", "text_string", None, {"status": "ok", "text": text}, ["cos.string.text"],
                 [R_TEXT + note], {"decode_hex": raw.hex()}))
    dec("ascii", b"Hello, world", "Hello, world")
    dec("empty", b"", "")
    dec("pdfdoc-latin1-high", bytes(range(0xA1, 0xAD)) + bytes(range(0xAE, 0x100)), "".join(chr(c) for c in list(range(0xA1, 0xAD)) + list(range(0xAE, 0x100))), ": codes A1 to FF other than AD are Latin-1")
    pd80 = "\u2022\u2020\u2021\u2026\u2014\u2013\u0192\u2044\u2039\u203a\u2212\u2030\u201e\u201c\u201d\u2018\u2019\u201a\u2122\ufb01\ufb02\u0141\u0152\u0160\u0178\u017d\u0131\u0142\u0153\u0161\u017e"
    dec("pdfdoc-80-to-9e", bytes(range(0x80, 0x9F)), pd80, ": codes 80 to 9E (Table D.2)")
    dec("pdfdoc-euro-a0", b"\xa0", "\u20ac", ": code A0 is the euro sign")
    dec("pdfdoc-accents-18-to-1f", bytes(range(0x18, 0x20)), "\u02d8\u02c7\u02c6\u02d9\u02dd\u02db\u02da\u02dc", ": codes 18 to 1F are the spacing accents")
    dec("pdfdoc-controls", b"a\tb\nc\rd", "a\tb\nc\rd")
    dec("utf16be-bom", b"\xfe\xff\x00H\x00i\x00 \x26\x3a", "Hi \u263a")
    dec("utf16be-surrogate-pair", b"\xfe\xff\xd8\x3d\xde\x00", "\U0001F600")
    dec("utf16be-bom-only", b"\xfe\xff", "")
    dec("utf16be-language-escape", b"\xfe\xff\x00\x1b\x00e\x00n\x00\x1b\x00H\x00i", "Hi", ": language escape sequences are removed")
    dec("utf16le-bom", b"\xff\xfeH\x00i\x00", "Hi", " (the byte-order mark FF FE selects little-endian)")
    dec("utf8-bom", b"\xef\xbb\xbfcaf\xc3\xa9 \xe2\x82\xac", "caf\u00e9 \u20ac", " (PDF 2.0: UTF-8 with a byte-order mark)")
    dec("utf8-bom-four-byte-sequence", b"\xef\xbb\xbf\xf0\x9f\x98\x80", "\U0001F600")
    for name, text in (("ascii", "Plain ASCII text"), ("empty", ""), ("latin1", "caf\u00e9 \u00bd \u00ff"), ("euro-and-quotes", "\u20ac \u201cquoted\u201d \u2022"),
                       ("cjk", "\u65e5\u672c\u8a9e\u30c6\u30ad\u30b9\u30c8"), ("emoji", "pair \U0001F600 end"), ("mixed-scripts", "\u0645\u0631\u062d\u0628\u0627 hello \u05e9\u05dc\u05d5\u05dd"),
                       ("pdfdoc-only-chars", "\u2022\u2020\u2021\u2026\u0141\u0152"), ("accents", "\u02d8\u02c7\u02c6\u02d9\u02dd\u02db\u02da\u02dc"),
                       ("newline-and-tab", "a\nb\tc"), ("long", "x" * 3000)):
        add(spec(f"own:syntax/text-string/encode-{name}", "text_string", None, {"status": "ok", "round_trip": text}, ["cos.string.text"],
                 [R_TEXT + ": a text string encodes as PDFDocEncoding or as UTF-16BE with a byte-order mark and reads back as the same text"], {"encode": text}))

    # -- references that lead nowhere, and keys ----------------------------------------------------------------------------------
    d = Doc("1.7")
    base_doc(d)
    d.put(5, 0, D(ToMissing=Ref(40), ToFree=Ref(6), ToNull=Ref(7), ToLive=Ref(8), Self=Ref(5)))
    d.put(6, 0, D(Soon=True))
    d.put(7, 0, None, body=b"null")
    d.put(8, 0, D(Alive=True))
    d.free(6)
    d.xref_table()
    data = d.finish()
    add(spec("own:syntax/reference/resolve-missing-free-null", "resolve", data,
             {"status": "ok", "resolved": [None, None, None, D(Alive=True), D(ToMissing=Ref(40), ToFree=Ref(6), ToNull=Ref(7), ToLive=Ref(8), Self=Ref(5))],
              "got": [None, None, None, D(Alive=True)], "objects": [None, None, None, None]},
             ["open.getobject", "cos.reference.chain"], [R_REF + "; 7.5.4: a free entry has no object"],
             {"resolve": [[40, 0], [6, 0], [7, 0], [8, 0], [5, 0]], "get": [[5, "ToMissing"], [5, "ToFree"], [5, "ToNull"], [5, "ToLive"]], "objects": [40, 6, 7, 99]}))
    d = Doc("1.7")
    base_doc(d)
    d.put_raw(5, 0, b"5 0 obj\n6 0 R\nendobj\n", None)
    d.put_raw(6, 0, b"6 0 obj\n7 0 R\nendobj\n", None)
    d.put(7, 0, S(b"end of the chain"))
    d.put_raw(8, 0, b"8 0 obj\n9 0 R\nendobj\n", None)
    d.put_raw(9, 0, b"9 0 obj\n8 0 R\nendobj\n", None)
    d.put(10, 0, D(Chain=Ref(5), Loop=Ref(8)))
    d.xref_table()
    data = d.finish()
    add(spec("own:syntax/reference/chain-and-loop", "resolve", data,
             {"status": "ok", "got": [{"any_of": [None, S(b"end of the chain")]}, None]},
             ["cos.reference.chain"], ["ISO 32000-2 7.3.10: an indirect object's value is not a reference, so a chain has no defined value (null, or the object it ends at); a loop has no value at all and reads as null"],
             {"get": [[10, "Chain"], [10, "Loop"]]}))
    d = Doc("1.7")
    base_doc(d)
    d.put_raw(5, 0, b"5 0 obj\n<</A 1/A 2/B 3>>\nendobj\n", None)
    d.put_raw(6, 0, b"6 0 obj\n<</A 1 2 3/B 4/C/D>>\nendobj\n", None)
    d.put_raw(7, 0, b"7 0 obj\n<</A/B 7 /C 8>>\nendobj\n", None)
    d.put_raw(8, 0, b"8 0 obj\n<</K/V /Lonely>>\nendobj\n", None)
    d.xref_table()
    data = d.finish()
    exp = {"status": "ok", "version": "1.7", "objects": [
        {"number": 5, "generation": 0, "value": {"dict_subset": {"A": {"any_of": [1, 2]}, "B": 3}}},
        {"number": 6, "generation": 0, "value": {"dict_subset": {"A": 1, "B": 4, "C": N("D")}}},
        {"number": 7, "generation": 0, "value": {"dict_subset": {"A": N("B")}}},
        {"number": 8, "generation": 0, "value": {"dict_subset": {"K": N("V")}}}]}
    add(Spec(id="own:syntax/dictionary/duplicate-and-malformed-keys", suite="syntax",
             refs=["ISO 32000-2 7.3.7 (dictionary objects): keys are unique names, each followed by a value; a file that breaks this is read leniently, so only the entries that are well formed are judged, and a key given twice may keep either value"],
             expect=exp, args={"probe": [5, 8]}, op="dump", files={"input.pdf": data}, tags=tags("cos.dict.duplicate"), requires=["dump"],
             provenance={"generator": "tools/gen", "witness": "qpdf 12.3.2 keeps the last of a duplicated key and the entries around a stray token"}))

    # -- external streams ---------------------------------------------------------------------------------------------------------
    d = Doc("1.7")
    base_doc(d)
    fs = D(Type=N("Filespec"), F=S(b"outside.bin"))
    d.put_stream(5, 0, {"F": fs}, b"", None, [])
    d.put_stream(6, 0, {"F": fs}, b"bytes the file says are not the data", b"", [])
    d.xref_table()
    data = d.finish()
    last = d.revisions[-1]["objects"]
    e6 = [e for e in last if e["number"] == 6][0]
    e6["value"]["stream"]["raw"] = {"length": 0, "sha256": sha(b"")}
    e6["value"]["stream"]["decoded"] = {"length": 0, "sha256": sha(b"")}
    exp = {"status": "ok", "version": "1.7", "objects": [e for e in last if e["number"] in (5, 6)]}
    add(Spec(id="own:syntax/stream/external-file-is-empty", suite="syntax",
             refs=["ISO 32000-2 7.3.8.2 (stream extent): with an /F entry the data lives in the named file, which a library that never opens other files cannot read, so the stream is empty"],
             expect={"status": "ok", "version": "1.7", "objects": [e for e in exp["objects"]]}, args={"probe": [5, 6]}, op="dump", files={"input.pdf": data},
             tags=tags("cos.stream.external"), requires=["dump"], provenance=dict(PROV)))
    out += linearized_and_junk()
    return out


def linearized_bytes() -> tuple[bytes, dict]:
    """A linearized file (ISO 32000-2 Annex F) written by hand: a linearization dictionary, the first-page cross-reference
    section with its objects, then the other objects and the main section, whose `startxref` is the first-page section."""
    def build(offs: dict) -> tuple[bytes, dict]:
        L, T, E, H0, H1 = offs.get("L", 0), offs.get("T", 0), offs.get("E", 0), offs.get("H0", 0), offs.get("H1", 0)
        buf = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
        pos = {}
        lin = f"7 0 obj\n<</Linearized 1/L {L:010d}/H [{H0:010d} {H1:010d}]/O 9/E {E:010d}/N 1/T {T:010d}>>\nendobj\n".encode()
        pos[7] = len(buf)
        buf += lin
        first_xref = len(buf)
        # First-page section: objects 7 to 10 (the linearization dictionary, catalog, page, content), then the trailer.
        head_entries = len(buf)
        first_body_offsets = offs.get("first", [0, 0, 0, 0])
        tab = b"xref\n7 4\n" + b"".join(f"{o:010d} 00000 n \n".encode() for o in first_body_offsets)
        tab += f"trailer\n<</Size 11/Prev {offs.get('prev', 0):010d}/Root 8 0 R>>\nstartxref\n0\n%%EOF\n".encode()
        buf += tab
        for n, body in ((8, b"<</Type/Catalog/Pages 1 0 R>>"), (9, b"<</Type/Page/Parent 1 0 R/MediaBox[0 0 200 200]/Resources<<>>/Contents 10 0 R>>"),
                        (10, None)):
            pos[n] = len(buf)
            if body is None:
                buf += b"10 0 obj\n<</Length 5>>\nstream\nBT ET\nendstream\nendobj\n"
            else:
                buf += f"{n} 0 obj\n".encode() + body + b"\nendobj\n"
        end_first = len(buf)
        pos[1] = len(buf)
        buf += b"1 0 obj\n<</Type/Pages/Kids[9 0 R]/Count 1>>\nendobj\n"
        for n in (2, 3):
            pos[n] = len(buf)
            buf += f"{n} 0 obj\n<</Extra {n}>>\nendobj\n".encode()
        main = len(buf)
        buf += b"xref\n0 7\n0000000000 65535 f \n" + b"".join(f"{pos.get(n, 0):010d} 00000 n \n".encode() if n in pos else b"0000000000 00000 f \n" for n in range(1, 7))
        buf += f"trailer\n<</Size 7>>\nstartxref\n{first_xref}\n%%EOF\n".encode()
        return bytes(buf), {"pos": pos, "first_xref": first_xref, "main": main, "end_first": end_first, "head": head_entries}
    data, info = build({})
    p = info["pos"]
    data, info = build({"L": len(data), "T": info["main"], "E": info["end_first"], "H0": info["head"], "H1": 40,
                        "first": [p[7], p[8], p[9], p[10]], "prev": info["main"]})
    return data, info


def linearized_and_junk() -> list:
    out = []
    data, info = linearized_bytes()
    cat = D(Type=N("Catalog"), Pages=Ref(1))
    objs = [{"number": 1, "generation": 0, "value": D(Type=N("Pages"), Kids=[Ref(9)], Count=1)},
            {"number": 2, "generation": 0, "value": D(Extra=2)}, {"number": 3, "generation": 0, "value": D(Extra=3)},
            {"number": 7, "generation": 0, "value": D(Linearized=1, L=len(data), H=[info["head"], 40], O=9, E=info["end_first"], N=1, T=info["main"])},
            {"number": 8, "generation": 0, "value": cat},
            {"number": 9, "generation": 0, "value": D(Type=N("Page"), Parent=Ref(1), MediaBox=[0, 0, 200, 200], Resources=D(), Contents=Ref(10))},
            {"number": 10, "generation": 0, "value": stream_truth({"Length": 5}, b"BT ET", b"BT ET", [])}]
    out.append(Spec(id="own:syntax/linearized/hand-written", suite="syntax", refs=[R_LIN, "ISO 32000-2 7.5.8.4 and Annex F.3: the first-page cross-reference section and the main section are chained by /Prev"],
                    expect={"status": "ok", "version": "1.7", "objects": objs}, args={"probe": [1, 10]}, op="dump", files={"input.pdf": data},
                    tags=tags("xref.linearized"), requires=["dump"], provenance={"generator": "tools/gen/open_cases.py (hand-assembled, offsets computed)", "witness": "qpdf 12.3.2 and pdfium read the same objects and one page"}))
    common.WITNESS["own:syntax/linearized/hand-written"] = {"pdf": data, "objects": [o for o in objs], "probe": (1, 10)}
    for src in ("bytes", "path"):
        out.append(spec(f"own:syntax/linearized/summary-{src}", "open_summary", data,
                        {"status": "ok", "version": "1.7", "object_count": 11, "page_count": 1, "catalog": cat["dict"]},
                        ["xref.linearized", "open.path"], [R_LIN], {"source": src}, requires=["open_summary", f"open_summary:{src}"]))

    # -- junk before the header: offsets as the file counts them, and (PDF 2.0) from the header ------------------------------
    for junk_len in (7, 300, 1000):
        for relative in (False, True):
            junk = (b"JUNK" * 300)[:junk_len - 1] + b"\n"
            d = Doc("1.7", header=junk + b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
            if relative:
                d.bias = junk_len
            base_doc(d)
            d.put(5, 0, D(Producer=S(b"junk before the header")))
            d.xref_table(info=5)
            name = f"junk-{junk_len}-bytes-{'offsets-from-header' if relative else 'absolute-offsets'}"
            sp = from_doc(f"own:syntax/header/{name}", d, ["ISO 32000-2 7.5.2 (file header): the header may start after leading bytes; PDF 2.0 counts offsets from it"],
                          ["xref.header"], witness=True, trailer=True)
            sp.expect["version"] = "1.7"
            out.append(sp)
    return out
