"""Interpretation cases, fourth part: the display list as an object, limits, the base device, output rounding and the
remaining image and font cases."""

from __future__ import annotations

import struct

from gen.casegen import Spec

S32 = "ISO 32000-2"


def outlines_expect(text: str, code_names: dict | None = None, check_gid: bool = True) -> list:
    """The outline of every glyph the recorded text shows, from the glyph table the fonts were made from."""
    import re
    from gen.interpret_font_data import GLYPHS, ORDER
    out = []
    for line in text.split("\n"):
        if not line.strip().startswith("text "):
            continue
        for g in re.findall(r"(\d+)@[-\d.]+,[-\d.]+,[-\d.]+((?::[gu][0-9a-f]+)*)", line):
            code = int(g[0])
            gm = re.search(r":g(\d+)", g[1])
            name = ORDER[int(gm.group(1))] if gm and int(gm.group(1)) < len(ORDER) else (code_names or {}).get(code, ".notdef")
            pts = GLYPHS[name][1]
            e = {"code": code, "contours": [[[x / 1000.0, y / 1000.0] for x, y in pts]] if pts else []}
            if name == ".notdef":
                e["contours"] = None      # whether a missing glyph draws the font's .notdef is not judged
            if gm and check_gid:
                e["gid"] = int(gm.group(1))
            out.append(e)
    return out


