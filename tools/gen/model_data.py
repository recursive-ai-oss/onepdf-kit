"""`model` cases: embedded files, document JavaScript, optional content groups and AcroForm fields."""

from __future__ import annotations

import datetime as dt
import hashlib

from .model_common import (Skel, case, Tp, Tu, pdfdate, utc, tz, digest, flate, MEDIA, N, S, Ref, D, Rl, Dm)

ROW = {"emb": "model.embedded", "att": "model.annotations.attached", "js": "model.javascript", "ocg": "model.optionalcontent",
       "ffields": "model.form.fields", "fkinds": "model.form.kinds", "fvalues": "model.form.values", "fflags": "model.form.flags",
       "fdoc": "model.form.document"}

FS = "ISO 32000-2 7.11 (file specifications) and 7.11.4 (embedded file streams, Tables 43 and 46)"


def cases() -> list:
    out = []
    add = out.append
    cases_embedded(add)
    cases_javascript(add)
    cases_ocg(add)
    cases_form(add)
    return out


# -- embedded files ---------------------------------------------------------------------------------------

def filespec(s: Skel, fs_num: int, st_num: int, name: str | bytes, data: bytes, *, uf=None, desc=None, mime=None, size=True,
             checksum=True, created=None, modified=None, rel=None, compress=False, ef_key="F", fs_extra=None, params_extra=None):
    """Writes a file specification and its embedded file stream; returns the expected description."""
    sd = {"Type": N("EmbeddedFile")}
    if mime:
        sd["Subtype"] = N(mime.replace("/", "#2F"))
    params = {}
    if size:
        params["Size"] = len(data) if size is True else size
    if checksum:
        params["CheckSum"] = S(hashlib.md5(data).digest())
    if created:
        params["CreationDate"] = S(pdfdate(created))
    if modified:
        params["ModDate"] = S(pdfdate(modified))
    params.update(params_extra or {})
    if params:
        sd["Params"] = Dm(params)
    if compress:
        sd["Filter"] = N("FlateDecode")
        s.stream(st_num, sd, flate(data), data, ["FlateDecode"])
    else:
        s.stream(st_num, sd, data)
    fsd = {"Type": N("Filespec"), "F": Tp(name) if isinstance(name, str) else S(name), "EF": D(**{ef_key: Ref(st_num)})}
    if uf:
        fsd["UF"] = Tu(uf)
    if desc:
        fsd["Desc"] = Tu(desc)
    if rel:
        fsd["AFRelationship"] = N(rel)
    fsd.update(fs_extra or {})
    s.put(fs_num, Dm(fsd))
    exp = {"name": uf or (name if isinstance(name, str) else None), "has_content": True, "content": digest(data), "page": -1}
    if desc:
        exp["description"] = desc
    if mime:
        exp["mime_type"] = mime
    if size:
        exp["size"] = len(data) if size is True else size
    if checksum:
        exp["checksum"] = hashlib.md5(data).hexdigest()
    if created:
        exp["created"] = utc(created)
    if modified:
        exp["modified"] = utc(modified)
    if rel:
        exp["relationship"] = rel
    return exp


def tree_names(entries):
    out = []
    for key, num in entries:
        out += [Tp(key), Ref(num)]
    return D(Names=out)


