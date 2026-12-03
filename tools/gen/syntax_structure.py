"""Syntax cases, file structure: header, classic tables, cross-reference streams, object streams, hybrid files and
incremental updates. Every file is written by `pdfb.Doc`; its truth is what the generator put in it."""

from __future__ import annotations

import random

from . import common
from .common import from_doc, tags, Doc, N, S, Ref, D, base_doc
from .pdfb import Rl, Dm, ser

R_TABLE = "ISO 32000-2 7.5.4 (cross-reference table)"
R_TRAILER = "ISO 32000-2 7.5.5 (file trailer)"
R_XSTM = "ISO 32000-2 7.5.8 (cross-reference streams)"
R_OBJSTM = "ISO 32000-2 7.5.7 (object streams)"
R_HYBRID = "ISO 32000-2 7.5.8.4 (compatibility with applications that do not support compressed reference streams)"
R_INCR = "ISO 32000-2 7.5.6 (incremental updates)"
R_HEADER = "ISO 32000-2 7.5.2 (file header)"

ID = [S(bytes(range(16))), S(bytes(range(16, 32)))]


def info(doc: Doc, num: int = 5) -> int:
    doc.put(num, 0, D(Producer=S(b"onepdf-kit"), Title=S(b"Synthetic file")))
    return num


def simple(version="1.7", **kw) -> Doc:
    d = Doc(version, **kw)
    base_doc(d)
    return d


def extra_objects(d: Doc, first: int, count: int) -> None:
    for i in range(count):
        d.put(first + i, 0, D(Type=N("Extra"), Index=i, Name=S(f"object {first + i}".encode())))


