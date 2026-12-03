"""Repair cases about object syntax, object streams and references (docs/suite-repair.md)."""

from __future__ import annotations

import re
import zlib

from .casegen import Spec
from .common import WITNESS
from .pdfb import Doc, N, S, Ref, D, Rl, ser
from .repair_cases import (std_doc, finish, ok_case, strict_of, reoffset, offset_of, warn, make, ID, R_OBJ, R_REPAIR, R_OBJSTM, R_FILE,
                           strip)

R_SYNTAX = "ISO 32000-2 7.3 (objects)"
R_NUM = "ISO 32000-2 7.3.3 (numeric objects)"
R_STR = "ISO 32000-2 7.3.4 (string objects), 7.3.5 (name objects)"
R_NULL = "ISO 32000-2 7.3.7 (dictionary objects): an entry whose value is null is the same as no entry"


def cases() -> list[Spec]:
    out: list[Spec] = []
    add = out.append

    def raw_case(cid, rows, refs, body: bytes, value, *, tail=b"\nendobj\n", where="inline", diag=None, strict=True, version="x", trailer=("Root",)):
        """Object 30 is written as the given bytes; `value` is what a reader must make of it."""
        d, ids = std_doc(1)
        d.put_raw(30, 0, b"30 0 obj\n" + body + tail, value)
        d.put(31, 0, D(After=True))
        data = finish(d, ids)
        if where != "inline":
            a = data.index(b"30 0 obj")
            end = data.index(b"\n31 0 obj", a) + 1
            seg = data[a:end]
            data = data[:a] + data[end:]
            anchor = {"before-startxref": b"startxref", "before-trailer": b"trailer", "before-xref": b"xref\n"}[where]
            # The anchors are searched from the end, so the one in the final section is the one that is used.
            i = data.rindex(anchor)
            if where == "before-xref":
                i = data.rindex(b"\nxref\n") + 1
            data = data[:i] + seg + data[i:]
            data = reoffset(data, d)
        spec = ok_case(cid, data, d, list(rows), refs, diag=diag, witness=False, version=version, trailer=trailer)
        add(spec)
        if strict:
            add(strict_of(spec, cid + "-strict", ["open.strict"]))

    W = {"has": [{"severity": "warning"}]}
    # ---- repair.containers ------------------------------------------------------------------------------------------
    rc = ["repair.containers", "open.diagnostics"]
    rf = [R_SYNTAX + ": arrays and dictionaries", R_REPAIR + ": 'Unterminated containers'"]
    raw_case("own:repair/containers/array-unterminated-at-endobj", rc, rf, b"[1 2 3", [1, 2, 3], diag={"has": [warn(30)]})
    raw_case("own:repair/containers/dictionary-unterminated-at-endobj", rc, rf, b"<</A 1 /B 2", D(A=1, B=2), diag={"has": [warn(30)]})
    raw_case("own:repair/containers/nested-unterminated-at-endobj", rc, rf, b"<</A [1 2 <</C 3", D(A=[1, 2, D(C=3)]), diag={"has": [warn(30)]})
    raw_case("own:repair/containers/array-in-array-unterminated", rc, rf, b"[[1 2] [3 4", [[1, 2], [3, 4]], diag={"has": [warn(30)]})
    raw_case("own:repair/containers/dictionary-unterminated-at-obj-keyword", rc, rf, b"<</A 1 /B 2 obj", D(A=1, B=2), tail=b"\nendobj\n", diag={"has": [warn(30)]})
    raw_case("own:repair/containers/array-unterminated-at-xref", rc, rf, b"[1 2 3", [1, 2, 3], tail=b"\n", where="before-xref", diag={"has": [W["has"][0]]})
    raw_case("own:repair/containers/array-unterminated-at-trailer", rc, rf, b"[1 2 3", [1, 2, 3], tail=b"\n", where="before-trailer", diag={"has": [W["has"][0]]})
    raw_case("own:repair/containers/dictionary-unterminated-at-startxref", rc, rf, b"<</A 1 /B 2", D(A=1, B=2), tail=b"\n", where="before-startxref", diag={"has": [W["has"][0]]})
    # A dictionary cut off by the stream keyword still has its stream.
    d, ids = std_doc(1)
    sdata = b"abcdefgh"
    d.put_raw(30, 0, b"30 0 obj\n<</Length 8 /A 1\nstream\n" + sdata + b"\nendstream\nendobj\n",
              {"stream": {"dict": {"Length": 8, "A": 1}, "raw": {"length": 8, "sha256": __import__("hashlib").sha256(sdata).hexdigest()},
                          "decoded": {"length": 8, "sha256": __import__("hashlib").sha256(sdata).hexdigest()}, "filters": []}})
    d.put(31, 0, D(After=True))
    data = finish(d, ids)
    spec = ok_case("own:repair/containers/dictionary-unterminated-at-stream", data, d, rc, rf, diag={"has": [warn(30)]}, witness=False)
    add(spec)
    add(strict_of(spec, spec.id + "-strict", ["open.strict"]))
    rs = ["repair.containers"]
    raw_case("own:repair/containers/stray-array-end-in-dictionary", rs, rf, b"<</A 1 ] /B 2>>", D(A=1, B=2), diag=W)
    raw_case("own:repair/containers/stray-dictionary-end-in-array", rs, rf, b"[1 >> 2]", [1, 2], diag=W)
    raw_case("own:repair/containers/key-is-not-a-name", rs, rf, b"<</A 1 5 /B 2>>", D(A=1, B=2), diag=W)
    raw_case("own:repair/containers/key-without-value", rs, rf, b"<</A 1 /B>>", D(A=1), diag=W)
    raw_case("own:repair/containers/null-value-is-no-entry", rs, rf + [R_NULL], b"<</A null /B 2>>", D(B=2), diag={"max_severity": "info"}, strict=False)

    # ---- repair.numbers ----------------------------------------------------------------------------------------------
    rn = ["repair.numbers"]
    ref = [R_NUM, R_REPAIR + ": 'Numbers'"]
    raw_case("own:repair/numbers/double-minus", rn, ref, b"<</A --5>>", D(A=-5), diag=None, strict=False)
    raw_case("own:repair/numbers/second-decimal-point", rn, ref, b"<</A 1.2.3>>", D(A=Rl(1.2)), diag=None, strict=False)
    raw_case("own:repair/numbers/minus-after-digits", rn, ref, b"<</A 5-3>>", D(A=5), diag=None, strict=False)
    raw_case("own:repair/numbers/integer-beyond-64-bits", rn, ref, b"<</A 99999999999999999999>>", D(A=Rl(1e20)), diag=None, strict=False)
    raw_case("own:repair/numbers/negative-integer-beyond-64-bits", rn, ref, b"<</A -99999999999999999999>>", D(A=Rl(-1e20)), diag=None, strict=False)
    raw_case("own:repair/numbers/triple-minus", rn, ref, b"<</A ---5>>", D(A=-5), diag=None, strict=False)
    raw_case("own:repair/numbers/repeated-plus", rn, ref, b"<</A ++5>>", D(A=5), diag=None, strict=False)
    raw_case("own:repair/numbers/all-together-in-an-array", rn, ref, b"[--5 1.2.3 5-3 7]", [-5, Rl(1.2), 5, 7], diag=None, strict=False)

    # ---- repair.strings ------------------------------------------------------------------------------------------------
    d, ids = std_doc(1)
    d.put(31, 0, D(After=True))
    d.put_raw(30, 0, b"30 0 obj\n(runs to the end", S(b""))
    data = finish(d, ids)
    off = offset_of(data, 30)
    rest = data[off + len(b"30 0 obj\n("):]
    assert b"(" not in rest and b")" not in rest and b"\\" not in rest and b"\r" not in rest
    # The string holds every byte from the opening parenthesis to the end of the file (ISO 32000-2 7.3.4.2).
    d.cur[30]["value"] = S(rest)
    for e in d.revisions[-1]["objects"]:
        if e["number"] == 30:
            e["value"] = S(rest)
    spec = ok_case("own:repair/strings/unterminated-runs-to-the-end", data, d, ["repair.strings", "open.diagnostics"],
                   [R_STR, R_REPAIR + ": 'Strings and names'"], diag={"has": [warn(30)]}, witness=False)
    add(spec)

    def names(cid, body, value, strict=False):
        raw_case(cid, ["repair.strings"], [R_STR + ": a # in a name is followed by two hexadecimal digits", R_REPAIR + ": 'Bad #xx escapes stay literal'"],
                 body, value, diag={"max_severity": "warning"}, strict=strict)

    names("own:repair/strings/bad-name-escape-letters", b"<</A#zz 1>>", {"dict": {"A#23zz": 1}})
    names("own:repair/strings/bad-name-escape-one-digit", b"<</A#4 1>>", {"dict": {"A#234": 1}})
    names("own:repair/strings/bad-name-escape-at-end", b"<</A# 1>>", {"dict": {"A#23": 1}})
    names("own:repair/strings/good-and-bad-name-escapes", b"<</A#41#zz#42 1>>", {"dict": {"AA#23zzB": 1}} if False else {"dict": {"AA#23zzB": 1}})

    # ---- repair.objstm ---------------------------------------------------------------------------------------------------
    members = [(6, D(Title=S(b"in a stream"), N=1)), (7, [1, 2, 3]), (8, D(Flag=True))]
    mbodies = [ser(v) for _, v in members]

    def objstm_doc(name, *, n="ok", first="ok", header=None, container=5, missing=False):
        d = Doc("1.7")
        d.put(1, 0, D(Type=N("Catalog"), Pages=Ref(2)))
        d.put(2, 0, D(Type=N("Pages"), Kids=[Ref(3)], Count=1))
        d.put(3, 0, D(Type=N("Page"), Parent=Ref(2), MediaBox=[0, 0, 200, 200], Resources=D(), Contents=Ref(4)))
        d.put_stream(4, 0, {}, b"0 0 10 10 re f")
        pos, heads = 0, []
        for (num, _), b in zip(members, mbodies):
            heads.append(b"%d %d" % (num, pos))
            pos += len(b) + 1
        head = (header if header is not None else b" ".join(heads)) + b"\n"
        data = head + b"".join(b + b" " for b in mbodies)
        dd = {"Type": N("ObjStm"), "Filter": N("FlateDecode")}
        parts = []
        nval = {"ok": len(members), "missing": None, "negative": -1, "too-large": 500, "zero": 0}[n]
        fval = {"ok": len(head), "missing": None, "negative": -3, "too-large": len(data) + 9999, "inside-header": 2}[first]
        if nval is not None:
            dd["N"] = nval
        if fval is not None:
            dd["First"] = fval
        raw = zlib.compress(data, 6)
        dd["Length"] = len(raw)
        if not missing:
            off = d.pos()
            d.buf += b"5 0 obj\n" + ser({"dict": dd}) + b"\nstream\n" + raw + b"\nendstream\nendobj\n"
            d.dirty[5] = ("n", off, 0)
            from .pdfb import stream_truth
            d.cur[5] = {"generation": 0, "value": stream_truth(dd, raw, data, ["FlateDecode"]), "offset": off, "container": -1}
            d.max_num = max(d.max_num, 5)
        for i, (num, v) in enumerate(members):
            d.dirty[num] = ("c", container, i)
            d.max_num = max(d.max_num, num)
        return d, data

    def objstm_case(name, *, readable, strict=True, **kw):
        d, _ = objstm_doc(name, **kw)
        for num, v in members:
            if num in readable:
                d.cur[num] = {"generation": 0, "value": v, "offset": -1, "container": 5}
        d.xref_stream(9, ident=ID)
        data = d.finish()
        spec = ok_case(f"own:repair/object-stream/{name}", data, d, ["repair.objstm", "open.diagnostics"],
                       [R_OBJSTM, R_REPAIR + ": 'Object streams'"], drop=(9,), diag={"has": [W["has"][0]]}, witness=False, lenient=(5,) if kw.get("n") == "negative" else ())
        add(spec)
        if strict:
            add(strict_of(spec, spec.id + "-strict", ["open.strict"]))

    all_members = {6, 7, 8}
    objstm_case("n-missing", readable=all_members, n="missing")
    objstm_case("n-negative", readable=all_members, n="negative")
    objstm_case("n-too-large", readable=all_members, n="too-large")
    objstm_case("first-missing", readable=all_members, first="missing")
    objstm_case("first-negative", readable=all_members, first="negative")
    objstm_case("first-too-large", readable=all_members, first="too-large")
    objstm_case("first-inside-the-header", readable=all_members, first="inside-header")
    # The header stops after two complete pairs: the member it never lists is null.
    objstm_case("header-stops-early", readable={6, 7}, header=b"6 0 7 %d 8" % (len(mbodies[0]) + 1))
    objstm_case("container-missing", readable=set(), missing=True)

    # ---- repair.references --------------------------------------------------------------------------------------------------
    def chain_case(name, links: int, expect_value, *, limits=None, diag=None, rows=("repair.references",), strict=False, target=None, extra=()):
        """Object 29 holds /A, a reference to the head of a chain of `links` objects that each hold only a reference."""
        d, ids = std_doc(1)
        d.put(29, 0, D(A=Ref(100)))
        for i in range(links):
            d.put(100 + i, 0, None, body=(b"%d 0 R" % (101 + i)))
        end = 100 + links
        if target is not None:
            d.put(end, 0, target)
        for fn in extra:
            fn(d)
        data = finish(d, ids)
        a = {"open": {"limits": limits}} if limits else {}
        spec = ok_case(f"own:repair/references/{name}", data, d, list(rows), [R_OBJ + ": an indirect reference to an object that does not exist is the null object", R_REPAIR + ": 'References'"],
                       resolved=[(29, "A", expect_value)], diag=diag, args=a, objects=False, witness=False)
        add(spec)
        if strict:
            add(strict_of(spec, spec.id + "-strict", ["open.strict"]))

    chain_case("chain-of-five-reaches-the-value", 5, 42, target=42)
    chain_case("chain-longer-than-the-limit", 40, None, target=42, diag={"has": [W["has"][0]]}, rows=("repair.references", "limits.recursion"), strict=True)
    chain_case("chain-of-limit-references-passes", 8, 42, target=42, limits={"max_recursion_depth": 8}, rows=("repair.references", "limits.recursion"))
    chain_case("chain-one-past-the-limit", 9, None, target=42, limits={"max_recursion_depth": 8}, diag={"has": [W["has"][0]]}, rows=("repair.references", "limits.recursion"))
    chain_case("chain-ends-at-a-missing-object", 3, None, diag=None)
    chain_case("chain-ends-at-a-free-object", 3, None, extra=[lambda d: d.declare_free(103, 1)])
    chain_case("chain-ends-at-null", 3, None, target=None, extra=[lambda d: d.put_raw(103, 0, b"103 0 obj\nnull\nendobj\n", None)])

    def loop_case(name, size):
        d, ids = std_doc(1)
        d.put(29, 0, D(A=Ref(100)))
        for i in range(size):
            d.put(100 + i, 0, None, body=(b"%d 0 R" % (100 + (i + 1) % size)))
        data = finish(d, ids)
        spec = ok_case(f"own:repair/references/{name}", data, d, ["repair.references"], [R_OBJ, R_REPAIR + ": a loop of references reads as null"],
                       resolved=[(29, "A", None)], diag={"has": [W["has"][0]]}, objects=False, witness=False)
        add(spec)
        add(strict_of(spec, spec.id + "-strict", ["open.strict"]))

    loop_case("reference-to-itself", 1)
    loop_case("loop-of-two", 2)
    loop_case("loop-of-five", 5)

    # A stream whose /Length is the stream's own object: the file is damaged, and the answer is only that the library copes.
    d, ids = std_doc(1)
    d.put_stream(30, 0, {}, b"abc", length=Ref(30))
    data = finish(d, ids)
    add(make("own:repair/references/length-refers-to-its-own-stream", data, ["repair.references"], [R_LEN_SELF], {"status": "any"}, {"probe": [1, 31]}))
    return [s for s in out if s is not None]


R_LEN_SELF = "ISO 32000-2 7.3.8.2: /Length is the number of bytes of the stream; an indirect /Length that needs the stream itself has no value, so only a clean open or a clean refusal is expected"
