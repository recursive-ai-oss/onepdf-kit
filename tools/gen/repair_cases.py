"""Repair cases: damaged files whose intended objects are known by construction (docs/suite-repair.md).

Each case builds a sound document with the kit's writer (so every object, stream and page is known), damages the
bytes in one stated way, and expects the objects the damage leaves intact, the diagnostics a repair must raise and,
where the case is about pages, the page tree as the repair rules read it.
"""

from __future__ import annotations

import copy
import re
import zlib

from . import common
from .casegen import Spec
from .common import PROV, WITNESS, tags
from .pdfb import Doc, N, S, Ref, D, Rl, ser, stream_truth

R_FILE = "ISO 32000-2 7.5 (file structure)"
R_XREF = "ISO 32000-2 7.5.4 (cross-reference table)"
R_TRAILER = "ISO 32000-2 7.5.5 (file trailer)"
R_HEADER = "ISO 32000-2 7.5.2 (file header)"
R_LEN = "ISO 32000-2 7.3.8.2 (stream objects: /Length and the end-of-line before endstream)"
R_OBJ = "ISO 32000-2 7.3.10 (indirect objects)"
R_OBJSTM = "ISO 32000-2 7.5.7 (object streams)"
R_PAGES = "ISO 32000-2 7.7.3 (page tree), 7.7.3.3 (page objects), 7.7.3.4 (inheritance)"
R_BOXES = "ISO 32000-2 14.11.2 (page boundaries)"
R_REPAIR = "onepdf-csharp docs/repair.md (the family's repair rules)"

REPAIR_PROV = {
    "generator": "tools/gen/repair_cases.py: a sound file from the kit's writer, then one stated byte-level damage; "
                 "the intended objects are known by construction",
    "witness": "qpdf 12.3.2 recovers the same objects where it can read the file (build.py --witness); pypdfium2 5.9.0 counts the pages; cases neither reads the same way are named in docs/suite-repair.md",
}
LETTER = [0, 0, 612, 792]


def strip(entries, drop=()):
    out = []
    for e in copy.deepcopy(entries):
        if e["number"] in drop:
            continue
        e.pop("offset", None)
        e.pop("container", None)
        out.append(e)
    return out


def std_doc(npages: int = 1, info: bool = True, mediabox=True, version: str = "1.7") -> tuple[Doc, dict]:
    """Catalog 1, page tree 2, page i at 3+2i with its content at 4+2i, then the Info dictionary."""
    d = Doc(version)
    kids = [3 + 2 * i for i in range(npages)]
    d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
    d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(k) for k in kids], Count=npages))
    for i, k in enumerate(kids):
        body = dict(Type=N("Page"), Parent=Ref(2), Resources=D(), Contents=Ref(k + 1))
        if mediabox:
            body["MediaBox"] = [0, 0, 200, 200]
        d.put(k, 0, D(**body))
        d.put_stream(k + 1, 0, {}, f"0 0 {10 + i} {10 + i} re f".encode())
    ids = {"info": 3 + 2 * npages}
    if info:
        d.put(ids["info"], 0, D(Title=S(b"Repair"), Producer=S(b"kit")))
    ids["hi"] = ids["info"] + 3
    return d, ids


ID = [S(b"0123456789abcdef"), S(b"0123456789abcdef")]


def finish(d: Doc, ids: dict, **kw) -> bytes:
    d.xref_table(info=ids["info"] if ids.get("info") in d.cur else None, ident=ID, **kw)
    return d.finish()


def offset_of(data: bytes, num: int, gen: int = 0) -> int:
    m = re.search(rb"(?m)^%d %d obj\b" % (num, gen), data)
    if not m:
        raise ValueError(f"object {num} not found")
    return m.start()


def entry(off: int, gen: int = 0) -> bytes:
    return b"%010d %05d n" % (off, gen)


def caps(args: dict) -> list[str]:
    out = ["inspect", "inspect:diagnostics"]
    if args.get("pages"):
        out.append("inspect:pages")
    if args.get("metadata"):
        out.append("inspect:metadata")
    if args.get("limits") or "limits" in args.get("open", {}):
        out.append("inspect:limits")
    if "interpret" in args:
        out.append("inspect:interpret")
    return sorted(set(out))


