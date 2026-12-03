"""Cases of the `interpret` suite: content streams we write, interpreted into the display-list text format.

Every case is a small PDF whose content stream is written here; the expected display list is recorded from the operator
semantics of ISO 32000-2 by tools/record/record_interpret.py (the recorder), which this module calls when it writes a case.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "record"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.dont_write_bytecode = True
import record_interpret_core as recorder  # noqa: E402
from gen.casegen import Spec  # noqa: E402
from gen.interpret_pdf import Pdf  # noqa: E402

SPECS: list[Spec] = []
SPEC32 = "ISO 32000-2"


def tags(*rows):
    return [f"feature:{r}" for r in rows]


def add(cid: str, rows, refs, pdf: Pdf, args: dict | None = None, mask=None, warnings=None, isolate=False,
        requires=None, extra_files=None, expect_extra=None, outlines=None):
    """One case: `cid` is `path/under/interpret/own`, `rows` the feature rows it judges."""
    data = pdf.finish()
    a = dict(args or {})
    if outlines is not None:
        a["outlines"] = True
    runaway = bool(expect_extra and expect_extra.get("invariants_only"))      # nothing to record: the output of a runaway recursion is not specified
    text = "" if runaway else recorder.record(data, a)
    expect = {"status": "ok"} if runaway else {"status": "ok", "file": "expected.txt"}
    if mask:
        expect["mask"] = mask
    if warnings:
        expect["warnings"] = warnings
    if outlines is not None:
        from gen import interpret_cases4
        expect["outlines"] = interpret_cases4.outlines_expect(text, **outlines)
    if expect_extra:
        expect.update(expect_extra)
    files = {"input.pdf": data} if runaway else {"input.pdf": data, "expected.txt": text.encode("utf-8")}
    files.update(extra_files or {})
    SPECS.append(Spec(
        id=f"own:interpret/{cid}", suite="interpret", refs=list(refs), expect=expect, args=a, op="interpret",
        files=files, tags=tags(*([rows] if isinstance(rows, str) else rows)), requires=["interpret"] + list(requires or []),
        provenance={"generator": "tools/gen/interpret_cases.py (every byte of the PDF is written by the case)",
                    "recorder": "tools/record/record_interpret.py (the operator semantics of the clauses in refs; no library output is used)"},
        isolate=isolate))


def S(cid, rows, refs, content, res="", args=None, **kw):
    """A case with a content stream and page resources."""
    pdf = Pdf(content, res, **{k: kw.pop(k) for k in ("media", "page_extra", "catalog_extra") if k in kw})
    add(cid, rows, refs, pdf, args, **kw)


# ---------------------------------------------------------------- paths, state, clipping


def paths():
    S("path/fill-rules", "interpret.path.fill", [f"{SPEC32} 8.5.3.3.2, 8.5.3.3.3 (fill rules)"],
      "0 0 1 rg 10 10 m 90 10 l 90 90 l 10 90 l h 30 30 m 70 30 l 70 70 l 30 70 l h f\n"
      "1 0 0 rg 110 10 m 190 10 l 190 90 l 110 90 l h 130 30 m 170 30 l 170 70 l 130 70 l h f*\n"
      "0 1 0 rg 10 110 40 40 re F\n")
    S("path/construction", "interpret.path.construction", [f"{SPEC32} 8.5.2 (path construction operators)"],
      "10 10 m 50 10 l 50 50 l h f\n"
      "60 10 m 80 30 100 30 120 10 c S\n"
      "10 70 m 40 90 60 90 v S\n"
      "10 100 m 20 120 60 120 y S\n"
      "130.123456 20.987654 30.5 40.25 re S\n"
      "0.00004 0.00005 m 0.1 0 l S\n"
      "-5 -5 m 1000000 3 l S\n"
      "100 100 m 150 100 l 150 150 l s\n"
      "20 150 m 40 150 l 40 170 l 20 170 l n\n")
    S("path/stroke-widths", "interpret.path.stroke", [f"{SPEC32} 8.4.3 (line width, cap, join, miter limit, dash)"],
      "0 w 10 10 m 90 10 l S\n5 w 0 J 10 30 m 90 30 l S\n5 w 1 J 10 50 m 90 50 l S\n5 w 2 J 10 70 m 90 70 l S\n"
      "8 w 0 j 110 10 m 140 40 l 170 10 l S\n8 w 1 j 110 60 m 140 90 l 170 60 l S\n8 w 2 j 110 110 m 140 140 l 170 110 l S\n"
      "3 w 0 j 2 M 10 120 m 40 150 l 70 120 l S\n")
    S("path/dash", "interpret.path.stroke", [f"{SPEC32} 8.4.3.6 (line dash pattern)"],
      "2 w [3] 0 d 10 10 m 190 10 l S\n[4 2] 1 d 10 30 m 190 30 l S\n[5 3 1] 2.5 d 10 50 m 190 50 l S\n[] 0 d 10 70 m 190 70 l S\n"
      "[0 4] 0 d 1 J 10 90 m 190 90 l S\n")
    S("path/fillstroke", "interpret.path.fillstroke", [f"{SPEC32} 8.5.3.1 (B, B*, b, b*), 11.7.4.4"],
      "1 0 0 rg 0 0 1 RG 4 w 10 10 60 60 re B\n10 80 m 70 80 l 40 130 l h B*\n"
      "0 1 0 rg 90 10 m 150 10 l 120 60 l b\n90 80 m 150 80 l 120 130 l b*\n"
      "0.5 g 160 10 30 30 re f 160 10 30 30 re S\n")
    S("state/matrix", "interpret.state.matrix", [f"{SPEC32} 8.3.3 (common transformations), 8.4.2 (cm, q, Q)"],
      "1 0 0 rg 10 10 20 20 re f\nq 2 0 0 2 50 50 cm 0 0 10 10 re f q 0.5 0 0 0.5 20 0 cm 0 0 10 10 re f Q 0 0 5 5 re f Q\n"
      "q 0.866025 0.5 -0.5 0.866025 100 20 cm 0 0 40 20 re f Q\nq 1 0.5 0 1 0 100 cm 0 0 30 30 re f Q\n"
      "q -1 0 0 1 190 150 cm 0 0 20 20 re f Q\n0 0 1 rg 150 10 10 10 re f Q Q\n150 30 10 10 re f\n")
    S("state/line", "interpret.state.line", [f"{SPEC32} 8.4.3 (line width, J, j, M, d, i)"],
      "7 w 1 J 2 j 3.5 M [6 2] 3 d 4.5 i 10 10 m 100 10 l 100 60 l S\nq 1 w 0 J 0 j 10 M [] 0 d 0 i 10 80 m 100 80 l S Q\n"
      "10 100 m 100 100 l S\n")
    S("state/extgstate", "interpret.state.extgstate", [f"{SPEC32} 8.4.5 (graphics state parameter dictionaries), Table 57"],
      "/G1 gs 1 0 0 rg 0 0 1 RG 10 10 80 80 re B\n/G2 gs 100 10 80 80 re B\n/G3 gs 10 100 80 80 re f\n/G4 gs 100 100 80 80 re f\n"
      "/G5 gs 5 5 20 20 re f",
      "/ExtGState << /G1 << /LW 6 /LC 1 /LJ 2 /ML 4 /D [[5 2] 1] /RI /Saturation /CA 0.5 /ca 0.25 /AIS true /BM /Multiply >> "
      "/G2 << /OP true /OPM 1 /BM [/Foo /Screen] /TK false >> /G3 << /op true /OP false /BM /Compatible >> "
      "/G4 << /Font [5 0 R 12] /SMask /None /CA 1 /ca 1 /AIS false /TK true /OP false /op false /OPM 0 /BM /Normal >> /G5 << /LW 0 /D [[] 0] >> >>")
    S("clip/nested", "interpret.clip", [f"{SPEC32} 8.5.4 (clipping path operators), 8.4.2 (q and Q restore the clip)"],
      "q 10 10 100 100 re W n 1 0 0 rg 0 0 200 200 re f q 60 60 100 100 re W* n 0 1 0 rg 0 0 200 200 re f Q 0 0 1 rg 0 0 30 30 re f Q\n"
      "q 10 120 m 100 120 l 55 190 l h W f 0 0 0 rg 0 0 200 200 re f Q\n"
      "q 120 10 m 190 10 l 190 80 l 120 80 l h 140 30 m 170 30 l 170 60 l 140 60 l h W* S 1 g 0 0 200 200 re f Q\n"
      "q 150 120 40 40 re W n 100 140 m 140 140 l 120 180 l W* n 0.5 g 0 0 200 200 re f\n", )


# ---------------------------------------------------------------- colour


def func_obj(pdf: Pdf, kind: int):
    if kind == 2:
        return "<< /FunctionType 2 /Domain [0 1] /C0 [0.9 0.1 0] /C1 [0.1 0.7 0.3] /N 1.5 >>"
    if kind == 3:
        a = "<< /FunctionType 2 /Domain [0 1] /C0 [1 0 0] /C1 [0 1 0] /N 1 >>"
        b = "<< /FunctionType 2 /Domain [0 1] /C0 [0 1 0] /C1 [0 0 1] /N 2 >>"
        return f"<< /FunctionType 3 /Domain [0 1] /Functions [{a} {b}] /Bounds [0.4] /Encode [0 1 1 0] >>"
    if kind == 0:
        samples = bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 0])
        n = pdf.stream("FunctionType 0 /Domain [0 1] /Range [0 1 0 1 0 1] /Size [4] /BitsPerSample 8", samples)
        return f"{n} 0 R"
    if kind == 4:
        n = pdf.stream("FunctionType 4 /Domain [0 1] /Range [0 1 0 1 0 1]",
                       "{ dup 0.5 gt { 1 exch sub 2 mul dup 0.25 mul exch } { 2 mul dup 3 index mul 0.5 } ifelse 3 1 roll exch pop 1.0 exch pop 0.5 exch }")
        return f"{n} 0 R"


def colours():
    S("color/device", "interpret.color.device", [f"{SPEC32} 8.6.4 (device colour spaces), 8.6.8 (g, rg, k, G, RG, K)"],
      "0.25 g 0 0 20 20 re f 0.1 0.2 0.3 rg 30 0 20 20 re f 0.1 0.2 0.3 0.4 k 60 0 20 20 re f\n"
      "0.75 G 4 w 90 0 20 20 re S 0 0.5 1 RG 120 0 20 20 re S 1 0 0.5 0.25 K 150 0 20 20 re S\n"
      "/DeviceGray cs 0.3 sc 0 30 20 20 re f /DeviceRGB cs 1 0 0 sc 30 30 20 20 re f /DeviceCMYK cs 0 0 0 1 sc 60 30 20 20 re f\n"
      "/DeviceGray CS 0.6 SC 90 30 20 20 re S /DeviceRGB CS 0 1 0 SC 120 30 20 20 re S /DeviceCMYK CS 1 1 0 0 SC 150 30 20 20 re S\n"
      "/DeviceRGB cs 0 20 20 20 re f /DeviceCMYK cs 0 20 20 20 re f /DeviceGray cs 0 20 20 20 re f\n"
      "1.5 g 0 60 10 10 re f -0.5 0 2 rg 20 60 10 10 re f\n")
    S("color/cal", "interpret.color.cal", [f"{SPEC32} 8.6.5.2 (CalGray), 8.6.5.3 (CalRGB)"],
      "/CG cs 0.4 sc 0 0 20 20 re f /CG2 cs 0.9 scn 30 0 20 20 re f\n/CR cs 0.1 0.5 0.9 sc 60 0 20 20 re f /CR2 cs 1 0.2 0 sc 90 0 20 20 re f\n"
      "/CR CS 0.3 0.3 0.6 SC 5 w 120 0 20 20 re S\n/CR cs 0 20 20 20 re f\n",
      "/ColorSpace << /CG [/CalGray << /WhitePoint [0.9505 1 1.089] /Gamma 2.2 >>] /CG2 [/CalGray << /WhitePoint [0.9505 1 1.089] >>] "
      "/CR [/CalRGB << /WhitePoint [0.9505 1 1.089] /Gamma [2.2 2.2 2.2] /Matrix [0.4124 0.2126 0.0193 0.3576 0.7152 0.1192 0.1805 0.0722 0.9505] /BlackPoint [0 0 0] >>] "
      "/CR2 [/CalRGB << /WhitePoint [0.9505 1 1.089] >>] >>")
    S("color/lab", "interpret.color.lab", [f"{SPEC32} 8.6.5.4 (Lab colour spaces)"],
      "/L1 cs 50 20 -30 sc 0 0 20 20 re f 100 -100 100 sc 30 0 20 20 re f 150 -150 150 sc 60 0 20 20 re f -10 0 0 sc 90 0 20 20 re f\n"
      "/L2 cs 70 100 -100 sc 0 30 20 20 re f 30 -100 100 sc 30 30 20 20 re f 40 10 10 sc 60 30 20 20 re f\n/L2 cs 0 60 20 20 re f\n"
      "/L1 CS 30 -20 20 SC 3 w 90 30 20 20 re S\n",
      "/ColorSpace << /L1 [/Lab << /WhitePoint [0.9642 1 0.8249] /Range [-128 127 -128 127] >>] /L2 [/Lab << /WhitePoint [0.9642 1 0.8249] /Range [-60 60 -80 80] >>] >>")
    # ICC: a minimal valid matrix/TRC profile (ICC.1:2010 7, 9) built here for 3 components, plus gray and CMYK headers
    def profile(space: bytes, n: int) -> bytes:
        tags_ = [(b"desc", b"desc" + b"\0" * 4 + struct.pack(">I", 5) + b"kit\0\0" + b"\0" * 20), (b"cprt", b"text\0\0\0\0CC0\0")]
        body = b""
        table = b""
        off = 128 + 4 + 12 * len(tags_)
        for sig, data in tags_:
            data = data + b"\0" * (-len(data) % 4)
            table += sig + struct.pack(">II", off + len(body), len(data))
            body += data
        size = off + len(body)
        hdr = struct.pack(">I4sI4s4s4s", size, b"none", 0x02100000, b"scnr", space, b"XYZ ") + b"\0" * 12 + b"acsp" + b"\0" * 28
        hdr += struct.pack(">iii", 63190, 65536, 54061) + b"\0" * 48
        hdr = hdr[:128]
        return hdr + struct.pack(">I", len(tags_)) + table + body
    pdf = Pdf("/I3 cs 0.2 0.4 0.6 sc 0 0 20 20 re f 1.5 -1 0.5 sc 30 0 20 20 re f\n/I1 cs 0.7 sc 60 0 20 20 re f /I4 cs 0.1 0.2 0.3 0.4 sc 90 0 20 20 re f\n"
              "/I3 CS 0.9 0.8 0.7 SC 4 w 120 0 20 20 re S /Bad cs 0.5 0.5 0.5 sc 0 30 20 20 re f /Bad4 cs 0.5 0.5 sc 30 30 20 20 re f\n"
              "/I3 cs 0 60 20 20 re f /Rg cs 0.1 0.9 0.5 sc 30 60 20 20 re f\n")
    p3 = pdf.stream("N 3 /Alternate /DeviceRGB", profile(b"RGB ", 3))
    p1 = pdf.stream("N 1", profile(b"GRAY", 1))
    p4 = pdf.stream("N 4 /Alternate /DeviceCMYK", profile(b"CMYK", 4))
    bad = pdf.stream("N 3 /Alternate /DeviceRGB", b"not a profile")
    bad4 = pdf.stream("N 4", profile(b"RGB ", 3))
    rg = pdf.stream("N 3 /Range [0 0.5 0 1 0 1]", profile(b"RGB ", 3))
    pdf.resources = (f"/ColorSpace << /I3 [/ICCBased {p3} 0 R] /I1 [/ICCBased {p1} 0 R] /I4 [/ICCBased {p4} 0 R] "
                     f"/Bad [/ICCBased {bad} 0 R] /Bad4 [/ICCBased {bad4} 0 R] /Rg [/ICCBased {rg} 0 R] >>")
    add("color/icc", "interpret.color.icc", [f"{SPEC32} 8.6.5.5 (ICCBased colour spaces)", "ICC.1:2010 7.2 (profile header)"], pdf)
    pdf = Pdf("/CS1 cs 0 sc 0 0 20 20 re f 1 sc 30 0 20 20 re f 2.4 sc 60 0 20 20 re f 3 sc 90 0 20 20 re f 9 sc 120 0 20 20 re f\n"
              "/CS1 CS 2 SC 4 w 150 0 20 20 re S /CS2 cs 0 sc 0 30 20 20 re f 1 sc 30 30 20 20 re f /CS2 cs 60 30 20 20 re f\n"
              "/CS3 cs 0 sc 90 30 20 20 re f 1 sc 120 30 20 20 re f\n/CS1 cs 0 60 20 20 re f\n")
    t = pdf.stream("", bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 0, 10, 20, 30, 40]))
    pdf.resources = (f"/ColorSpace << /CS1 [/Indexed /DeviceRGB 3 <ff0000 00ff00 0000ff ffff00>] /CS2 [/Indexed /DeviceCMYK 1 {t} 0 R] "
                     "/CS3 [/Indexed [/Lab << /WhitePoint [0.9642 1 0.8249] /Range [-100 100 -100 100] >>] 1 <ff8000 0080ff>] >>")
    add("color/indexed", "interpret.color.indexed", [f"{SPEC32} 8.6.6.3 (Indexed colour spaces)"], pdf)
    S("color/resolve", "interpret.color.resolve", [f"{SPEC32} 8.6.3 (colour space families, resources), 8.6.6.1"],
      "/CS0 cs 0.5 sc 0 0 20 20 re f /Named cs 0.2 0.4 0.6 sc 30 0 20 20 re f /Dev cs 1 0 1 sc 90 0 20 20 re f\n"
      "1 0 0 rg 120 0 20 20 re f\n",
      "/ColorSpace << /CS0 /DeviceGray /Named [/DeviceRGB] /Dev /DeviceRGB >>")


def separation():
    for kind, label in ((2, "exponential"), (3, "stitching"), (0, "sampled"), (4, "calculator")):
        pdf = Pdf()
        fo = func_obj(pdf, kind)
        tint = "<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [0 1 1 0] /N 1 >>"
        if kind == 0:
            samples = bytes([0, 0, 0, 0, 0, 128, 128, 0, 0, 255, 255, 0, 255, 255, 255, 255])
            n = pdf.stream("FunctionType 0 /Domain [0 1] /Range [0 1 0 1 0 1 0 1] /Size [4] /BitsPerSample 8", samples)
            fo4 = f"{n} 0 R"
        elif kind == 4:
            n = pdf.stream("FunctionType 4 /Domain [0 1] /Range [0 1 0 1 0 1 0 1]", "{ dup 0.5 mul exch dup dup mul exch 1 exch sub 0 }")
            fo4 = f"{n} 0 R"
        elif kind == 2:
            fo4 = "<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [0 1 1 0.2] /N 2 >>"
        else:
            a = "<< /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [1 0 0 0] /N 1 >>"
            b = "<< /FunctionType 2 /Domain [0 1] /C0 [1 0 0 0] /C1 [0 0 1 1] /N 1 >>"
            fo4 = f"<< /FunctionType 3 /Domain [0 1] /Functions [{a} {b}] /Bounds [0.5] /Encode [0 1 0 1] >>"
        ops = " ".join(f"{t} sc {10 + 25 * i} 0 20 20 re f" for i, t in enumerate(("0", "0.1", "0.25", "0.4", "0.5", "0.6", "0.75", "1")))
        pdf.content = ("/Sp cs " + ops + "\n/Sp CS 0.3 SC 4 w 0 30 20 20 re S /Sp cs 30 30 20 20 re f\n").encode()
        pdf.resources = f"/ColorSpace << /Sp [/Separation /Spot /DeviceCMYK {fo4}] >>"
        add(f"color/separation-{label}", ["interpret.color.separation", f"interpret.function.{label}"],
            [f"{SPEC32} 8.6.6.4 (Separation), 7.10 (functions)"], pdf)
    # DeviceN with attributes, None and All
    pdf = Pdf()
    fo = pdf.stream("FunctionType 4 /Domain [0 1 0 1] /Range [0 1 0 1 0 1]", "{ 2 copy add 2 div 3 1 roll exch }")
    pdf.content = ("/Dn cs 0 0 sc 0 0 20 20 re f 1 0 sc 30 0 20 20 re f 0.5 0.25 sc 60 0 20 20 re f 1 1 sc 90 0 20 20 re f\n/Dn cs 0 30 20 20 re f\n"
                   "/Non cs 0.5 sc 30 30 20 20 re f /All cs 0.5 sc 60 30 20 20 re f\n").encode()
    pdf.resources = (f"/ColorSpace << /Dn [/DeviceN [/Cyan /Magenta] /DeviceRGB {fo} 0 R << /Subtype /DeviceN /Colorants << >> >>] "
                     "/Non [/Separation /None /DeviceGray << /FunctionType 2 /Domain [0 1] /C0 [1] /C1 [0] /N 1 >>] "
                     "/All [/Separation /All /DeviceGray << /FunctionType 2 /Domain [0 1] /C0 [1] /C1 [0] /N 1 >>] >>")
    add("color/devicen", "interpret.color.separation", [f"{SPEC32} 8.6.6.5 (DeviceN), 8.6.6.4 (None and All)"], pdf)
    # sampled functions: multi-dimensional input, encode, decode, bits per sample
    pdf = Pdf()
    two = pdf.stream("FunctionType 0 /Domain [0 1 0 1] /Range [0 1 0 1 0 1] /Size [2 3] /BitsPerSample 8 /Encode [0 1 0 2] /Decode [0 1 0 1 0 0.5]",
                     bytes([0, 255, 0, 255, 0, 0, 0, 0, 255, 128, 128, 0, 0, 255, 255, 255, 255, 255]))
    b12 = pdf.stream("FunctionType 0 /Domain [0 1] /Range [0 1 0 1 0 1] /Size [3] /BitsPerSample 12", bytes([0x00, 0x00, 0x00, 0x00, 0xFF, 0xFF, 0x80, 0x00, 0x08, 0x00, 0x00, 0xFF, 0xFF, 0xF0, 0x00][:9]))
    pdf.content = ("/F2 cs 0 0 sc 0 0 20 20 re f 1 0 sc 30 0 20 20 re f 0 1 sc 60 0 20 20 re f 0.5 0.5 sc 90 0 20 20 re f 1 1 sc 120 0 20 20 re f 0.25 0.75 sc 150 0 20 20 re f\n"
                   "/F12 cs 0 sc 0 30 20 20 re f 0.25 sc 30 30 20 20 re f 0.5 sc 60 30 20 20 re f 1 sc 90 30 20 20 re f\n").encode()
    pdf.resources = (f"/ColorSpace << /F2 [/DeviceN [/A /B] /DeviceRGB {two} 0 R] /F12 [/Separation /S /DeviceRGB {b12} 0 R] >>")
    add("function/sampled-2d", "interpret.function.sampled", [f"{SPEC32} 7.10.2 (sampled functions: Size, Encode, Decode, BitsPerSample)"], pdf)
    # exponential: N = 0, 1, 2, 0.5 and defaults; stitching: boundary handling and reversed encode
    pdf = Pdf()
    pdf.content = "".join(f"/E{k} cs {t} sc {10 + 25 * i} {30 * k} 20 20 re f\n" for k in range(4) for i, t in enumerate((0, 0.3, 0.5, 1))).encode()
    pdf.resources = ("/ColorSpace << /E0 [/Separation /A /DeviceRGB << /FunctionType 2 /Domain [0 1] /C0 [0 0 0] /C1 [1 0.5 0.25] /N 1 >>] "
                     "/E1 [/Separation /A /DeviceRGB << /FunctionType 2 /Domain [0 1] /C0 [1 1 0] /C1 [0 0 1] /N 0 >>] "
                     "/E2 [/Separation /A /DeviceRGB << /FunctionType 2 /Domain [0 1] /C0 [0 0 0] /C1 [1 1 1] /N 0.5 >>] "
                     "/E3 [/Separation /A /DeviceRGB << /FunctionType 2 /Domain [0 1] /Range [0.2 0.8 0 1 0 1] /C0 [0 0 0] /C1 [1 1 1] /N 3 >>] >>")
    add("function/exponential-exponents", "interpret.function.exponential", [f"{SPEC32} 7.10.3 (exponential interpolation functions)"], pdf)
    pdf = Pdf()
    f3 = ("<< /FunctionType 3 /Domain [0 1] /Bounds [0.25 0.5 0.75] /Encode [0 1 1 0 0 1 1 0] /Functions ["
          "<< /FunctionType 2 /Domain [0 1] /C0 [1 0 0] /C1 [0 1 0] /N 1 >> << /FunctionType 2 /Domain [0 1] /C0 [0 1 0] /C1 [0 0 1] /N 1 >> "
          "<< /FunctionType 2 /Domain [0 1] /C0 [0 0 1] /C1 [1 1 0] /N 1 >> << /FunctionType 2 /Domain [0 1] /C0 [1 1 0] /C1 [1 0 1] /N 1 >>] >>")
    pdf.content = " ".join(f"{t} sc {10 + 20 * i} 0 15 20 re f" for i, t in enumerate((0, 0.1, 0.24, 0.25, 0.3, 0.49, 0.5, 0.6, 0.75, 0.9, 1))).encode()
    pdf.content = b"/St cs " + pdf.content
    pdf.resources = f"/ColorSpace << /St [/Separation /S /DeviceRGB {f3}] >>"
    add("function/stitching-bounds", "interpret.function.stitching", [f"{SPEC32} 7.10.4 (stitching functions: Bounds, Encode, boundary values)"], pdf)
    # calculator: every operator, in small programs on a Separation tint
    progs = {
        "arith": "{ dup 2 mul 1 exch sub exch 0.25 add 0.5 }",
        "round": "{ 10 mul dup floor exch dup ceiling exch round 10 div 3 1 roll 10 div exch 10 div exch }",
        "logic": "{ dup 0.5 gt exch dup 0.25 lt 3 -1 roll or { 1 } { 0 } ifelse exch pop dup 0.5 mul exch 0.1 }",
        "trig": "{ 360 mul dup sin 0.5 mul 0.5 add exch dup cos 0.5 mul 0.5 add exch pop 0.5 }",
        "stack1": "{ dup 0.5 3 1 roll 2 index pop 1 index pop }",
        "stack2": "{ dup 2 copy pop add exch 0.3 exch pop 0.2 }",
        "int": "{ 100 mul cvi dup 3 idiv 10 div exch 2 bitshift 400 div 0.25 }",
        "mod": "{ 100 mul cvi 7 mod 7 div 0.5 exch 0.2 }",
        "exp": "{ 2 exp dup sqrt exch 1 add ln 0.5 mul 0 exch pop 0.1 }",
        "log": "{ 9 mul 1 add log 0.5 0.25 }",
        "atan": "{ 1 atan 90 div 0.5 0.25 }",
        "compare": "{ dup 0.5 ge { 1 } { 0 } ifelse exch dup 0.5 le { 0.5 } { 0 } ifelse exch 0.3 eq { 1 } { 0.25 } ifelse }",
        "bool": "{ dup 0.5 gt exch 0.2 ne true xor and not { 0.9 } { 0.1 } ifelse dup 0.5 mul exch 0.75 }",
        "unary": "{ dup neg abs exch truncate 0.5 add exch pop dup cvr 1 exch sub exch 0.5 }",
    }
    pdf = Pdf()
    res = []
    body = ""
    for k, (name, prog) in enumerate(progs.items()):
        n = pdf.stream("FunctionType 4 /Domain [0 1] /Range [0 1 0 1 0 1]", prog)
        res.append(f"/P{k} [/Separation /S /DeviceRGB {n} 0 R]")
        body += "".join(f"/P{k} cs {t} sc {10 + 22 * i} {10 + 14 * k} 18 12 re f\n" for i, t in enumerate((0, 0.1, 0.3, 0.55, 0.8, 1)))
    pdf.content = body.encode()
    pdf.resources = "/ColorSpace << " + " ".join(res) + " >>"
    pdf.media = "0 0 200 220"
    add("function/calculator-operators", "interpret.function.calculator", [f"{SPEC32} 7.10.5 (PostScript calculator functions), Table 42"], pdf)


def cases() -> list[Spec]:
    SPECS.clear()
    paths()
    colours()
    separation()
    try:
        from gen import interpret_cases2
        interpret_cases2.build(sys.modules[__name__])
    except ImportError:
        pass
    from gen import interpret_cases5
    interpret_cases5.build(sys.modules[__name__])
    from gen import interpret_cases6
    interpret_cases6.build(sys.modules[__name__])
    from gen import interpret_cases7
    interpret_cases7.build(sys.modules[__name__])
    from gen import interpret_cases8
    interpret_cases8.build(sys.modules[__name__])
    from gen import interpret_cases9
    interpret_cases9.build(sys.modules[__name__])
    from gen import interpret_cases10
    interpret_cases10.build(sys.modules[__name__])
    from gen import interpret_colours
    interpret_colours.build(sys.modules[__name__])
    from gen import interpret_images
    interpret_images.build(sys.modules[__name__])
    from gen import interpret_paint
    interpret_paint.build(sys.modules[__name__])
    from gen import interpret_fonts3
    interpret_fonts3.build(sys.modules[__name__])
    return list(SPECS)
