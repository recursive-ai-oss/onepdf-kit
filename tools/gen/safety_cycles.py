"""Reference cycles and fan-out in every place a document can refer to itself (docs/suite-safety.md, `cycles/`)."""

from __future__ import annotations

import struct

from .safety_pdf import HDR, ID, P, b, flate, skeleton, spec

ISO = "ISO 32000-2 7.3.10 (indirect objects may refer to each other, so a reader must not assume a tree)"


def xs_file(plain: dict, entries: dict, trailer: bytes = b"") -> bytes:
    """A file whose cross-reference stream says what `entries` (number -> (type, a, b)) say, with `plain` objects written
    as given; numbers not in `entries` are plain objects at their real offsets."""
    out = bytearray(HDR)
    ent = dict(entries)
    for n in sorted(plain):
        if n not in entries:
            ent[n] = (1, len(out), 0)
        out += f"{n} 0 obj\n".encode() + plain[n] + b"\nendobj\n"
    xn = max(max(plain), max(ent)) + 1
    ent[xn] = (1, len(out), 0)
    rows = b"".join(struct.pack(">BII", *ent.get(n, (0, 0, 0))) for n in range(xn + 1))
    data = flate(rows)
    out += (f"{xn} 0 obj\n<</Type/XRef/Size {xn + 1}/W[1 4 4]/Root 1 0 R/ID ".encode() + ID + b" " + trailer +
            f"/Filter/FlateDecode/Length {len(data)}>>\nstream\n".encode() + data + b"\nendstream\nendobj\n")
    return bytes(out) + f"startxref\n{ent[xn][1]}\n%%EOF\n".encode()


def objstm(num: int, members: list, extends: int | None = None, n_override: int | None = None) -> bytes:
    head, body = b"", b""
    for n, text in members:
        head += f"{n} {len(body)} ".encode()
        body += text + b"\n"
    data = flate(head + body)
    ext = f"/Extends {extends} 0 R".encode() if extends else b""
    n = len(members) if n_override is None else n_override
    return (f"<</Type/ObjStm/N {n}/First {len(head)}".encode() + ext +
            f"/Filter/FlateDecode/Length {len(data)}>>\nstream\n".encode() + data + b"\nendstream")