def build(m) -> None:
    Pdf, add, S = m.Pdf, m.add, m.S
    body = ("1 0 0 rg 0 0 1 RG 4 w 10 10 60 60 re B 10 80 m 70 80 l 40 130 l b* 0.5 g 160 10 30 30 re f 3 w [4 2] 0 d 100 150 m 190 190 l S\n"
            "q 2 0 0 2 0 0 cm 0 1 0 rg 60 20 20 20 re f Q 0 0 1 rg 10 150 m 20 190 60 190 70 150 c f\n")
    S("displaylist/items", "interpret.displaylist.record", ["docs/display-list-format.md: the recording device keeps every call with a device-space bounding box per item"],
      body, args={"items": True}, expect_extra={"items": {}})
    S("displaylist/replay-all", "interpret.displaylist.replay", ["a replay into another recording device reproduces the list"],
      body, args={"replay": {}}, expect_extra={"replay": {}})
    far = ("0 0 1 rg 10 10 20 20 re f 1 0 0 rg 150 150 20 20 re f 0 g 5 w 160 20 m 190 40 l S 0.5 g 12 12 10 10 re f\n")
    S("displaylist/replay-clip", "interpret.displaylist.replay", ["Replay(device, clipRect) culls items whose bounds miss the rectangle"],
      far, args={"replay": {"clip": [0, 140, 60, 200]}, "items": True}, expect_extra={"replay": {"clip": [0, 140, 60, 200]}, "items": {}})
    S("device/base", "interpret.device.base", ["a device overriding only FillPath and ShowGlyphRun sees fill, fill-and-stroke (as a fill and a stroke) and text runs"],
      body + "BT /F1 12 Tf 10 100 Td (ab) Tj (c) Tj ET\n", "/Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Courier >> >>",
      args={"base_device": True}, mask=["glyph_ids"], expect_extra={"base_device": {"fills": 5, "text_runs": 2}})
    # rounding and printing of numbers
    S("displaylist/number-format", "interpret.displaylist.text", ["docs/display-list-format.md, Numbers: four decimals, ties to even, no exponent, no negative zero, huge"],
      "0.03125 0.09375 m 0.15625 1.03125 l 1.5625 -0.00001 l 123456.78905 0.5 l 100000000000000 5 l -100000000000000 7 l S\n"
      "0.00012 0.00018 0.99996 0.99994 re f\n1.00005 g 5 w 0.5 0.25 m 3.0 4.00 l S\n"
      "0.33333333 0 0 0.66666667 0.12345 0.98765 cm 10 10 m 20 20 l S\n")
    # bounds
    ops = [{"op": "union", "a": [0, 0, 10, 10], "b": [5, 5, 20, 30]}, {"op": "union", "a": [0, 0, 10, 10], "b": [-5, 2, 3, 4]}, {"op": "intersects", "a": [0, 0, 10, 10], "b": [5, 5, 20, 20]},
           {"op": "intersects", "a": [0, 0, 10, 10], "b": [11, 0, 20, 5]}, {"op": "intersects", "a": [0, 0, 10, 10], "b": [2, 2, 3, 3]}, {"op": "inflate", "a": [0, 0, 10, 10], "amount": 2},
           {"op": "inflate", "a": [-1.5, 2, 3, 4], "amount": 0.25}, {"op": "finite", "a": [0, 0, 10, 10]}, {"op": "finite", "a": [0, 0, "inf", 1]},
           {"op": "finite", "a": [0, "nan", 1, 1]}, {"op": "size", "a": [1, 2, 4, 8]}]
    pdf = Pdf("0 g 0 0 1 1 re f\n")
    data = pdf.finish()
    m.SPECS.append(Spec(id="own:interpret/geometry/bounds-arithmetic", suite="interpret", refs=["rectangle arithmetic: union, intersection test, inflate, finiteness and size"],
                        expect={"status": "ok"}, args={"bounds_ops": ops}, op="interpret", files={"input.pdf": data},
                        tags=["feature:interpret.geometry.bounds"], requires=["interpret"],
                        provenance={"generator": "tools/gen/interpret_cases4.py", "recorder": "the arithmetic is computed by the judge from the definitions in the case"}))
    # options: GlyphOutlines
    pdf = Pdf()
    a = pdf.stream("", "600 0 0 0 500 700 d1 0 0 500 700 re f")
    f1 = pdf.add(f"<< /Type /Font /Subtype /Type3 /FontBBox [0 0 800 800] /FontMatrix [0.001 0 0 0.001 0 0] /CharProcs << /sq {a} 0 R >> /Encoding << /Type /Encoding /Differences [65 /sq] >> /FirstChar 65 /LastChar 65 /Widths [600] /Resources << >> >>")
    pdf.content = b"BT /F1 20 Tf 10 100 Td (AA) Tj /F2 12 Tf 0 -20 Td (txt) Tj ET\n"
    pdf.resources = f"/Font << /F1 {f1} 0 R /F2 << /Type /Font /Subtype /Type1 /BaseFont /Courier >> >>"
    add("option/glyph-outlines-off", "interpret.option.outlines", ["GlyphOutlines=false: Type 3 glyph procedures are not run; the text records are unchanged"], pdf,
        args={"options": {"glyph_outlines": False}}, mask=["glyph_ids"])
    add("option/glyph-outlines-on", "interpret.option.outlines", ["GlyphOutlines=true (the default): Type 3 glyph procedures run"], pdf, args={"options": {"glyph_outlines": True}}, mask=["glyph_ids"])
    # limits: a form that draws itself, and a chain deeper than the recursion limit
    pdf = Pdf()
    n = pdf.reserve()
    pdf.stream(f"Type /XObject /Subtype /Form /BBox [0 0 100 100] /Resources << /XObject << /Me {n} 0 R >> >>", "0 g 0 0 10 10 re f q 0.5 0 0 0.5 10 10 cm /Me Do Q", number=n)
    pdf.content = f"/Me Do\n".encode()
    pdf.resources = f"/XObject << /Me {n} 0 R >>"
    add("limits/form-cycle", "interpret.limits", [f"{S32} 8.10.2: a form must not invoke itself; the interpreter stops the cycle"], pdf)
    pdf = Pdf()
    depth = 40
    nums = [pdf.reserve() for _ in range(depth)]
    for i, n in enumerate(nums):
        inner = f"/XObject << /N {nums[i + 1]} 0 R >>" if i + 1 < depth else ""
        pdf.stream(f"Type /XObject /Subtype /Form /BBox [-1000 -1000 1000 1000] /Resources << {inner} >>",
                   f"{i % 2} g {i} 0 3 3 re f " + ("/N Do" if i + 1 < depth else ""), number=n)
    pdf.content = b"/N Do\n"
    pdf.resources = f"/XObject << /N {nums[0]} 0 R >>"
    add("limits/form-depth", "interpret.limits", ["PdfLimits.MaxRecursionDepth (32): nested forms beyond the limit are skipped"], pdf)
    pdf = Pdf("1 0 0 rg " + "0 0 1 1 re f " * 2000 + "BT BT ET ET Q Q Q ) ] >> 5 5 re f junk /X /Y Do 1 2 3 4 5 6 7 8 9 re 0 0 m\n")
    add("limits/bad-operators", "interpret.limits", [f"{S32} 7.8.2: unknown or malformed operators are skipped; an unbalanced Q is ignored"], pdf)
    # simple CFF font: the bare CFF table in a Type1C font program
    pdf = Pdf()
    otf = (m_fonts() / "kit-cff.otf").read_bytes()
    nt = struct.unpack(">H", otf[4:6])[0]
    cff = b""
    for i in range(nt):
        tag, _, off, ln = struct.unpack(">4sIII", otf[12 + 16 * i:28 + 16 * i])
        if tag == b"CFF ":
            cff = otf[off:off + ln]
    ff = pdf.stream("Subtype /Type1C", cff)
    fd = pdf.add(f"<< /Type /FontDescriptor /FontName /KitSansCFF /Flags 32 /FontBBox [0 0 800 800] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 /FontFile3 {ff} 0 R >>")
    f1 = pdf.add(f"<< /Type /Font /Subtype /Type1 /BaseFont /KitSansCFF /FirstChar 32 /LastChar 67 /Widths [300 {' '.join(['0'] * 32)} 600 700 800] /FontDescriptor {fd} 0 R /Encoding << /Type /Encoding /Differences [65 /A /B /C] >> >>")
    pdf.content = b"BT /F1 20 Tf 10 150 Td (ABC A) Tj ET\n"
    pdf.resources = f"/Font << /F1 {f1} 0 R >>"
    add("font/cff-simple", "interpret.font.cff", ["Adobe Technical Note 5176 (CFF), ISO 32000-2 9.6.2 (Type1C programs in simple fonts)"], pdf, mask=["glyph_ids"],
        outlines={"code_names": {65: "A", 66: "B", 67: "C", 32: "space"}, "check_gid": False})
    # mesh tessellation caps: a lattice of 1025 x 1025 vertices (2 * 1024 * 1024 triangles) is cut at 2^20 triangles
    pdf = Pdf()
    vpr = 1025
    row = b"".join(struct.pack(">HH", (x * 64) % 65536, 0) + b"\x80\x80\x80" for x in range(vpr))
    big = pdf.stream(f"ShadingType 5 /ColorSpace /DeviceRGB /Decode [0 100 0 100 0 1 0 1 0 1] /BitsPerCoordinate 16 /BitsPerComponent 8 /VerticesPerRow {vpr}", row * vpr, flate=True)
    pdf.content = b"/S sh\n"
    pdf.resources = f"/Shading << /S {big} 0 R >>"
    add("shading/mesh-cap", "interpret.shading.mesh", ["docs: meshes are cut at 2^20 triangles with a diagnostic; the record says `truncated`; how many vertices stay is not judged"], pdf, mask=["mesh_hash", "mesh_cap"])
    # SMaskInData
    pdf = Pdf()
    j1 = pdf.stream("Type /XObject /Subtype /Image /Width 2 /Height 1 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /JPXDecode /SMaskInData 1", b"jpx")
    j0 = pdf.stream("Type /XObject /Subtype /Image /Width 2 /Height 1 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /JPXDecode", b"jpx")
    pdf.content = ("q 40 0 0 30 10 10 cm /A Do Q q 40 0 0 30 60 10 cm /B Do Q\n").encode()
    pdf.resources = f"/XObject << /A {j1} 0 R /B {j0} 0 R >>"
    add("image/smask-in-data", "interpret.image.smaskindata", [f"{S32} 8.9.5.1: SMaskInData 1 uses the alpha channel the JPEG 2000 codestream carries"], pdf,
        args={"decoders": [{"filter": "JPXDecode", "width": 2, "height": 1, "components": 3, "has_alpha": True, "samples": "ff000080 00ff00ff"}]},
        requires=["interpret:decoders"], isolate=True)


def m_fonts():
    from pathlib import Path
    return Path(__file__).resolve().parents[2] / "suites" / "interpret" / "fonts"