def cases() -> list:
    out = []
    add = out.append

    # -- header ------------------------------------------------------------------------------
    for v in ("1.0", "1.1", "1.2", "1.3", "1.4", "1.5", "1.6", "1.7", "2.0"):
        d = simple(v)
        info(d)
        d.xref_table(info=5)
        add(from_doc(f"own:syntax/header/version-{v}", d, [R_HEADER], ["xref.version", "open.path"]))
    d = Doc("1.4", binary=False)
    base_doc(d)
    d.xref_table()
    add(from_doc("own:syntax/header/no-binary-comment", d, [R_HEADER], ["xref.header"]))
    d = Doc("1.7", header=b"%PDF-1.7\r\n%\xe2\xe3\xcf\xd3\r\n")
    base_doc(d)
    d.xref_table(entry_eol=b"\r\n", line_eol=b"\r\n")
    add(from_doc("own:syntax/header/crlf-lines", d, [R_HEADER, R_TABLE], ["xref.header", "xref.table"]))

    # -- classic tables ----------------------------------------------------------------------
    d = simple()
    info(d)
    d.xref_table(info=5, ident=ID)
    add(from_doc("own:syntax/xref-table/basic", d, [R_TABLE, R_TRAILER], ["xref.table", "xref.trailer", "open.path", "open.getobject"],
                 positions=True, extra_expect={}, args={}))
    for name, eol in (("eol-crlf", b"\r\n"), ("eol-space-cr", b" \r"), ("eol-space-lf", b" \n")):
        d = simple()
        info(d)
        d.xref_table(info=5, entry_eol=eol)
        add(from_doc(f"own:syntax/xref-table/entry-{name}", d, [R_TABLE + ": each entry is exactly 20 bytes, with a two-character end of line"], ["xref.table"]))
    d = simple()
    info(d)
    d.xref_table(info=5, line_eol=b"\r\n", entry_eol=b"\r\n")
    add(from_doc("own:syntax/xref-table/crlf-section", d, [R_TABLE], ["xref.table"]))
    d = simple()
    info(d)
    d.xref_table(info=5, line_eol=b"\r", entry_eol=b" \r")
    add(from_doc("own:syntax/xref-table/cr-only-section", d, [R_TABLE], ["xref.table"]))

    # Subsections with gaps: numbers that have no entry are absent.
    d = simple()
    for n in (6, 7, 12, 13, 14, 30):
        d.put(n, 0, D(Type=N("Extra"), N=n))
    d.xref_table()
    add(from_doc("own:syntax/xref-table/subsections-with-gaps", d, [R_TABLE + ": one subsection per run of numbers"], ["xref.table", "open.getobject"]))

    # Free entries: a deleted object is a free entry with the generation one higher, chained from entry 0.
    d = simple()
    extra_objects(d, 5, 5)
    d.declare_free(7, 1)
    d.cur.pop(7, None)
    d.dirty[7] = ("f", 0, 1)
    d.declare_free(9, 4)
    d.cur.pop(9, None)
    d.xref_table()
    add(from_doc("own:syntax/xref-table/free-entries", d, [R_TABLE + ": the free list, generation numbers of freed entries"], ["xref.table", "open.getobject"]))
    # A reference to a freed object stays a reference in the dictionary that holds it; the object itself is absent.
    d = simple()
    d.put(5, 0, D(Held=Ref(6), Also=Ref(7)))
    d.put(7, 0, D(Alive=True))
    d.declare_free(6, 1)
    d.xref_table()
    add(from_doc("own:syntax/xref-table/reference-to-free-object", d, [R_TABLE + "; ISO 32000-2 7.3.10: an indirect reference to a free or missing object is the null object"], ["xref.table", "cos.reference", "open.getobject"]))

    d = simple()
    d.put(5, 3, D(Gen=3))
    d.put(6, 65534, D(Gen=65534))
    d.put(7, 0, D(To5=Ref(5, 3), To6=Ref(6, 65534)))
    d.xref_table()
    add(from_doc("own:syntax/xref-table/generation-numbers", d, [R_TABLE + ": an in-use entry's generation number is the one in its object header"], ["xref.table", "cos.reference"]))

    d = Doc("1.7")
    base_doc(d)
    for i in range(5, 305):
        d.put(i, 0, i * 7 - 1000)
    d.xref_table()
    add(from_doc("own:syntax/xref-table/three-hundred-objects", d, [R_TABLE], ["xref.table", "open.getobject"], positions=True))

    d = Doc("1.7")
    base_doc(d)
    pad = bytes((i * 37 + 11) % 251 for i in range(120_000))
    d.put_stream(5, 0, {}, pad)
    d.put(6, 0, D(AfterPad=True))
    d.xref_table()
    add(from_doc("own:syntax/xref-table/offsets-past-99999", d, [R_TABLE + ": ten-digit offsets"], ["xref.table"], positions=True))

    d = simple()
    info(d)
    d.xref_table(info=5, ident=ID)
    add(from_doc("own:syntax/trailer/id-and-info", d, [R_TRAILER], ["xref.trailer"]))
    d = simple()
    d.xref_table(ident=[S(b""), S(b"\xff" * 16)], size=None)
    add(from_doc("own:syntax/trailer/id-odd-lengths", d, [R_TRAILER + ": /ID is an array of two byte strings"], ["xref.trailer"]))
    d = simple()
    d.xref_table(eof=b"%%EOF")
    add(from_doc("own:syntax/trailer/eof-without-end-of-line", d, [R_TRAILER], ["xref.table"]))
    d = simple()
    d.xref_table(eof=b"%%EOF\r\n", tail_sep=b"\r\n")
    add(from_doc("own:syntax/trailer/startxref-crlf", d, [R_TRAILER], ["xref.table"]))
    d = simple()
    d.xref_table()
    d.buf += b"\n\n\r\n  \n"
    add(from_doc("own:syntax/trailer/white-space-after-eof", d, [R_TRAILER], ["xref.table"], trailer=True))

    # -- cross-reference streams -----------------------------------------------------------------
    widths = [((1, 2, 1), "w-1-2-1"), ((1, 3, 2), "w-1-3-2"), ((1, 4, 2), "w-1-4-2"), ((1, 4, 1), "w-1-4-1"),
              ((2, 3, 1), "w-2-3-1"), ((1, 8, 2), "w-1-8-2"), ((1, 2, 0), "w-1-2-0-zero-generation-width"),
              ((0, 2, 0), "w-0-2-0-all-fields-default"), ((3, 3, 3), "w-3-3-3"), ((1, 5, 3), "w-1-5-3")]
    for w, name in widths:
        d = simple("1.5")
        info(d)
        zero = 0 in w
        d.xref_stream(6, w=w, info=5, ident=ID if not zero else None, first_free=not zero)
        add(from_doc(f"own:syntax/xref-stream/{name}", d, [R_XSTM + ": /W gives the byte width of each field; a zero width means the default value"], ["xref.stream", "xref.objstm" if False else "xref.stream"],
                     extra_expect={}))
    for name, kw in (("no-filter", dict(flate=False)), ("flate-no-predictor", dict(predictor=None)),
                     ("flate-png-up-predictor", dict(predictor=12)), ("flate-png-paeth-predictor", dict(predictor=14))):
        d = simple("1.5")
        info(d)
        d.xref_stream(6, info=5, **kw)
        add(from_doc(f"own:syntax/xref-stream/{name}", d, [R_XSTM + "; ISO 32000-2 7.4.4.4 (predictors)"], ["xref.stream"]))
    d = simple("1.5")
    info(d)
    d.xref_stream(6, info=5, index_default=True)
    add(from_doc("own:syntax/xref-stream/index-omitted", d, [R_XSTM + ": /Index defaults to [0 Size]"], ["xref.stream"]))
    d = simple("1.5")
    for n in (7, 8, 20, 21, 22, 90):
        d.put(n, 0, D(N=n))
    d.xref_stream(6, first_free=True)
    add(from_doc("own:syntax/xref-stream/index-several-subsections", d, [R_XSTM + ": /Index lists one pair per subsection"], ["xref.stream"]))
    d = simple("1.5")
    extra_objects(d, 5, 4)
    d.declare_free(7, 2)
    d.cur.pop(7, None)
    d.dirty[7] = ("f", 0, 2)
    d.xref_stream(10)
    add(from_doc("own:syntax/xref-stream/free-entries-and-generations", d, [R_XSTM + ": type 0 entries carry the next free object and the generation to use"], ["xref.stream"]))
    d = simple("1.5")
    d.put(5, 7, D(Gen=7))
    d.put(6, 0, D(To5=Ref(5, 7)))
    d.xref_stream(8)
    add(from_doc("own:syntax/xref-stream/generation-numbers", d, [R_XSTM], ["xref.stream", "cos.reference"]))
    d = Doc("2.0")
    base_doc(d)
    info(d)
    d.xref_stream(6, info=5, ident=ID)
    add(from_doc("own:syntax/xref-stream/pdf-2-0", d, [R_XSTM], ["xref.stream", "xref.version"]))

    # -- object streams -----------------------------------------------------------------------
    def objstm_base(version="1.5"):
        d = Doc(version)
        d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
        return d

    d = objstm_base()
    page_members = [(2, D(Type=N("Pages"), Kids=[Ref(3)], Count=1), None),
                    (3, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 200, 200], Resources=D()), None),
                    (5, D(Producer=S(b"in an object stream"), Pi=Rl(3.25)), None)]
    d.put_objstm(4, page_members)
    d.xref_stream(6, info=5)
    add(from_doc("own:syntax/objstm/basic-flate", d, [R_OBJSTM], ["xref.objstm", "xref.stream"], positions=True))
    d = objstm_base()
    d.put_objstm(4, page_members, flate=False)
    d.xref_stream(6, info=5)
    add(from_doc("own:syntax/objstm/unfiltered", d, [R_OBJSTM], ["xref.objstm"]))
    d = objstm_base()
    d.put_objstm(4, page_members, gap=b"\r\n")
    d.xref_stream(6, info=5)
    add(from_doc("own:syntax/objstm/crlf-between-objects", d, [R_OBJSTM + ": the objects are separated by white space"], ["xref.objstm"]))
    d = objstm_base()
    d.put_objstm(4, list(reversed(page_members)))
    d.xref_stream(6, info=5)
    add(from_doc("own:syntax/objstm/members-out-of-number-order", d, [R_OBJSTM + ": the header lists number and offset pairs in any order"], ["xref.objstm"]))
    d = objstm_base()
    d.put_objstm(4, page_members[:2])
    d.put_objstm(6, [page_members[2], (7, D(Second=True), None), (8, [1, 2, [3]], None)])
    d.xref_stream(9, info=5)
    add(from_doc("own:syntax/objstm/two-object-streams", d, [R_OBJSTM], ["xref.objstm"], positions=True))
    d = objstm_base()
    d.put_objstm(4, page_members[:2])
    d.put_objstm(6, [page_members[2], (7, D(Second=True), None)], extends=4)
    d.xref_stream(9, info=5)
    add(from_doc("own:syntax/objstm/extends", d, [R_OBJSTM + ": /Extends names an earlier object stream"], ["xref.objstm"]))
    d = objstm_base()
    ms = [(2, D(Type=N("Pages"), Kids=[Ref(3)], Count=1), None), (3, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 200, 200], Resources=D()), None)]
    ms += [(10 + i, D(Index=i, Text=S(f"member {i}".encode()), Real=Rl(i / 8)), None) for i in range(200)]
    d.put_objstm(4, ms)
    d.xref_stream(5, w=(1, 3, 2))
    add(from_doc("own:syntax/objstm/two-hundred-members", d, [R_OBJSTM], ["xref.objstm"]))
    d = objstm_base()
    values = [(2, D(Type=N("Pages"), Kids=[Ref(3)], Count=1), None),
              (3, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 200, 200], Resources=D()), None),
              (10, True, None), (11, 42, None), (12, Rl(-1.5), None), (13, S(b"\x00\xffbytes"), None), (14, N("A#20Name"), None),
              (15, [1, [2, [3, None]], D(K=Ref(2))], None), (16, D(Nested=D(Deeper=[S(b"x")])), None)]
    d.put_objstm(4, values)
    d.xref_stream(5)
    add(from_doc("own:syntax/objstm/every-object-type", d, [R_OBJSTM + ": any object that is not a stream, including numbers, arrays and strings"], ["xref.objstm"]))
    d = Doc("1.5")
    d.put_objstm(4, [(1, D(Type=N("Catalog"), Pages=Ref(2)), None), (2, D(Type=N("Pages"), Kids=[Ref(3)], Count=1), None),
                     (3, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 200, 200], Resources=D()), None)])
    d.xref_stream(5)
    add(from_doc("own:syntax/objstm/catalog-in-object-stream", d, [R_OBJSTM], ["xref.objstm"]))
    # An object stream and an ordinary object side by side with objects of generation > 0 elsewhere.
    d = objstm_base()
    d.put(7, 2, D(Plain=True))
    d.put_objstm(4, page_members)
    d.xref_stream(6, info=5)
    add(from_doc("own:syntax/objstm/compressed-objects-have-generation-zero", d, [R_OBJSTM + "; ISO 32000-2 7.5.8.3: a compressed object's generation number is zero"], ["xref.objstm", "cos.reference"], positions=True))

    # -- hybrid files -----------------------------------------------------------------------------
    def hybrid_base():
        d = Doc("1.5")
        base_doc(d)
        d.put(5, 0, D(Producer=S(b"plain object")))
        d.put_objstm(6, [(7, D(Hidden=True, N=7), None), (8, D(Hidden=True, Pi=Rl(3.5)), None), (9, [1, 2, [3]], None)], hidden=True)
        d.xref_table(info=5)
        return d

    d = hybrid_base()
    d.put(10, 0, D(Updated=S(b"in the update table")))
    d.hybrid(11, info=5)
    add(from_doc("own:syntax/hybrid/basic", d, [R_HYBRID], ["xref.hybrid", "xref.objstm", "xref.revisions"], revisions=True, positions=True))
    d = hybrid_base()
    d.put(10, 0, D(Updated=True))
    d.hybrid(11, info=5, flate=False, w=(1, 3, 1))
    add(from_doc("own:syntax/hybrid/unfiltered-stream-and-wide-fields", d, [R_HYBRID], ["xref.hybrid"]))
    d = hybrid_base()
    d.put(10, 0, D(Updated=True))
    d.hybrid(11, info=5)
    d.put(12, 0, D(AfterHybrid=True))
    d.put(5, 0, D(Producer=S(b"changed after the hybrid section")))
    d.xref_table(info=5)
    add(from_doc("own:syntax/hybrid/table-update-after-hybrid", d, [R_HYBRID, R_INCR], ["xref.hybrid", "xref.revisions", "xref.revisions.objects"], revisions=True))

    # -- incremental updates -------------------------------------------------------------------------
    def update_base(table=True):
        d = simple()
        info(d)
        d.xref_table(info=5, ident=ID)
        return d

    d = update_base()
    d.put(5, 0, D(Producer=S(b"changed in the update"), Title=S(b"Synthetic file"), Added=True))
    d.xref_table(info=5, ident=ID)
    add(from_doc("own:syntax/incremental/replace-object", d, [R_INCR], ["xref.revisions", "xref.revisions.objects", "xref.prev"], revisions=True))
    d = update_base()
    d.put(6, 0, D(New=S(b"added")))
    d.xref_table(info=5, ident=ID)
    add(from_doc("own:syntax/incremental/add-object", d, [R_INCR], ["xref.revisions", "xref.revisions.objects"], revisions=True))
    d = update_base()
    d.put(6, 0, D(Soon=S(b"deleted")))
    d.xref_table(info=5)
    d.free(6)
    d.xref_table(info=5)
    add(from_doc("own:syntax/incremental/delete-object", d, [R_INCR + "; ISO 32000-2 7.5.4: a deleted object becomes a free entry with its generation raised"], ["xref.revisions", "xref.revisions.objects", "xref.table"], revisions=True))
    d = update_base()
    d.put(6, 0, D(First=True))
    d.xref_table(info=5)
    d.free(6)
    d.xref_table(info=5)
    d.put(6, 1, D(Second=True))
    d.xref_table(info=5)
    add(from_doc("own:syntax/incremental/number-reused-with-higher-generation", d, [R_INCR + "; ISO 32000-2 7.5.4"], ["xref.revisions", "xref.revisions.objects", "xref.table"], revisions=True))
    d = update_base()
    for i in range(3):
        d.put(6 + i, 0, D(Revision=i + 1))
        d.put(5, 0, D(Producer=S(f"update {i + 1}".encode())))
        d.xref_table(info=5, ident=ID)
    add(from_doc("own:syntax/incremental/four-revisions", d, [R_INCR], ["xref.revisions", "xref.revisions.objects", "xref.prev"], revisions=True))
    d = update_base()
    d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3), Ref(6)], Count=2))
    d.put(6, 0, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 100, 100], Resources=D()))
    d.xref_table(info=5, page_count=2)
    add(from_doc("own:syntax/incremental/page-added", d, [R_INCR], ["xref.revisions", "xref.revisions.objects"], revisions=True))
    d = update_base()
    d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2), PageMode=N("UseOutlines")))
    d.xref_table(info=5)
    add(from_doc("own:syntax/incremental/catalog-replaced", d, [R_INCR], ["xref.revisions", "xref.trailer"], revisions=True))
    # Update with an xref stream after a classic section, and after another xref stream.
    d = update_base()
    d.put(6, 0, D(New=True))
    d.put(5, 0, D(Producer=S(b"by xref stream")))
    d.xref_stream(7, info=5, ident=ID)
    add(from_doc("own:syntax/incremental/table-then-xref-stream", d, [R_INCR + "; ISO 32000-2 7.5.8: a file may mix table and stream sections"], ["xref.revisions", "xref.stream", "xref.prev"], revisions=True))
    d = simple("1.5")
    info(d)
    d.xref_stream(6, info=5)
    d.put(7, 0, D(Added=True))
    d.put(5, 0, D(Producer=S(b"second stream")))
    d.xref_stream(8, info=5)
    add(from_doc("own:syntax/incremental/two-xref-streams", d, [R_INCR], ["xref.revisions", "xref.stream", "xref.prev"], revisions=True))
    d = simple("1.5")
    info(d)
    d.xref_stream(6, info=5)
    d.put(7, 0, D(Added=True))
    d.free(3)
    d.put(3, 1, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 300, 300], Resources=D(), Contents=Ref(4)))
    d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3, 1)], Count=1))
    d.xref_stream(8, info=5)
    add(from_doc("own:syntax/incremental/xref-stream-free-and-reuse", d, [R_INCR + "; ISO 32000-2 7.5.8.3"], ["xref.revisions", "xref.stream"], revisions=True))
    # Replace a compressed object by an ordinary one, and add an object stream in the update.
    d = Doc("1.5")
    d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
    d.put_objstm(4, page_members)
    d.xref_stream(6, info=5)
    d.put(5, 0, D(Producer=S(b"now an ordinary object")))
    d.put_objstm(7, [(8, D(InUpdate=True), None)])
    d.xref_stream(9, info=5)
    add(from_doc("own:syntax/incremental/compressed-object-replaced", d, [R_INCR + "; " + R_OBJSTM], ["xref.revisions", "xref.revisions.objects", "xref.objstm"], revisions=True))
    # Hybrid update.
    d = update_base()
    d.put_objstm(7, [(8, D(Compressed=True), None)], hidden=True)
    d.xref_table(info=5)
    d.put(5, 0, D(Producer=S(b"hybrid update")))
    d.hybrid(9, info=5)
    add(from_doc("own:syntax/incremental/hybrid-update", d, [R_INCR + "; " + R_HYBRID], ["xref.revisions", "xref.hybrid"], revisions=True))
    # Newest trailer wins; Root/Info/ID of the newest trailer that has them.
    d = update_base()
    d.put(5, 0, D(Producer=S(b"newer info")))
    d.xref_table(info=5, ident=[S(b"a" * 16), S(b"b" * 16)])
    add(from_doc("own:syntax/incremental/trailer-id-replaced", d, [R_INCR, R_TRAILER], ["xref.trailer", "xref.revisions"], revisions=True))
    return out