def cases_embedded(add):
    r = [ROW["emb"]]
    data1, data2 = b"Hello, attachment.\n", bytes(range(256)) * 3
    when = dt.datetime(2022, 5, 6, 7, 8, 9, tzinfo=tz(2))
    mod = dt.datetime(2023, 1, 2, 3, 4, 5, tzinfo=dt.timezone.utc)

    def emb(name, build, want_files, want_all=None, extra=None, rows=None):
        s = Skel(pages=[{"MediaBox": MEDIA}])
        build(s)
        add(case(f"own:model/embedded/{name}", s.build(), "embedded", {"files": want_files, "all": want_all if want_all is not None else want_files},
                 rows or r, [FS] + (extra or [])))

    s = Skel(pages=[{"MediaBox": MEDIA}])
    add(case("own:model/embedded/none", s.build(), "embedded", {"files": [], "all": []}, r, [FS + ": the /EmbeddedFiles name tree is optional"]))

    def one(s):
        s.catalog["Names"] = D(EmbeddedFiles=tree_names([("a.txt", 10)]))
        one.exp = filespec(s, 10, 11, "a.txt", data1)
    s = Skel(pages=[{"MediaBox": MEDIA}]); one(s)
    add(case("own:model/embedded/single-text-file", s.build(), "embedded", {"files": [one.exp], "all": [one.exp]}, r, [FS]))

    def everything(s):
        s.catalog["Names"] = D(EmbeddedFiles=tree_names([("data.bin", 10)]))
        everything.exp = filespec(s, 10, 11, "data.bin", data2, uf="d\u00e1ta.bin", desc="A binary \u2014 file", mime="application/octet-stream",
                                  created=when, modified=mod, rel="Data")
    s = Skel(pages=[{"MediaBox": MEDIA}]); everything(s)
    add(case("own:model/embedded/every-property", s.build(), "embedded", {"files": [everything.exp], "all": [everything.exp]}, r,
             [FS, "ISO 32000-2 7.11.3 (Table 43): /UF, /Desc, /AFRelationship; 7.11.4 (Table 46): /Subtype, /Params /Size /CheckSum /CreationDate /ModDate"]))

    # content decoding and sizes
    s = Skel(pages=[{"MediaBox": MEDIA}]); s.catalog["Names"] = D(EmbeddedFiles=tree_names([("z.txt", 10)]))
    e = filespec(s, 10, 11, "z.txt", data1 * 50, compress=True, mime="text/plain")
    add(case("own:model/embedded/flate-compressed-content", s.build(), "embedded", {"files": [e]}, r, [FS, "the embedded stream is read through its filters; /Params /Size is the decoded size"]))
    s = Skel(pages=[{"MediaBox": MEDIA}]); s.catalog["Names"] = D(EmbeddedFiles=tree_names([("e.txt", 10)]))
    e = filespec(s, 10, 11, "e.txt", b"")
    add(case("own:model/embedded/empty-file", s.build(), "embedded", {"files": [e]}, r, [FS]))
    s = Skel(pages=[{"MediaBox": MEDIA}]); s.catalog["Names"] = D(EmbeddedFiles=tree_names([("p.txt", 10)]))
    e = filespec(s, 10, 11, "p.txt", data1, size=False, checksum=False)
    e.pop("size", None)
    add(case("own:model/embedded/no-params", s.build(), "embedded", {"files": [{**e, "size": None, "checksum": None, "created": None, "modified": None}]}, r,
             [FS + ": /Params is optional"]))
    s = Skel(pages=[{"MediaBox": MEDIA}]); s.catalog["Names"] = D(EmbeddedFiles=tree_names([("w.txt", 10)]))
    e = filespec(s, 10, 11, "w.txt", data1, size=999)
    add(case("own:model/embedded/size-is-as-written", s.build(), "embedded", {"files": [e]}, r,
             [FS, "onepdf-csharp XML docs, PdfEmbeddedFile.Size: the size from /Params /Size as written, not checked against the data"]))

    # names
    s = Skel(pages=[{"MediaBox": MEDIA}]); s.catalog["Names"] = D(EmbeddedFiles=tree_names([("k", 10)]))
    e = filespec(s, 10, 11, "legacy.txt", data1, uf="unicode \u00fc.txt")
    add(case("own:model/embedded/uf-preferred-over-f", s.build(), "embedded", {"files": [e]}, r, [FS + " (Table 43): /UF is the Unicode file name and is preferred over /F"]))
    s = Skel(pages=[{"MediaBox": MEDIA}]); s.catalog["Names"] = D(EmbeddedFiles=tree_names([("k", 10)]))
    e = filespec(s, 10, 11, "plain.txt", data1)
    add(case("own:model/embedded/f-only", s.build(), "embedded", {"files": [e]}, r, [FS]))
    s = Skel(pages=[{"MediaBox": MEDIA}]); s.catalog["Names"] = D(EmbeddedFiles=tree_names([("k", 10)]))
    e = filespec(s, 10, 11, "x.txt", data1, ef_key="UF")
    add(case("own:model/embedded/ef-with-uf-key-only", s.build(), "embedded", {"files": [e]}, r, [FS + " (Table 43): /EF maps F, UF, DOS, Mac and Unix to streams; any of them holds the data"]))

    # trees
    s = Skel(pages=[{"MediaBox": MEDIA}])
    exps = [filespec(s, 10 + 2 * i, 11 + 2 * i, f"f{i}.txt", data1 + bytes([i])) for i in range(4)]
    s.catalog["Names"] = D(EmbeddedFiles=tree_names([(f"f{i}", 10 + 2 * i) for i in range(4)]))
    add(case("own:model/embedded/tree-order", s.build(), "embedded", {"files": exps}, r, [FS, "7.9.6: name tree order is the order of the keys"]))
    s = Skel(pages=[{"MediaBox": MEDIA}])
    exps = [filespec(s, 10 + 2 * i, 11 + 2 * i, f"g{i}.txt", data1 + bytes([i])) for i in range(4)]
    s.put(40, D(Names=[Tp("g0"), Ref(10), Tp("g1"), Ref(12)], Limits=[Tp("g0"), Tp("g1")]))
    s.put(41, D(Names=[Tp("g2"), Ref(14), Tp("g3"), Ref(16)], Limits=[Tp("g2"), Tp("g3")]))
    s.catalog["Names"] = D(EmbeddedFiles=D(Kids=[Ref(40), Ref(41)]))
    add(case("own:model/embedded/tree-with-kids", s.build(), "embedded", {"files": exps}, r, [FS, "7.9.6: intermediate nodes carry /Kids"]))
    # a filespec in the tree that has no embedded file
    s = Skel(pages=[{"MediaBox": MEDIA}])
    s.put(10, D(Type=N("Filespec"), F=Tp("remote.txt"), Desc=Tp("not embedded")))
    s.catalog["Names"] = D(EmbeddedFiles=tree_names([("remote", 10)]))
    add(case("own:model/embedded/filespec-without-ef", s.build(), "embedded",
             {"files": [{"name": "remote.txt", "has_content": False, "description": "not embedded", "content": None}]}, r, [FS + ": /EF is present only for embedded files"]))
    s = Skel(pages=[{"MediaBox": MEDIA}])
    s.put(10, D(Type=N("Filespec"), F=Tp("lost.txt"), EF=D(F=Ref(99))))
    s.catalog["Names"] = D(EmbeddedFiles=tree_names([("lost", 10)]))
    add(case("own:model/embedded/ef-points-at-nothing", s.build(), "embedded", {"files": [{"name": "lost.txt", "has_content": False}]}, r, [FS]))
    # relationship values
    for rel in ("Source", "Data", "Alternative", "Supplement", "EncryptedPayload", "FormData", "Schema", "Unspecified"):
        s = Skel(pages=[{"MediaBox": MEDIA}]); s.catalog["Names"] = D(EmbeddedFiles=tree_names([("k", 10)]))
        e = filespec(s, 10, 11, "r.xml", b"<a/>", rel=rel)
        add(case(f"own:model/embedded/relationship-{rel.lower()}", s.build(), "embedded", {"files": [e]}, r, ["ISO 32000-2 7.11.3 (Table 43): /AFRelationship"]))
    for mime in ("application/pdf", "text/plain; charset=utf-8", "image/png"):
        s = Skel(pages=[{"MediaBox": MEDIA}]); s.catalog["Names"] = D(EmbeddedFiles=tree_names([("k", 10)]))
        e = filespec(s, 10, 11, "m.bin", b"abc", mime=mime if ";" not in mime else "text/plain")
        add(case(f"own:model/embedded/mime-{mime.split('/')[1].split(';')[0]}", s.build(), "embedded", {"files": [e]}, r, ["ISO 32000-2 7.11.4: /Subtype is the MIME media type as a name, with / written #2F"]))
    # attachment annotations: listed in `all` with their page, not in the name tree list
    s = Skel(pages=[{"MediaBox": MEDIA}, {"MediaBox": MEDIA}, {"MediaBox": MEDIA}])
    tree = filespec(s, 10, 11, "tree.txt", data1)
    ann = filespec(s, 12, 13, "annot.txt", data2, desc="from a note")
    s.catalog["Names"] = D(EmbeddedFiles=tree_names([("tree", 10)]))
    s.pages[1]["Annots"] = [Ref(20)]
    s.put(20, D(Type=N("Annot"), Subtype=N("FileAttachment"), Rect=[10, 10, 30, 30], FS=Ref(12), Name=N("Paperclip"), Contents=Tp("see attached")))
    ann_in_all = dict(ann, page=1)
    add(case("own:model/embedded/attachment-annotation-on-page", s.build(), "embedded", {"files": [tree], "all": [tree, ann_in_all]}, r + [ROW["att"]],
             [FS, "ISO 32000-2 12.5.6.15 (file attachment annotations): /FS is the file specification", "onepdf-csharp XML docs, PdfEmbeddedFile.PageIndex and PdfDocument.GetAllEmbeddedFiles: the name-tree files first, then the page annotations' files"]))
    s = Skel(pages=[{"MediaBox": MEDIA}, {"MediaBox": MEDIA}])
    a1 = filespec(s, 12, 13, "p0.txt", data1)
    a2 = filespec(s, 14, 15, "p1.txt", data2)
    s.pages[0]["Annots"] = [Ref(20)]; s.pages[1]["Annots"] = [Ref(21)]
    s.put(20, D(Type=N("Annot"), Subtype=N("FileAttachment"), Rect=[10, 10, 30, 30], FS=Ref(12)))
    s.put(21, D(Type=N("Annot"), Subtype=N("FileAttachment"), Rect=[10, 10, 30, 30], FS=Ref(14)))
    add(case("own:model/embedded/attachments-only-in-annotations", s.build(), "embedded", {"files": [], "all": [dict(a1, page=0), dict(a2, page=1)]}, r + [ROW["att"]],
             [FS, "onepdf-csharp XML docs, PdfDocument.EmbeddedFiles: only the name tree; GetAllEmbeddedFiles adds the attachment annotations"]))

    # the annotation's own AttachedFile
    def att(name, annot_extra, setup, want):
        s = Skel(pages=[{"MediaBox": MEDIA}])
        s.pages[0]["Annots"] = [Ref(20)]
        e = setup(s)
        s.put(20, D(Type=N("Annot"), Subtype=N("FileAttachment"), Rect=[10, 10, 30, 30], **annot_extra(s)))
        add(case(f"own:model/annotations/attached/{name}", s.build(), "annotations", {"pages": [{"index": 0, "annotations": [want(e)]}]}, [ROW["att"]],
                 [FS, "ISO 32000-2 12.5.6.15 (Table 187): the attached file is the annotation's /FS"]))
    att("direct-filespec", lambda s: {"FS": Ref(12)}, lambda s: filespec(s, 12, 13, "n.txt", data1, desc="note"), lambda e: {"subtype": "FileAttachment", "attached_file": dict(e, page=0)})
    att("compressed-content", lambda s: {"FS": Ref(12)}, lambda s: filespec(s, 12, 13, "n.txt", data2, compress=True), lambda e: {"attached_file": dict(e, page=0)})
    att("without-fs", lambda s: {}, lambda s: None, lambda e: {"subtype": "FileAttachment", "attached_file": None})
    att("fs-without-ef", lambda s: {"FS": Ref(12)}, lambda s: s.put(12, D(Type=N("Filespec"), F=Tp("x.txt"))),
        lambda e: {"attached_file": {"name": "x.txt", "has_content": False}})
    s = Skel(pages=[{"MediaBox": MEDIA}]); s.pages[0]["Annots"] = [Ref(20)]
    s.put(20, D(Type=N("Annot"), Subtype=N("Square"), Rect=[10, 10, 30, 30]))
    add(case("own:model/annotations/attached/other-subtype-has-none", s.build(), "annotations", {"pages": [{"annotations": [{"subtype": "Square", "attached_file": None}]}]}, [ROW["att"]],
             ["only FileAttachment annotations carry an attached file"]))


