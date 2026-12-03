"""Cases of the `write` suite: saving, encryption on write, the editable view, attachments, creating documents.

Every input is built here, byte by byte (tools/gen/write_docs.py), so a case knows what the document holds. The
expectation is what a save must leave behind, stated from the clause in `refs` and read from the saved bytes by qpdf,
openssl and the kit; the library under test is asked only for the bytes (and to read them back).
"""

from __future__ import annotations

import base64
import hashlib

from .casegen import Spec
from .pdfb import D, Dm, N, S, Ref
from .pdfcrypt import Crypt
from .write_docs import pages_doc, with_update, Built
from .write_signed import signed_doc

PROV = {"generator": "tools/gen/write_cases.py (the input is built byte by byte; the expectation states what the operation must leave, from the clauses in refs)",
        "witness": "qpdf 12.3.2 (--check, --json, --show-xref) reads every saved file; openssl cms verifies signatures; pdftotext reads page text where installed; the library's own dump of the saved file is compared with qpdf's"}

SAVE_REFS = ["ISO 32000-2 7.5.1 (file structure)", "ISO 32000-2 7.5.4 (cross-reference table)", "ISO 32000-2 7.5.8 (cross-reference streams)"]


def b(x: bytes) -> str:
    return base64.b64encode(x).decode("ascii")


def mk(cid: str, rows, built, args: dict, expect: dict, refs, *, inputs: dict | None = None, op: str = "save",
       input_name="input.pdf", pdf: bytes | None = None) -> Spec:
    suite = cid.split(":", 1)[1].split("/", 1)[0]
    files = {}
    data = pdf if pdf is not None else (built.pdf if built is not None else None)
    if data:
        files[input_name] = data
    extra = {}
    if inputs:
        extra["inputs"] = {}
        for name, v in inputs.items():
            files[f"{name}.pdf"] = v.pdf if hasattr(v, "pdf") else v
            extra["inputs"][name] = {"file": f"{name}.pdf"}
    return Spec(id=cid, suite=suite, refs=refs, expect={"status": "ok", **expect}, args=args, op=op, files=files,
                tags=[f"feature:{r}" for r in (rows if isinstance(rows, (list, tuple)) else [rows])],
                requires=[op], provenance=dict(PROV), operation_extra=extra)


def pg(*texts, **common):
    return [{"text": t, **common} for t in texts]


def full(options=None, **kw):
    return {"mode": "full", "options": options or {}, **kw}


def inc(options=None, **kw):
    return {"mode": "incremental", "options": options or {}, **kw}


def info(k, v):
    return {"do": "set_info", "key": k, "value": v}


def edit(target, action, **kw):
    return {"do": "edit", "target": target, "action": action, **kw}


CAT = {"catalog": True}

PAGES5 = [f"Page {i}" for i in range(1, 6)]
ID_A, ID_B = b"ABCDEFGHIJKLMNOP", b"abcdefghijklmnop"
ID_X = b"0123456789ABCDEF"


def A():
    return pages_doc(5, info={"Title": "Plain"})


def A_id():
    return pages_doc(5, info={"Title": "Plain"}, ident=[S(ID_A), S(ID_B)])


def STREAM_DOC():
    return pages_doc(5, version="1.5", xref="stream", objstm=True, compress_content=True, info={"Title": "Packed"})


def RICH():
    return pages_doc(5, version="1.7", tree="inherit", rotate=90, outlines=True, links=True, dests="names",
                     page_labels=[[0, D(S=N("r"))], [2, D(S=N("D"))]], fields=True, struct=True, xmp=True,
                     viewer_prefs={"HideToolbar": True, "DisplayDocTitle": True}, info={"Title": "Rich", "Author": "Kit"})


RICH_PAGES = [{"text": f"Page {i + 1}", "rotate": 90, "media": [0, 0, 200, 200],
               "annots": [{"subtype": "Link", "page": (i + 1) % 5 + 1, "rect": [10, 10, 60, 30]}, {"subtype": "Widget"}]} for i in range(5)]


def out(**kw):
    return {"outputs": [kw]}