def cases() -> list:
    out = []

    def add(name, data, attack, refs=(ISO,), **kw):
        out.append(spec("cycles", name, data, attack, refs, **kw))

    # ---- page tree ---------------------------------------------------------------------------------------------------
    p = skeleton()
    p.add(2, b"<</Type/Pages/Kids[2 0 R 3 0 R]/Count 2>>")
    add("page-tree-node-is-its-own-kid", p.build(), "a Pages node lists itself among its kids")

    p = skeleton()
    p.add(2, b"<</Type/Pages/Kids[6 0 R 3 0 R]/Count 2>>").add(6, b"<</Type/Pages/Parent 2 0 R/Kids[2 0 R]/Count 1>>")
    add("page-tree-two-node-loop", p.build(), "two Pages nodes list each other")

    p = skeleton()
    p.add(3, b"<</Type/Page/Parent 6 0 R/Contents 4 0 R>>").add(6, b"<</Type/Pages/Parent 3 0 R/Kids[3 0 R]/Count 1>>")
    p.add(2, b"<</Type/Pages/Kids[6 0 R]/Count 1>>")
    add("parent-loop-with-inherited-attributes", p.build(),
        "a page and its parent name each other as /Parent, and the page inherits /MediaBox and /Resources through that chain")

    p = skeleton()
    p.add(2, b"<</Type/Pages/Kids[" + b" ".join([b"3 0 R"] * 20000) + b"]/Count 20000>>")
    add("one-page-listed-20000-times", p.build(), "the page tree lists the same page object 20,000 times")

    # a binary tree of depth 22 whose two kids are the same node: millions of leaf references from 24 objects
    p = skeleton()
    depth = 22
    for i in range(depth):
        n = 10 + i
        p.add(n, f"<</Type/Pages/Kids[{n + 1} 0 R {n + 1} 0 R]/Count {2 ** (depth - i)}>>")
    p.add(10 + depth, b"<</Type/Page/MediaBox[0 0 100 100]>>")
    p.add(2, b"<</Type/Pages/Kids[10 0 R 10 0 R]/Count 8388608>>")
    add("page-tree-diamond-8-million-leaves", p.build(), "every Pages node lists the next one twice: 2^23 leaf references from 24 objects")

    p = skeleton()
    p.add(2, b"<</Type/Pages/Kids[3 0 R]/Count 2147483647>>")
    add("page-count-2-31", p.build(), "/Count 2147483647 on a tree with one page")
    p.add(2, b"<</Type/Pages/Kids[3 0 R]/Count -5>>")
    add("page-count-negative", p.build(), "/Count -5 on a tree with one page")

    p = skeleton()
    p.add(1, b"<</Type/Catalog/Pages 1 0 R>>")
    add("catalog-pages-is-the-catalog", p.build(), "/Pages of the catalog refers to the catalog itself")

    p = skeleton()
    p.add(1, b"<</Type/Catalog/Pages 6 0 R>>").add(6, b"6 0 R")
    add("object-whose-value-is-a-reference-to-itself", p.build(), "an indirect object whose value is a reference to itself")
    p.add(6, b"7 0 R").add(7, b"6 0 R")
    add("two-objects-that-are-references-to-each-other", p.build(), "two indirect objects whose values are references to each other")

    # ---- annotations -------------------------------------------------------------------------------------------------
    p = skeleton(page_extra=b"/Annots[3 0 R 6 0 R]")
    p.add(6, b"<</Type/Annot/Subtype/Link/Rect[0 0 10 10]/P 3 0 R/Parent 6 0 R/Popup 6 0 R/Dest[6 0 R /Fit]>>")
    add("annotation-refers-to-itself", p.build(), "an annotation is its own /Parent and /Popup, and a page lists the page itself as an annotation")

    p = skeleton(page_extra=b"/Annots[6 0 R]")
    p.add(6, b"<</Type/Annot/Subtype/Stamp/Rect[0 0 100 100]/AP<</N 7 0 R>>>>")
    p.stream(7, b"/Type/XObject/Subtype/Form/BBox[0 0 100 100]/Resources<</XObject<</X 7 0 R>>>>", b"/X Do 0 0 10 10 re f")
    add("appearance-form-draws-itself", p.build(), "an annotation's appearance stream draws itself through its resources")

    p = skeleton(page_extra=b"/Annots[6 0 R 7 0 R]")
    p.add(6, b"<</Type/Annot/Subtype/Widget/FT/Tx/T(a)/Rect[0 0 100 100]/Parent 7 0 R>>")
    p.add(7, b"<</T(b)/Kids[6 0 R 7 0 R]/Parent 6 0 R>>")
    p.add(1, b"<</Type/Catalog/Pages 2 0 R/AcroForm<</Fields[7 0 R 7 0 R 6 0 R]/DR<</Font 5 0 R>>>>>>")
    add("form-field-parent-and-kids-loop", p.build(), "form fields that are each other's /Parent and /Kids; /DR holds a font object as its font dictionary")

    p = skeleton()
    p.add(1, b"<</Type/Catalog/Pages 2 0 R/AcroForm<</Fields[10 0 R]>>>>")
    for i in range(2000):
        nxt = 10 + i + 1
        p.add(10 + i, f"<</T(f{i})/FT/Tx/V(x)/Kids[{nxt} 0 R {nxt} 0 R]>>")
    p.add(2010, b"<</T(leaf)/FT/Tx/V(x)>>")
    add("form-field-tree-doubling-2000-deep", p.build(),
        "every field lists the next one twice, 2000 levels: a walk that does not remember visited fields never finishes")

    # ---- outlines, names, destinations -------------------------------------------------------------------------------
    p = skeleton(cat_extra=b"/Outlines 6 0 R")
    p.add(6, b"<</Type/Outlines/First 7 0 R/Last 7 0 R/Count 1>>")
    p.add(7, b"<</Title(a)/Parent 6 0 R/First 7 0 R/Last 7 0 R/Next 7 0 R/Prev 7 0 R/Count 5/Dest[3 0 R/Fit]>>")
    add("outline-item-is-its-own-child-and-sibling", p.build(), "an outline item whose /First, /Next, /Prev and /Last are itself")

    p = skeleton(cat_extra=b"/Outlines 6 0 R")
    p.add(6, b"<</Type/Outlines/First 7 0 R/Last 8 0 R/Count 2>>")
    p.add(7, b"<</Title(a)/Parent 6 0 R/Next 8 0 R>>").add(8, b"<</Title(b)/Parent 6 0 R/Next 7 0 R/Prev 7 0 R>>")
    add("outline-sibling-ring", p.build(), "two outline items that are each other's /Next")

    p = skeleton(cat_extra=b"/Outlines 6 0 R")
    p.add(6, b"<</Type/Outlines/First 7 0 R/Last 7 0 R/Count 1>>")
    p.add(7, b"<</Title(a)/Parent 6 0 R/First 8 0 R/Last 8 0 R/Count 1>>").add(8, b"<</Title(b)/Parent 7 0 R/First 7 0 R/Last 7 0 R/Count 1>>")
    add("outline-parent-child-ring", p.build(), "an outline item whose child's child is the item")

    p = skeleton(cat_extra=b"/Outlines 6 0 R")
    p.add(6, b"<</Type/Outlines/First 10 0 R/Last 10 0 R/Count 1>>")
    for i in range(300):
        p.add(10 + i, f"<</Title(l{i})/Parent {10 + i - 1} 0 R/First {11 + i} 0 R/Last {11 + i} 0 R/Count 1/Next {10 + i} 0 R>>")
    add("outline-300-deep-with-self-next", p.build(), "an outline 300 levels deep, every item its own /Next")

    p = skeleton(cat_extra=b"/Names<</Dests 6 0 R>>")
    p.add(6, b"<</Kids[6 0 R 7 0 R]/Limits[(a)(z)]>>").add(7, b"<</Names[(a)[3 0 R/Fit](b)7 0 R]/Limits[(a)(b)]>>")
    add("name-tree-kids-include-the-node", p.build(), "a name tree whose /Kids list the node itself, and a name whose value is its own node")

    p = skeleton(cat_extra=b"/Names<</Dests 6 0 R>>")
    p.add(6, b"<</Kids[7 0 R]>>")
    for i in range(7, 400):
        p.add(i, f"<</Kids[{i + 1} 0 R {i + 1} 0 R]>>")
    p.add(400, b"<</Names[(a)[3 0 R/Fit]]>>")
    add("name-tree-doubling-390-deep", p.build(), "each name-tree node lists the next twice, 390 levels deep")

    p = skeleton(cat_extra=b"/Dests 6 0 R")
    p.add(6, b"<</a 7 0 R/b[3 0 R/XYZ 1e308 1e308 1e308]>>").add(7, b"<</D 7 0 R>>")
    add("old-style-destination-dictionary-loop", p.build(), "a /Dests dictionary whose entry is a /D dictionary that refers to itself")

    p = skeleton(cat_extra=b"/Names<</EmbeddedFiles 6 0 R>>")
    p.add(6, b"<</Names[(a) 7 0 R]>>").add(7, b"<</Type/Filespec/F(a)/EF<</F 7 0 R>>/RF<</F 7 0 R>>>>")
    add("embedded-file-specification-refers-to-itself", p.build(), "a file specification whose embedded file is itself")

    p = skeleton(cat_extra=b"/PageLabels 6 0 R")
    p.add(6, b"<</Nums[0<</S/D>> 1 6 0 R 2 <</P(x)/St 2147483647>> 4 [6 0 R]]/Kids[6 0 R]>>")
    add("page-labels-tree-loop-and-huge-start", p.build(), "a page-label number tree with itself as kid and entry, and /St 2147483647")

    # ---- structure tree ----------------------------------------------------------------------------------------------
    p = skeleton(cat_extra=b"/MarkInfo<</Marked true>>/StructTreeRoot 6 0 R", page_extra=b"/StructParents 0")
    p.add(6, b"<</Type/StructTreeRoot/K 7 0 R/ParentTree 8 0 R/RoleMap<</A /B/B /A/C /C>>>>")
    p.add(7, b"<</Type/StructElem/S/A/P 6 0 R/K[7 0 R 7 0 R 0]/Pg 3 0 R>>")
    p.add(8, b"<</Nums[0[7 0 R]]/Kids[8 0 R]>>")
    add("structure-element-is-its-own-child", p.build(),
        "a structure element that is its own kid, a role map with loops (A to B to A, C to C) and a parent tree listing itself")

    p = skeleton(cat_extra=b"/MarkInfo<</Marked true>>/StructTreeRoot 6 0 R", page_extra=b"/StructParents 0")
    p.add(6, b"<</Type/StructTreeRoot/K 7 0 R/ParentTree 9 0 R>>")
    p.add(7, b"<</Type/StructElem/S/Div/P 6 0 R/K 8 0 R>>").add(8, b"<</Type/StructElem/S/P/P 7 0 R/K 7 0 R>>")
    p.add(9, b"<</Nums[0 7 0 R]>>")
    add("structure-elements-kid-and-parent-ring", p.build(), "a structure element whose child's kid is the element")

    p = skeleton(cat_extra=b"/MarkInfo<</Marked true>>/StructTreeRoot 6 0 R", page_extra=b"/StructParents 0")
    p.add(6, b"<</Type/StructTreeRoot/K 10 0 R>>")
    for i in range(10, 2010):
        p.add(i, f"<</Type/StructElem/S/Div/P {i - 1} 0 R/K[{i + 1} 0 R {i + 1} 0 R]>>")
    p.add(2010, b"<</Type/StructElem/S/P/K 0/Pg 3 0 R>>")
    add("structure-tree-doubling-2000-deep", p.build(), "each structure element lists the next one twice, 2000 levels deep: 2^2000 paths through 2000 objects")

    p = skeleton(cat_extra=b"/MarkInfo<</Marked true>>/StructTreeRoot 6 0 R", page_extra=b"/StructParents 0")
    p.add(6, b"<</Type/StructTreeRoot/K 7 0 R>>")
    p.add(7, b"<</Type/StructElem/S/P/Pg 3 0 R/K[<</Type/MCR/Pg 3 0 R/MCID 2147483647>> <</Type/OBJR/Obj 7 0 R>> -1 99999999999]>>")
    add("structure-mcid-out-of-range-and-objr-to-itself", p.build(),
        "marked-content references with MCID 2^31-1, -1 and 99999999999, and an object reference to the element")

    # ---- content, resources ------------------------------------------------------------------------------------------
    p = skeleton(content=b"/X0 Do", res=b"/XObject<</X0 10 0 R>>")
    for i in range(30):
        p.stream(10 + i, f"/Type/XObject/Subtype/Form/BBox[0 0 612 792]/Resources<</XObject<</X {11 + i} 0 R>>>>", b"/X Do /X Do")
    p.stream(40, b"/Type/XObject/Subtype/Form/BBox[0 0 612 792]", b"0 0 10 10 re f")
    add("forms-draw-the-next-form-twice-30-levels", p.build(),
        "30 forms, each drawing the next twice: a billion draws of one rectangle through nesting that stays under the depth bound")

    p = skeleton(content=b"/X0 Do", res=b"/XObject<</X0 10 0 R>>")
    p.stream(10, b"/Type/XObject/Subtype/Form/BBox[0 0 612 792]/Resources<</XObject<</A 11 0 R/B 10 0 R>>>>", b"/A Do /B Do /A Do")
    p.stream(11, b"/Type/XObject/Subtype/Form/BBox[0 0 612 792]/Resources<</XObject<</A 10 0 R/B 11 0 R>>>>", b"/A Do /B Do")
    add("two-forms-draw-each-other-and-themselves", p.build(), "two forms that each draw both forms")

    pat = b"/P1 cs /Pt scn 0 0 600 700 re f"
    pres = b"/ColorSpace<</P1[/Pattern]>>/Pattern<</Pt 10 0 R>>"
    p = skeleton(content=pat, res=pres)
    p.stream(10, b"/PatternType 1/PaintType 1/TilingType 1/BBox[0 0 10 10]/XStep 10/YStep 10/Resources<</Pattern<</Pt 10 0 R>>/ColorSpace<</P1[/Pattern]>>>>",
             b"/P1 cs /Pt scn 0 0 10 10 re f")
    add("tiling-pattern-paints-with-itself", p.build(), "a tiling pattern whose cell paints with the pattern")

    p = skeleton(content=pat, res=pres)
    p.stream(10, b"/PatternType 1/PaintType 1/TilingType 1/BBox[0 0 10 10]/XStep 0/YStep 0/Resources<<>>", b"0 0 5 5 re f")
    add("tiling-pattern-with-zero-step", p.build(), "XStep and YStep of 0")
    p.stream(10, b"/PatternType 1/PaintType 1/TilingType 1/BBox[0 0 10 10]/XStep 1e-9/YStep 1e-9/Resources<<>>", b"0 0 5 5 re f")
    add("tiling-pattern-with-step-1e-9", p.build(), "a page filled with a pattern whose step is a billionth of a unit: 10^23 tiles")
    p.stream(10, b"/PatternType 1/PaintType 1/TilingType 1/BBox[0 0 1e9 1e9]/XStep 1e9/YStep 1e9/Resources<<>>", b"0 0 5 5 re f")
    add("tiling-pattern-with-a-billion-unit-cell", p.build(), "a pattern cell of 10^9 by 10^9 units")

    t3 = (b"<</Type/Font/Subtype/Type3/FontBBox[0 0 1000 1000]/FontMatrix[0.001 0 0 0.001 0 0]/CharProcs<</a 11 0 R>>"
          b"/Encoding<</Type/Encoding/Differences[97/a]>>/FirstChar 97/LastChar 97/Widths[1000]/Resources<<%s>>>>")
    p = skeleton(content=b"BT /T3 12 Tf (aa) Tj ET", res=b"/Font<</T3 10 0 R>>", font=False)
    p.add(10, t3 % b"/Font<</T3 10 0 R>>")
    p.stream(11, b"", b"1000 0 d0 BT /T3 1 Tf (aa) Tj ET")
    add("type3-glyph-shows-its-own-font", p.build(), "a Type 3 glyph procedure that shows two glyphs of its own font: 2^depth glyph runs")

    p = skeleton(content=b"BT /T3 12 Tf (a) Tj ET", res=b"/Font<</T3 10 0 R>>", font=False)
    p.add(10, t3 % b"/XObject<</X 12 0 R>>/Font<</T3 10 0 R>>")
    p.stream(11, b"", b"1000 0 d0 /X Do")
    p.stream(12, b"/Type/XObject/Subtype/Form/BBox[0 0 1000 1000]/Resources<</Font<</T3 10 0 R>>>>", b"BT /T3 1 Tf (a) Tj ET")
    add("type3-glyph-draws-a-form-that-shows-the-glyph", p.build(), "a Type 3 glyph procedure that draws a form that shows the glyph")

    p = skeleton(content=b"/G gs 0 0 600 700 re f", res=b"/ExtGState<</G 10 0 R>>")
    p.add(10, b"<</Type/ExtGState/SMask<</Type/Mask/S/Luminosity/G 11 0 R/BC[0 0 0]/TR 11 0 R>>/AIS true/BM[/Multiply 10 0 R]>>")
    p.stream(11, b"/Type/XObject/Subtype/Form/BBox[0 0 612 792]/Group<</S/Transparency/CS/DeviceGray>>/Resources<</ExtGState<</G 10 0 R>>>>",
             b"/G gs 0 0 600 700 re f")
    add("soft-mask-group-paints-with-its-own-mask", p.build(), "a soft mask whose group paints under the same soft mask")

    p = skeleton(content=b"/I Do", res=b"/XObject<</I 10 0 R>>")
    p.stream(10, b"/Type/XObject/Subtype/Image/Width 4/Height 4/ColorSpace/DeviceGray/BitsPerComponent 8/SMask 10 0 R/Mask 10 0 R", b"\0" * 16)
    add("image-is-its-own-mask-and-soft-mask", p.build(), "an image whose /SMask and /Mask are itself")

    p = skeleton(content=b"BT /F0 12 Tf (abc) Tj ET", res=b"/Font<</F0 10 0 R>>", font=False)
    p.add(10, b"<</Type/Font/Subtype/Type0/BaseFont/X/Encoding/Identity-H/DescendantFonts[10 0 R]/ToUnicode 10 0 R>>")
    add("composite-font-is-its-own-descendant", p.build(), "a Type 0 font whose descendant and /ToUnicode are itself")

    cmap = (b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /X def /X usecmap "
            b"1 begincodespacerange <00><ff> endcodespacerange endcmap")
    p = skeleton(content=b"BT /F0 12 Tf (abc) Tj ET", res=b"/Font<</F0 11 0 R>>", font=False)
    p.stream(10, b"/Type/CMap/CMapName/X/UseCMap 10 0 R/WMode 1", cmap)
    p.add(11, b"<</Type/Font/Subtype/Type0/BaseFont/X/Encoding 10 0 R/DescendantFonts[12 0 R]>>")
    p.add(12, b"<</Type/Font/Subtype/CIDFontType2/BaseFont/X/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>/DW 1000>>")
    add("cmap-uses-itself", p.build(), "an embedded CMap whose /UseCMap entry and `usecmap` operator name the CMap itself")

    p = skeleton(content=b"/CS0 cs 0.5 sc 0 0 100 100 re f", res=b"/ColorSpace<</CS0 10 0 R>>")
    p.add(10, b"[/Indexed 10 0 R 255 <00>]")
    add("indexed-colour-space-with-itself-as-base", p.build(), "an Indexed space whose base is the space")
    p.add(10, b"[/ICCBased 11 0 R]").stream(11, b"/N 3/Alternate [/ICCBased 11 0 R]", b"\0" * 64)
    add("icc-profile-alternate-is-itself", p.build(), "an ICCBased space whose /Alternate is the same profile")
    p.add(10, b"[/Separation/Spot 10 0 R 11 0 R]").add(11, b"<</FunctionType 3/Domain[0 1]/Functions[11 0 R 11 0 R]/Bounds[0.5]/Encode[0 1 0 1]>>")
    add("separation-alternate-and-tint-transform-loop", p.build(),
        "a Separation space with itself as the alternate and a stitching function that has itself as sub-functions")
    p.add(10, b"[/DeviceN[/A/B] /DeviceRGB 11 0 R]").add(11, b"<</FunctionType 3/Domain[0 1 0 1]/Functions[11 0 R]/Bounds[]/Encode[0 1]>>")
    add("devicen-with-a-self-stitching-tint-transform", p.build(), "a DeviceN tint transform that is a stitching function over itself")

    p = skeleton(content=b"/S0 sh", res=b"/Shading<</S0 10 0 R>>")
    p.add(10, b"<</ShadingType 2/ColorSpace/DeviceRGB/Coords[0 0 100 0]/Function 11 0 R/Extend[true true]>>")
    p.add(11, b"<</FunctionType 3/Domain[0 1]/Functions[11 0 R 12 0 R]/Bounds[0.5]/Encode[0 1 0 1]>>")
    p.add(12, b"<</FunctionType 2/Domain[0 1]/N 1>>")
    add("stitching-function-contains-itself", p.build(), "a shading whose stitching function lists itself as a sub-function")

    p = skeleton(content=b"/OC /MC0 BDC 0 0 100 100 re f EMC", res=b"/Properties<</MC0 10 0 R>>",
                 cat_extra=b"/OCProperties<</OCGs[10 0 R 11 0 R]/D<</Order[10 0 R[11 0 R 10 0 R] 12 0 R]"
                           b"/AS[<</Event/View/OCGs[10 0 R]/Category[/View]>>]/ON[10 0 R]/OFF[11 0 R]/RBGroups[[10 0 R 11 0 R]]>>>>")
    p.add(10, b"<</Type/OCMD/OCGs[10 0 R 11 0 R]/P/AllOn/VE[/And 10 0 R[/Not 10 0 R]]>>")
    p.add(11, b"<</Type/OCG/Name(a)>>").add(12, b"<</Type/OCMD/OCGs 12 0 R/VE 12 0 R>>")
    add("optional-content-membership-and-visibility-expression-loops", p.build(),
        "membership dictionaries listing themselves, a visibility expression that contains its own object, and an /Order that includes the membership")

    p = skeleton(content=b"/X0 Do", res=b"/XObject<</X0 10 0 R>>")
    p.stream(10, b"/Type/XObject/Subtype/Form/BBox[0 0 612 792]/Resources 10 0 R/Group 10 0 R/OC 10 0 R/Matrix 10 0 R", b"/X0 Do 0 0 5 5 re f")
    add("form-resources-group-and-matrix-are-the-form", p.build(), "a form whose /Resources, /Group, /OC and /Matrix entries are the form stream itself")

    p = skeleton(content=b"0 0 5 5 re f")
    p.add(3, b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents [4 0 R " + b" ".join([b"4 0 R"] * 50000) + b"]>>")
    add("contents-array-lists-one-stream-50000-times", p.build(), "a /Contents array that lists the same stream 50,000 times")
    p.add(6, b"[6 0 R]").add(3, b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 6 0 R/Resources 6 0 R/Annots 6 0 R>>")
    add("contents-resources-and-annots-are-an-array-containing-itself", p.build(), "an array that contains itself used as /Contents, /Resources and /Annots")

    # ---- revisions and object streams --------------------------------------------------------------------------------
    base = skeleton().build()
    s0 = int(base[base.rfind(b"startxref") + 10:].split()[0])
    a = base + b"xref\n0 1\n0000000000 65535 f \ntrailer\n<</Size 6/Root 1 0 R/Prev " + b(len(base)) + b">>\nstartxref\n" + b(len(base)) + b"\n%%EOF\n"
    add("prev-points-at-its-own-section", a, "an update's /Prev is the offset of its own cross-reference section")

    tail = bytearray(base)
    prev = s0
    for _ in range(3000):
        off = len(tail)
        tail += b"xref\n0 1\n0000000000 65535 f \ntrailer\n<</Size 6/Root 1 0 R/Prev " + b(prev) + b">>\nstartxref\n" + b(off) + b"\n%%EOF\n"
        prev = off
    add("prev-chain-3000-updates-long", bytes(tail), "3000 incremental updates, each pointing at the one before")

    ring = bytearray(base)
    s1 = len(ring)
    s2 = s1 + len(b"xref\n0 1\n0000000000 65535 f \ntrailer\n<</Size 6/Root 1 0 R/Prev 00000000>>\nstartxref\n" + b(s1) + b"\n%%EOF\n")
    ring += b"xref\n0 1\n0000000000 65535 f \ntrailer\n<</Size 6/Root 1 0 R/Prev " + f"{s2:08d}".encode() + b">>\nstartxref\n" + b(s1) + b"\n%%EOF\n"
    ring += b"xref\n0 1\n0000000000 65535 f \ntrailer\n<</Size 6/Root 1 0 R/Prev " + b(s1) + b">>\nstartxref\n" + b(s2) + b"\n%%EOF\n"
    add("prev-chain-ring-of-two", bytes(ring), "two update sections whose /Prev entries point at each other")

    cat = (1, b"<</Type/Catalog/Pages 2 0 R>>")
    pages = (2, b"<</Type/Pages/Kids[3 0 R]/Count 1>>")
    page = (3, b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 100 100]>>")
    # the catalog lives in object stream 7, and the cross-reference stream says object 7 lives in object stream 7
    f = xs_file({7: objstm(7, [cat, pages, page])}, {1: (2, 7, 0), 2: (2, 7, 1), 3: (2, 7, 2), 7: (2, 7, 0)})
    add("object-stream-lives-inside-itself", f, "the cross-reference stream puts object stream 7 inside object stream 7")
    f = xs_file({7: objstm(7, [cat, pages]), 8: objstm(8, [page])},
                {1: (2, 7, 0), 2: (2, 7, 1), 3: (2, 8, 0), 7: (2, 8, 0), 8: (2, 7, 0)})
    add("object-streams-live-inside-each-other", f, "object stream 7 lives in object stream 8 and 8 in 7")
    f = xs_file({7: objstm(7, [cat, pages, page], extends=8), 8: objstm(8, [(9, b"null")], extends=7)}, {1: (2, 7, 0), 2: (2, 7, 1), 3: (2, 7, 2)})
    add("object-stream-extends-chain-is-a-ring", f, "object stream 7 extends 8 and 8 extends 7")
    f = xs_file({7: objstm(7, [cat, pages, page, (7, b"<<>>"), (1, b"null")])}, {1: (2, 7, 0), 2: (2, 7, 1), 3: (2, 7, 2)})
    add("object-stream-lists-its-own-number-and-the-catalog-twice", f, "an object stream that holds an object with its own number and a second copy of the catalog")
    f = xs_file({7: objstm(7, [(1, b"<</Type/Catalog/Pages 2 0 R>>"), (2, b"<</Type/Pages/Kids[2 0 R 1 0 R]/Count 1>>")])}, {1: (2, 7, 0), 2: (2, 7, 1)})
    add("page-tree-in-an-object-stream-lists-itself", f, "a page tree held in an object stream that lists itself and the catalog as kids")
    f = xs_file({7: objstm(7, [cat, pages, page], n_override=2000000000)}, {1: (2, 7, 0), 2: (2, 7, 1), 3: (2, 7, 2)})
    add("object-stream-declares-two-billion-members", f, "/N 2000000000 on an object stream of three objects")
    f = xs_file({7: objstm(7, [cat, pages, page])}, {1: (2, 7, 0), 2: (2, 7, 5), 3: (2, 7, 4294967295 % 65536)})
    add("cross-reference-stream-indexes-past-the-object-stream", f, "type-2 entries whose index is beyond the members of the object stream")
    return out