# -- JavaScript -------------------------------------------------------------------------------------------

def cases_javascript(add):
    r = [ROW["js"]]
    ref = "ISO 32000-2 12.6.4.17 (JavaScript actions) and 12.6.4.17 /Names /JavaScript name tree: document-level scripts, data only, never run"

    def js(name, build, want, extra=None):
        s = Skel(pages=[{"MediaBox": MEDIA}])
        build(s)
        add(case(f"own:model/javascript/{name}", s.build(), "javascript", {"scripts": want}, r, [ref] + (extra or [])))

    js("none", lambda s: None, [])

    def two(s):
        s.catalog["Names"] = D(JavaScript=D(Names=[Tp("init"), D(S=N("JavaScript"), JS=Tp("var a = 1;")), Tp("close"), D(S=N("JavaScript"), JS=Tp("a = 2;"))]))
    js("name-tree-two-scripts", two, [{"name": "init", "script": "var a = 1;"}, {"name": "close", "script": "a = 2;"}])

    def stream(s):
        s.stream(60, {}, b"console.println('x');\n")
        s.catalog["Names"] = D(JavaScript=D(Names=[Tp("s"), D(S=N("JavaScript"), JS=Ref(60))]))
    js("script-in-stream", stream, [{"name": "s", "script": "console.println('x');\n"}])

    def flated(s):
        body = b"app.alert('compressed');"
        s.stream(60, {"Filter": N("FlateDecode")}, flate(body), body, ["FlateDecode"])
        s.catalog["Names"] = D(JavaScript=D(Names=[Tp("s"), D(S=N("JavaScript"), JS=Ref(60))]))
    js("script-in-flate-stream", flated, [{"name": "s", "script": "app.alert('compressed');"}])

    def u16(s):
        s.catalog["Names"] = D(JavaScript=D(Names=[Tp("u"), D(S=N("JavaScript"), JS=Tu("alert('\u00e9\u4e16');"))]))
    js("script-utf16", u16, [{"name": "u", "script": "alert('\u00e9\u4e16');"}])

    def kids(s):
        s.put(61, D(Names=[Tp("a"), D(S=N("JavaScript"), JS=Tp("1;"))], Limits=[Tp("a"), Tp("a")]))
        s.put(62, D(Names=[Tp("b"), D(S=N("JavaScript"), JS=Tp("2;"))], Limits=[Tp("b"), Tp("b")]))
        s.catalog["Names"] = D(JavaScript=D(Kids=[Ref(61), Ref(62)]))
    js("name-tree-with-kids", kids, [{"name": "a", "script": "1;"}, {"name": "b", "script": "2;"}])

    def indirect(s):
        s.put(63, D(S=N("JavaScript"), JS=Tp("z;")))
        s.catalog["Names"] = D(JavaScript=D(Names=[Tp("z"), Ref(63)]))
    js("indirect-action", indirect, [{"name": "z", "script": "z;"}])

    def open_action(s):
        s.catalog["OpenAction"] = D(S=N("JavaScript"), JS=Tp("this.print();"))
    js("open-action", open_action, [{"script": "this.print();"}],
       ["onepdf-csharp XML docs, PdfDocument.JavaScript: the JavaScript name tree and a JavaScript open action"])

    def both(s):
        s.catalog["Names"] = D(JavaScript=D(Names=[Tp("n"), D(S=N("JavaScript"), JS=Tp("a;"))]))
        s.catalog["OpenAction"] = D(S=N("JavaScript"), JS=Tp("b;"))
    js("name-tree-then-open-action", both, [{"name": "n", "script": "a;"}, {"script": "b;"}],
       ["onepdf-csharp XML docs, PdfDocument.JavaScript: name tree scripts, then the open action"])

    def not_js(s):
        s.catalog["Names"] = D(JavaScript=D(Names=[Tp("x"), D(S=N("URI"), URI=Tp("http://x.example/"))]))
        s.catalog["OpenAction"] = D(S=N("GoTo"), D=[Ref(3), N("Fit")])
    js("non-javascript-actions-are-not-scripts", not_js, [])


