"""Syntax cases, lexical conventions and object syntax (ISO 32000-2 7.2 and 7.3). Each case is a small file whose
objects are written by hand, with the value each must read as stated next to its bytes."""

from __future__ import annotations

from .common import from_doc, Doc, N, S, Ref, D, base_doc, tags
from .pdfb import Rl, Dm, ser

R_LEX = "ISO 32000-2 7.2 (lexical conventions)"
R_STR = "ISO 32000-2 7.3.4 (string objects)"
R_NAME = "ISO 32000-2 7.3.5 (name objects)"
R_NUM = "ISO 32000-2 7.3.3 (numeric objects)"
R_ARR = "ISO 32000-2 7.3.6 (array objects)"
R_DICT = "ISO 32000-2 7.3.7 (dictionary objects)"
R_STREAM = "ISO 32000-2 7.3.8 (stream objects)"
R_INDIRECT = "ISO 32000-2 7.3.10 (indirect objects)"


def lex_doc(items: list[tuple], sep: bytes = b"\n") -> Doc:
    """A file whose objects 5, 6, ... are `items`: (body bytes, canonical value). Objects 1-4 are a page."""
    d = Doc("1.7")
    base_doc(d)
    for i, (body, value) in enumerate(items):
        d.put(5 + i, 0, value, body=body, sep=sep)
    d.xref_table()
    return d


def lex_case(cid: str, items: list[tuple], refs: list[str], rows: list[str], sep: bytes = b"\n"):
    return from_doc(cid, lex_doc(items, sep), refs, rows)


def Str(b: bytes) -> dict:
    return S(b)


