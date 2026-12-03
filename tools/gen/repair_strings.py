"""Repair cases for damaged strings and numbers: the forms the standard defines no reading for (docs/suite-repair.md).

ISO 32000-2 7.3.4.3 defines a hexadecimal string over the digits 0-9, A-F and a-f and white space only, and 7.3.3 says a
writer shall not use exponential notation; neither says what a reader makes of a stray character or of `1e5`. So these cases
judge what no reading can excuse: the file opens, the entries the damage cannot reach keep their exact values, a damaged
entry that is still there holds a value of the right kind, and nothing above a warning is reported."""

from __future__ import annotations

from .casegen import Spec
from .pdfb import D, S
from .repair_cases import R_REPAIR, finish, offset_of, ok_case, std_doc

R_HEX = "ISO 32000-2 7.3.4.3 (hexadecimal strings): only hexadecimal digits and white space are defined between the angle brackets"
R_EXP = "ISO 32000-2 7.3.3 (numeric objects): decimal digits with an optional sign and a decimal point; exponential notation is not PDF syntax"
R_LIT = "ISO 32000-2 7.3.4.2 (literal strings): an unbalanced parenthesis, an escape cut off by the end of the data"
R_DOC = R_REPAIR + ": 'Strings and names', 'Numbers'"
NO_READING = ("no reading is defined, so the case judges invariants only: the neighbouring entries are exact, a damaged entry that is "
              "kept holds a string, and nothing above a warning is reported")


def cases() -> list[Spec]:
    out: list[Spec] = []

    def partial(cid, rows, refs, body: bytes, want: dict):
        d, ids = std_doc(1)
        d.put_raw(30, 0, b"30 0 obj\n" + body + b"\nendobj\n", D())
        d.put(31, 0, D(After=True))
        data = finish(d, ids)
        spec = ok_case(cid, data, d, rows, refs + [R_DOC, NO_READING], drop=(30,), diag={"max_severity": "warning"}, witness=False,
                       extra={"partial": [{"number": 30, **want}]})
        out.append(spec)

    rows = ["repair.strings"]
    partial("own:repair/strings/hex-with-a-letter-past-f-in-the-middle", rows, [R_HEX], b"<</S <41zz42> /T 3>>", {"dict": {"T": 3}, "string_keys": ["S"]})
    partial("own:repair/strings/hex-with-a-non-digit-between-white-space", rows, [R_HEX], b"<</S <4 1 g 4 2> /T 3>>", {"dict": {"T": 3}, "string_keys": ["S"]})
    partial("own:repair/strings/hex-with-a-capital-g-at-the-end", rows, [R_HEX], b"<</S <41G> /T 3>>", {"dict": {"T": 3}, "string_keys": ["S"]})
    partial("own:repair/strings/hex-with-no-digit-at-all", rows, [R_HEX], b"<</S <zz> /T 3>>", {"dict": {"T": 3}, "string_keys": ["S"]})
    partial("own:repair/strings/hex-with-a-slash-and-a-parenthesis", rows, [R_HEX], b"<</S <41(42)> /T 3>>", {"dict": {"T": 3}, "string_keys": ["S"]})
    partial("own:repair/strings/hex-with-a-high-byte", rows, [R_HEX], b"<</S <41\xff\xfe42> /T 3>>", {"dict": {"T": 3}, "string_keys": ["S"]})
    partial("own:repair/strings/hex-string-in-an-array-among-numbers", rows, [R_HEX], b"[<41zz> 2 3]", {"array_tail": [2, 3]})
    partial("own:repair/strings/hex-damage-in-two-entries", rows, [R_HEX], b"<</S <4x> /U <y2> /T 3>>", {"dict": {"T": 3}, "string_keys": ["S", "U"]})

    partial("own:repair/strings/exponent-after-an-integer", rows, [R_EXP], b"<</A 1e5 /B 2>>", {"dict": {"B": 2}})
    partial("own:repair/strings/exponent-after-a-real-with-sign", rows, [R_EXP], b"<</A 1.5E-3 /B 2>>", {"dict": {"B": 2}})
    partial("own:repair/strings/exponent-with-a-plus-sign", rows, [R_EXP], b"<</A 1e+5 /B 2>>", {"dict": {"B": 2}})
    partial("own:repair/strings/exponent-letter-without-digits", rows, [R_EXP], b"<</A 2e /B 2>>", {"dict": {"B": 2}})
    partial("own:repair/strings/exponent-in-an-array", rows, [R_EXP], b"[1e5 2 3]", {"array_tail": [2, 3]})
    partial("own:repair/strings/exponent-with-a-long-mantissa", rows, [R_EXP], b"<</A 6.02E23 /B 2 /C [1 2e3 3]>>", {"dict": {"B": 2}})
    partial("own:repair/strings/radix-number-as-in-postscript", rows, [R_EXP], b"<</A 16#FFFE /B 2>>", {"dict": {"B": 2}})
    partial("own:repair/strings/exponent-before-a-name-and-a-dictionary", rows, [R_EXP], b"<</A 1e5/B 2/C<</D 3e1>>>>", {"dict": {"B": 2}})

    # Unterminated literal strings of other shapes: they run to the end of the data (ISO 32000-2 7.3.4.2, onepdf-csharp docs/repair.md).
    def runs(cid, head: bytes, value_head: bytes):
        d, ids = std_doc(1)
        d.put(31, 0, D(After=True))
        d.put_raw(30, 0, b"30 0 obj\n" + head, S(b""))
        data = finish(d, ids)
        off = offset_of(data, 30)
        rest = data[off + len(b"30 0 obj\n" + head):]
        assert b"\\" not in rest and b"\r" not in rest and rest.count(b"(") == rest.count(b")"), "the tail would change the string's balance"
        value = S(value_head + rest)
        d.cur[30]["value"] = value
        for e in d.revisions[-1]["objects"]:
            if e["number"] == 30:
                e["value"] = value
        out.append(ok_case(cid, data, d, rows, [R_LIT, R_DOC], diag={"has": [{"severity": "warning", "object": 30}]}, witness=False))

    runs("own:repair/strings/unterminated-with-balanced-parentheses-inside", b"(open (inner) still open", b"open (inner) still open")
    runs("own:repair/strings/unterminated-after-an-escaped-parenthesis", b"(a \\) b", b"a ) b")
    runs("own:repair/strings/unterminated-after-an-octal-escape", b"(x\\101y", b"xAy")
    runs("own:repair/strings/unterminated-after-a-line-continuation", b"(one \\\ntwo", b"one two")
    return out