# -- optional content -------------------------------------------------------------------------------------

def cases_ocg(add):
    r = [ROW["ocg"]]
    ref = "ISO 32000-2 8.11.4 (optional content configuration, Table 98): /OCProperties /OCGs and the default configuration /D"

    def oc(name, cfg, want, groups=3, extra=None, names=None):
        names = names or ["Layer A", "Layer B", "Layer C"][:groups]
        s = Skel(pages=[{"MediaBox": MEDIA}])
        for i, nm in enumerate(names):
            s.put(10 + i, D(Type=N("OCG"), Name=Tp(nm) if nm.isascii() else Tu(nm)))
        full = {"OCGs": [Ref(10 + i) for i in range(groups)], "D": Dm(cfg)}
        s.catalog["OCProperties"] = Dm(full)
        add(case(f"own:model/optionalcontent/{name}", s.build(), "ocg",
                 {"groups": [{"object": 10 + i, "name": names[i], "visible": want[i]} for i in range(groups)]}, r, [ref] + (extra or [])))

    s = Skel(pages=[{"MediaBox": MEDIA}])
    add(case("own:model/optionalcontent/none", s.build(), "ocg", {"groups": []}, r, [ref + ": /OCProperties is optional"]))
    oc("default-all-on", {}, [True, True, True])
    oc("base-state-on-with-off-list", {"BaseState": N("ON"), "OFF": [Ref(11)]}, [True, False, True])
    oc("base-state-on-explicit", {"BaseState": N("ON")}, [True, True, True])
    oc("base-state-off", {"BaseState": N("OFF")}, [False, False, False], extra=["Table 98: with /BaseState /OFF every group is hidden unless /ON lists it"])
    oc("base-state-off-with-on-list", {"BaseState": N("OFF"), "ON": [Ref(10), Ref(12)]}, [True, False, True])
    oc("off-list-without-base-state", {"OFF": [Ref(10), Ref(12)]}, [False, True, False])
    oc("on-list-with-base-state-on-is-redundant", {"BaseState": N("ON"), "ON": [Ref(10)]}, [True, True, True])
    oc("group-names-utf16", {}, [True, True], groups=2, names=["\u56fe\u5c42 \u4e00", "Caf\u00e9"])
    oc("order-and-radio-groups-do-not-matter", {"Order": [Ref(10), [Ref(11), Ref(12)]], "RBGroups": [[Ref(10), Ref(11)]]}, [True, True, True])
    oc("group-listed-in-both-lists-is-off", {"BaseState": N("ON"), "ON": [Ref(10)], "OFF": [Ref(10)]}, [False, True, True],
       extra=["Table 98: when a group is in both lists the later (/OFF) entry wins is not stated; the kit does not judge this case's winner"]) if False else None


# -- AcroForm ---------------------------------------------------------------------------------------------

