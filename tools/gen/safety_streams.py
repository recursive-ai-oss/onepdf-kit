"""Decompression bombs per filter, malformed filter parameters, images, functions, shadings (docs/suite-safety.md,
`bombs/`, `filters/`, `images/`, `functions/`)."""

from __future__ import annotations

import re
import struct
from pathlib import Path

from . import enc
from .safety_pdf import P, b, flate, flate_zeros, skeleton, spec

DATA = Path(__file__).resolve().parent / "data"
ISO_F = "ISO 32000-2 7.4 (filters): a decoder must produce what the data says without trusting its declared sizes"
ISO_I = "ISO 32000-2 8.9 (images): dimensions, component counts and bit depths come from the file and bound nothing by themselves"
ISO_FN = "ISO 32000-2 7.10 (functions): every parameter is data, including the sample counts, domains and programs"
ISO_SH = "ISO 32000-2 8.7.4 (shadings): geometry, functions and mesh streams are data"


def img(d: bytes, data: bytes, z: bool = False, extra_res: bytes = b"", cat: bytes = b"") -> bytes:
    m = re.search(rb"/Filter/(\w+)(?:/DecodeParms<<(.*)>>)?$", d)
    if len(data) > 100000 and m:
        # Large repetitive data travels under a Flate layer so the file stays small; the codec still sees it whole.
        d = d[:m.start()] + b"/Filter[/FlateDecode/" + m.group(1) + b"]"
        if m.group(2) is not None:
            d += b"/DecodeParms[null<<" + m.group(2) + b">>]"
        data = flate(data)
    p = skeleton(content=b"q 100 0 0 100 10 10 cm /I Do Q", res=b"/XObject<</I 10 0 R" + extra_res + b">>", cat_extra=cat)
    p.stream(10, b"/Type/XObject/Subtype/Image " + d, data, z=z)
    return p.build()


