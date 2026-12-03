#!/usr/bin/env python3
"""Second and third decoders for the CCITT cases, run as black boxes: pdfium (pypdfium2) renders the stream as a
1-bit image at one pixel per sample, and libtiff (Pillow's bundled copy) decodes the same coded data in a TIFF wrapper
where libtiff has an equivalent (Group 4; Group 3 one-dimensional and mixed with EOL codes, rows not byte aligned).
Both must reproduce the generator's picture exactly. Needs the venv from tools/fetch-tools.sh: run `build.py --witness`
with `$KIT_CACHE/venv/bin/python`."""

from __future__ import annotations

import io
import struct


def pdf_for(coded: bytes, parms: dict, w: int, h: int) -> bytes:
    def ser(v):
        if v is True:
            return "true"
        if v is False:
            return "false"
        return str(v)
    dp = "<<" + "".join(f"/{k} {ser(v)}" for k, v in parms.items()) + ">>"
    img = (f"4 0 obj\n<</Type/XObject/Subtype/Image/Width {w}/Height {h}/ColorSpace/DeviceGray/BitsPerComponent 1"
           f"/Filter/CCITTFaxDecode/DecodeParms {dp}/Length {len(coded)}>>\nstream\n").encode() + coded + b"\nendstream\nendobj\n"
    content = f"q {w} 0 0 {h} 0 0 cm /Im Do Q".encode()
    objs = [b"1 0 obj\n<</Type/Catalog/Pages 2 0 R>>\nendobj\n", b"2 0 obj\n<</Type/Pages/Kids[3 0 R]/Count 1>>\nendobj\n",
            f"3 0 obj\n<</Type/Page/Parent 2 0 R/MediaBox[0 0 {w} {h}]/Resources<</XObject<</Im 4 0 R>>>>/Contents 5 0 R>>\nendobj\n".encode(),
            img, b"5 0 obj\n<</Length %d>>\nstream\n" % len(content) + content + b"\nendstream\nendobj\n"]
    out = bytearray(b"%PDF-1.4\n")
    offs = []
    for o in objs:
        offs.append(len(out))
        out += o
    x = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offs)
    out += b"trailer\n<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % x
    return bytes(out)


def pdfium_rows(coded: bytes, parms: dict, w: int, h: int, black_is_1: bool) -> list[list[int]] | str:
    import pypdfium2 as pdfium
    try:
        doc = pdfium.PdfDocument(pdf_for(coded, parms, w, h))
        page = doc[0]
        pil = page.render(scale=1.0, grayscale=True).to_pil().convert("L")
        page.close()
        doc.close()
    except Exception as e:  # noqa: BLE001 - any failure is reported, never hidden
        return f"pdfium failed: {e}"
    if pil.size != (w, h):
        return f"pdfium rendered {pil.size}, expected {(w, h)}"
    return [[1 if pil.getpixel((x, y)) < 128 else 0 for x in range(w)] for y in range(h)]


def tiff_rows(coded: bytes, parms: dict, w: int, h: int) -> list[list[int]] | str | None:
    """None when libtiff has no equivalent of the parameters."""
    from PIL import Image
    k = parms.get("K", 0)
    if parms.get("EncodedByteAlign") and k < 0:
        return None
    if parms.get("EncodedByteAlign") and k >= 0 and not parms.get("EndOfLine"):
        return None
    if k == 0 and not parms.get("EndOfLine"):
        return None
    comp = 4 if k < 0 else 3
    ent = [(256, 4, w), (257, 4, h), (258, 3, 1), (259, 3, comp), (262, 3, 0), (273, 4, 0), (277, 3, 1), (278, 4, h), (279, 4, len(coded))]
    if comp == 3:
        opts = (1 if k > 0 else 0) | (4 if parms.get("EncodedByteAlign") else 0)
        ent.append((292, 4, opts))
    ent.sort()
    off = 8 + 2 + 12 * len(ent) + 4
    ifd = struct.pack("<H", len(ent)) + b"".join(
        struct.pack("<HHII", t, ty, 1, off if t == 273 else v) if ty == 4 else struct.pack("<HHIHH", t, ty, 1, v, 0)
        for t, ty, v in ent) + struct.pack("<I", 0)
    try:
        im = Image.open(io.BytesIO(b"II*\0" + struct.pack("<I", 8) + ifd + coded))
        im.load()
    except Exception as e:  # noqa: BLE001
        return f"libtiff failed: {e}"
    return [[1 if im.getpixel((x, y)) == 0 else 0 for x in range(w)] for y in range(h)]


def check(entry: dict) -> list[str]:
    rows, parms, coded, w, h = entry["rows"], entry["parms"], entry["coded"], entry["w"], entry["h"]
    problems = []
    got = pdfium_rows(coded, parms, w, len(rows), entry["black_is_1"])
    if isinstance(got, str):
        problems.append(got)
    elif ([[1 - p for p in r] for r in got] if entry["black_is_1"] else got) != rows:
        bad = next(y for y in range(len(rows)) if got[y] != rows[y])
        problems.append(f"pdfium picture differs from the construction at row {bad}")
    t = tiff_rows(coded, parms, w, len(rows))
    if isinstance(t, str):
        problems.append(t)
    elif t is not None and t != rows:
        bad = next(y for y in range(len(rows)) if t[y] != rows[y])
        problems.append(f"libtiff picture differs from the construction at row {bad}")
    return problems