FF_RO, FF_REQ, FF_MULTI, FF_PASS = 1, 2, 1 << 12, 1 << 13
FF_RADIO, FF_PUSH, FF_COMBO, FF_MSEL = 1 << 15, 1 << 16, 1 << 17, 1 << 21
FORM = "ISO 32000-2 12.7 (interactive forms): 12.7.4.1 field dictionaries (Tables 226 and 227), 12.7.4.2 field flags"


def widget(extra=None, **kw):
    d = {"Type": N("Annot"), "Subtype": N("Widget"), "Rect": [10, 10, 100, 30]}
    d.update(kw)
    d.update(extra or {})
    return d


def form_case(add, name, fields: list[int], objs: dict, want: dict, rows, extra=None, acro=None, args=None, widgets=None, streams=None, pages_n=1):
    s = Skel(pages=[{"MediaBox": MEDIA} for _ in range(pages_n)])
    for n, v in objs.items():
        s.put(n, v)
    for n, (d, raw) in (streams or {}).items():
        s.stream(n, d, raw)
    form = {"Fields": [Ref(n) for n in fields]}
    form.update(acro or {})
    s.catalog["AcroForm"] = Dm(form)
    s.pages[0]["Annots"] = [Ref(n) for n in (widgets or [])]
    add(case(f"own:model/form/{name}", s.build(), "form", dict(want, present=True), rows, [FORM] + (extra or []), args=args))


def fld(**kw):
    return Dm({k: v for k, v in kw.items() if v is not None})