# ------------------------------------------------------------------------------------------------------------
# write.save, write.save.compress, objstm, xref, version, id, deterministic, signed
# ------------------------------------------------------------------------------------------------------------

def save_cases() -> list[Spec]:
    r = []
    a = A()
    r.append(mk("own:write/save/plain-table", "write.save", a, {"steps": [], "save": full()},
                out(same_graph_as_input=True, pages=pg(*PAGES5), xref="table", header_version="1.4"), SAVE_REFS))
    rich = RICH()
    r.append(mk("own:write/save/rich-document", "write.save", rich, {"steps": [], "save": full()},
                out(same_graph_as_input=True, pages=RICH_PAGES, header_version="1.7"), SAVE_REFS + ["ISO 32000-2 7.7.3.4 (inheritance of page attributes)"]))
    c = STREAM_DOC()
    r.append(mk("own:write/save/packed-input", ["write.save", "write.save.xref"], c, {"steps": [], "save": full()},
                out(same_graph_as_input=True, pages=pg(*PAGES5), xref="stream", objstm="some"), SAVE_REFS))
    r.append(mk("own:write/save/read-only-document", "write.save", a, {"open": {"editing": False}, "steps": [], "save": full()},
                out(same_graph_as_input=True, pages=pg(*PAGES5)), SAVE_REFS))
    nested = pages_doc(6, tree="nested", info={"Title": "Nested"})
    r.append(mk("own:write/save/nested-page-tree", "write.save", nested, {"steps": [], "save": full()},
                out(same_graph_as_input=True, pages=pg(*[f"Page {i}" for i in range(1, 7)])), SAVE_REFS + ["ISO 32000-2 7.7.3 (page tree)"]))
    two_rev = with_update(pages_doc(3, info={"Title": "Old"}), lambda d: d.put(95, 0, D(Title=S(b"unused"))))
    r.append(mk("own:write/save/history-dropped", ["write.save", "write.unused"], two_rev, {"steps": [], "save": full()},
                out(same_graph_as_input=True, pages=pg("Page 1", "Page 2", "Page 3"), revisions=1), SAVE_REFS + ["ISO 32000-2 7.5.6 (incremental updates)"]))
    return r


def compress_cases() -> list[Spec]:
    r = []
    rows = "write.save.compress"
    big = b"A" * 3000
    tiny = b"abc"
    flat = b"hello hello hello hello hello hello hello hello hello hello"
    import zlib
    z = zlib.compress(flat, 9)
    hexed = flat.hex().upper().encode() + b">"

    def steps():
        return [
            {"do": "create_stream", "data": b(big), "compress": False, "as": "big"},
            {"do": "create_stream", "data": b(tiny), "compress": False, "as": "tiny"},
            {"do": "create_stream", "data": b(z), "compress": False, "as": "flate", "dict": {"Filter": {"name": "FlateDecode"}}},
            {"do": "create_stream", "data": b(hexed), "compress": False, "as": "hex", "dict": {"Filter": {"name": "ASCIIHexDecode"}}},
            edit(CAT, "dict_set", key="Big", value={"var": "big"}),
            edit(CAT, "dict_set", key="Tiny", value={"var": "tiny"}),
            edit(CAT, "dict_set", key="Flate", value={"var": "flate"}),
            edit(CAT, "dict_set", key="Hex", value={"var": "hex"}),
        ]

    base = pages_doc(2, xmp=True, info={"Title": "T"}, pad=20)
    content = "Root/Pages/Kids/0/Contents"
    on = out(pages=pg("Page 1", "Page 2"), at=[
        {"path": "Root/Big", "stream_filter": ["/FlateDecode"], "stream_decoded": b(big)},
        {"path": "Root/Tiny", "stream_filter": [], "stream_decoded": b(tiny)},
        {"path": "Root/Flate", "stream_filter": ["/FlateDecode"], "stream_decoded": b(flat)},
        {"path": "Root/Hex", "stream_filter": ["/ASCIIHexDecode"], "stream_decoded": b(flat)},
        {"path": content, "stream_filter": ["/FlateDecode"]},
        {"path": "Root/Metadata", "stream_filter": []}])
    refs = ["ISO 32000-2 7.4.4 (FlateDecode)", "ISO 32000-2 7.3.8.2 (stream dictionary, /Filter)"]
    r.append(mk("own:write/compress/on", rows, base, {"steps": steps(), "save": full({"compress": True})}, on, refs))
    off = out(pages=pg("Page 1", "Page 2"), at=[
        {"path": "Root/Big", "stream_filter": [], "stream_decoded": b(big)},
        {"path": "Root/Flate", "stream_filter": ["/FlateDecode"], "stream_decoded": b(flat)},
        {"path": "Root/Hex", "stream_filter": ["/ASCIIHexDecode"], "stream_decoded": b(flat)},
        {"path": content, "stream_filter": []},
        {"path": "Root/Metadata", "stream_filter": []}])
    r.append(mk("own:write/compress/off", rows, base, {"steps": steps(), "save": full({"compress": False})}, off, refs))
    r.append(mk("own:write/compress/default-off", rows, base, {"steps": steps(), "save": full()}, off, refs))
    already = pages_doc(2, compress_content=True)
    r.append(mk("own:write/compress/flate-input-not-recompressed", rows, already, {"steps": [], "save": full({"compress": True})},
                out(same_graph_as_input=True, pages=pg("Page 1", "Page 2"), at=[{"path": content, "stream_filter": ["/FlateDecode"]}]), refs))
    r.append(mk("own:write/compress/incremental-new-streams", ["write.save.compress", "write.incremental"], base,
                {"steps": steps()[:1] + [edit(CAT, "dict_set", key="Big", value={"var": "big"})], "save": inc({"compress": True})},
                out(prefix_of_input=True, pages=pg("Page 1", "Page 2"), at=[{"path": "Root/Big", "stream_filter": ["/FlateDecode"], "stream_decoded": b(big)}]),
                refs + ["ISO 32000-2 7.5.6 (incremental updates)"]))
    return r