def make(cid, data, rows, refs, expect, args=None, *, witness=None, suite="repair", provenance=None) -> Spec:
    a = dict(args or {})
    s = Spec(id=cid, suite=suite, refs=refs, expect=expect, args=a, op="inspect", files={"input.pdf": data},
             tags=tags(*rows), requires=caps(a), provenance=provenance or dict(REPAIR_PROV))
    if witness:
        WITNESS[cid] = witness
    return s


def ok_case(cid, data, d: Doc, rows, refs, *, drop=(), override=None, trailer=("Root",), diag=None, args=None, pages=None,
            lost=None, version="x", extra=None, witness=True, resolved=None, lenient=(), catalog=None, objects=True, pdfium=None):
    """Expect the objects of `d` (less `drop`, with `override` values) and the stated trailer entries."""
    hi = max(d.max_num, max(d.cur, default=1)) + 3
    objs = strip(d.revisions[-1]["objects"] if d.revisions else [{"number": n, **e} for n, e in sorted(d.cur.items())], drop)
    for e in objs:
        if override and e["number"] in override:
            e["value"] = override[e["number"]]
    a = {"probe": [1, hi]}
    a.update(args or {})
    ex = {"status": "ok"}
    if objects:
        ex["objects"] = objs
    else:
        a.pop("probe")
    last_trailer = d.revisions[-1]["trailer"] if d.revisions else {}
    if trailer:
        ex["trailer"] = {k: last_trailer[k] for k in trailer if k in last_trailer}
    if version != "x":
        ex["version"] = version
    if diag is not None:
        ex["diagnostics"] = diag
    if pages is not None:
        a["pages"] = True
        ex.update(pages)
    if lost is not None:
        a["pages"] = True
        ex["lost_pages"] = lost
    if resolved is not None:
        a["resolve"] = [{"object": r[0], "key": r[1]} for r in resolved]
        ex["resolved"] = [{"object": r[0], "key": r[1], "value": r[2]} for r in resolved]
    if catalog is not None:
        a["catalog"] = True
        ex["catalog"] = catalog
    if lenient:
        ex["lenient_length"] = list(lenient)
    if extra:
        ex.update(extra)
    wit = None
    if witness and objects:
        wit = {"pdf": data, "objects": [{"number": e["number"], **{k: v for k, v in e.items() if k != "number"}} for e in objs], "probe": (1, hi)}
    if pdfium is not None:
        common.PDFIUM[cid] = {"pdf": data, "pages": pdfium}
    return make(cid, data, rows, refs, ex, a, witness=wit)


def strict_of(spec: Spec, sid: str, rows: list[str]) -> Spec:
    """The same file opened with Strict: the repair becomes a format error."""
    a = dict(spec.args)
    a["open"] = {"strict": True}
    return make(sid, spec.files["input.pdf"], rows, spec.refs + ["onepdf-csharp docs/repair.md: Strict turns every warning into an error"],
                {"status": "error", "category": "format"}, {k: v for k, v in a.items() if k in ("probe", "resolve", "pages")} | {"open": {"strict": True}})


W = {"severity": "warning"}


def warn(obj=None):
    return {"severity": "warning", **({"object": obj} if obj else {})}