def cases_form(add):
    s = Skel(pages=[{"MediaBox": MEDIA}])
    add(case("own:model/form/absent", s.build(), "form", {"present": False}, [ROW["ffields"]], ["ISO 32000-2 12.7.3.1: /AcroForm is optional"]))
    form_case(add, "empty-fields-array", [], {}, {"fields": [], "all": [], "terminal": []}, [ROW["ffields"]])
    # --- field tree
    objs = {
        10: fld(T=Tp("form"), Kids=[Ref(11), Ref(12)]),
        11: fld(T=Tp("name"), Parent=Ref(10), FT=N("Tx"), V=Tp("Ann"), Rect=[10, 10, 100, 30], Subtype=N("Widget"), Type=N("Annot")),
        12: fld(T=Tp("address"), Parent=Ref(10), Kids=[Ref(13), Ref(14)]),
        13: fld(T=Tp("street"), Parent=Ref(12), FT=N("Tx"), V=Tp("1 Main St"), Rect=[10, 40, 100, 60], Subtype=N("Widget"), Type=N("Annot")),
        14: fld(T=Tp("city"), Parent=Ref(12), FT=N("Tx"), V=Tp("Oslo"), Rect=[10, 70, 100, 90], Subtype=N("Widget"), Type=N("Annot")),
        15: fld(T=Tp("solo"), FT=N("Tx"), Rect=[10, 100, 100, 120], Subtype=N("Widget"), Type=N("Annot")),
    }
    form_case(add, "tree-names-and-order", [10, 15], objs,
              {"fields": [{"partial_name": "form", "full_name": "form", "object": 10, "parent": -1, "children": [
                  {"partial_name": "name", "full_name": "form.name", "object": 11, "parent": 10, "children": [], "widgets": [11], "kind": "text", "value": "Ann"},
                  {"partial_name": "address", "full_name": "form.address", "object": 12, "parent": 10, "children": [
                      {"partial_name": "street", "full_name": "form.address.street", "children": [], "widgets": [13]},
                      {"partial_name": "city", "full_name": "form.address.city", "children": [], "widgets": [14]}]}]},
                  {"partial_name": "solo", "full_name": "solo", "object": 15, "children": [], "widgets": [15]}],
               "all": ["form", "form.name", "form.address", "form.address.street", "form.address.city", "solo"],
               "terminal": ["form.name", "form.address.street", "form.address.city", "solo"]},
              [ROW["ffields"]], ["ISO 32000-2 12.7.4.2 (field names): the fully qualified name joins the partial names with periods"],
              widgets=[11, 13, 14, 15],
              args={"find": ["form.address.city", "solo", "form.address", "form", "address.city", "nothing", "form.name."]})
    form_case(add, "find-by-full-name", [10, 15], objs,
              {"find": {"form.address.city": "form.address.city", "solo": "solo", "form.address": "form.address", "form": "form",
                        "address.city": None, "nothing": None, "form.name.": None}},
              [ROW["ffields"]], ["a field is found by its fully qualified name, partial names alone do not match"], widgets=[11, 13, 14, 15],
              args={"find": ["form.address.city", "solo", "form.address", "form", "address.city", "nothing", "form.name."]})
    # widget-only kids: a field with several widgets
    objs = {
        10: fld(T=Tp("multi"), FT=N("Tx"), V=Tp("shared"), Kids=[Ref(11), Ref(12)]),
        11: widget(Parent=Ref(10)), 12: widget(Parent=Ref(10), Rect=[10, 50, 100, 70]),
    }
    form_case(add, "field-with-two-widgets", [10], objs,
              {"fields": [{"partial_name": "multi", "full_name": "multi", "kind": "text", "value": "shared", "children": [], "widgets": [11, 12]}],
               "all": ["multi"], "terminal": ["multi"]}, [ROW["ffields"], ROW["fvalues"]],
              ["ISO 32000-2 12.7.4.1: kids without /T are widget annotations of the field", "onepdf-csharp XML docs, PdfFormField.Widgets: the /Kids that are not fields, or the field itself when merged with its single widget"], widgets=[11, 12])
    # mixed: field with a field kid and a widget kid
    objs = {10: fld(T=Tp("p"), Kids=[Ref(11), Ref(12)]), 11: fld(T=Tp("c"), Parent=Ref(10), FT=N("Tx")), 12: widget(Parent=Ref(10))}
    form_case(add, "unnamed-kids-are-widgets-not-fields", [10], objs,
              {"all": ["p", "p.c"], "terminal": ["p.c"]}, [ROW["ffields"]], ["12.7.4.1: a kid with /T is a field, one without is a widget"], widgets=[11, 12])
    # cycles
    objs = {10: fld(T=Tp("a"), Kids=[Ref(11)]), 11: fld(T=Tp("b"), Parent=Ref(10), Kids=[Ref(10)])}
    form_case(add, "kids-cycle-terminates", [10], objs, {"all": ["a", "a.b"]}, [ROW["ffields"]],
              ["onepdf-csharp docs/repair.md: form field trees are walked with a visited set, so a loop ends and each field is read once"])
    # kinds
    kinds = {
        10: fld(T=Tp("t"), FT=N("Tx")), 11: fld(T=Tp("cb"), FT=N("Btn")), 12: fld(T=Tp("rb"), FT=N("Btn"), Ff=FF_RADIO),
        13: fld(T=Tp("pb"), FT=N("Btn"), Ff=FF_PUSH), 14: fld(T=Tp("co"), FT=N("Ch"), Ff=FF_COMBO), 15: fld(T=Tp("lb"), FT=N("Ch")),
        16: fld(T=Tp("sg"), FT=N("Sig")), 17: fld(T=Tp("un")), 18: fld(T=Tp("fo"), FT=N("Foo")),
    }
    expect = ["text", "checkbox", "radio", "pushbutton", "combo", "list", "signature", "unknown", "unknown"]
    form_case(add, "kinds", list(kinds), kinds,
              {"fields": [{"kind": k, "partial_name": kinds[10 + i]["dict"]["T"]["string"] and ["t", "cb", "rb", "pb", "co", "lb", "sg", "un", "fo"][i]} for i, k in enumerate(expect)]},
              [ROW["fkinds"]], ["ISO 32000-2 12.7.4: /FT is Btn, Tx, Ch or Sig; 12.7.5.2.1 (Table 228): Ff bit 16 makes a radio button, bit 17 a push button; 12.7.5.4 (Table 232): bit 18 makes a combo box"],
              widgets=[])
    # flags and kinds with flag combinations
    kinds = {
        10: fld(T=Tp("rb_and_push"), FT=N("Btn"), Ff=FF_RADIO | FF_PUSH),   # push button flag wins (pushbutton is a distinct bit)
    }
    # --- values
    objs = {
        10: fld(T=Tp("t1"), FT=N("Tx"), V=Tp("hello"), DV=Tp("default"), MaxLen=12),
        11: fld(T=Tp("t2"), FT=N("Tx"), V=Tu("\u65e5\u672c \u00e9")),
        12: fld(T=Tp("t3"), FT=N("Tx")),
        13: fld(T=Tp("t4"), FT=N("Tx"), V=Ref(30)),
        14: fld(T=Tp("t5"), FT=N("Tx"), V=Tp("")),
    }
    form_case(add, "text-values", [10, 11, 12, 13, 14], objs,
              {"fields": [
                  {"kind": "text", "value": "hello", "values": ["hello"], "raw_value": {"string": b"hello".hex()}, "default_value": "default", "max_length": 12},
                  {"value": "\u65e5\u672c \u00e9", "values": ["\u65e5\u672c \u00e9"]},
                  {"value": None, "values": [], "default_value": None, "max_length": None, "raw_value": None},
                  {"value": "indirect", "values": ["indirect"]},
                  {"value": "", "values": [""]}]},
              [ROW["fvalues"]], ["ISO 32000-2 12.7.5.3 (Table 229): the value of a text field is a text string (/V), /DV its default, /MaxLen the longest value"],
              streams=None, widgets=[]) if False else None
    objs = {
        10: fld(T=Tp("t1"), FT=N("Tx"), V=Tp("hello"), DV=Tp("default"), MaxLen=12),
        11: fld(T=Tp("t2"), FT=N("Tx"), V=Tu("\u65e5\u672c \u00e9")),
        12: fld(T=Tp("t3"), FT=N("Tx")),
        13: fld(T=Tp("t4"), FT=N("Tx"), V=Ref(30)),
        14: fld(T=Tp("t5"), FT=N("Tx"), V=Tp("")),
        30: Tp("indirect"),
    }
    form_case(add, "text-values", [10, 11, 12, 13, 14], {k: v for k, v in objs.items() if k != 30} | {30: objs[30]},
              {"fields": [
                  {"kind": "text", "value": "hello", "values": ["hello"], "raw_value": {"string": b"hello".hex()}, "default_value": "default", "max_length": 12},
                  {"value": "\u65e5\u672c \u00e9", "values": ["\u65e5\u672c \u00e9"]},
                  {"value": None, "values": [], "default_value": None, "max_length": None, "raw_value": None},
                  {"value": "indirect", "values": ["indirect"]},
                  {"value": "", "values": [""]}]},
              [ROW["fvalues"]], ["ISO 32000-2 12.7.5.3 (Table 229): the value of a text field is a text string (/V), /DV its default, /MaxLen the longest value"])
    body = b"plain text in a stream"
    form_case(add, "text-value-in-a-stream", [10], {10: fld(T=Tp("t"), FT=N("Tx"), V=Ref(30))},
              {"fields": [{"value": body.decode(), "values": [body.decode()]}]}, [ROW["fvalues"]],
              ["ISO 32000-2 12.7.5.3 (Table 229): /V of a text field may be a text string or a stream", "onepdf-csharp XML docs, PdfFormField.Value: the text of a rich text or text stream"],
              streams={30: ({}, body)})
    objs = {
        10: fld(T=Tp("c1"), FT=N("Btn"), V=N("Yes"), DV=N("Off")),
        11: fld(T=Tp("c2"), FT=N("Btn"), V=N("Off")),
        12: fld(T=Tp("c3"), FT=N("Btn")),
        13: fld(T=Tp("r1"), FT=N("Btn"), Ff=FF_RADIO, V=N("choice2")),
    }
    form_case(add, "button-values", [10, 11, 12, 13], objs,
              {"fields": [{"kind": "checkbox", "value": "Yes", "values": ["Yes"], "raw_value": {"name": "Yes"}, "default_value": "Off"},
                          {"value": "Off", "values": ["Off"]}, {"value": None, "values": []},
                          {"kind": "radio", "value": "choice2", "raw_value": {"name": "choice2"}}]},
              [ROW["fvalues"]], ["ISO 32000-2 12.7.5.2.3 (Table 227): the value of a check box or radio button is a name, the state name of its on appearance, or Off"])
    opts = [Tp("alpha"), Tp("beta"), Tp("gamma")]
    objs = {
        10: fld(T=Tp("co1"), FT=N("Ch"), Ff=FF_COMBO, Opt=opts, V=Tp("beta")),
        11: fld(T=Tp("co2"), FT=N("Ch"), Ff=FF_COMBO, Opt=[[Tp("e1"), Tp("Display One")], [Tp("e2"), Tu("\u00dcber")]], V=Tp("e2")),
        12: fld(T=Tp("li1"), FT=N("Ch"), Opt=[Tp("x"), [Tp("y"), Tp("Why")]], V=Tp("x")),
        13: fld(T=Tp("li2"), FT=N("Ch"), Ff=FF_MSEL, Opt=opts, V=[Tp("alpha"), Tp("gamma")], DV=[Tp("alpha")]),
        14: fld(T=Tp("li3"), FT=N("Ch"), Opt=opts),
    }
    form_case(add, "choice-values-and-options", [10, 11, 12, 13, 14], objs,
              {"fields": [
                  {"kind": "combo", "value": "beta", "values": ["beta"], "options": [{"export": "alpha", "display": "alpha"}, {"export": "beta", "display": "beta"}, {"export": "gamma", "display": "gamma"}]},
                  {"kind": "combo", "value": "e2", "options": [{"export": "e1", "display": "Display One"}, {"export": "e2", "display": "\u00dcber"}]},
                  {"kind": "list", "value": "x", "options": [{"export": "x", "display": "x"}, {"export": "y", "display": "Why"}]},
                  {"kind": "list", "value": "alpha", "values": ["alpha", "gamma"], "multi_select": True, "default_value": "alpha"},
                  {"kind": "list", "value": None, "values": [], "options": [{"export": "alpha"}, {"export": "beta"}, {"export": "gamma"}]}]},
              [ROW["fvalues"]], ["ISO 32000-2 12.7.5.4 (Table 231): /Opt is an array of option strings or [export display] pairs; /V is one string or, for a multiple-selection list, an array"])
    form_case(add, "options-absent-is-empty", [10], {10: fld(T=Tp("c"), FT=N("Ch"), Ff=FF_COMBO)}, {"fields": [{"options": []}]}, [ROW["fvalues"]], ["12.7.5.4: /Opt is optional"])
    form_case(add, "max-length-zero-and-large", [10, 11], {10: fld(T=Tp("a"), FT=N("Tx"), MaxLen=0), 11: fld(T=Tp("b"), FT=N("Tx"), MaxLen=100000)},
              {"fields": [{"max_length": 0}, {"max_length": 100000}]}, [ROW["fvalues"]], ["12.7.5.3 (Table 229): /MaxLen is the maximum length in characters"])
    form_case(add, "ff-reported-as-written", [10, 11, 12], {10: fld(T=Tp("a"), FT=N("Tx"), Ff=FF_MULTI | FF_REQ), 11: fld(T=Tp("b"), FT=N("Tx")), 12: fld(T=Tp("c"), FT=N("Tx"), Ff=(1 << 24) | (1 << 25) | 7)},
              {"fields": [{"flags": FF_MULTI | FF_REQ}, {"flags": 0}, {"flags": (1 << 24) | (1 << 25) | 7}]}, [ROW["fvalues"], ROW["fflags"]], ["ISO 32000-2 12.7.5.1 (Table 226): /Ff is the field flags as a bit field"])
    # signature
    sig_value = D(Type=N("Sig"), Filter=N("Adobe.PPKLite"), SubFilter=N("adbe.pkcs7.detached"), ByteRange=[0, 0, 0, 0], Contents=S(b"\x00" * 8))
    form_case(add, "signature-signed", [10, 11], {10: fld(T=Tp("signed"), FT=N("Sig"), V=Ref(30)), 11: fld(T=Tp("unsigned"), FT=N("Sig")), 30: sig_value},
              {"fields": [{"kind": "signature", "signed": True, "value": None, "values": []}, {"kind": "signature", "signed": False, "value": None}]},
              [ROW["fkinds"], ROW["fflags"], ROW["fvalues"]], ["ISO 32000-2 12.7.5.5 (signature fields): /V is the signature dictionary; a field without one is unsigned",
                                                              "onepdf-csharp XML docs, PdfFormField.Value: null when the value is a signature dictionary"])
    # --- flags
    for label, kind_entries, flag, field in (("read-only", dict(FT=N("Tx")), FF_RO, "read_only"), ("required", dict(FT=N("Tx")), FF_REQ, "required"),
                                             ("multiline", dict(FT=N("Tx")), FF_MULTI, "multiline"), ("password", dict(FT=N("Tx")), FF_PASS, "password"),
                                             ("multi-select", dict(FT=N("Ch")), FF_MSEL, "multi_select")):
        names = ["read_only", "required", "multiline", "password", "multi_select"]
        want = {n: (n == field) for n in names}
        form_case(add, f"flag-{label}", [10], {10: fld(T=Tp("f"), Ff=flag, **kind_entries)}, {"fields": [dict(want, flags=flag)]}, [ROW["fflags"]],
                  [f"ISO 32000-2 12.7.5.1 (Table 226) and 12.7.5.3 (Table 228): the {label} flag"])
    form_case(add, "flags-all-clear", [10], {10: fld(T=Tp("f"), FT=N("Tx"))},
              {"fields": [{"read_only": False, "required": False, "multiline": False, "password": False, "multi_select": False, "signed": False}]}, [ROW["fflags"]], [FORM])
    form_case(add, "flags-combined", [10], {10: fld(T=Tp("f"), FT=N("Tx"), Ff=FF_RO | FF_REQ | FF_MULTI | FF_PASS)},
              {"fields": [{"read_only": True, "required": True, "multiline": True, "password": True, "multi_select": False}]}, [ROW["fflags"]], [FORM])
    # --- inheritance
    objs = {
        10: fld(T=Tp("grp"), FT=N("Tx"), Ff=FF_REQ, V=Tp("inherited"), DV=Tp("dv"), MaxLen=5, Kids=[Ref(11), Ref(12)]),
        11: fld(T=Tp("a"), Parent=Ref(10)),
        12: fld(T=Tp("b"), Parent=Ref(10), V=Tp("own"), Ff=FF_PASS),
    }
    form_case(add, "inherited-attributes", [10], objs,
              {"fields": [{"children": [
                  {"full_name": "grp.a", "kind": "text", "value": "inherited", "default_value": "dv", "max_length": 5, "required": True, "flags": FF_REQ},
                  {"full_name": "grp.b", "kind": "text", "value": "own", "default_value": "dv", "max_length": 5, "password": True, "required": False, "flags": FF_PASS}]}]},
              [ROW["fvalues"], ROW["ffields"], ROW["fflags"], ROW["fkinds"]],
              ["ISO 32000-2 12.7.4.1 (Table 226): /FT, /V, /DV and /Ff are inheritable; /MaxLen is inheritable for text fields (Table 229)"])
    objs = {10: fld(T=Tp("top"), Kids=[Ref(11)]), 11: fld(T=Tp("mid"), Parent=Ref(10), FT=N("Btn"), Ff=FF_RADIO, Kids=[Ref(12)]), 12: fld(T=Tp("leaf"), Parent=Ref(11), V=N("x"))}
    form_case(add, "inherited-through-three-levels", [10], objs,
              {"all": ["top", "top.mid", "top.mid.leaf"], "fields": [{"kind": "unknown", "children": [{"kind": "radio", "children": [{"full_name": "top.mid.leaf", "kind": "radio", "value": "x", "flags": FF_RADIO}]}]}]},
              [ROW["ffields"], ROW["fkinds"]], ["12.7.4.1: inheritable attributes come from the nearest ancestor that has them"])
    # --- radio group with widgets
    objs = {10: fld(T=Tp("grp"), FT=N("Btn"), Ff=FF_RADIO, V=N("B"), Kids=[Ref(11), Ref(12), Ref(13)]),
            11: widget(Parent=Ref(10), AS=N("A")), 12: widget(Parent=Ref(10), AS=N("B")), 13: widget(Parent=Ref(10), AS=N("Off"))}
    form_case(add, "radio-group-widgets", [10], objs,
              {"fields": [{"kind": "radio", "value": "B", "widgets": [11, 12, 13], "children": []}], "terminal": ["grp"]}, [ROW["ffields"], ROW["fkinds"]],
              ["ISO 32000-2 12.7.5.2.4: the buttons of a radio group are the widgets of one field"], widgets=[11, 12, 13])
    # --- document-level entries
    for label, val in (("true", True), ("false", False), ("absent", None)):
        acro = {"NeedAppearances": val} if val is not None else {}
        form_case(add, f"need-appearances-{label}", [], {}, {"need_appearances": bool(val)}, [ROW["fdoc"]], ["ISO 32000-2 12.7.3.1 (Table 224): /NeedAppearances"], acro=acro)
    for flags in (0, 1, 2, 3):
        form_case(add, f"signature-flags-{flags}", [], {}, {"signature_flags": flags}, [ROW["fdoc"]], ["ISO 32000-2 12.7.3.1 (Table 224): /SigFlags bit 1 SignaturesExist, bit 2 AppendOnly"],
                  acro={"SigFlags": flags} if flags else {})
    xfa = b"<xdp:xdp xmlns:xdp='http://ns.adobe.com/xdp/'><template/></xdp:xdp>"
    form_case(add, "xfa-stream", [], {}, {"has_xfa": True, "xfa": digest(xfa)}, [ROW["fdoc"]], ["ISO 32000-2 12.7.8 (XFA): /XFA is a stream or an array of name and stream pairs; the XML is data and is never rendered"],
              acro={"XFA": Ref(30)}, streams={30: ({}, xfa)})
    p1, p2, p3 = b"<xdp:xdp xmlns:xdp='http://ns.adobe.com/xdp/'>", b"<template/>", b"</xdp:xdp>"
    form_case(add, "xfa-array-concatenated", [], {}, {"has_xfa": True, "xfa": digest(p1 + p2 + p3)}, [ROW["fdoc"]],
              ["ISO 32000-2 12.7.8: for the array form, the XML packets are concatenated in order to make the XFA document (Adobe XFA specification: preamble, template, postamble ...)"],
              acro={"XFA": [Tp("xdp:xdp"), Ref(30), Tp("template"), Ref(31), Tp("postamble"), Ref(32)]}, streams={30: ({}, p1), 31: ({}, p2), 32: ({}, p3)})
    form_case(add, "xfa-flate-stream", [], {}, {"has_xfa": True, "xfa": digest(xfa)}, [ROW["fdoc"]], ["ISO 32000-2 12.7.8: the XFA stream is decoded"],
              acro={"XFA": Ref(30)}, streams={30: ({"Filter": N("FlateDecode")}, flate(xfa))})
    form_case(add, "xfa-absent", [], {}, {"has_xfa": False, "xfa": None}, [ROW["fdoc"]], ["ISO 32000-2 12.7.8: /XFA is optional"])