def cases() -> list:
    out = []

    def add(group, name, data, attack, refs=(ISO_F,), **kw):
        out.append(spec(group, name, data, attack, refs, **kw))

    # ---- bombs, one per filter and per place a stream is read ------------------------------------------------------------
    z600 = flate_zeros(300 << 20)
    gray = b"/Width 1000/Height 1000/ColorSpace/DeviceGray/BitsPerComponent 8"

    def raw_stream(num_dict: bytes, data: bytes, **kw) -> P:
        return P()

    p = skeleton()
    p.o[4] = b"<</Filter/FlateDecode/Length " + b(len(z600)) + b">>\nstream\n" + z600 + b"\nendstream"
    add("bombs", "flate-300-mib-as-page-content", p.build(), "a page content stream that inflates to 300 MiB of zero bytes")
    p = skeleton(content=b"/I Do", res=b"/XObject<</I 10 0 R>>")
    p.o[10] = b"<</Type/XObject/Subtype/Image " + gray + b"/Filter/FlateDecode/Length " + b(len(z600)) + b">>\nstream\n" + z600 + b"\nendstream"
    add("bombs", "flate-300-mib-as-image-data", p.build(), "an image whose data inflates to 300 MiB")
    p = skeleton(cat_extra=b"/Metadata 10 0 R")
    p.o[10] = b"<</Type/Metadata/Subtype/XML/Filter/FlateDecode/Length " + b(len(z600)) + b">>\nstream\n" + z600 + b"\nendstream"
    add("bombs", "flate-300-mib-as-xmp-metadata", p.build(), "an XMP packet that inflates to 300 MiB")
    p = skeleton(content=b"BT /F0 12 Tf (abc) Tj ET", res=b"/Font<</F0 10 0 R>>", font=False)
    p.add(10, b"<</Type/Font/Subtype/Type0/BaseFont/X/Encoding/Identity-H/DescendantFonts[11 0 R]/ToUnicode 12 0 R>>")
    p.add(11, b"<</Type/Font/Subtype/CIDFontType2/BaseFont/X/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>/FontDescriptor 13 0 R>>")
    p.o[12] = b"<</Filter/FlateDecode/Length " + b(len(z600)) + b">>\nstream\n" + z600 + b"\nendstream"
    p.add(13, b"<</Type/FontDescriptor/FontName/X/Flags 4/FontFile2 12 0 R/FontBBox[0 0 1 1]/ItalicAngle 0/Ascent 1/Descent 0/CapHeight 1/StemV 1>>")
    add("bombs", "flate-300-mib-as-tounicode-and-font-file", p.build(), "one stream of 300 MiB used as both a ToUnicode CMap and an embedded TrueType font")
    p = skeleton(cat_extra=b"/Names<</EmbeddedFiles<</Names[(a)10 0 R]>>>>")
    p.add(10, b"<</Type/Filespec/F(a.bin)/EF<</F 11 0 R>>>>")
    p.o[11] = b"<</Type/EmbeddedFile/Filter/FlateDecode/Length " + b(len(z600)) + b">>\nstream\n" + z600 + b"\nendstream"
    add("bombs", "flate-300-mib-as-an-embedded-file", p.build(), "an embedded file that inflates to 300 MiB")
    p = skeleton()
    p.stream(10, b"/Type/ObjStm/N 1/First 4", b"6 0 <<>>", z=True)
    p.o[10] = b"<</Type/ObjStm/N 100000/First 8/Filter/FlateDecode/Length " + b(len(z600)) + b">>\nstream\n" + z600 + b"\nendstream"
    add("bombs", "flate-300-mib-as-an-object-stream", p.build(), "an object stream that inflates to 300 MiB of zeros and claims 100,000 members")
    out_x = bytearray(b"%PDF-1.5\n")
    out_x += b"1 0 obj\n<</Type/Catalog/Pages 2 0 R>>\nendobj\n2 0 obj\n<</Type/Pages/Kids[]/Count 0>>\nendobj\n"
    xp = len(out_x)
    out_x += b"3 0 obj\n<</Type/XRef/Size 4/W[1 4 2]/Root 1 0 R/Filter/FlateDecode/Length " + b(len(z600)) + b">>\nstream\n" + z600 + b"\nendstream\nendobj\nstartxref\n" + b(xp) + b"\n%%EOF\n"
    add("bombs", "flate-300-mib-as-the-cross-reference-stream", bytes(out_x), "a cross-reference stream that inflates to 300 MiB")

    # layers
    l2 = flate(z600)
    l3 = flate(l2)
    p = skeleton()
    p.o[4] = b"<</Filter[/FlateDecode/FlateDecode/FlateDecode]/Length " + b(len(l3)) + b">>\nstream\n" + l3 + b"\nendstream"
    add("bombs", "flate-three-layers-300-mib-in-a-small-file", p.build(), "three Flate layers around 300 MiB of zeros: the outer file is small")
    fifty = flate_zeros(1 << 20)
    layered = fifty
    for _ in range(40):
        layered = flate(layered)
    p = skeleton()
    p.o[4] = b"<</Filter[" + b"/FlateDecode " * 41 + b"]/Length " + b(len(layered)) + b">>\nstream\n" + layered + b"\nendstream"
    add("bombs", "flate-41-layers", p.build(), "41 nested Flate layers around 1 MiB of zeros")
    p = skeleton()
    p.o[4] = b"<</Filter[" + b"/FlateDecode " * 60000 + b"]/Length 6>>\nstream\n0 0 1 1 re f\nendstream"
    add("bombs", "filter-array-of-60000-flate", p.build(), "a /Filter array that names FlateDecode 60,000 times over data that is not Flate")
    p = skeleton()
    p.o[4] = b"<</Filter[" + b"/ASCIIHexDecode " * 20000 + b"]/DecodeParms[" + b"<</K 1>> " * 20000 + b"]/Length 4>>\nstream\n3030>\nendstream"
    add("bombs", "filter-array-of-20000-asciihex-with-parameters", p.build(), "a /Filter array of 20,000 ASCIIHexDecode entries with 20,000 parameter dictionaries")

    n_lzw = 12 << 20
    lz = enc.lzw_encode(b"\0" * n_lzw)
    p = skeleton()
    p.o[4] = b"<</Filter/LZWDecode/Length " + b(len(lz)) + b">>\nstream\n" + lz + b"\nendstream"
    add("bombs", "lzw-12-mib-of-zeros", p.build(), "an LZW stream that decodes to 12 MiB of zeros")
    p = skeleton()
    p.o[4] = b"<</Filter[/FlateDecode/LZWDecode]/Length " + b(len(flate(lz))) + b">>\nstream\n" + flate(lz) + b"\nendstream"
    p2 = flate(enc.lzw_encode(b"\0" * (4 << 20)))
    add("bombs", "lzw-inside-flate", p.build(), "an LZW stream (12 MiB of zeros) wrapped in Flate")
    big_lz = enc.lzw_encode(flate_zeros(3 << 20))
    p = skeleton()
    p.o[4] = b"<</Filter[/LZWDecode/FlateDecode]/Length " + b(len(big_lz)) + b">>\nstream\n" + big_lz + b"\nendstream"
    add("bombs", "flate-inside-lzw", p.build(), "a Flate stream of 3 MiB of zeros wrapped in LZW")

    rl = b"\x81\x00" * 350000      # 128 bytes per 2 bytes: 43 MiB from 700 KB
    p = skeleton()
    p.o[4] = b"<</Filter/RunLengthDecode/Length " + b(len(rl)) + b">>\nstream\n" + rl + b"\x80\nendstream"
    add("bombs", "runlength-43-mib-in-700-kb", p.build(), "a run-length stream that decodes to 43 MiB from 700 KB")
    rl2 = b"\x81\x00" * (4 << 20)   # 512 MiB
    f2 = flate(rl2)
    p = skeleton()
    p.o[4] = b"<</Filter[/FlateDecode/RunLengthDecode]/Length " + b(len(f2)) + b">>\nstream\n" + f2 + b"\nendstream"
    add("bombs", "flate-then-runlength-1-gib", p.build(), "Flate around run-length data: 1 GiB of zeros in a few kilobytes")
    p = skeleton()
    p.o[4] = b"<</Filter/RunLengthDecode/Length 8>>\nstream\n\x00\x00\x7f\x01\x80\x00\x00\x00\nendstream"
    add("bombs", "runlength-literal-counts-past-the-data", p.build(), "run-length literal runs that claim more bytes than remain, then data after the EOD marker")
    z85 = b"z" * 400000
    p = skeleton()
    p.o[4] = b"<</Filter/ASCII85Decode/Length " + b(len(z85)) + b">>\nstream\n" + z85 + b"~>\nendstream"
    add("bombs", "ascii85-z-shorthand-1-6-mb", p.build(), "400,000 `z` shorthands: four zero bytes each")
    p.o[4] = b"<</Filter/ASCII85Decode/Length 40>>\nstream\nuuuuu!!!!!z~~>>>>>>>zz!uuuuuuuuuuuuuuuuuuuuuu~>\nendstream"
    add("bombs", "ascii85-groups-past-2-32", p.build(), "five-character groups whose value passes 2^32, a `z` inside a group and a stray `~`")
    p.o[4] = b"<</Filter/ASCIIHexDecode/Length 30>>\nstream\n4g4 zz 4>5 5555555 <> >>\nendstream"
    add("bombs", "asciihex-with-non-digits-and-early-end", p.build(), "hexadecimal data with non-digits, a `>` in the middle and an odd final digit")

    # predictors: row sizes that overflow 32 bits, zero columns and rows of one byte
    def pred(name, d, data, attack):
        p = skeleton(content=b"/I Do", res=b"/XObject<</I 10 0 R>>")
        p.o[10] = (b"<</Type/XObject/Subtype/Image/Width 4/Height 4/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/FlateDecode/DecodeParms<<" + d +
                   b">>/Length " + b(len(data)) + b">>\nstream\n" + data + b"\nendstream")
        add("filters", name, p.build(), attack)

    small = flate(bytes(range(256)) * 4)
    pred("png-predictor-columns-2-31", b"/Predictor 15/Columns 2147483647/Colors 1/BitsPerComponent 8", small, "PNG predictor with /Columns 2147483647")
    pred("png-predictor-row-bytes-past-2-32", b"/Predictor 12/Columns 1073741824/Colors 8/BitsPerComponent 16", small, "a row of 2^30 pixels at 8 components of 16 bits: 16 GiB per row")
    pred("png-predictor-columns-zero", b"/Predictor 15/Columns 0/Colors 3/BitsPerComponent 8", small, "PNG predictor with /Columns 0")
    pred("png-predictor-negative-parameters", b"/Predictor 12/Columns -4/Colors -1/BitsPerComponent -8", small, "PNG predictor with negative parameters")
    pred("png-predictor-colors-2-31", b"/Predictor 12/Columns 4/Colors 2147483647/BitsPerComponent 16", small, "PNG predictor with /Colors 2147483647")
    pred("png-predictor-unknown-bits-per-component", b"/Predictor 12/Columns 4/Colors 3/BitsPerComponent 5", small, "PNG predictor with 5 bits per component")
    pred("tiff-predictor-bits-per-component-1-and-16-and-32", b"/Predictor 2/Columns 100/Colors 3/BitsPerComponent 32", small, "TIFF predictor with 32 bits per component")
    pred("tiff-predictor-columns-2-31", b"/Predictor 2/Columns 2147483647/Colors 4/BitsPerComponent 16", small, "TIFF predictor with /Columns 2147483647")
    pred("predictor-value-99", b"/Predictor 99/Columns 4", small, "an unknown predictor")
    pred("predictor-real-and-string-values", b"/Predictor 12.5/Columns(4)/Colors /x/BitsPerComponent [8]", small, "predictor parameters of the wrong types")
    one_byte_rows = flate_zeros(300 << 20)
    pred("png-predictor-one-byte-rows-300-mib", b"/Predictor 15/Columns 1/Colors 1/BitsPerComponent 1", one_byte_rows, "300 MiB of zeros through the PNG predictor with rows of two bytes: 150 million rows")
    pred("png-predictor-with-every-row-tag", b"/Predictor 15/Columns 3/Colors 1/BitsPerComponent 8", flate(bytes(i % 256 for i in range(4000))), "row tags from 0 to 255, most of them undefined")

    # ---- images: one malformed file per codec -----------------------------------------------------------------------------
    jpg = (DATA / "tiny-rgb.jpg").read_bytes()
    gjpg = (DATA / "tiny-gray.jpg").read_bytes()
    pjpg = (DATA / "tiny-progressive.jpg").read_bytes()
    cjpg = (DATA / "tiny-cmyk.jpg").read_bytes()

    def dct(name, data, attack, d=b"/Width 16/Height 16/ColorSpace/DeviceRGB/BitsPerComponent 8"):
        add("images", name, img(d + b"/Filter/DCTDecode", data), attack, refs=(ISO_I, "ITU-T T.81 (JPEG), B.2: frame, scan and table segments"))

    dct("jpeg-valid-control", jpg, "a valid 16 by 16 JPEG, the control for the damaged ones")
    dct("jpeg-gray-and-cmyk-and-progressive-controls", pjpg, "a valid progressive JPEG")
    dct("jpeg-cmyk-with-rgb-colour-space", cjpg, "a four-component JPEG declared as DeviceRGB")
    for cut in (2, 20, 100, 330, len(jpg) - 2):
        dct(f"jpeg-cut-at-{cut}", jpg[:cut], f"a JPEG cut after {cut} bytes")
    sof = jpg.find(b"\xff\xc0")
    dct("jpeg-frame-65535-by-65535", jpg[:sof + 5] + b"\xff\xff\xff\xff" + jpg[sof + 9:], "a baseline frame header of 65535 by 65535 pixels over 659 bytes of data")
    dct("jpeg-frame-height-zero", jpg[:sof + 5] + b"\x00\x00" + jpg[sof + 7:], "a frame header with height 0 (defined by a later DNL marker)")
    dct("jpeg-255-components", jpg[:sof + 9] + bytes([255]) + jpg[sof + 10:], "a frame header that declares 255 components")
    dct("jpeg-sampling-factors-zero", jpg[:sof + 11] + b"\x00" + jpg[sof + 12:], "a component with sampling factors of 0")
    dct("jpeg-segment-length-zero-in-a-loop", jpg[:20] + b"\xff\xe1\x00\x00" * 50000 + jpg[20:], "50,000 APP1 segments of length 0")
    dct("jpeg-segment-length-past-the-end", jpg[:20] + b"\xff\xe1\xff\xff" + jpg[20:], "an APP1 segment of 65535 bytes in a 659-byte file")
    dct("jpeg-start-of-scan-repeated-100000-times", jpg + b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00\x00" * 100000, "100,000 extra scans after the image")
    dct("jpeg-progressive-scans-without-end", pjpg[:-2] + (b"\xff\xda\x00\x0c\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00\x00" * 60000), "60,000 progressive scans after the last")
    dct("jpeg-restart-interval-1-and-garbage-data", jpg[:sof] + b"\xff\xdd\x00\x04\x00\x01" + jpg[sof:-2] + b"\xff\xd0\xff\xd1" * 200000, "a restart interval of 1 and 400,000 restart markers")
    dht = jpg.find(b"\xff\xc4")
    dct("jpeg-huffman-table-with-255-symbols-per-length", jpg[:dht + 5] + b"\xff" * 16 + jpg[dht + 21:], "a Huffman table whose counts claim 4080 symbols")
    dct("jpeg-quantisation-table-of-zeros", jpg.replace(b"\xff\xdb\x00\x43\x00", b"\xff\xdb\x00\x43\x00" + b"\x00" * 0, 1)[:0] + jpg.replace(jpg[jpg.find(b"\xff\xdb") + 5:jpg.find(b"\xff\xdb") + 69], b"\x00" * 64, 1), "a quantisation table of zeros")
    dct("jpeg-arithmetic-coding-frame", jpg[:sof + 1] + b"\xc9" + jpg[sof + 2:], "an arithmetic-coded frame marker (SOF9)")
    dct("jpeg-lossless-and-hierarchical-frames", jpg[:sof + 1] + b"\xc3" + jpg[sof + 2:], "a lossless frame marker (SOF3)")
    dct("jpeg-twelve-bit-precision", jpg[:sof + 4] + b"\x0c" + jpg[sof + 5:], "a frame with 12-bit precision")
    dct("jpeg-image-dictionary-says-gray-data-is-rgb", gjpg, "a one-component JPEG declared as DeviceRGB with /Decode of the wrong length", d=b"/Width 16/Height 16/ColorSpace/DeviceRGB/BitsPerComponent 8/Decode[1 0]")
    dct("jpeg-declared-dimensions-do-not-match-the-data", jpg, "a 16 by 16 JPEG declared as 100000 by 100000", d=b"/Width 100000/Height 100000/ColorSpace/DeviceRGB/BitsPerComponent 8")
    dct("jpeg-not-a-jpeg", b"\x00" * 5000, "5,000 zero bytes in a DCT stream")
    dct("jpeg-with-image-mask-and-soft-mask-mix", jpg, "a DCT image that is also an image mask with a /SMask that is itself", d=b"/Width 16/Height 16/ImageMask true/BitsPerComponent 1/SMask 10 0 R")

    # JPX
    box = lambda t, body: struct.pack(">I4s", len(body) + 8, t) + body
    sig = box(b"jP  ", b"\r\n\x87\n")
    ftyp = box(b"ftyp", b"jp2 \x00\x00\x00\x00jp2 ")
    ihdr = lambda w, h, c: box(b"ihdr", struct.pack(">IIHBBBB", h, w, c, 7, 7, 0, 0))
    colr = box(b"colr", b"\x01\x00\x00\x10\x00\x00\x00\x10")
    siz = lambda w, h, tw, th, c: (b"\xff\x4f\xff\x51" + struct.pack(">HHIIIIIIIIH", 38 + 3 * c, 0, w, h, 0, 0, tw, th, 0, 0, c) + b"\x07\x01\x01" * c)
    cod = b"\xff\x52\x00\x0c\x00\x00\x00\x01\x00\x05\x04\x04\x00\x01"
    qcd = b"\xff\x5c\x00\x04\x40\x40"
    sot = b"\xff\x90\x00\x0a\x00\x00\x00\x00\x00\x00\x00\x01\xff\x93\xff\xd9"

    def jp2(name, w, h, tw, th, c, attack, body=b""):
        cs = siz(w, h, tw, th, c) + cod + qcd + sot + body
        data = sig + ftyp + box(b"jp2h", ihdr(w, h, c) + colr) + box(b"jp2c", cs)
        add("images", name, img(b"/Width 16/Height 16/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/JPXDecode", data), attack,
            refs=(ISO_I, "ITU-T T.800 (JPEG 2000) Annex A: codestream markers; Annex I: JP2 boxes"))
    jp2("jpx-valid-shape-control", 16, 16, 16, 16, 3, "a JPEG 2000 file with correct headers and no tile data")
    jp2("jpx-image-4-billion-square", 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF, 3, "image and tile size 2^32-1")
    jp2("jpx-one-pixel-tiles-over-a-large-image", 60000, 60000, 1, 1, 3, "3.6 billion one-pixel tiles")
    jp2("jpx-16384-components", 16, 16, 16, 16, 16384, "16,384 components")
    jp2("jpx-zero-tile-size", 16, 16, 0, 0, 3, "tile size 0")
    jp2("jpx-no-components", 16, 16, 16, 16, 0, "no components")
    data = sig + ftyp + box(b"jp2h", ihdr(16, 16, 3) + colr) + struct.pack(">I4s", 0, b"jp2c") + siz(16, 16, 16, 16, 3) + cod + qcd
    add("images", "jpx-box-of-length-zero-with-no-end", img(b"/Width 16/Height 16/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/JPXDecode", data), "a codestream box of length 0 (to the end of file) with no tiles", refs=(ISO_I,))
    data = sig + ftyp + struct.pack(">I4s", 1, b"jp2h") + struct.pack(">Q", 0xFFFFFFFFFFFFFFFF) + b"x" * 100
    add("images", "jpx-extended-box-length-2-64", img(b"/Width 16/Height 16/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/JPXDecode", data), "a box with an extended length of 2^64-1", refs=(ISO_I,))
    data = sig + ftyp + (box(b"jp2h", b"") * 40000)
    add("images", "jpx-forty-thousand-empty-boxes", img(b"/Width 16/Height 16/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/JPXDecode", data), "40,000 empty header boxes", refs=(ISO_I,))
    data = sig + ftyp + box(b"jp2h", box(b"jp2h", box(b"jp2h", b"") * 3) * 3000)
    add("images", "jpx-header-boxes-nested", img(b"/Width 16/Height 16/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/JPXDecode", data), "super boxes nested inside super boxes, 3,000 at one level", refs=(ISO_I,))
    add("images", "jpx-not-jpeg-2000", img(b"/Width 16/Height 16/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/JPXDecode", bytes(range(256)) * 20), "2 KB of counting bytes in a JPX stream", refs=(ISO_I,))
    add("images", "jpx-without-declared-colour-space-and-smask-in-data", img(b"/Width 16/Height 16/SMaskInData 1/Filter/JPXDecode", sig + ftyp), "a JPX image with no /ColorSpace, /SMaskInData 1 and only a signature box", refs=(ISO_I,))

    # JBIG2
    def seg(num, typ, refs=b"", page=1, data=b"", refcount_byte=None):
        rc = bytes([len(refs) << 5]) if refcount_byte is None else bytes([refcount_byte])
        return struct.pack(">IBB", num, typ, 0)[:5] + rc[:0] + rc + refs + bytes([page]) + struct.pack(">I", len(data)) + data

    def jb2(name, data, attack, glob=None, d=b"/Width 16/Height 16/ColorSpace/DeviceGray/BitsPerComponent 1"):
        p = skeleton(content=b"q 100 0 0 100 10 10 cm /I Do Q", res=b"/XObject<</I 10 0 R>>")
        parms = b"/DecodeParms<</JBIG2Globals 11 0 R>>" if glob is not None else b""
        if len(data) > 100000:
            p.stream(10, b"/Type/XObject/Subtype/Image " + d + b"/Filter[/FlateDecode/JBIG2Decode]" + (b"/DecodeParms[null<</JBIG2Globals 11 0 R>>]" if parms else b""), flate(data))
        else:
            p.stream(10, b"/Type/XObject/Subtype/Image " + d + b"/Filter/JBIG2Decode " + parms, data)
        if glob is not None:
            p.stream(11, b"", glob)
        add("images", name, p.build(), attack, refs=(ISO_I, "ITU-T T.88 (JBIG2) 7.2: segment header; 7.4: segment types"))

    pageinfo = lambda w, h: seg(0, 48, data=struct.pack(">IIIIBH", w, h, 0, 0, 0, 0))
    jb2("jbig2-page-of-4-billion-square", pageinfo(0xFFFFFFFF, 0xFFFFFFFF), "a page information segment of 2^32-1 by 2^32-1")
    jb2("jbig2-page-of-unknown-height", pageinfo(1000000, 0xFFFFFFFF), "a page of a million columns and unknown (striped) height with no stripes")
    jb2("jbig2-generic-region-4-billion-wide", pageinfo(16, 16) + seg(1, 38, data=struct.pack(">IIIIB", 0xFFFFFFFF, 0xFFFFFFFF, 0, 0, 0) + b"\x00\x03\xff\xfd\xff\x02\xfe\xfe\xfe" + b"\x00" * 20),
        "a generic region of 2^32-1 by 2^32-1")
    jb2("jbig2-text-region-with-4-billion-instances", pageinfo(16, 16) + seg(1, 6, data=struct.pack(">IIIIB", 16, 16, 0, 0, 0) + b"\x00\x00" + struct.pack(">I", 0xFFFFFFFF) + b"\x00" * 30),
        "a text region that declares 2^32-1 symbol instances")
    jb2("jbig2-symbol-dictionary-with-4-billion-symbols", pageinfo(16, 16) + seg(1, 0, data=b"\x00\x00\x00\x03\xff\xfd\xff\x02\xfe\xfe\xfe" + struct.pack(">II", 0xFFFFFFFF, 0xFFFFFFFF) + b"\x00" * 20),
        "a symbol dictionary that exports and declares 2^32-1 symbols")
    jb2("jbig2-segment-refers-to-itself", pageinfo(16, 16) + seg(1, 38, refs=b"\x01", data=b"\x00" * 30), "a region segment whose referred-to list names itself")
    jb2("jbig2-segment-count-100000-empty", b"".join(seg(i, 62, data=b"") for i in range(100000)), "100,000 empty extension segments")
    jb2("jbig2-segment-length-4-billion", struct.pack(">IBBB", 0, 38, 0, 1) + struct.pack(">I", 0xFFFFFFFF) + b"\x00" * 100, "a segment data length of 2^32-1 with 100 bytes behind it")
    jb2("jbig2-referred-segment-count-7-bits-all-set", struct.pack(">IBB", 0, 38, 0xE0) + b"\xff\xff\xff\xff" + b"\x01\x00\x00\x00\x00" + b"\x00" * 100, "the long form of the referred-to count with a count of 536,870,911")
    jb2("jbig2-globals-refer-to-the-stream-itself", pageinfo(16, 16), "a /JBIG2Globals stream that is the image stream itself", glob=b"")
    jb2("jbig2-globals-with-a-page-and-embedded-page", pageinfo(16, 16), "globals that contain a page information segment, then an embedded stream with another", glob=pageinfo(1 << 20, 1 << 20))
    jb2("jbig2-halftone-region-with-4-billion-cells", pageinfo(16, 16) + seg(1, 22, data=struct.pack(">IIIIB", 16, 16, 0, 0, 0) + b"\x00" + struct.pack(">IIiiHH", 0xFFFFFFFF, 0xFFFFFFFF, 0, 0, 1, 1) + b"\x00" * 10),
        "a halftone region with 2^32-1 by 2^32-1 grid cells")
    jb2("jbig2-refinement-region-without-reference", pageinfo(16, 16) + seg(1, 42, data=struct.pack(">IIIIB", 16, 16, 0, 0, 0) + b"\x00\x00\x00" + b"\x00" * 20), "a refinement region that refers to no segment and no page bitmap")
    jb2("jbig2-random-bytes", bytes((i * 131 + 7) % 256 for i in range(4000)), "4,000 pseudo-random bytes in a JBIG2 stream")
    jb2("jbig2-image-dictionary-width-2-31", pageinfo(16, 16) + seg(1, 38, data=struct.pack(">IIIIB", 16, 16, 0, 0, 0) + b"\x00" * 20), "a good file under a dictionary that declares 2^31-1 by 2^31-1", d=b"/Width 2147483647/Height 2147483647/ColorSpace/DeviceGray/BitsPerComponent 1")

    # CCITT
    def ccitt(name, parms, data, attack, d=b"/Width 64/Height 64/ColorSpace/DeviceGray/BitsPerComponent 1"):
        add("images", name, img(d + b"/Filter/CCITTFaxDecode/DecodeParms<<" + parms + b">>", data), attack,
            refs=(ISO_I, "ITU-T T.6 (Group 4) and T.4 (Group 3), as ISO 32000-2 7.4.6 specifies the CCITTFaxDecode parameters"))
    noise = bytes((i * 37 + 11) % 256 for i in range(2000))
    ccitt("ccitt-columns-2-31-rows-2-31", b"/K -1/Columns 2147483647/Rows 2147483647", noise, "a Group 4 stream with 2^31-1 columns and rows")
    ccitt("ccitt-columns-1e6-rows-1e6", b"/K -1/Columns 1000000/Rows 1000000", noise, "a Group 4 stream of 10^12 pixels from 2 KB")
    ccitt("ccitt-columns-zero", b"/K -1/Columns 0/Rows 10", noise, "/Columns 0")
    ccitt("ccitt-negative-columns-and-rows", b"/K -1/Columns -5/Rows -5", noise, "negative /Columns and /Rows")
    ccitt("ccitt-k-positive-mixed-mode", b"/K 4/Columns 64/Rows 64/EndOfLine true/EncodedByteAlign true", noise, "mixed one- and two-dimensional coding with random data")
    ccitt("ccitt-group3-all-zero-bits", b"/K 0/Columns 1728/EndOfLine true", b"\x00" * 500000, "500 KB of zero bits in Group 3: an end-of-line flood")
    ccitt("ccitt-group4-all-one-bits", b"/K -1/Columns 1728", b"\xff" * 500000, "500 KB of one bits in Group 4")
    ccitt("ccitt-group4-all-zero-bits-no-rows", b"/K -1/Columns 1728/Rows 0", b"\x00" * 500000, "500 KB of zero bits in Group 4 with /Rows 0 (decode to the end)")
    ccitt("ccitt-k-huge", b"/K 2147483647/Columns 64/Rows 64", noise, "/K 2147483647")
    ccitt("ccitt-damaged-rows-before-eof", b"/K -1/Columns 64/Rows 64/DamagedRowsBeforeError 2147483647/EndOfBlock false", noise, "/DamagedRowsBeforeError 2147483647")
    ccitt("ccitt-uncompressed-mode-flood", b"/K -1/Columns 64/Rows 64", b"\x00\x0f" * 100000, "the extension (uncompressed mode) code repeated 100,000 times")
    ccitt("ccitt-parameter-types-wrong", b"/K (a)/Columns [1]/Rows <</A 1>>/BlackIs1 5", noise, "parameters of the wrong types")

    # inline images
    inl = lambda body: add("images", body[0], skeleton(content=body[1]).build(), body[2], refs=(ISO_I,))
    inl(("inline-image-100000-square", b"BI /W 100000 /H 100000 /BPC 8 /CS /RGB ID abc EI", "an inline image of 100,000 by 100,000 with three bytes of data"))
    inl(("inline-image-negative-and-zero-sizes", b"BI /W -5 /H 0 /BPC 0 /CS /G ID a EI BI /W 2147483648 /H 2 /BPC 1 /IM true ID a EI", "inline images with negative, zero and 2^31 sizes"))
    inl(("inline-image-with-flate-bomb", b"BI /W 100 /H 100 /BPC 8 /CS /G /F /Fl ID " + flate_zeros(300 << 20) + b" EI", "an inline Flate image that inflates to 300 MiB"))
    inl(("inline-image-with-unknown-filter-and-colour-space", b"BI /W 2 /H 2 /BPC 8 /CS /Nope /F [/A85 /Nope /AHx /Fl /Fl /Fl /Fl] ID abcd EI", "an unknown colour space and a chain of abbreviated filters"))
    inl(("inline-image-indexed-with-huge-table", b"BI /W 2 /H 2 /BPC 8 /CS [/I /RGB 100000 <00>] ID abcd EI", "an indexed inline colour space of 100,001 entries and a one-byte table"))
    inl(("inline-image-keys-repeated-20000-times", b"BI " + b"/W 2 /H 2 " * 20000 + b"/BPC 8 /CS /G ID abcd EI", "an inline image dictionary that repeats /W and /H 20,000 times"))

    # ---- functions ---------------------------------------------------------------------------------------------------------
    def fn(name, fdict, data, attack, cs=b"/DeviceRGB", z=False, extra=b""):
        p = skeleton(content=b"/S0 sh", res=b"/Shading<</S0 10 0 R>>")
        p.add(10, b"<</ShadingType 2/ColorSpace" + cs + b"/Coords[0 0 100 0]/Function 11 0 R/Extend[true true]>>")
        if data is None:
            p.add(11, fdict)
        else:
            p.stream(11, fdict, data, z=True)
        add("functions", name, p.build(), attack, refs=(ISO_FN,))

    fn("type0-sample-counts-multiply-past-2-64", b"/FunctionType 0/Domain[0 1]/Range[0 1 0 1 0 1]/Size[4294967295]/BitsPerSample 32", b"\0" * 64, "a sampled function declaring 2^32-1 samples of 3 outputs at 32 bits")
    fn("type0-eight-inputs-of-1000-samples", b"/FunctionType 0/Domain[0 1 0 1 0 1 0 1 0 1 0 1 0 1 0 1]/Range[0 1 0 1 0 1]/Size[1000 1000 1000 1000 1000 1000 1000 1000]/BitsPerSample 8", b"\0" * 64, "a sampled function with eight inputs of 1000 samples each: 10^24 samples")
    fn("type0-bits-per-sample-0-3-and-64", b"/FunctionType 0/Domain[0 1]/Range[0 1 0 1 0 1]/Size[4]/BitsPerSample 3", b"\0" * 64, "a sampled function with 3 bits per sample")
    fn("type0-bits-per-sample-negative", b"/FunctionType 0/Domain[0 1]/Range[0 1 0 1 0 1]/Size[4]/BitsPerSample -8", b"\0" * 64, "a sampled function with -8 bits per sample")
    fn("type0-size-zero-and-negative", b"/FunctionType 0/Domain[0 1]/Range[0 1 0 1 0 1]/Size[-1]/BitsPerSample 8", b"\0" * 64, "a sampled function with /Size [-1]")
    fn("type0-order-3-and-encode-decode-nonsense", b"/FunctionType 0/Domain[0 1]/Range[0 1 0 1 0 1]/Size[4]/BitsPerSample 8/Order 3/Encode[1e30 -1e30]/Decode[nan 1]", b"\0" * 64, "a sampled function with /Order 3 and non-finite /Encode and /Decode")
    fn("type0-domain-and-range-wrong-lengths", b"/FunctionType 0/Domain[0]/Range[0 1 0]/Size[4 4]/BitsPerSample 8", b"\0" * 64, "odd-length /Domain and /Range with two sizes")
    fn("type0-data-shorter-than-the-samples", b"/FunctionType 0/Domain[0 1]/Range[0 1 0 1 0 1]/Size[100000]/BitsPerSample 8", b"\0" * 8, "100,000 samples declared and 8 bytes present")
    fn("type0-inverted-domain-and-nan", b"/FunctionType 0/Domain[1 0]/Range[1 0 1e308 -1e308 0 0]/Size[4]/BitsPerSample 8", b"\x10" * 64, "an inverted domain and ranges of 1e308")
    fn("type2-exponent-1e30-and-negative", b"/FunctionType 2/Domain[0 1]/N 1e30/C0[0 0 0]/C1[1 1 1]", None, "an exponential function with N = 1e30")
    fn("type2-negative-base-fractional-exponent", b"/FunctionType 2/Domain[-1 0]/N 0.5/C0[-1e308 0 0]/C1[1e308 1 1]", None, "a negative domain with a fractional exponent")
    fn("type2-zero-to-the-negative-power", b"/FunctionType 2/Domain[0 1]/N -3/C0[0 0 0]/C1[1 1 1]", None, "a domain that includes 0 with a negative exponent")
    fn("type2-c0-and-c1-of-100000-entries", b"/FunctionType 2/Domain[0 1]/N 1/C0[" + b"0 " * 100000 + b"]/C1[" + b"1 " * 50000 + b"]", None, "output vectors of 100,000 and 50,000 components")
    fn("type3-five-thousand-subfunctions", b"/FunctionType 3/Domain[0 1]/Functions[" + b"<</FunctionType 2/Domain[0 1]/N 1>> " * 5000 + b"]/Bounds[" + b"0.5 " * 4999 + b"]/Encode[" + b"0 1 " * 5000 + b"]", None, "a stitching function with 5,000 sub-functions and equal bounds")
    fn("type3-bounds-unsorted-nan-and-too-few", b"/FunctionType 3/Domain[0 1]/Functions[<</FunctionType 2/Domain[0 1]/N 1>> <</FunctionType 2/Domain[0 1]/N 1>> <</FunctionType 2/Domain[0 1]/N 1>>]/Bounds[0.9 0.1]/Encode[0 1]", None, "unsorted bounds and a short /Encode")
    fn("type3-zero-subfunctions", b"/FunctionType 3/Domain[0 1]/Functions[]/Bounds[]/Encode[]", None, "a stitching function with no sub-functions")
    nest = b"<</FunctionType 2/Domain[0 1]/N 1>>"
    for _ in range(5000):
        nest = b"<</FunctionType 3/Domain[0 1]/Functions[" + nest + b"]/Bounds[]/Encode[0 1]>>"
    fn("type3-nested-5000-deep", nest, None, "stitching functions nested 5,000 deep, written inline")
    fn("function-type-99-and-missing", b"/FunctionType 99/Domain[0 1]", None, "an unknown function type and one with no type", )
    fn("type4-division-by-zero-and-domain-errors", b"/FunctionType 4/Domain[0 1]/Range[0 1 0 1 0 1]", b"{ dup 0 div 0 0 div 1 0 idiv 1 0 mod -1 0.5 exp 0 -1 exp -1 sqrt 0 ln -5 log 1e308 1e308 mul 2147483647 2147483647 add 2147483647 neg 1 sub 1e300 cvi }", "arithmetic errors in a PostScript calculator function")
    fn("type4-roll-with-huge-counts", b"/FunctionType 4/Domain[0 1]/Range[0 1 0 1 0 1]", b"{ 1000000000 1 roll 3 2147483647 roll 2147483647 -2147483648 roll 0 0 roll }", "`roll` with a count of 10^9 and 2^31-1")
    fn("type4-copy-and-index-with-huge-counts", b"/FunctionType 4/Domain[0 1]/Range[0 1 0 1 0 1]", b"{ 1000000000 copy 2147483647 index -1 index 0 index 100 copy }", "`copy` and `index` with counts of 10^9 and 2^31-1")
    fn("type4-stack-growth", b"/FunctionType 4/Domain[0 1]/Range[0 1 0 1 0 1]", b"{ " + b"dup " * 3000000 + b"}", "three million `dup` operators: the stack doubles every time")
    fn("type4-braces-unbalanced-and-nested-200000-deep", b"/FunctionType 4/Domain[0 1]/Range[0 1 0 1 0 1]", b"{ " + b"{ " * 200000 + b"} " * 100000, "200,000 opening braces and 100,000 closing")
    fn("type4-if-without-operands-and-ifelse-misuse", b"/FunctionType 4/Domain[0 1]/Range[0 1 0 1 0 1]", b"{ if ifelse { } if 1 { } { } ifelse { 1 } if { 1 } { 2 } ifelse pop pop pop pop pop pop }", "if and ifelse with missing operands and blocks")
    fn("type4-bit-shift-by-huge-counts", b"/FunctionType 4/Domain[0 1]/Range[0 1 0 1 0 1]", b"{ 1 2147483647 bitshift 1 -2147483648 bitshift 1 64 bitshift 1 -64 bitshift 255 cvr 3 cvi }", "bitshift by 2^31-1 and -2^31")
    fn("type4-no-braces-and-binary-bytes", b"/FunctionType 4/Domain[0 1]/Range[0 1 0 1 0 1]", b"dup dup \x00\xff\xfe 99999999999999999999 1e999 abc }{ {", "program text without a block, with binary bytes and numbers past the range")
    fn("type4-ten-million-operations", b"/FunctionType 4/Domain[0 1]/Range[0 1 0 1 0 1]", b"{ " + b"1 add " * 5000000 + b"}", "ten million operations in one evaluation, past the 100,000 bound")
    fn("type4-range-of-100000-outputs", b"/FunctionType 4/Domain[0 1]/Range[" + b"0 1 " * 100000 + b"]", b"{ dup dup }", "a range of 100,000 outputs for a three-operation program")

    # ---- shadings and meshes -----------------------------------------------------------------------------------------------
    def sh(name, dict_text, data, attack, extra=b"", content=b"/S0 sh"):
        p = skeleton(content=content, res=b"/Shading<</S0 10 0 R>>" + extra)
        if data is None:
            p.add(10, b"<<" + dict_text + b">>")
        else:
            p.stream(10, dict_text, data, z=True)
        add("shadings", name, p.build(), attack, refs=(ISO_SH,))

    fx = b"/Function<</FunctionType 2/Domain[0 1]/N 1/C0[0 0 0]/C1[1 1 1]>>"
    sh("axial-zero-length-axis-extended", b"/ShadingType 2/ColorSpace/DeviceRGB/Coords[5 5 5 5]" + fx + b"/Extend[true true]", None, "an axis of length zero, extended on both ends")
    sh("axial-domain-1e30", b"/ShadingType 2/ColorSpace/DeviceRGB/Coords[0 0 1e30 0]/Domain[-1e30 1e30]" + fx + b"/Extend[true true]", None, "a domain of +-1e30 over a 1e30 axis")
    sh("axial-coords-wrong-length-and-types", b"/ShadingType 2/ColorSpace/DeviceRGB/Coords[0 0 (a)]" + fx, None, "a three-element /Coords with a string")
    sh("radial-equal-circles-zero-radius", b"/ShadingType 3/ColorSpace/DeviceRGB/Coords[5 5 0 5 5 0]" + fx + b"/Extend[true true]", None, "two circles at the same point with radius 0, extended")
    sh("radial-negative-radii", b"/ShadingType 3/ColorSpace/DeviceRGB/Coords[0 0 -5 100 0 -50]" + fx + b"/Extend[true true]", None, "negative radii")
    sh("radial-circle-contains-the-other-1e30", b"/ShadingType 3/ColorSpace/DeviceRGB/Coords[0 0 1e30 1 1 1e-30]" + fx + b"/Extend[true true]", None, "one circle of radius 1e30 around another of radius 1e-30")
    sh("function-based-singular-matrix-and-huge-domain", b"/ShadingType 1/ColorSpace/DeviceRGB/Domain[-1e30 1e30 -1e30 1e30]/Matrix[0 0 0 0 0 0]/Function<</FunctionType 4/Domain[-1e30 1e30 -1e30 1e30]/Range[0 1 0 1 0 1]/Length 20>>", None, "a function-based shading with a zero matrix over a 1e30 domain")
    p = skeleton(content=b"/S0 sh", res=b"/Shading<</S0 10 0 R>>")
    p.add(10, b"<</ShadingType 1/ColorSpace/DeviceRGB/Domain[0 1 0 1]/Matrix[1e-9 0 0 1e-9 0 0]/Function 11 0 R>>")
    p.stream(11, b"/FunctionType 4/Domain[0 1 0 1]/Range[0 1 0 1 0 1]", b"{ 2 copy add 2 copy mul }")
    add("shadings", "function-based-tiny-matrix-4-input-program", p.build(), "a function-based shading with a 1e-9 matrix: every device pixel maps into one corner", refs=(ISO_SH,))
    sh("shading-with-an-unknown-type-and-colour-space", b"/ShadingType 9/ColorSpace/Nope" + fx, None, "shading type 9 over an undefined colour space")
    sh("shading-background-and-bbox-nonsense", b"/ShadingType 2/ColorSpace/DeviceRGB/Coords[0 0 1 1]" + fx + b"/Background[1e30]/BBox[1e30 1e30 -1e30 -1e30]/AntiAlias(x)", None, "a one-component background on an RGB shading and an inverted bounding box")

    def mesh(typ, bits_coord, bits_comp, bits_flag, decode, data, extra=b"", name=None, attack=""):
        d = (b"/ShadingType %d/ColorSpace/DeviceRGB/BitsPerCoordinate %d/BitsPerComponent %d" % (typ, bits_coord, bits_comp)
             + (b"/BitsPerFlag %d" % bits_flag if bits_flag else b"") + b"/Decode" + decode + extra)
        sh(name, d, data, attack)

    dec = b"[0 100 0 100 0 1 0 1 0 1]"
    rnd = bytes((i * 91 + 13) % 256 for i in range(4096))
    mesh(4, 8, 8, 8, dec, rnd, name="mesh4-random-data", attack="a free-form triangle mesh over pseudo-random data")
    mesh(4, 32, 16, 8, b"[-1e30 1e30 -1e30 1e30 0 1 0 1 0 1]", rnd, name="mesh4-32-bit-coordinates-over-1e30", attack="32-bit coordinates decoded over +-1e30")
    mesh(4, 8, 8, 8, dec, b"\x02" + rnd[:6] + b"\x01" + rnd[:6] * 3, name="mesh4-flags-2-and-1-with-no-previous-triangle", attack="edge flags that refer to a triangle that does not exist")
    mesh(4, 8, 8, 8, dec, (b"\x00" + rnd[:5]) * 3 + (b"\x01" + rnd[:5]) * 250000, name="mesh4-250000-fan-vertices", attack="a triangle fan of 250,000 vertices")
    mesh(4, 7, 3, 5, dec, rnd, name="mesh4-odd-bit-sizes", attack="7-bit coordinates, 3-bit components and 5-bit flags")
    mesh(4, 0, 0, 0, dec, rnd, name="mesh4-zero-bit-sizes", attack="every bit size zero")
    mesh(5, 8, 8, 0, dec, rnd, b"/VerticesPerRow 2147483647", name="mesh5-vertices-per-row-2-31", attack="a lattice mesh with 2^31-1 vertices per row")
    mesh(5, 8, 8, 0, dec, rnd, b"/VerticesPerRow 1", name="mesh5-one-vertex-per-row", attack="a lattice mesh with one vertex per row")
    mesh(5, 8, 8, 0, dec, rnd, b"/VerticesPerRow 0", name="mesh5-zero-vertices-per-row", attack="a lattice mesh with no vertices per row")
    mesh(6, 8, 8, 8, dec, rnd, name="mesh6-coons-patches-over-random-data", attack="Coons patches over pseudo-random data")
    mesh(7, 8, 8, 8, dec, rnd, name="mesh7-tensor-patches-over-random-data", attack="tensor patches over pseudo-random data")
    patch = b"\x00" + bytes(range(1, 25)) * 1
    mesh(6, 8, 8, 8, dec, patch * 20000, name="mesh6-20000-identical-degenerate-patches", attack="20,000 patches whose control points are all the same", extra=b"")
    mesh(7, 8, 8, 8, dec, (b"\x00" + b"\x80" * 32 + b"\x00" * 12) * 20000, name="mesh7-20000-degenerate-tensor-patches", attack="20,000 tensor patches with every control point at the centre")
    mesh(6, 8, 8, 8, b"[0 0 0 0 0 0 0 0 0 0]", rnd, name="mesh6-decode-array-of-zeros", attack="a /Decode array of zeros")
    mesh(6, 8, 8, 8, b"[0 100]", rnd, name="mesh6-decode-array-too-short", attack="a /Decode array with two entries for an RGB mesh")
    mesh(4, 8, 8, 8, dec, rnd, extra=b"/Function<</FunctionType 2/Domain[0 1]/N 1/C0[0]/C1[1]>>", name="mesh4-with-a-function-over-three-components", attack="a mesh with a function and three colour components per vertex")

    # patterns: shading patterns with a matrix that makes them enormous
    p = skeleton(content=b"/P1 cs /Pt scn 0 0 600 700 re f", res=b"/ColorSpace<</P1[/Pattern]>>/Pattern<</Pt 10 0 R>>")
    p.add(10, b"<</PatternType 2/Matrix[1e-30 0 0 1e30 1e30 1e-30]/Shading<</ShadingType 2/ColorSpace/DeviceRGB/Coords[0 0 1 1]" + fx + b"/Extend[true true]>>>>")
    add("shadings", "shading-pattern-with-an-extreme-matrix", p.build(), "a shading pattern whose matrix scales by 1e30 in one axis and 1e-30 in the other", refs=(ISO_SH,))
    p = skeleton(content=b"/P1 cs /Pt scn 0 0 600 700 re f", res=b"/ColorSpace<</P1[/Pattern]>>/Pattern<</Pt 10 0 R>>")
    p.add(10, b"<</PatternType 2/Matrix[0 0 0 0 0 0]/ExtGState<</Type/ExtGState/SMask 10 0 R/LW 1e30>>/Shading 10 0 R>>")
    add("shadings", "shading-pattern-is-its-own-shading-and-soft-mask", p.build(), "a shading pattern whose shading and soft mask are the pattern itself, with a zero matrix", refs=(ISO_SH,))
    return out