def objstm_cases() -> list[Spec]:
    r = []
    rows = "write.save.objstm"
    refs = ["ISO 32000-2 7.5.7 (object streams)", "ISO 32000-2 7.5.8 (cross-reference streams)"]
    a = A()
    r.append(mk("own:write/objstm/on", [rows, "write.save.xref"], a, {"steps": [], "save": full({"xref": "stream", "object_streams": True})},
                out(same_graph_as_input=True, xref="stream", objstm="some", min_version="1.5", pages=pg(*PAGES5)), refs))
    r.append(mk("own:write/objstm/off", [rows, "write.save.xref"], a, {"steps": [], "save": full({"xref": "stream", "object_streams": False})},
                out(same_graph_as_input=True, xref="stream", objstm="none", min_version="1.5", pages=pg(*PAGES5)), refs))
    r.append(mk("own:write/objstm/default-on-with-stream-xref", rows, a, {"steps": [], "save": full({"xref": "stream"})},
                out(same_graph_as_input=True, xref="stream", objstm="some"), refs))
    r.append(mk("own:write/objstm/table-ignores-flag", rows, STREAM_DOC(), {"steps": [], "save": full({"xref": "table", "object_streams": True})},
                out(same_graph_as_input=True, xref="table", objstm="none", pages=pg(*PAGES5)), refs))
    rich = RICH()
    r.append(mk("own:write/objstm/catalog-and-streams-stay-plain", rows, rich, {"steps": [], "save": full({"xref": "stream"})},
                out(same_graph_as_input=True, xref="stream", objstm="some", pages=RICH_PAGES), refs))
    many = pages_doc(2, version="1.5", extra_objects=250)
    r.append(mk("own:write/objstm/size-bound", rows, many, {"steps": [], "save": full({"xref": "stream"})},
                out(same_graph_as_input=True, xref="stream", objstm="some", objstm_max=100, objstm_min_streams=3), refs))
    r.append(mk("own:write/objstm/encryption-dictionary-stays-plain", [rows, "write.encrypt.set.cipher"], a,
                {"steps": [], "save": full({"xref": "stream", "encryption": "set", "new_encryption": {"cipher": "aes256", "user": "pw", "owner": "own"}})},
                out(password="pw", same_graph_as_input=True, xref="stream", objstm="some", pages=pg(*PAGES5), encrypt={"R": 6, "V": 5}), refs + ["ISO 32000-2 7.6.1 (encryption)"]))
    return r


