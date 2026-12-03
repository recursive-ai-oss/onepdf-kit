"""Cases for the container accessors of the object model (operation `access`, tools/onepdf_kit/ops/access.py): typed
getters with defaults, resolved against raw access, null against a missing key, key and entry order, counts, where an
object was read from, and objects as of one revision.

The file is written by the generator, so each value an accessor must return is known by construction; qpdf reads the
same bytes as a witness for the objects themselves (build.py --witness). The answers follow the rules the standard
states (a null dictionary value is the same as no entry, 7.3.7; a reference to a missing object is null, 7.3.10; array
positions are kept, 7.3.6) and the documented contract of the object model: a getter follows references and answers
its default for an absent value or a value of another type, a real is truncated toward zero when an integer is asked
for, raw access leaves references alone."""

from __future__ import annotations

from .casegen import Spec
from .common import WITNESS, PDFIUM, PROV, tags, Doc, N, S, Ref, D, base_doc
from .pdfb import Rl, Dm

R_DICT = "ISO 32000-2 7.3.7 (dictionary objects): an entry whose value is null is the same as no entry"
R_ARR = "ISO 32000-2 7.3.6 (array objects): elements keep their positions, a null element included"
R_REF = "ISO 32000-2 7.3.10 (indirect objects): a reference is replaced by the object it names, null when there is none"
R_ACC = ("the object model's contract: a typed getter follows references and answers its default for an absent value or a "
         "value of another type; a real is truncated toward zero when an integer is asked for; raw access leaves references alone")
R_ID = "ISO 32000-2 7.3.10 and 7.5.7 (object streams): an object has the number and generation of its header, or of its slot in an object stream"
R_REV = "ISO 32000-2 7.5.6 (incremental updates): each update's section shows the file as it was when that update was written"

BIG = 9223372036854775807


def spec(cid, data, queries, answers, rows, refs, doc, requires=None):
    last = doc.revisions[-1]
    hi = max(max(doc.cur, default=1), doc.max_num) + 2
    WITNESS[cid] = {"pdf": data, "objects": last["objects"], "probe": (1, hi)}
    PDFIUM[cid] = {"pdf": data, "pages": last["page_count"]}
    prov = {"generator": PROV["generator"],
            "witness": PROV["witness"] + "; the accessor answers follow the standard's null and reference rules and the object model's documented getters"}
    return Spec(id=cid, suite="syntax", refs=refs, expect={"status": "ok", "answers": answers}, args={"queries": queries},
                op="access", files={"input.pdf": data}, tags=tags(*rows), requires=requires or ["access"], provenance=prov)


class Q:
    """Queries and the answers they must get, kept side by side."""

    def __init__(self):
        self.queries, self.answers = [], []

    def add(self, call, at, answer, **kw):
        self.queries.append({"at": at, "call": call, **kw})
        self.answers.append(answer)

    def resolve(self, ref, answer, **kw):
        self.queries.append({"call": "resolve", "ref": list(ref), **kw})
        self.answers.append(answer)


ARR10 = [1, Rl(2.5), N("N"), S(b"s"), None, Ref(7), Rl(-3.9), N("Name2")]


def dict_doc():
    """Object 5 holds an entry of every type, most also behind a reference; 10 is an array with a null, a reference and a
    real in it; 12 is a stream."""
    d = Doc("1.7")
    base_doc(d)
    body = (b"<</Zeta 1/Alpha 2.5/Mid true/Nm /Value/Str (abc)/Arr [1 2.5 /N (s) null 7 0 R]/Dic <</In 1>>/Ref 6 0 R"
            b"/NullVal null/Real 3.9/Neg -3.9/Big 9223372036854775807/IntRef 7 0 R/NameRef 8 0 R/StrRef 9 0 R"
            b"/ArrRef 10 0 R/DictRef 11 0 R/Strm 12 0 R/NullRef 13 0 R/Bool false/BoolRef 14 0 R/Int 42>>")
    truth = {"Zeta": 1, "Alpha": Rl(2.5), "Mid": True, "Nm": N("Value"), "Str": S(b"abc"), "Arr": ARR10[:6], "Dic": D(In=1),
             "Ref": Ref(6), "Real": Rl(3.9), "Neg": Rl(-3.9), "Big": BIG, "IntRef": Ref(7), "NameRef": Ref(8),
             "StrRef": Ref(9), "ArrRef": Ref(10), "DictRef": Ref(11), "Strm": Ref(12), "NullRef": Ref(13), "Bool": False,
             "BoolRef": Ref(14), "Int": 42}
    d.put(5, 0, Dm(truth), body=body)
    d.put(6, 0, 100)
    d.put(7, 0, 12)
    d.put(8, 0, N("RefName"))
    d.put(9, 0, S(b"indirect"))
    d.put(10, 0, ARR10, body=b"[1 2.5 /N (s) null 7 0 R -3.9 /Name2]")
    d.put(11, 0, D(K=1))
    d.put_stream(12, 0, {}, b"stream bytes")
    d.put(13, 0, None, body=b"null")
    d.put(14, 0, True)
    d.xref_table()
    return d, truth


