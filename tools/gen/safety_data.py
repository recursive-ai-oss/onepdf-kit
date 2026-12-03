"""Depth bombs, declared counts and sizes, extreme numbers and quadratic traps (docs/suite-safety.md, `depth/`, `counts/`,
`numbers/`, `quadratic/`)."""

from __future__ import annotations

import random

from .safety_pdf import P, b, flate, skeleton, spec

ISO_SYNTAX = "ISO 32000-2 7.3 (objects): arrays, dictionaries and strings may nest and repeat without a stated bound"


def cases() -> list:
    out = []

    def add(group, name, data, attack, refs=(ISO_SYNTAX,), **kw):
        out.append(spec(group, name, data, attack, refs, **kw))

    # ---- depth -------------------------------------------------------------------------------------------------------
    for label, opener, closer in [("arrays", b"[", b"]"), ("dictionaries", b"<</A ", b">>"), ("array-in-dictionary", b"<</A [", b"]>>")]:
        p = skeleton()
        n = 120000 if opener == b"[" else 40000
        p.add(6, opener * n + closer * n)
        p.add(1, b"<</Type/Catalog/Pages 2 0 R/X 6 0 R>>")
        add("depth", f"{label}-in-a-catalog-entry", p.build(), f"{n} nested {label} in an object the catalog refers to")
        p = skeleton()
        p.add(1, b"<</Type/Catalog/Pages 2 0 R/X " + opener * n + closer * n + b">>")
        add("depth", f"{label}-in-the-catalog-itself", p.build(), f"{n} nested {label} written directly in the catalog")
    p = skeleton()
    p.add(1, b"<</Type/Catalog/Pages 2 0 R/X " + b"[" * 300000)
    add("depth", "arrays-never-closed-300000-deep", p.build(), "300,000 opening brackets and no end: the file ends inside them")
    add("depth", "parenthesised-string-nested-250000-deep", skeleton(cat_extra=b"/X " + b"(" * 250000 + b")" * 250000).build(),
        "a literal string with 250,000 balanced parentheses nested")
    add("depth", "parentheses-never-closed", skeleton(cat_extra=b"/X " + b"(" * 400000).build(), "400,000 opening parentheses and no end")

    # the content stream: marked content, save/restore, text objects and arrays
    def content(name, data, attack, **kw):
        add("depth", name, skeleton(content=data).build(), attack, **kw)

    content("save-state-1-million-deep", b"q " * 1000000, "1,000,000 `q` operators without a `Q`")
    content("restore-state-1-million-underflows", b"Q " * 1000000, "1,000,000 `Q` operators with nothing saved")
    content("marked-content-500000-deep", b"/A BMC " * 500000 + b"0 0 10 10 re f", "500,000 nested `BMC` without `EMC`")
    content("marked-content-with-property-dictionaries-300000-deep", b"/A <</K [1 2 3]>> BDC " * 300000, "300,000 nested `BDC` with inline dictionaries")
    content("end-marked-content-1-million-underflows", b"EMC " * 1000000, "1,000,000 `EMC` operators with nothing open")
    content("begin-text-200000-times-without-end", b"BT " * 200000 + b"/F1 12 Tf (x) Tj", "200,000 `BT` operators without `ET`")
    content("compatibility-sections-300000-deep", b"BX " * 300000 + b"foo ", "300,000 `BX` sections never ended, with unknown operators inside")
    content("inline-array-operand-nested-200000-deep", b"[" * 200000 + b"] TJ", "an unclosed-then-closed array operand 200,000 deep")
    content("inline-dictionary-operand-nested-100000-deep", b"/P " + b"<</A " * 100000 + b"1" + b">>" * 100000 + b" BDC", "an inline property dictionary 100,000 deep")
    content("hex-string-of-a-million-digits", b"BT /F1 12 Tf <" + b"4142" * 500000 + b"> Tj ET", "a one-megabyte hexadecimal string shown as text")
    content("one-megabyte-name-operand", b"/" + b"N" * 1000000 + b" gs", "a one-megabyte name used as a graphics-state name")
    content("ten-million-no-op-operators", b"n\n" * 10000000, "ten million path-ending operators, below the default operator bound")
    content("two-million-fills", b"0 0 10 10 re f\n" * 2000000, "two million small fills, six million operators")
    content("one-million-paths-of-one-point", b"1 1 m 2 2 l\n" * 1000000 + b"S", "two million path segments in one path")
    content("path-with-3-million-segments", (b"1 1 m " + b"2 2 3 3 4 4 c " * 1000000 + b"f"), "one path with a million curves")
    content("operators-only-no-operands", b"Tj TJ ' \" Do sh gs cs scn Tf d w cm re " * 100000, "operators that need operands, with none, repeated 100,000 times")
    content("numbers-that-never-end", b"1" * 2000000 + b" w", "a two-million digit number")
    content("many-tiny-operands", b"1 " * 3000000 + b"re", "three million operands before one operator")
    content("inline-image-without-end", b"BI /W 10 /H 10 /BPC 8 /CS /G ID " + b"\xff" * 3000000, "an inline image whose data never ends with EI")
    content("inline-image-dictionary-never-ends", b"BI " + b"/A 1 " * 500000, "an inline image dictionary with 500,000 keys and no ID")
    content("a-thousand-inline-images-with-false-ends", (b"BI /W 1 /H 1 /BPC 8 /CS /G ID \x00 EI Q EI " * 50000), "50,000 inline images whose data holds a false EI")

    # page tree and structures chained 40,000 deep, kept small with an object stream
    def chain(n, mk, tail):
        p = skeleton()
        for i in range(n):
            p.add(10 + i, mk(10 + i, 10 + i + 1))
        p.add(10 + n, tail)
        return p

    p = chain(40000, lambda i, nx: f"<</Type/Pages/Parent {i - 1} 0 R/Kids[{nx} 0 R]/Count 1>>".encode(), b"<</Type/Page/MediaBox[0 0 10 10]>>")
    p.add(2, b"<</Type/Pages/Kids[10 0 R]/Count 1>>")
    add("depth", "page-tree-40000-levels", p.build_objstm(set(range(10, 40011))), "a page tree that is a chain of 40,000 Pages nodes in an object stream")

    p = chain(40000, lambda i, nx: f"<</Title(t)/First {nx} 0 R/Last {nx} 0 R/Count 1>>".encode(), b"<</Title(leaf)>>")
    p.add(1, b"<</Type/Catalog/Pages 2 0 R/Outlines 10 0 R>>")
    add("depth", "outline-40000-levels", p.build_objstm(set(range(10, 40011))), "an outline that is a chain of 40,000 levels")

    p = chain(40000, lambda i, nx: f"<</Type/StructElem/S/Div/P {i - 1} 0 R/K {nx} 0 R>>".encode(), b"<</Type/StructElem/S/P/K 0>>")
    p.add(1, b"<</Type/Catalog/Pages 2 0 R/MarkInfo<</Marked true>>/StructTreeRoot 6 0 R>>").add(6, b"<</Type/StructTreeRoot/K 10 0 R>>")
    add("depth", "structure-tree-40000-levels", p.build_objstm(set(range(10, 40011)) | {6}), "a structure tree that is a chain of 40,000 elements")

    p = chain(40000, lambda i, nx: f"<</Kids[{nx} 0 R]>>".encode(), b"<</Names[(a)[3 0 R/Fit]]>>")
    p.add(1, b"<</Type/Catalog/Pages 2 0 R/Names<</Dests 10 0 R>>>>")
    add("depth", "name-tree-40000-levels", p.build_objstm(set(range(10, 40011))), "a name tree that is a chain of 40,000 nodes")

    p = chain(40000, lambda i, nx: f"[{nx} 0 R]".encode(), b"[]")
    p.add(1, b"<</Type/Catalog/Pages 2 0 R/X 10 0 R/OpenAction 10 0 R>>")
    add("depth", "array-of-array-of-reference-40000-levels", p.build_objstm(set(range(10, 40011))), "40,000 indirect arrays, each holding a reference to the next, reached from the catalog")

    p = chain(40000, lambda i, nx: f"{nx} 0 R".encode(), b"<</Type/Pages/Kids[3 0 R]/Count 1>>")
    p.add(1, b"<</Type/Catalog/Pages 10 0 R>>")
    add("depth", "reference-chain-40000-long", p.build_objstm(set(range(10, 40011))), "the page tree is reached through 40,000 objects that are each only a reference")

    p = skeleton(content=b"/X0 Do", res=b"/XObject<</X0 10 0 R>>")
    for i in range(3000):
        p.stream(10 + i, f"/Type/XObject/Subtype/Form/BBox[0 0 612 792]/Resources<</XObject<</X {11 + i} 0 R>>>>", b"/X Do")
    p.stream(3010, b"/Type/XObject/Subtype/Form/BBox[0 0 612 792]", b"0 0 10 10 re f")
    add("depth", "forms-nested-3000-deep", p.build(), "3000 forms, each drawing the next")

    p = skeleton(content=b"BT /F0 12 Tf (abc) Tj ET", res=b"/Font<</F0 10 0 R>>", font=False)
    p.add(10, b"<</Type/Font/Subtype/Type0/BaseFont/X/Encoding/Identity-H/DescendantFonts[11 0 R]/ToUnicode 12 0 R>>")
    p.add(11, b"<</Type/Font/Subtype/CIDFontType2/BaseFont/X/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>/W[" + b"0 [500] " * 80000 + b"]>>")
    p.stream(12, b"", b"/CIDInit /ProcSet findresource begin begincmap 1 begincodespacerange <0000><ffff> endcodespacerange "
             + b"1 beginbfchar <0001> <0041> endbfchar " * 20000 + b"endcmap", z=True)
    add("depth", "width-array-of-80000-entries-and-20000-cmap-sections", p.build(), "a /W array with 80,000 runs and a ToUnicode CMap with 20,000 sections")

    # ---- declared counts and sizes --------------------------------------------------------------------------------------
    def counts(name, data, attack, **kw):
        add("counts", name, data, attack, **kw)

    base = skeleton().build()
    counts("trailer-size-2-31", base.replace(b"/Size 6", b"/Size 2147483647"), "/Size 2147483647 in the trailer of a six-object file")
    counts("trailer-size-negative", base.replace(b"/Size 6", b"/Size -1"), "/Size -1 in the trailer")
    counts("trailer-size-real", base.replace(b"/Size 6", b"/Size 1e30"), "/Size 1e30 in the trailer")
    counts("xref-subsection-2-31-entries", base.replace(b"xref\n0 6", b"xref\n0 2147483647"), "a cross-reference subsection that announces 2^31-1 entries")
    counts("xref-subsection-start-2-31", base.replace(b"xref\n0 6", b"xref\n2147483640 6"), "a cross-reference subsection that starts at object 2^31-8")
    counts("xref-subsection-start-negative", base.replace(b"xref\n0 6", b"xref\n-5 6"), "a cross-reference subsection that starts at -5")
    counts("xref-20000-free-entries", base.replace(b"xref\n0 6\n", b"xref\n0 20000\n" + b"0000000000 65535 f \n" * 20000 + b"6 0\n", 1).replace(b"0000000000 65535 f \n0000000015", b"0000000000 65535 f \n0000000015", 1),
           "a cross-reference table of 20,000 free entries before the real ones")
    counts("startxref-offset-2-63", base.replace(b"startxref\n", b"startxref\n9223372036854775807\n%", 1), "startxref 2^63-1")
    counts("startxref-offset-beyond-2-64", base.replace(b"startxref\n", b"startxref\n99999999999999999999999999\n%", 1), "a startxref number with 26 digits")

    px = P()
    px.add(1, b"<</Type/Catalog/Pages 2 0 R>>")
    s = skeleton()
    for n, val in [("length-2-63", 9223372036854775807), ("length-negative", -5), ("length-2-32", 4294967296)]:
        s.o[4] = b"<</Length " + b(val) + b">>\nstream\n0 0 10 10 re f\nendstream"
        counts(f"stream-{n}", s.build(), f"a content stream with /Length {val}")
    s.o[4] = b"<</Length 4 0 R>>\nstream\n0 0 10 10 re f\nendstream"
    counts("stream-length-is-the-stream", s.build(), "a stream whose /Length is an indirect reference to the stream")
    s.o[4] = b"<</Length 6 0 R>>\nstream\n0 0 10 10 re f\nendstream"
    s.add(6, b"7 0 R").add(7, b"<</Length 6 0 R>>")
    counts("stream-length-chain-loops", s.build(), "a stream whose /Length is a reference chain that loops")

    s = skeleton()
    s.o[3] = b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 1e30 1e30]/CropBox[-1e30 -1e30 1e30 1e30]/UserUnit 1e300/Rotate 2147483647/Contents 4 0 R>>"
    counts("page-box-1e30-and-rotate-2-31", s.build(), "a page with 1e30-unit boxes, UserUnit 1e300 and /Rotate 2147483647")
    s.o[3] = b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 0 0]/CropBox[5 5 1 1]/Rotate -90/Contents 4 0 R>>"
    counts("page-box-empty-and-inverted", s.build(), "an empty MediaBox and an inverted CropBox")
    s.o[3] = b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612]/CropBox(x)/UserUnit -1/Rotate(a)/Contents 4 0 R>>"
    counts("page-box-wrong-types", s.build(), "a three-number box, a string CropBox, a negative UserUnit and a string /Rotate")
    s.o[3] = b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 1000000 1000000]/Contents 4 0 R>>"
    counts("page-box-million-units-square", s.build(), "a page one million units on a side, which a renderer would need 10^12 points for")

    s = skeleton(content=b"BT /F1 12 Tf (abc) Tj ET")
    s.add(5, b"<</Type/Font/Subtype/TrueType/BaseFont/Arial/FirstChar 0/LastChar 2147483647/Widths[500]/Encoding/WinAnsiEncoding>>")
    counts("font-last-char-2-31-with-one-width", s.build(), "/FirstChar 0, /LastChar 2147483647 and one width")
    s.add(5, b"<</Type/Font/Subtype/TrueType/BaseFont/Arial/FirstChar -100000/LastChar -5/Widths[" + b"600 " * 120000 + b"]/FontDescriptor<</Type/FontDescriptor/FontName/Arial/Flags 4294967295/MissingWidth 1e30/ItalicAngle 1e30/FontBBox[1e30 0 0 -1e30]>>>>")
    counts("font-negative-char-range-and-120000-widths", s.build(), "a negative character range, 120,000 widths and extreme descriptor values")
    s.add(5, b"<</Type/Font/Subtype/Type3/FontBBox[0 0 0 0]/FontMatrix[0 0 0 0 0 0]/CharProcs<<>>/Encoding<</Differences[0/a 2147483647/b]>>/FirstChar 0/LastChar 255/Widths[]>>")
    counts("type3-zero-font-matrix-and-huge-differences", s.build(), "a Type 3 font with a zero matrix and a /Differences array that jumps to 2^31-1")
    s.add(5, b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding<</Type/Encoding/Differences[" + b"0 /A /B /C " * 60000 + b"]>>>>")
    counts("encoding-differences-240000-names", s.build(), "an /Differences array of 240,000 names")

    s = skeleton(content=b"/I Do /J Do /K Do", res=b"/XObject<</I 10 0 R/J 11 0 R/K 12 0 R>>")
    s.stream(10, b"/Type/XObject/Subtype/Image/Width 2147483647/Height 2147483647/ColorSpace/DeviceRGB/BitsPerComponent 8", b"\0" * 10, z=True)
    s.stream(11, b"/Type/XObject/Subtype/Image/Width 100000/Height 100000/ColorSpace/DeviceCMYK/BitsPerComponent 16", b"\0" * 10, z=True)
    s.stream(12, b"/Type/XObject/Subtype/Image/Width 0/Height -1/ColorSpace/DeviceGray/BitsPerComponent 7", b"\0" * 10)
    counts("image-dimensions-2-31-and-1e5-by-1e5-and-nonsense", s.build(), "images 2^31-1 square, 100,000 square CMYK at 16 bits and 0 by -1 at 7 bits")
    s = skeleton(content=b"/I Do", res=b"/XObject<</I 10 0 R>>")
    s.stream(10, b"/Type/XObject/Subtype/Image/Width 4/Height 4/ColorSpace[/Indexed/DeviceRGB 2147483647 <00>]/BitsPerComponent 8", b"\0" * 16)
    counts("indexed-hival-2-31-with-one-byte-table", s.build(), "an Indexed image with hival 2^31-1 and a one-byte lookup table")
    s.stream(10, b"/Type/XObject/Subtype/Image/Width 4/Height 4/ColorSpace[/ICCBased 11 0 R]/BitsPerComponent 8", b"\0" * 16)
    s.stream(11, b"/N 2147483647", b"\0" * 64)
    counts("icc-profile-with-2-31-components", s.build(), "an ICC profile stream with /N 2147483647 and 64 bytes")
    s.stream(11, b"/N 3", b"\xff" * 128)
    counts("icc-profile-of-garbage", s.build(), "an ICC profile of 128 0xFF bytes")
    s.stream(11, b"/N 4", b"\x00\x00\x00\x80" + b"\x00" * 124)
    counts("icc-profile-with-a-declared-size-and-no-tags", s.build(), "an ICC header declaring 128 bytes and no tags")
    s.stream(11, b"/N 3", b"\x00\x10\x00\x00" + b"\x00" * 32 + b"acsp" + b"\x00" * 84 + b"\xff\xff\xff\xff" + b"\x00" * 16)
    counts("icc-profile-with-4-billion-tags", s.build(), "an ICC profile whose tag count is 4,294,967,295")

    # many objects, many keys, long strings
    p = skeleton()
    for i in range(15000):
        p.add(10 + i, b"null")
    add("counts", "fifteen-thousand-objects-no-xref-needed", p.build(), "15,000 small objects; the control for the next case", ())
    d = p.build()
    add("counts", "fifteen-thousand-objects-with-a-damaged-xref", d.replace(b"startxref\n", b"startxref\n7\n%", 1), "the same file with a startxref that points into the header, so every object is found by scanning")

    kw = b"<</Type/Catalog/Pages 2 0 R" + b"".join(f"/K{i} {i}".encode() for i in range(30000)) + b">>"
    pp = skeleton()
    pp.add(1, kw)
    add("counts", "dictionary-with-30000-keys", pp.build(), "a catalog with 30,000 distinct keys")
    pp.add(1, b"<</Type/Catalog/Pages 2 0 R" + b"/K 1" * 150000 + b">>")
    add("counts", "dictionary-with-one-key-150000-times", pp.build(), "a catalog that repeats one key 150,000 times")
    pp.add(1, b"<</Type/Catalog/Pages 2 0 R/X[" + b"1 " * 250000 + b"]>>")
    add("counts", "array-of-250000-numbers", pp.build(), "an array of 250,000 numbers")
    pp.add(1, b"<</Type/Catalog/Pages 2 0 R/X(" + b"\\(" * 300000 + b")>>")
    add("counts", "string-of-300000-escaped-parentheses", pp.build(), "a string of 300,000 escapes")
    pp.add(1, b"<</Type/Catalog/Pages 2 0 R/X(" + b"\\777\\8\\" + b"\\0" * 100000 + b")>>")
    add("counts", "string-with-octal-escapes-past-a-byte", pp.build(), "octal escapes that overflow a byte and a backslash at the end of the data")
    pp.add(1, b"<</Type/Catalog/Pages 2 0 R/X<" + b"zz4 " * 100000 + b">>>")
    add("counts", "hex-string-with-non-hex-digits", pp.build(), "a hexadecimal string with 100,000 groups containing non-hexadecimal digits")
    pp.add(1, b"<</Type/Catalog/Pages 2 0 R/" + b"#" * 100000 + b" 1/" + b"#4" * 50000 + b" 2/#zz#1 3>>")
    add("counts", "names-with-bad-escapes", pp.build(), "names made of 100,000 '#' signs and truncated or non-hexadecimal escapes")

    # ---- numbers -------------------------------------------------------------------------------------------------------
    def num(name, data, attack, **kw):
        add("numbers", name, skeleton(content=data).build(), attack, **kw)

    num("rectangle-1e38-square", b"0 0 1e38 1e38 re f 1e38 w 0 0 1e38 1e38 re S", "a rectangle and a stroke with 1e38 coordinates and width")
    num("rectangle-with-numbers-past-double", b"1" + b"0" * 400 + b" 0 " + b"1" + b"0" * 400 + b" 1 re f", "numbers with 400 digits")
    num("rectangle-with-nan-like-operands", b"0 0 -- -- re f +-1 .e5 1..2 -.- l S", "operands that are not numbers: `--`, `+-1`, `.e5`, `1..2`")
    num("matrix-singular-then-huge-draw", b"0 0 0 0 0 0 cm 0 0 100 100 re f 1e-30 0 0 1e30 0 0 cm 0 0 100 100 re S", "a zero matrix, then a matrix with a 10^60 shear")
    num("matrix-10-to-the-300-ten-times", b"1e30 0 0 1e30 0 0 cm " * 11 + b"0 0 1 1 re f", "eleven matrices of scale 1e30 multiplied: 1e330, past the double range")
    num("dash-array-1e-9-on-a-long-line", b"[1e-9] 0 d 0 0 m 1e9 0 l S", "a 10^9-unit line dashed with 1e-9 units: 10^18 dashes")
    num("dash-array-with-zero-and-negative", b"[0 0] 0 d 0 0 m 100 0 l S [-1 -2] 5 d 0 0 m 100 0 l S [] 1e30 d 0 0 m 100 0 l S", "dash arrays of zeros, negatives and a phase of 1e30")
    num("dash-array-of-100000-entries", b"[" + b"0.001 " * 100000 + b"] 0 d 0 0 m 1e6 0 l S", "a dash array with 100,000 entries on a long line")
    num("line-width-1e30-and-miter-limit-zero", b"1e30 w 0 M 0 j 0 0 m 100 100 l 200 0 l S", "a line width of 1e30 and a miter limit of 0")
    num("flatness-and-curves-with-huge-control-points", b"1e30 i 0 0 m 1e30 1e30 -1e30 1e30 100 100 c f", "a flatness of 1e30 and a curve with 1e30 control points")
    num("clip-with-a-million-rectangles", b"0 0 10 10 re W n " * 1000000, "a million intersecting clips")
    num("text-size-1e9-and-horizontal-scale-zero", b"BT /F1 1e9 Tf (abc) Tj 0 Tz (abc) Tj 1e30 Tc 1e30 Tw 1e30 TL (x) ' T* ET", "font size 1e9, scaling 0, character spacing 1e30")
    num("text-rendering-mode-nonsense-and-negative-size", b"BT /F1 -12 Tf 99 Tr (abc) Tj -1 Tr 1e308 Ts (a) Tj ET", "render mode 99, size -12 and a rise of 1e308")
    num("show-text-array-with-huge-adjustments", b"BT /F1 12 Tf [(a) -1e30 (b) 1e30 (c) 2147483648 (d)] TJ ET", "a TJ array with adjustments of 1e30 and 2^31")
    num("color-components-out-of-range", b"1e30 -1e30 1e30 rg 1e30 g 1e30 1e30 1e30 1e30 k /Cs0 cs 1e30 sc 0 0 5 5 re f", "colour components of 1e30 and an undefined colour space")
    num("zero-area-fills-and-degenerate-curves", b"0 0 m 0 0 0 0 0 0 c h f 5 5 m 5 5 l S 0 0 0 0 re B 1 1 m h f", "degenerate paths")
    num("shading-fill-on-a-page-of-1e30", b"1e30 0 0 1e30 0 0 cm /Sh sh", "a shading painted over the whole 1e30 plane", )
    s = skeleton(content=b"1e30 0 0 1e30 0 0 cm /Sh sh", res=b"/Shading<</Sh 10 0 R>>")
    s.add(10, b"<</ShadingType 3/ColorSpace/DeviceRGB/Coords[0 0 0 1e30 1e30 1e30]/Function<</FunctionType 2/Domain[0 1]/N 1/C0[0 0 0]/C1[1 1 1]>>/Extend[true true]>>")
    add("numbers", "radial-shading-with-1e30-radii", s.build(), "a radial shading with radii of 1e30, extended, painted on a 1e30 plane")

    # ---- quadratic traps -----------------------------------------------------------------------------------------------------
    def quad(name, data, attack, **kw):
        add("quadratic", name, skeleton(content=data).build(), attack, **kw)

    quad("300000-glyphs-at-one-point", b"BT /F1 12 Tf 100 100 Td " + b"(AAAAAAAAAA) Tj 0 0 Td " * 30000 + b"ET", "300,000 glyphs on top of each other at one point")
    rng = random.Random(7)
    pts = b"".join(f"BT /F1 6 Tf {rng.randrange(0, 600)} {rng.randrange(0, 780)} Td (w{i}) Tj ET\n".encode() for i in range(30000))
    quad("60000-words-scattered-over-the-page", pts, "60,000 one-word text objects at random places")
    quad("200000-single-letter-lines", b"".join(f"BT /F1 6 Tf 10 {780 - (i % 780)} Td (a) Tj ET\n".encode() for i in range(200000)), "200,000 one-letter lines stacked in 780 rows")
    quad("a-single-text-run-of-5-million-characters", b"BT /F1 1 Tf 0 0 Td (" + b"abcdefghij" * 500000 + b") Tj ET", "one string of five million characters")
    quad("overlapping-duplicate-bold-text-100000-times", b"BT /F1 12 Tf 72 700 Td (Duplicate me) Tj ET\n" * 100000, "the same word drawn 100,000 times at one place (fake bold)")
    quad("text-with-alternating-writing-directions", b"BT /F1 12 Tf 72 700 Td " + b"(\xd7\x90\xd7\x91 abc 123) Tj -5 0 Td (\xd7\x90) Tj 5 -2 Td " * 80000 + b"ET", "alternating Hebrew-like and Latin bytes in 160,000 runs")
    s = skeleton(content=b"BT /F1 12 Tf 72 700 Td 12 TL " + b"(line) ' " * 300000 + b"ET")
    add("quadratic", "300000-lines-moving-down-off-the-page", s.build(), "300,000 lines that run below the page")
    s = skeleton(page_extra=b"/Annots[" + b" ".join(f"{10 + i} 0 R".encode() for i in range(30000)) + b"]")
    for i in range(30000):
        s.add(10 + i, b"<</Type/Annot/Subtype/Highlight/Rect[0 0 612 792]/QuadPoints[0 0 612 0 0 792 612 792]/C[1 1 0]>>")
    add("quadratic", "30000-full-page-highlights", s.build_objstm(set(range(10, 30010))), "30,000 full-page highlight annotations without appearance streams")
    s = skeleton()
    s.add(1, b"<</Type/Catalog/Pages 2 0 R/AcroForm<</Fields[" + b" ".join(f"{10 + i} 0 R".encode() for i in range(40000)) + b"]>>>>")
    for i in range(40000):
        s.add(10 + i, f"<</FT/Tx/T(f)/V(v{i})>>".encode())
    add("quadratic", "40000-form-fields-with-the-same-name", s.build_objstm(set(range(10, 40010))), "40,000 sibling fields all named f, so every full name collides")
    s = skeleton(content=b"".join(f"/X{i % 50} Do\n".encode() for i in range(300000)), res=b"/XObject<<" + b"".join(f"/X{i} 10 0 R".encode() for i in range(50)) + b">>")
    s.stream(10, b"/Type/XObject/Subtype/Form/BBox[0 0 612 792]", b"0 0 1 1 re f", z=True)
    add("quadratic", "300000-draws-of-one-form", s.build(), "300,000 draws of one form under 50 names")
    s = skeleton(content=b"/I Do\n" * 200000, res=b"/XObject<</I 10 0 R>>")
    s.stream(10, b"/Type/XObject/Subtype/Image/Width 1000/Height 1000/ColorSpace/DeviceRGB/BitsPerComponent 8", b"\x80" * 3000000, z=True)
    add("quadratic", "200000-draws-of-a-megapixel-image", s.build(), "a 1000 by 1000 RGB image drawn 200,000 times")
    return out