def xref_cases() -> list[Spec]:
    r = []
    rows = "write.save.xref"
    refs = ["ISO 32000-2 7.5.4 (cross-reference table)", "ISO 32000-2 7.5.8 (cross-reference streams)"]
    a, c = A(), STREAM_DOC()
    r.append(mk("own:write/xref/auto-follows-table", rows, a, {"steps": [], "save": full({"xref": "auto"})}, out(xref="table", objstm="none", same_graph_as_input=True), refs))
    r.append(mk("own:write/xref/auto-follows-stream", rows, c, {"steps": [], "save": full({"xref": "auto"})}, out(xref="stream", same_graph_as_input=True), refs))
    r.append(mk("own:write/xref/table-from-stream-input", rows, c, {"steps": [], "save": full({"xref": "table"})},
                out(xref="table", objstm="none", header_version="1.5", same_graph_as_input=True), refs))
    r.append(mk("own:write/xref/stream-from-table-input", rows, a, {"steps": [], "save": full({"xref": "stream"})},
                out(xref="stream", min_version="1.5", same_graph_as_input=True), refs))
    r.append(mk("own:write/xref/auto-follows-newest-revision", rows, with_update(pages_doc(3, info={"Title": "T"}), lambda d: None, stream=True),
                {"steps": [], "save": full({"xref": "auto"})}, out(xref="stream", same_graph_as_input=True), refs + ["ISO 32000-2 7.5.6 (incremental updates)"]))
    return r


def version_cases() -> list[Spec]:
    r = []
    rows = "write.save.version"
    refs = ["ISO 32000-2 7.5.2 (file header)", "ISO 32000-2 7.5.8 (cross-reference streams are PDF 1.5)"]
    a = A()
    r.append(mk("own:write/version/raised", rows, a, {"steps": [], "save": full({"minimum_version": "1.7"})}, out(header_version="1.7", same_graph_as_input=True), refs))
    r.append(mk("own:write/version/never-lowered", rows, pages_doc(2, version="1.7"), {"steps": [], "save": full({"minimum_version": "1.4"})},
                out(header_version="1.7", same_graph_as_input=True), refs))
    r.append(mk("own:write/version/default-keeps-document-version", rows, a, {"steps": [], "save": full()}, out(header_version="1.4"), refs))
    r.append(mk("own:write/version/stream-xref-needs-1-5", rows, a, {"steps": [], "save": full({"xref": "stream", "minimum_version": "1.3"})},
                out(header_version="1.5", xref="stream"), refs))
    r.append(mk("own:write/version/table-keeps-1-5", rows, STREAM_DOC(), {"steps": [], "save": full({"xref": "table"})}, out(header_version="1.5"), refs))
    r.append(mk("own:write/version/incremental-keeps-header", [rows, "write.incremental"], a,
                {"steps": [info("Title", "New")], "save": inc({"minimum_version": "1.7"})}, out(header_version="1.4", prefix_of_input=True), refs + ["ISO 32000-2 7.5.6"]))
    return r


def id_cases() -> list[Spec]:
    r = []
    rows = "write.save.id"
    refs = ["ISO 32000-2 14.4 (file identifiers)"]
    idx = ID_X.hex()
    r.append(mk("own:write/id/given-replaces-both", rows, A_id(), {"steps": [], "save": full({"document_id": idx})}, out(id=[idx, idx]), refs))
    r.append(mk("own:write/id/given-for-document-without-id", rows, A(), {"steps": [], "save": full({"document_id": idx})}, out(id=[idx, idx]), refs))
    r.append(mk("own:write/id/kept", rows, A_id(), {"steps": [], "save": full()}, out(id=[ID_A.hex(), ID_B.hex()]), refs))
    r.append(mk("own:write/id/derived-when-missing", rows, A(), {"steps": [], "save": full()},
                out(id="derived"), refs))
    r.append(mk("own:write/id/incremental-keeps-first", [rows, "write.incremental"], A_id(),
                {"steps": [info("Title", "N")], "save": inc({"document_id": idx})}, out(prefix_of_input=True, id=[ID_A.hex(), idx]), refs + ["ISO 32000-2 7.5.6"]))
    r.append(mk("own:write/id/incremental-new-second", [rows, "write.incremental"], A_id(),
                {"steps": [info("Title", "N")], "save": inc()}, out(prefix_of_input=True, id=[ID_A.hex(), "not:" + ID_B.hex()]), refs + ["ISO 32000-2 7.5.6"]))
    return r