def cases() -> list:
    out = []
    add = out.append
    d, truth = dict_doc()
    data = d.finish()
    strm = d.cur[12]["value"]
    five = [5]
    ten = [10]

    q = Q()
    for key, default, want in (("Int", -1, 42), ("Zeta", -1, 1), ("Missing", -1, -1), ("Real", -1, 3), ("Neg", -1, -3),
                               ("Str", 7, 7), ("NullVal", 9, 9), ("Nm", 5, 5), ("Bool", 5, 5), ("Big", 0, BIG), ("IntRef", -1, 12),
                               ("Ref", -1, 100), ("NullRef", 8, 8), ("Arr", 6, 6)):
        q.add("int", five, want, key=key, default=default)
    add(spec("own:syntax/access/dictionary-int", data, q.queries, q.answers, ["cos.dict.read", "cos.integer"], [R_ACC, R_REF, R_DICT], d))

    q = Q()
    for key, default, want in (("Alpha", -1.0, 2.5), ("Int", -1.0, 42.0), ("Missing", 1.5, 1.5), ("Real", 0.0, 3.9), ("Neg", 0.0, -3.9),
                               ("Str", 0.25, 0.25), ("IntRef", -1.0, 12.0), ("NullVal", 4.0, 4.0), ("Nm", 2.0, 2.0)):
        q.add("real", five, Rl(want), key=key, default=default)
    add(spec("own:syntax/access/dictionary-real", data, q.queries, q.answers, ["cos.dict.read", "cos.real"], [R_ACC, R_REF], d))

    q = Q()
    for key, default, want in (("Mid", False, True), ("Bool", True, False), ("Missing", True, True), ("Missing", False, False),
                               ("Int", False, False), ("Int", True, True), ("BoolRef", False, True), ("NullVal", True, True),
                               ("Str", True, True)):
        q.add("bool", five, want, key=key, default=default)
    add(spec("own:syntax/access/dictionary-bool", data, q.queries, q.answers, ["cos.dict.read", "cos.boolean"], [R_ACC, R_REF], d))

    q = Q()
    for key, want in (("Nm", "Value"), ("NameRef", "RefName"), ("Missing", None), ("Str", None), ("Int", None), ("NullVal", None), ("Arr", None)):
        q.add("name", five, None if want is None else N(want), key=key)
    for key, want in (("Str", b"abc"), ("StrRef", b"indirect"), ("Nm", None), ("Missing", None), ("NullVal", None), ("Int", None)):
        q.add("string", five, None if want is None else S(want), key=key)
    add(spec("own:syntax/access/dictionary-name-and-string", data, q.queries, q.answers, ["cos.dict.read", "cos.name", "cos.string.hex"], [R_ACC, R_REF], d))

    q = Q()
    q.add("array", five, ARR10[:6], key="Arr")
    q.add("array", five, ARR10, key="ArrRef")
    for key in ("Int", "Dic", "Missing", "NullVal"):
        q.add("array", five, None, key=key)
    q.add("dict", five, D(In=1), key="Dic")
    q.add("dict", five, D(K=1), key="DictRef")
    q.add("dict", five, D(Length=12), key="Strm")      # for a stream, its dictionary
    for key in ("Arr", "NullVal", "Int"):
        q.add("dict", five, None, key=key)
    q.add("stream", five, strm, key="Strm")
    for key in ("Dic", "DictRef", "Missing", "Int"):
        q.add("stream", five, None, key=key)
    add(spec("own:syntax/access/dictionary-array-dictionary-stream", data, q.queries, q.answers,
             ["cos.dict.read", "cos.array.read", "cos.stream.read"], [R_ACC, R_REF], d))

    q = Q()
    for key, want_get, want_raw in (("Zeta", 1, 1), ("Ref", 100, Ref(6)), ("IntRef", 12, Ref(7)), ("NameRef", N("RefName"), Ref(8)),
                                    ("StrRef", S(b"indirect"), Ref(9)), ("DictRef", D(K=1), Ref(11)), ("Strm", strm, Ref(12)),
                                    ("NullRef", None, Ref(13)), ("NullVal", None, None), ("Missing", None, None),
                                    ("Dic", D(In=1), D(In=1)), ("Real", Rl(3.9), Rl(3.9))):
        q.add("get", five, want_get, key=key)
        q.add("item", five, want_get, key=key)
        q.add("raw", five, want_raw, key=key)
    add(spec("own:syntax/access/dictionary-get-and-raw", data, q.queries, q.answers, ["cos.dict.read", "cos.reference", "cos.null"], [R_REF, R_ACC], d))

    q = Q()
    q.add("keys", five, list(truth))
    q.add("entries", five, [[k, v] for k, v in truth.items()])
    q.add("count", five, len(truth))
    for key, want in (("Zeta", True), ("Int", True), ("Dic", True), ("Missing", False), ("NullVal", False), ("NullRef", True)):
        q.add("has", five, want, key=key)
    q.add("count", [5, "Dic"], 1)
    q.add("keys", [5, "Dic"], ["In"])
    q.add("count", [11], 1)
    q.add("keys", [12], ["Length"])       # a stream answers for its dictionary
    add(spec("own:syntax/access/dictionary-keys-entries-order", data, q.queries, q.answers, ["cos.dict.read", "cos.null"],
             [R_DICT, "ISO 32000-2 7.3.7: a dictionary is an unordered set of entries; the library lists them in the order the file gives them"], d))

    q = Q()
    q.add("count", ten, 8)
    q.add("get", ten, None, index=4)
    q.add("item", ten, None, index=4)
    q.add("raw", ten, None, index=4)
    q.add("get", ten, 12, index=5)
    q.add("raw", ten, Ref(7), index=5)
    q.add("item", ten, 1, index=0)
    q.add("raw", ten, N("N"), index=2)
    for index, default, want in ((0, -1, 1), (1, -1, 2), (6, -1, -3), (2, 9, 9), (3, 9, 9), (4, 9, 9), (5, -1, 12)):
        q.add("int", ten, want, index=index, default=default)
    for index, default, want in ((0, -1.0, 1.0), (1, -1.0, 2.5), (6, 0.0, -3.9), (2, 0.5, 0.5), (4, 0.5, 0.5), (5, 0.0, 12.0)):
        q.add("real", ten, Rl(want), index=index, default=default)
    for index, want in ((2, "N"), (7, "Name2"), (0, None), (1, None), (3, None), (4, None), (5, None)):
        q.add("name", ten, None if want is None else N(want), index=index)
    q.add("items", ten, [1, Rl(2.5), N("N"), S(b"s"), None, 12, Rl(-3.9), N("Name2")])
    q.add("count", [5, "Arr"], 6)
    q.add("get", [5, "Arr"], 12, index=5)
    q.add("items", [5, "Arr"], [1, Rl(2.5), N("N"), S(b"s"), None, 12])
    add(spec("own:syntax/access/array", data, q.queries, q.answers, ["cos.array.read", "cos.null"], [R_ARR, R_REF, R_ACC], d))

    q = Q()
    off = {n: d.cur[n]["offset"] for n in d.cur}
    none = {"ref": None, "container": -1, "offset": -1}
    q.add("identity", [5], {"ref": [5, 0], "container": -1, "offset": off[5]})
    q.add("identity", [12], {"ref": [12, 0], "container": -1, "offset": off[12]})
    q.add("identity", [5, "DictRef"], {"ref": [11, 0], "container": -1, "offset": off[11]})
    q.add("identity", [5, "Dic"], none)         # a direct object has no identity
    q.add("identity", [5, "Arr"], none)
    q.add("identity", [5, "Nm"], none)
    q.add("identity", [5, "Strm"], {"ref": [12, 0], "container": -1, "offset": off[12]})
    q.add("identity", [5, {"dictionary": "Strm"}], {"ref": [12, 0], "container": -1, "offset": off[12]})   # a stream's dictionary is the same object
    q.add("identity", [5, "Ref"], {"ref": [6, 0], "container": -1, "offset": off[6]})
    q.add("identity", [5, "NameRef"], {"ref": [8, 0], "container": -1, "offset": off[8]})
    add(spec("own:syntax/access/identity", data, q.queries, q.answers, ["cos.reference"], [R_ID], d))

    d = Doc("1.5")
    d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
    d.put(7, 3, D(Gen=3, Self=Ref(7, 3)))
    d.put_objstm(6, [(2, D(Type=N("Pages"), Kids=[Ref(3)], Count=1), None),
                     (3, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 200, 200], Resources=D()), None),
                     (5, D(Packed=True, Items=[1, 2]), None), (8, [1, 2, 3], None), (9, S(b"packed string"), None)])
    d.xref_stream(10)
    data = d.finish()
    q = Q()
    for n in (2, 5, 8, 9):
        q.add("identity", [n], {"ref": [n, 0], "container": 6, "offset": -1})
    q.add("identity", [5, "Items"], none)
    q.add("identity", [7], {"ref": [7, 3], "container": -1, "offset": d.cur[7]["offset"]})
    q.add("identity", [6], {"ref": [6, 0], "container": -1, "offset": d.cur[6]["offset"]})
    q.add("count", [8], 3)
    q.add("get", [5], True, key="Packed")
    q.add("raw", [7], Ref(7, 3), key="Self")
    q.add("int", [7], 3, key="Gen", default=-1)
    add(spec("own:syntax/access/identity-object-stream-and-generation", data, q.queries, q.answers, ["cos.reference", "xref.objstm"], [R_ID], d))

    # -- objects as of each revision -----------------------------------------------------------------------------------------
    d = Doc("1.7")
    base_doc(d)
    ident = [S(b"0123456789abcdef"), S(b"0123456789abcdef")]
    d.put(5, 0, D(V=Ref(6), Gone=Ref(7), Later=Ref(8), Info=Ref(9)))
    d.put(6, 0, 1)
    d.put(7, 0, S(b"gone in the update"))
    d.put(9, 0, D(Title=S(b"first")))
    d.xref_table(info=9, ident=ident)
    d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2), Lang=S(b"en")))
    d.put(6, 0, 2)
    d.free(7)
    d.put(8, 0, 3)
    d.put(9, 0, D(Title=S(b"second")))
    d.xref_table(info=9, ident=[S(b"0123456789abcdef"), S(b"fedcba9876543210")])
    data = d.finish()
    rev = d.revisions
    q = Q()
    for r, v, gone, later, lang, title in ((0, 1, S(b"gone in the update"), None, None, b"first"), (1, 2, None, 3, S(b"en"), b"second")):
        q.add("get", [5], v, key="V", revision=r)
        q.add("get", [5], gone, key="Gone", revision=r)
        q.add("get", [5], later, key="Later", revision=r)
        q.add("raw", [5], Ref(6), key="V", revision=r)
        q.add("string", [5, "Info"], S(title), key="Title", revision=r)
        q.add("get", ["catalog"], lang, key="Lang", revision=r)
        q.add("identity", ["catalog"], {"ref": [1, 0], "container": -1, "offset": rev[r]["objects"][0]["offset"]}, revision=r)
    q.resolve((6, 0), 1, revision=0)
    q.resolve((6, 0), 2, revision=1)
    q.resolve((7, 0), S(b"gone in the update"), revision=0)
    q.resolve((7, 0), None, revision=1)
    q.resolve((8, 0), None, revision=0)
    q.resolve((8, 0), 3, revision=1)
    q.resolve((6, 0), 2)           # the document itself is the newest revision
    q.add("get", [5], 2, key="V")
    q.add("get", [5], None, key="Gone")
    q.add("get", ["catalog"], S(b"en"), key="Lang")
    add(spec("own:syntax/access/revisions-objects-and-catalog", data, q.queries, q.answers,
             ["xref.revisions", "xref.revisions.objects"], [R_REV], d, requires=["access", "access:revisions"]))

    q = Q()
    for r in (0, 1):
        t = rev[r]["trailer"]
        q.add("raw", ["trailer"], Ref(1), key="Root", revision=r)
        q.add("raw", ["trailer"], Ref(9), key="Info", revision=r)
        q.add("int", ["trailer"], t["Size"], key="Size", default=-1, revision=r)
        q.add("array", ["trailer"], t["ID"], key="ID", revision=r)
        q.add("has", ["trailer"], r == 1, key="Prev", revision=r)
        q.add("int", ["trailer"], t.get("Prev", -1), key="Prev", default=-1, revision=r)
    q.add("int", ["trailer"], rev[1]["trailer"]["Prev"], key="Prev", default=-1)
    q.add("int", ["trailer"], rev[1]["trailer"]["Size"], key="Size", default=-1)
    add(spec("own:syntax/access/revisions-trailers", data, q.queries, q.answers, ["xref.revisions", "xref.trailer", "xref.prev"],
             [R_REV, "ISO 32000-2 7.5.5 (file trailer): Prev is the offset of the previous cross-reference section; each section has its own trailer"],
             d, requires=["access", "access:revisions"]))
    return out