def cases() -> list[Spec]:
    out: list[Spec] = []
    add = out.append

    def with_strict(spec: Spec, rows=("open.strict",)):
        add(spec)
        add(strict_of(spec, spec.id + "-strict", list(rows)))

    # ---- repair.xref.offset ---------------------------------------------------------------------------------------
    def offset_case(name, mutate, *, victim=3, extra_note=""):
        d, ids = std_doc(2)
        data = finish(d, ids)
        off = d.cur[victim]["offset"]
        data = mutate(data, off, d)
        spec = ok_case(f"own:repair/xref-offset/{name}", data, d, ["repair.xref.offset", "open.diagnostics"],
                       [R_XREF, R_REPAIR + ": 'Fix individual objects by scanning'"], diag={"has": [warn(victim)]})
        with_strict(spec)

    offset_case("points-at-another-object", lambda b, off, d: b.replace(entry(off), entry(d.cur[5]["offset"])))
    offset_case("points-into-the-middle", lambda b, off, d: b.replace(entry(off), entry(off + 4)))
    offset_case("points-before-the-header", lambda b, off, d: b.replace(entry(off), entry(off - 3)))
    offset_case("points-past-the-end", lambda b, off, d: b.replace(entry(off), entry(9999999)))
    # Several wrong entries are all found by the one scan.
    d, ids = std_doc(3)
    data = finish(d, ids)
    for n in (3, 5, 7):
        data = data.replace(entry(d.cur[n]["offset"]), entry(d.cur[n]["offset"] + 1))
    add(ok_case("own:repair/xref-offset/several-entries", data, d, ["repair.xref.offset", "open.diagnostics"],
                [R_XREF, R_REPAIR], diag={"has": [warn(3), warn(5), warn(7)]}))
    # An entry that leads nowhere for an object the file does not hold: null, with an error diagnostic.
    d, ids = std_doc(2)
    data = finish(d, ids)
    off = d.cur[5]["offset"]
    end = data.index(b"endobj", off) + len(b"endobj")
    data = data[:off] + b" " * (end - off) + data[end:]
    add(ok_case("own:repair/xref-offset/object-not-found", data, d, ["repair.xref.offset", "open.diagnostics"],
                [R_XREF, R_OBJ + ": a reference to an object the file does not hold is the null object", R_REPAIR],
                drop=(5,), diag={"has": [{"severity": "error", "object": 5}]}, witness=False))
    # ---- repair.xref.rebuild ----------------------------------------------------------------------------------------
    def rebuild_case(name, mutate, *, docfn=None, drop=(), trailer=("Root",), refs=None, witness=True, rows=("repair.xref.rebuild", "open.diagnostics"),
                     strict=True, pages=None, override=None):
        d, ids = (docfn or (lambda: std_doc(2)))()
        data = finish(d, ids) if not d.revisions else d.finish()
        data = mutate(data, d)
        spec = ok_case(f"own:repair/xref-rebuild/{name}", data, d, list(rows), refs or [R_FILE, R_REPAIR + ": 'Rebuild'"], drop=drop,
                       trailer=trailer, diag={"has": [W]}, witness=witness, pages=pages, override=override)
        if strict:
            with_strict(spec)
        else:
            add(spec)

    def no_startxref(b, d):
        i = b.rindex(b"startxref")
        return b[:i] + b"%%EOF\n"

    rebuild_case("no-startxref", no_startxref)
    rebuild_case("startxref-points-at-garbage", lambda b, d: re.sub(rb"startxref\n\d+", b"startxref\n7", b))
    rebuild_case("startxref-past-the-end", lambda b, d: re.sub(rb"startxref\n\d+", b"startxref\n99999999", b))
    rebuild_case("startxref-not-a-number", lambda b, d: re.sub(rb"startxref\n\d+", b"startxref\nabc", b))
    rebuild_case("xref-keyword-damaged", lambda b, d: b.replace(b"\nxref\n", b"\nxrfe\n"))

    def cut_mid_table(b, d):
        i = b.index(b"\nxref\n")
        return b[:i + 40]

    rebuild_case("table-cut-mid-entries", cut_mid_table)

    def cut_before_trailer(b, d):
        return b[:b.index(b"trailer")]

    rebuild_case("trailer-keyword-missing", cut_before_trailer)

    rebuild_case("trailer-dictionary-garbled", lambda b, d: b.replace(b"trailer\n", b"trailer\n(", 1))
    rebuild_case("trailer-without-root", lambda b, d: b.replace(b"/Root 1 0 R", b"/Rooot 1 0 R"), trailer=(), witness=False)

    def prev_loop(b, d):
        x = int(re.search(rb"startxref\n(\d+)", b).group(1))
        return b.replace(b"/Size", b"/Prev %d /Size" % x, 1)

    rebuild_case("prev-points-at-itself", prev_loop)
    rebuild_case("prev-points-at-garbage", lambda b, d: b.replace(b"/Size", b"/Prev 3 /Size", 1))
    rebuild_case("subsection-count-beyond-the-file", lambda b, d: re.sub(rb"xref\n0 \d+\n", b"xref\n0 5000\n", b, 1))
    rebuild_case("subsection-header-damaged", lambda b, d: re.sub(rb"xref\n0 \d+\n", b"xref\nzero seven\n", b, 1))
    rebuild_case("garbage-between-xref-and-objects", lambda b, d: b[:d.cur[1]["offset"]] + b"\x00\xff garbage \x01\n" + b[d.cur[1]["offset"]:].replace(b"startxref", b"startxrefx", 1))

    # A rebuilt file keeps the newest definition of an object, even in a file with an update.
    d, ids = std_doc(2)
    d.xref_table(info=ids["info"], ident=ID)
    d.put(5, 0, D(Type=N("Page"), Parent=Ref(2), Resources=D(), MediaBox=[0, 0, 100, 100], Contents=Ref(6)))
    d.xref_table(info=ids["info"], ident=ID)
    data = d.finish()
    data = re.sub(rb"startxref\n\d+\n%%EOF\n$", b"startxref\n5\n%%EOF\n", data)
    add(ok_case("own:repair/xref-rebuild/newest-definition-wins", data, d, ["repair.xref.rebuild"], [R_FILE, R_REPAIR + ": the last definition of a number wins"],
                diag={"has": [W]}))
    # The scan skips bytes inside stream data: an embedded file's own object headers are not objects of this file.
    d, ids = std_doc(1)
    inner = b"%PDF-1.4\n9 0 obj\n<</Fake true>>\nendobj\n8 0 obj\n<</Fake true>>\nendobj\n"
    d.put_stream(ids["info"] + 1, 0, {"Type": N("EmbeddedFile")}, inner)
    ids["hi"] += 1
    data = finish(d, ids)
    data = re.sub(rb"startxref\n\d+", b"startxref\n11", data)
    add(ok_case("own:repair/xref-rebuild/objects-inside-stream-data", data, d, ["repair.xref.rebuild"], [R_FILE, R_REPAIR + ": the scan skips stream data"],
                diag={"has": [W]}, witness=False))
    # Compressed objects are recovered from their object streams after the scan.
    def objstm_doc():
        d = Doc("1.7")
        d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3)], Count=1))
        d.put_stream(4, 0, {}, b"0 0 10 10 re f")
        d.put_objstm(5, [(3, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 200, 200], Resources=D(), Contents=Ref(4)), None),
                          (6, D(Title=S(b"in a stream")), None), (7, [1, 2, 3], None)])
        d.xref_stream(8, ident=ID)
        return d, {"info": 99, "hi": 12}

    for name, mut in (("startxref-damaged", lambda b, d: re.sub(rb"startxref\n\d+", b"startxref\n3", b)),
                      ("no-startxref", no_startxref)):
        d, ids = objstm_doc()
        data = mut(d.finish(), d)
        add(ok_case(f"own:repair/xref-rebuild/object-stream-{name}", data, d, ["repair.xref.rebuild"], [R_FILE, R_OBJSTM, R_REPAIR + ": objects inside object streams are added after the scan"],
                    drop=(8,), diag={"has": [W]}, trailer=("Root",)))
    d, ids = objstm_doc()
    data = d.finish()
    assert b"/W [1 2 1]" in data
    data = data.replace(b"/W [1 2 1]", b"/W [9 9 9]", 1)
    add(ok_case("own:repair/xref-rebuild/xref-stream-damaged", data, d, ["repair.xref.rebuild"], [R_FILE, "ISO 32000-2 7.5.8 (cross-reference streams)", R_REPAIR],
                drop=(8,), diag={"has": [W]}, witness=False))

    # ---- repair.xref.subsection ----------------------------------------------------------------------------------------
    d, ids = std_doc(1)
    data = finish(d, ids)
    data = re.sub(rb"xref\n0 (\d+)\n", lambda m: b"xref\n1 " + m.group(1) + b"\n", data, 1)
    spec = ok_case("own:repair/xref-subsection/starts-at-one", data, d, ["repair.xref.subsection", "open.diagnostics"],
                   [R_XREF + ": the first subsection starts at object 0, the head of the free list", R_REPAIR + ": 'Table entries'"], diag={"has": [W]}, witness=False)
    with_strict(spec)
    # The same damage in a file with several subsections: only the first is renumbered.
    d, ids = std_doc(1)
    d.put(20, 0, D(Later=True))
    data = finish(d, ids)
    data = re.sub(rb"xref\n0 (\d+)\n", lambda m: b"xref\n1 " + m.group(1) + b"\n", data, 1)
    add(ok_case("own:repair/xref-subsection/starts-at-one-with-more-subsections", data, d, ["repair.xref.subsection"], [R_XREF, R_REPAIR], diag={"has": [W]}, witness=False))

    # ---- repair.catalog ----------------------------------------------------------------------------------------------
    def cat_case(name, mutate, *, drop=(), rows=("repair.catalog", "open.diagnostics"), refs=None, override=None, catalog=None, trailer=()):
        d, ids = std_doc(1)
        d.put(40, 0, D(Type=N("Catalog"), Pages=Ref(2), Lang=S(b"en")))
        d.declare_free(41, 1)
        data = finish(d, ids)
        data = mutate(data, d)
        spec = ok_case(f"own:repair/catalog/{name}", data, d, list(rows), refs or [R_TRAILER + ": /Root is the catalog", R_REPAIR + ": the last /Type /Catalog object"],
                       drop=drop, diag={"has": [W]}, witness=False, pages={"page_count": 1}, catalog=catalog or D(Type=N("Catalog"), Pages=Ref(2), Lang=S(b"en"))["dict"], trailer=trailer, override=override)
        with_strict(spec)

    cat_case("root-missing", lambda b, d: b.replace(b"/Root 1 0 R", b""))
    cat_case("root-is-free", lambda b, d: b.replace(b"/Root 1 0 R", b"/Root 41 0 R"))
    cat_case("root-is-an-integer", lambda b, d: b.replace(b"/Root 1 0 R", b"/Root 42"))
    cat_case("root-refers-to-a-missing-object", lambda b, d: b.replace(b"/Root 1 0 R", b"/Root 77 0 R"))
    # No catalog anywhere: the document has no structure and cannot be opened.
    d, ids = std_doc(1)
    data = finish(d, ids)
    data = data.replace(b"/Type /Catalog", b"/Type /Catalogue").replace(b"/Type/Catalog", b"/Type/Catalogue")
    data = data.replace(b"/Root 1 0 R", b"/Root 77 0 R")
    add(make("own:repair/catalog/none-at-all", data, ["repair.catalog"], [R_TRAILER, R_REPAIR + ": no catalog fails to open"], {"status": "error", "category": "format"}, {"probe": [1, 9]}))

    # ---- repair.header ----------------------------------------------------------------------------------------------------
    d, ids = std_doc(1)
    clean = finish(d, ids)
    body = clean[clean.index(b"\n") + 1:]
    junk = b"JUNK BEFORE THE HEADER\r\n\x00\x01 more\n"

    def hdr(name, data, rows=("repair.header", "open.diagnostics"), diag=None, version="1.7", strict_ok=False):
        spec = ok_case(f"own:repair/header/{name}", data, d, list(rows), [R_HEADER, R_REPAIR + ": 'Header'"], diag=diag, version=version, witness=False)
        add(spec)
        if strict_ok:
            s2 = make(spec.id + "-strict", data, ["open.strict"], spec.refs + ["onepdf-csharp docs/repair.md: informational notes never throw"],
                      spec.expect, dict(spec.args, open={"strict": True}))
            add(s2)

    hdr("junk-before-header", junk + clean, diag={"max_severity": "info"}, strict_ok=True)
    hdr("junk-then-header-in-a-deeper-line", b"\n" * 500 + clean, diag={"max_severity": "info"}, strict_ok=True)
    hdr("header-missing", body, diag={"has": [W]}, version=None)
    hdr("header-misspelled", b"%PFD-1.7\n" + body, diag={"has": [W]}, version=None)
    hdr("header-beyond-1024-bytes", b"x" * 1100 + b"\n" + clean, diag={"has": [W]}, version=None)
    hdr("header-version-1-3-with-junk", junk + clean.replace(b"%PDF-1.7", b"%PDF-1.3", 1), diag={"max_severity": "info"}, version="1.3", strict_ok=True)
    # Strict applies to the missing header too.
    add(strict_of(ok_case("own:repair/header/header-missing-x", body, d, ["repair.header"], [R_HEADER], witness=False), "own:repair/header/header-missing-strict", ["open.strict"]))

    # ---- repair.trailer -----------------------------------------------------------------------------------------------------
    d, ids = std_doc(1)
    d.xref_table(info=ids["info"], ident=ID)
    d.put(30, 0, D(Added=True))
    d.xref_table(ident=None)
    data = d.finish()
    spec = ok_case("own:repair/trailer/newest-lacks-info-and-id", data, d, ["repair.trailer"], [R_TRAILER, "ISO 32000-2 7.5.6 (incremental updates)", R_REPAIR + ": 'Trailer'"],
                   trailer=("Root",), extra={"trailer": {"Root": Ref(1), "Info": Ref(ids["info"]), "ID": ID}}, witness=False)
    add(spec)
    d, ids = std_doc(1)
    d.xref_table(info=ids["info"], ident=ID)
    d.put(30, 0, D(Added=True))
    d.xref_table(root=1, ident=[S(b"new0new0new0new0"), S(b"new0new0new0new0")])
    data = d.finish()
    add(ok_case("own:repair/trailer/newest-id-wins-info-from-older", data, d, ["repair.trailer"], [R_TRAILER, R_REPAIR],
                extra={"trailer": {"Root": Ref(1), "Info": Ref(ids["info"]), "ID": [S(b"new0new0new0new0")] * 2}}, trailer=(), witness=False))

    # ---- repair.stream.length -----------------------------------------------------------------------------------------------
    payload = b"0 0 100 100 re f\n1 0 0 rg 10 10 50 50 re f"
    flate = zlib.compress(payload, 6)

    def length_case(name, length, *, end_eol=b"\n", raw=payload, filt=False, dict_bytes=None, body=None, after=b"", extra_obj=None, diag=None, lenient=True,
                    rows=("repair.stream.length", "filters.length", "open.diagnostics"), strict=True, refs=None):
        d, ids = std_doc(1)
        body = {**(body or {}), **({"Filter": N("FlateDecode")} if filt else {})}
        r = flate if filt else raw
        dec = payload if filt else raw
        d.put_stream(30, 0, body, r, dec, ["FlateDecode"] if filt else [], length=length, end_eol=end_eol, pre=after, dict_bytes=dict_bytes)
        if extra_obj:
            extra_obj(d)
        d.put(31, 0, D(After=True))
        data = finish(d, ids)
        spec = ok_case(f"own:repair/stream-length/{name}", data, d, list(rows), refs or [R_LEN, R_REPAIR + ": 'Stream length'"],
                       diag=diag if diag is not None else {"has": [{**warn(30), "within": [offset_of(data, 30), len(data)]}]}, lenient=(30,) if lenient else (), witness=not lenient)
        if strict:
            with_strict(spec)
        else:
            add(spec)

    length_case("too-short", 10)
    length_case("too-long", 5000)
    length_case("zero", 0)
    length_case("negative", -5)
    length_case("real-number", Rl(12.5))
    length_case("string-value", S(b"41"))
    length_case("too-long-flate", 5000, filt=True)
    length_case("too-short-flate", 7, filt=True)
    length_case("end-eol-crlf", 5000, end_eol=b"\r\n")
    length_case("end-eol-cr", 5000, end_eol=b"\r")
    length_case("end-eol-none", 5000, end_eol=b"")
    # A missing /Length is the same damage.
    length_case("missing", None, dict_bytes=b"<</Foo /Bar>>", body={"Foo": N("Bar")})
    # Indirect lengths: to a missing object, to a non-integer, to a wrong integer, and to a good one (no repair).
    length_case("indirect-to-missing-object", Ref(77))
    length_case("indirect-to-non-integer", Ref(40), extra_obj=lambda d: d.put(40, 0, N("NotANumber")))
    length_case("indirect-wrong-value", Ref(40), extra_obj=lambda d: d.put(40, 0, 3))
    length_case("indirect-correct", Ref(40), extra_obj=lambda d: d.put(40, 0, len(payload)), diag={"max_severity": "info"}, lenient=False, strict=False,
                rows=("repair.stream.length", "filters.length"))
    # The length is trusted when endstream follows after white space.
    length_case("correct-then-white-space", len(payload), after=b" \n\t \r\n  ", diag={"max_severity": "info"}, lenient=False, strict=False)
    # The data itself holds the word endstream; a right length keeps it whole.
    tricky = b"q\nendstream\nQ\n0 0 5 5 re f"
    length_case("correct-with-endstream-inside-data", len(tricky), raw=tricky, diag={"max_severity": "info"}, lenient=False, strict=False,
                refs=[R_LEN + ": the stream is exactly /Length bytes"])

    # End of data is the endobj or the end of the file when there is no endstream.
    def no_endstream(name, trailer_text, rows=("repair.stream.length", "filters.length", "open.diagnostics")):
        d, ids = std_doc(1)
        d.put_stream(30, 0, {}, payload, length=5000)
        d.put(31, 0, D(After=True))
        data = finish(d, ids)
        at = data.index(b"30 0 obj")
        data = data[:at] + data[at:].replace(b"\nendstream\nendobj\n", trailer_text, 1)
        data = reoffset(data, d)
        add(ok_case(f"own:repair/stream-length/{name}", data, d, list(rows), [R_LEN, R_REPAIR + ": data ends at endstream, else endobj, else the end of the file"],
                    diag={"has": [warn(30)]}, lenient=(30,), witness=False))

    no_endstream("endstream-missing-endobj-follows", b"\nendobj\n")
    # The stream object is the last thing in the file, with nothing after it to the very end of the file, with nothing after it.
    solo = Doc("1.7")
    solo.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
    solo.put(2, 0, D(Type=N("Pages"), Kids=[], Count=0))
    solo.xref_table()
    sdata = solo.finish()
    sdata += b"30 0 obj\n<</Length 5000>>\nstream\n" + payload
    solo.cur[30] = {"generation": 0, "value": stream_truth({"Length": 5000}, payload, payload, []), "offset": len(sdata), "container": -1}
    solo.revisions[-1]["objects"].append({"number": 30, **solo.cur[30]})
    sdata = re.sub(rb"startxref\n\d+", b"startxref\n9999", sdata, 1)
    add(ok_case("own:repair/stream-length/data-runs-to-the-end-of-the-file", sdata, solo, ["repair.stream.length", "repair.xref.rebuild"],
                [R_LEN, R_REPAIR + ": 'else the end of the file'"], diag={"has": [W]}, lenient=(30,), witness=False))

    # ---- repair.stream.keyword ---------------------------------------------------------------------------------------------
    for name, eol in (("spaces-then-lf", b"  \n"), ("spaces-then-crlf", b" \r\n"), ("cr-alone", b"\r")):
        d, ids = std_doc(1)
        d.put_stream(30, 0, {}, payload, stream_eol=eol)
        d.put(31, 0, D(After=True))
        data = finish(d, ids)
        # The offsets are those of the file as written, so the cross-reference data still agrees with the objects.
        spec = ok_case(f"own:repair/stream-keyword/{name}", data, d, ["repair.stream.keyword"], [R_LEN + ": the keyword stream is followed by CRLF or LF; the repair rules also accept spaces and CR alone", R_REPAIR + ": 'Stream keyword'"],
                       diag=None, witness=False)
        add(spec)

    # ---- repair.endobj -------------------------------------------------------------------------------------------------------------
    def endobj_case(name, edit, *, diag=None, rows=("repair.endobj", "open.diagnostics"), strict=True, victim=30):
        d, ids = std_doc(1)
        d.put(30, 0, D(First=True, N=1))
        d.put(31, 0, D(Second=True, N=2))
        d.put(32, 0, [1, 2, 3])
        data = finish(d, ids)
        a = data.index(b"30 0 obj")
        end = data.index(b"endobj\n", a) + 7
        seg = edit(data[a:end])
        data = data[:a] + seg + data[end:]
        # Later objects moved: fix the table by pointing every entry at its header again.
        data = reoffset(data, d)
        spec = ok_case(f"own:repair/endobj/{name}", data, d, list(rows), [R_OBJ, R_REPAIR + ": 'Missing endobj'"], diag=diag or {"has": [{**warn(victim), "within": [offset_of(data, victim), len(data)]}]}, witness=False)
        if strict:
            with_strict(spec)
        else:
            add(spec)

    endobj_case("missing", lambda s: s.replace(b"endobj\n", b""))
    endobj_case("misspelled", lambda s: s.replace(b"endobj", b"endobject"))
    endobj_case("followed-by-garbage-token", lambda s: s.replace(b"endobj", b"garbage endobj"))
    endobj_case("endobj-glued-to-the-value", lambda s: s.replace(b"\nendobj", b"endobj"), diag={"max_severity": "info"}, strict=False)

    return [s for s in out if s is not None]


def reoffset(data: bytes, d: Doc) -> bytes:
    """After an edit that changes lengths, point every classic xref entry at the object headers again, so only the
    damage the case names is left."""
    m = re.search(rb"xref\n(\d+) (\d+)\n", data)
    first = m.start()
    out = bytearray(data)
    for n in d.cur:
        if d.cur[n]["container"] != -1:
            continue
        try:
            off = offset_of(data, n, d.cur[n]["generation"])
        except ValueError:
            continue
        old = d.cur[n]["offset"]
        e = entry(old, d.cur[n]["generation"])
        i = data.find(e, first)
        if i >= 0:
            out[i:i + 18] = entry(off, d.cur[n]["generation"])
    start = data.rindex(b"\nxref\n") + 1
    return bytes(re.sub(rb"startxref\n\d+", b"startxref\n%d" % start, bytes(out)))