def deterministic_cases() -> list[Spec]:
    r = []
    rows = "write.save.deterministic"
    refs = ["ISO 32000-2 7.5 (a file is a function of its objects)"]
    r.append(mk("own:write/deterministic/twice-in-one-run", rows, A(), {"steps": [], "save": full(times=2)}, {"outputs_equal": True, "outputs": [{}, {}]}, refs))
    r.append(mk("own:write/deterministic/second-process", rows, A(), {"steps": [], "save": full()}, {"repeat": "fresh", "outputs": [{}]}, refs))
    r.append(mk("own:write/deterministic/packed-compressed", [rows, "write.save.id"], RICH(), {"steps": [], "save": full({"xref": "stream", "compress": True, "document_id": ID_X.hex()})},
                {"repeat": "fresh", "outputs": [{"id": [ID_X.hex()] * 2}]}, refs))
    r.append(mk("own:write/deterministic/after-edits", rows, A(), {"steps": [info("Title", "E"), edit(CAT, "dict_set", key="X", value={"dict": {"A": 1}})], "save": full(times=2)},
                {"outputs_equal": True, "outputs": [{}, {}], "repeat": "process"}, refs))
    r.append(mk("own:write/deterministic/incremental", [rows, "write.incremental"], A(), {"steps": [info("Title", "E")], "save": inc(times=2)},
                {"outputs_equal": True, "outputs": [{}, {}], "repeat": "fresh"}, refs + ["ISO 32000-2 7.5.6"]))
    return r


def signed_cases() -> list[Spec]:
    r = []
    rows = "write.save.signed"
    refs = ["ISO 32000-2 12.8.1 (digital signatures: the byte range)", "RFC 5652 (CMS signed data)", "ISO 32000-2 7.5.6 (incremental updates)"]
    s = signed_doc()
    r.append(mk("own:write/signed/full-save-breaks-signature", rows, s, {"steps": [], "save": full()}, out(signatures="none_valid"), refs))
    r.append(mk("own:write/signed/incremental-keeps-signature", [rows, "write.incremental"], s, {"steps": [info("Title", "After")], "save": inc()},
                out(prefix_of_input=True, signatures=[True]), refs))
    return r


# ------------------------------------------------------------------------------------------------------------
# write.incremental, write.incremental.revisions, write.unused
# ------------------------------------------------------------------------------------------------------------

