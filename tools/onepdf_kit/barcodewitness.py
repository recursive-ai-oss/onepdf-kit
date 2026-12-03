"""Renders a page of a PDF with pdfium and reads every barcode on it with a decoder: the independent witness of the
barcode checks (tools/onepdf_kit/ops/layout_barcode.py).

Run with the witness venv's Python (installed by tools/fetch-tools.sh): `python barcodewitness.py <pdf> <page> <scale>`.
Prints a JSON list of {format, text, ec_level, valid}.
"""

import json
import sys

import pypdfium2 as pdfium
import zxingcpp


def main() -> None:
    path, page, scale = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
    doc = pdfium.PdfDocument(path)
    img = doc[page].render(scale=scale).to_pil().convert("RGB")
    out = []
    for r in zxingcpp.read_barcodes(img, try_rotate=False, try_downscale=False):
        out.append({"format": str(r.format.name), "text": r.text, "ec_level": r.ec_level, "valid": bool(r.valid), "symbology_identifier": r.symbology_identifier, "bytes_hex": bytes(r.bytes).hex()})
    print(json.dumps(out))


main()