def cases() -> list:
    out = []
    add = out.append
    lit = [
        (b"(Hello, world)", b"Hello, world"),
        (rb"(\n\r\t\b\f)", b"\n\r\t\x08\x0c"),
        (rb"(\(\)\\)", b"()\\"),
        (rb"(a\)b)", b"a)b"),
        (rb"(\()", b"("),
        (rb"(end\\)", b"end\\"),
        (b"()", b""),
        (b"(%not a comment)", b"%not a comment"),
        (b"(\xe9\xff\x80\x00 raw high bytes)", b"\xe9\xff\x80\x00 raw high bytes"),
        (b"(a(b(c)d)e)", b"a(b(c)d)e"),
        (b"(((())))", b"((()))"),
        (rb"(a\qb)", b"aqb"),
    ]
    add(lex_case("own:syntax/string-literal/escapes-and-nesting", [(b, S(v)) for b, v in lit],
                 [R_STR + "; ISO 32000-2 7.3.4.2 (literal strings): escape sequences, balanced parentheses; a backslash before another character is ignored"],
                 ["cos.string.literal"]))
    octal = [
        (rb"(\053)", b"+"), (rb"(\53)", b"+"), (rb"(\5)", b"\x05"), (rb"(\0)", b"\x00"), (rb"(\00)", b"\x00"),
        (rb"(\000)", b"\x00"), (rb"(\12)", b"\n"), (rb"(\123)", b"S"), (rb"(\1234)", b"S4"), (rb"(\0053)", b"\x053"),
        (rb"(\377)", b"\xff"), (rb"(\18)", b"\x018"), (rb"(\400)", b"\x00"), (rb"(\777)", b"\xff"),
        (rb"(a\101b)", b"aAb"),
    ]
    add(lex_case("own:syntax/string-literal/octal-escapes", [(b, S(v)) for b, v in octal],
                 [R_STR + "; ISO 32000-2 7.3.4.2: one to three octal digits, high-order overflow ignored"], ["cos.string.literal"]))
    eol = [
        (b"(a\\\nb)", b"ab"), (b"(a\\\r\nb)", b"ab"), (b"(a\\\rb)", b"ab"),
        (b"(a\nb)", b"a\nb"), (b"(a\r\nb)", b"a\nb"), (b"(a\rb)", b"a\nb"), (b"(a\n\rb)", b"a\n\nb"),
        (b"(a\r\n\r\nb)", b"a\n\nb"), (b"(\\\n)", b""),
    ]
    add(lex_case("own:syntax/string-literal/end-of-line-handling", [(b, S(v)) for b, v in eol],
                 [R_STR + "; ISO 32000-2 7.3.4.2: a backslash before an end-of-line joins lines, an unescaped end-of-line reads as a line feed"],
                 ["cos.string.literal"]))
    hexs = [
        (b"<48656C6C6F>", b"Hello"), (b"<48656c6c6f>", b"Hello"), (b"<48 65\n6C\t6c\r6F\x00\x0c>", b"Hello"),
        (b"<4>", b"\x40"), (b"<ABC>", b"\xab\xc0"), (b"<>", b""), (b"<00ff00>", b"\x00\xff\x00"),
        (b"<aBcD>", b"\xab\xcd"), (b"<  7 >", b"\x70"), (b"<FFFFFFFFFFFFFFFF>", b"\xff" * 8),
    ]
    add(lex_case("own:syntax/string-hex/digits-and-white-space", [(b, S(v)) for b, v in hexs],
                 [R_STR + "; ISO 32000-2 7.3.4.3 (hexadecimal strings): white space ignored, a missing final digit is zero"],
                 ["cos.string.hex"]))

    names = [
        (b"/Name1", "Name1"), (b"/A#20B", "A#20B"), (b"/#41#42", "AB"), (b"/", ""), (b"/#2F", "#2F"), (b"/#23", "#23"),
        (b"/lime#20Green", "lime#20Green"), (b"/#C3#A9", "#C3#A9"), (b"/1.2", "1.2"), (b"/$$", "$$"),
        (b"/@pattern", "@pattern"), (b"/.notdef", ".notdef"), (b"/A;Name_With-Various***Characters?", "A;Name_With-Various***Characters?"),
        (b"/#28#29#3C#3E#5B#5D#7B#7D#2F#25", "#28#29#3C#3E#5B#5D#7B#7D#2F#25"), (b"/A#2ab", "A*b"), (b"/#7e", "~"),
        (b"/ABC#61#62#63", "ABCabc"), (b"/Name-with.punctuation_", "Name-with.punctuation_"),
    ]
    add(lex_case("own:syntax/name/escapes", [(b, N(v)) for b, v in names],
                 [R_NAME + ": #xx for any byte; regular characters need no escape"], ["cos.name"]))
    add(lex_case("own:syntax/name/ended-by-delimiters",
                 [(b"[/A/B/C]", [N("A"), N("B"), N("C")]), (b"<</A/B/C/D>>", Dm({"A": N("B"), "C": N("D")})),
                  (b"[/A(str)/B<4a>/C[1]/D<<>>/E]", [N("A"), S(b"str"), N("B"), S(b"\x4a"), N("C"), [1], N("D"), D(), N("E")]),
                  (b"[/A%comment\n/B]", [N("A"), N("B")]), (b"[/A\x00/B\t/C\x0c/D\r/E\n/F]", [N(c) for c in "ABCDEF"])],
                 [R_NAME + "; ISO 32000-2 7.2.3: a name ends at white space or a delimiter"], ["cos.name"]))

    ints = [(b"0", 0), (b"123", 123), (b"+17", 17), (b"-98", -98), (b"43445", 43445), (b"-0", 0), (b"007", 7),
            (b"-007", -7), (b"+0", 0), (b"2147483647", 2147483647), (b"2147483648", 2147483648),
            (b"-2147483648", -2147483648), (b"-2147483649", -2147483649), (b"9223372036854775807", 9223372036854775807),
            (b"-9223372036854775808", -9223372036854775808)]
    add(lex_case("own:syntax/number/integers", ints_items(ints), [R_NUM + ": integer, optional sign; values beyond 32 bits are still integers"], ["cos.integer"]))
    reals = [(b"34.5", 34.5), (b"-3.62", -3.62), (b"+123.6", 123.6), (b"4.", 4.0), (b"-.002", -0.002), (b"0.0", 0.0),
             (b".5", 0.5), (b"+.5", 0.5), (b"-0.0", 0.0), (b"0.00001", 0.00001), (b"123456.789012", 123456.789012),
             (b"00.5", 0.5), (b"1.000000", 1.0), (b"3.141592653589793", 3.141592653589793), (b"-12345678901.25", -12345678901.25),
             (b"0.1", 0.1)]
    add(lex_case("own:syntax/number/reals", [(b, Rl(v)) for b, v in reals],
                 [R_NUM + ": a real has a decimal point, optional sign, digits on either side"], ["cos.real"]))
    add(lex_case("own:syntax/number/in-containers",
                 [(b"[1 -2 +3 4.5 -.5 6.]", [1, -2, 3, Rl(4.5), Rl(-0.5), Rl(6.0)]),
                  (b"[1 2.0 3]", [1, Rl(2.0), 3]),
                  (b"<</A 1/B 1.0/C -1/D +1/E .5>>", Dm({"A": 1, "B": Rl(1.0), "C": -1, "D": 1, "E": Rl(0.5)})),
                  (b"[0 0 612 792]", [0, 0, 612, 792])],
                 [R_NUM, R_ARR], ["cos.integer", "cos.real", "cos.array.read"]))

    add(lex_case("own:syntax/object/booleans-and-null",
                 [(b"true", True), (b"false", False), (b"[true false null true]", [True, False, None, True]),
                  (b"<</A true/B false/C null>>", Dm({"A": True, "B": False})), (b"null", None),
                  (b"<</A null/B null>>", D())],
                 [R_DICT + ": an entry whose value is null is the same as no entry; an indirect object whose value is null is not an object",
                  "ISO 32000-2 7.3.9 (null object)"], ["cos.boolean", "cos.null"]))
    add(lex_case("own:syntax/object/arrays",
                 [(b"[]", []), (b"[ ]", []), (b"[1 2 3]", [1, 2, 3]),
                  (b"[ 549 3.14 false (Ralph) /SomeName ]", [549, Rl(3.14), False, S(b"Ralph"), N("SomeName")]),
                  (b"[[1 2][3 [4]]]", [[1, 2], [3, [4]]]), (b"[1 0 R 5 0 R]", [Ref(1), Ref(5)]), (b"[1 0 5]", [1, 0, 5]),
                  (b"[1 0 R/A(s)<4a>[]<<>>]", [Ref(1), N("A"), S(b"s"), S(b"\x4a"), [], D()]),
                  (b"[2 1 R]", [Ref(2, 1)]), (b"[0 0 R 1 0 R 2 0 R]", [Ref(0), Ref(1), Ref(2)])],
                 [R_ARR + "; ISO 32000-2 7.3.10: `n g R` is a reference, other number pairs are two numbers"], ["cos.array.read", "cos.reference"]))
    add(lex_case("own:syntax/object/dictionaries",
                 [(b"<<>>", D()), (b"<< >>", D()), (b"<< /A 1 /B 2 >>", D(A=1, B=2)),
                  (b"<</A 1/B[1 2]/C<</D(x)>>/E/F>>", D(A=1, B=[1, 2], C=D(D=S(b"x")), E=N("F"))),
                  (b"<</A 1 0 R>>", D(A=Ref(1))), (b"<</Type/Foo/Kids[1 0 R 2 0 R]/Count 2>>", D(Type=N("Foo"), Kids=[Ref(1), Ref(2)], Count=2)),
                  (b"<</A<</B<</C<</D 1>>>>>>>>", D(A=D(B=D(C=D(D=1))))), (b"<</A#20B 1/C#23D 2>>", Dm({"A#20B": 1, "C#23D": 2})),
                  (b"<</A()/B<>/C[]/D<<>>>>", D(A=S(b""), B=S(b""), C=[], D=D())),
                  (b"<</A/B/B/A>>", D(A=N("B"), B=N("A")))],
                 [R_DICT], ["cos.dict.read"]))
    deep = b"[" * 100 + b"]" * 100
    v: list = []
    for _ in range(99):
        v = [v]
    add(lex_case("own:syntax/object/nesting-100-deep", [(deep, v), (b"<<" + b"/A<<" * 50 + b">>" * 50 + b">>", nest_dict(51))],
                 [R_ARR, R_DICT + ": arrays and dictionaries nest to any depth the implementation allows; 100 levels is well inside every limit"],
                 ["cos.array.read", "cos.dict.read"]))

    # -- comments and white space ------------------------------------------------------------------
    add(lex_case("own:syntax/comment/inside-objects",
                 [(b"<< % a comment\n/A 1 % another\r/B 2\n>>", D(A=1, B=2)), (b"[1 % c\n 2 %% d\r\n 3]", [1, 2, 3]),
                  (b"<</A 1 % ( [ < / unbalanced delimiters in a comment\n/B 2>>", D(A=1, B=2)),
                  (b"% first\n% second\n42", 42), (b"(not % a comment)", S(b"not % a comment")),
                  (b"/Name%comment right after\n", N("Name")), (b"[ % empty array with a comment\n]", [])],
                 [R_LEX + ", 7.2.4 (comments): from % to the end of the line, white space"], ["cos.dict.read"]))
    add(lex_case("own:syntax/whitespace/every-white-space-character",
                 [(b"<<\x00/A\t1\x0c/B\r2\n/C\x003\r\n/D 4>>", D(A=1, B=2, C=3, D=4)), (b"[\x001\t2\x0c3\r4\n5 6\r\n7]", [1, 2, 3, 4, 5, 6, 7]),
                  (b"\x00\t\n\x0c\r  [ ]", [])],
                 [R_LEX + ", 7.2.3 (white-space characters): NUL, tab, line feed, form feed, carriage return and space separate tokens"],
                 ["cos.dict.read"]))
    add(lex_case("own:syntax/whitespace/no-space-between-tokens",
                 [(b"<</A/B/C[/D(e)<66>]/G 1/H<</I 2>>>>", D(A=N("B"), C=[N("D"), S(b"e"), S(b"f")], G=1, H=D(I=2))),
                  (b"[1[2]3(x)4<41>5/N6]", [1, [2], 3, S(b"x"), 4, S(b"A"), 5, N("N6")]),
                  (b"[true false null]", [True, False, None])],
                 [R_LEX + ", 7.2.3: delimiters need no surrounding white space"], ["cos.dict.read"]))

    # -- indirect objects ---------------------------------------------------------------------------
    d = Doc("1.7")
    base_doc(d)
    d.put_raw(5, 0, b"5 0 obj<</Compact true>>endobj\n", D(Compact=True))
    d.put_raw(6, 0, b"6   0   obj\n  <</Spaced true>>\n  endobj\n", D(Spaced=True))
    d.put_raw(7, 0, b"7 0 obj\r\n<</CRLF true>>\r\nendobj\r\n", D(CRLF=True))
    d.put_raw(8, 0, b"8 0 obj\r<</CR true>>\rendobj\r", D(CR=True))
    d.put_raw(9, 0, b"9 0 obj % comment after the keyword\n<</Comment true>>\nendobj\n", D(Comment=True))
    d.put_raw(10, 0, b"10 0 obj\n42\nendobj\n11 0 obj\n(next object right after)\nendobj\n", 42)
    d.put_raw(11, 0, b"", S(b"next object right after"))
    off11 = d.cur[10]["offset"] + len(b"10 0 obj\n42\nendobj\n")
    d.dirty[11] = ("n", off11, 0)
    d.cur[11]["offset"] = off11
    d.put_raw(12, 0, b"12 0 obj\n/JustAName\nendobj\n", N("JustAName"))
    d.put_raw(13, 0, b"13 0 obj\n[1 2]\nendobj\n", [1, 2])
    d.put_raw(14, 0, b"14 0 obj\ntrue\nendobj\n", True)
    d.put_raw(15, 0, b"15 0 obj\n3.5\nendobj\n", Rl(3.5))
    d.put_raw(16, 0, b"16 0 obj\nnull\nendobj\n", None)
    d.xref_table()
    add(from_doc("own:syntax/indirect/object-header-and-body-forms", d, [R_INDIRECT + ": `n g obj ... endobj`, white space and comments around the keywords; any object type as the body"],
                 ["cos.reference", "open.getobject", "cos.null"], positions=True))
    return out


def ints_items(ints):
    return [(b, v) for b, v in ints]


def nest_dict(n: int):
    v = D()
    for _ in range(n - 1):
        v = D(A=v)
    return v