def incremental_cases() -> list[Spec]:
    r = []
    refs = ["ISO 32000-2 7.5.6 (incremental updates)"]
    a = pages_doc(5, info={"Title": "Plain"}, orphan=True)
    n = a.nums
    r.append(mk("own:write/incremental/table", "write.incremental", a,
                {"steps": [info("Title", "Changed"), edit({"page": 0}, "dict_set", key="Rotate", value=90),
                           {"do": "add_object", "value": {"dict": {"Made": {"text": "new"}}}, "as": "new"}, edit(CAT, "dict_set", key="Extra", value={"var": "new"})],
                 "save": inc()},
                out(prefix_of_input=True, xref="table", revisions=2, prev_is_input_startxref=True,
                    changed_objects=[1, n["page0"], n["info"], max(n.values()) + 1],
                    at=[{"path": "Info/Title", "is": {"text": "Changed"}}, {"path": "Root/Extra/Made", "is": {"text": "new"}}, {"path": "Root/Pages/Kids/0/Rotate", "is": 90}],
                    pages=[{"text": "Page 1", "rotate": 90}] + pg(*PAGES5[1:])), refs))
    c = pages_doc(3, version="1.5", xref="stream", objstm=True, info={"Title": "Packed"})
    r.append(mk("own:write/incremental/continues-stream-form", "write.incremental", c,
                {"steps": [info("Title", "Changed")], "save": inc()},
                out(prefix_of_input=True, xref="stream", revisions=2, prev_is_input_startxref=True, at=[{"path": "Info/Title", "is": {"text": "Changed"}}], pages=pg("Page 1", "Page 2", "Page 3")), refs))
    r.append(mk("own:write/incremental/removed-object-is-freed", ["write.incremental", "write.unused"], a,
                {"steps": [edit(CAT, "dict_set", key="Gone", value={"ref": [n["orphan"], 0]}), {"do": "remove_object", "number": n["orphan"]}], "save": inc()},
                out(prefix_of_input=True, revisions=2, absent_objects=[n["orphan"]], pages=pg(*PAGES5)), refs + ["ISO 32000-2 7.5.4 (free entries)"]))
    r.append(mk("own:write/incremental/unused-objects-kept", "write.unused", a, {"steps": [info("Title", "x")], "save": inc()},
                out(prefix_of_input=True, object_numbers_include=[n["orphan"]]), refs))
    r.append(mk("own:write/incremental/no-changes", "write.incremental", a, {"steps": [], "save": inc()}, out(prefix_of_input=True, pages=pg(*PAGES5)), refs))
    r.append(mk("own:write/incremental/same-update-twice", "write.incremental", a, {"steps": [info("Title", "x")], "save": inc(times=2)},
                {"outputs_equal": True, "outputs": [{}, {}]}, refs))
    r.append(mk("own:write/incremental/refuses-new-encryption", "write.incremental", a,
                {"steps": [], "save": inc({"encryption": "set", "new_encryption": {"cipher": "aes256", "user": "u"}})},
                {"failures": [{"step": 0, "kind": "argument"}], "outputs": []}, refs + ["ISO 32000-2 7.6 (encryption)"]))
    r.append(mk("own:write/incremental/refuses-removing-encryption", "write.incremental", a,
                {"steps": [], "save": inc({"encryption": "remove"})}, {"failures": [{"step": 0, "kind": "argument"}], "outputs": []}, refs))
    return r


def revision_cases() -> list[Spec]:
    r = []
    refs = ["ISO 32000-2 7.5.6 (incremental updates)", "ISO 32000-2 7.7.3 (page tree)"]
    b0 = pages_doc(3, info={"Title": "R0"})
    n = b0.nums
    extra_page, extra_content = 90, 91

    def grow(d):
        d.put(extra_page, 0, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 200, 200], Resources=D(Font=D(F1=Ref(n["font"]))), Contents=Ref(extra_content)))
        d.put_stream(extra_content, 0, {}, b"BT /F1 12 Tf 20 100 Td (Page 4) Tj ET")
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(p) for p in b0.pages + [extra_page]], Count=4))

    b1 = with_update(b0, grow, pages=4)
    r.append(mk("own:write/revisions/each-revision-reads-as-it-was", "write.incremental.revisions", b1,
                {"steps": [{"do": "insert_blank", "index": 4, "width": 100, "height": 100}], "save": inc()},
                out(prefix_of_input=True, revisions=3, revision_page_counts=[3, 4, 5],
                    revision_checks=[{"rev": 0, "object": 2, "key": "Count", "is": 3}, {"rev": 1, "object": 2, "key": "Count", "is": 4}, {"rev": 2, "object": 2, "key": "Count", "is": 5}],
                    pages=pg("Page 1", "Page 2", "Page 3", "Page 4", "")), refs))
    r.append(mk("own:write/revisions/original-revision-opens", "write.incremental.revisions", b0,
                {"steps": [info("Title", "R1")], "save": inc()},
                out(prefix_of_input=True, revisions=2, revision_page_counts=[3, 3], pages=pg("Page 1", "Page 2", "Page 3")), refs))
    return r


def cases() -> list[Spec]:
    out_: list[Spec] = []
    for f in (save_cases, compress_cases, objstm_cases, xref_cases, version_cases, id_cases, deterministic_cases, signed_cases,
              incremental_cases, revision_cases):
        out_ += f()
    from . import write_cases2
    return out_ + write_cases2.cases()
