"""Interpretation cases, fifth part: the image decoder registry, PreferEncoded, decoder requests and JBIG2 globals.

None of this is visible in the display-list text, so the cases ask the library's image API directly (`registry_ops`,
`decoder_calls`; docs/suite-interpret.md, Optional answers). Expectations follow from what the case itself wrote: the
encoded bytes, the globals stream and the samples the test decoders return.
"""

from __future__ import annotations

import zlib

S32 = "ISO 32000-2"


def fnv(b: bytes) -> str:
    h = 14695981039346656037
    for x in b:
        h = ((h ^ x) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return f"{h:016x}"


def dec(i, w=2, h=2, comps=3, samples="ff000000ff000000ff112233", **k):
    return dict({"id": i, "width": w, "height": h, "components": comps, "bits": 8, "samples": samples}, **k)


def decoded(d, name="A", enc=b"", codec="", invert=False, **extra):
    """What a decoded image answers: the samples of the test decoder, and the encoded data, which stays available."""
    return dict({"name": name, "decoded": True, "stencil": False, "width": d["width"], "height": d["height"], "components": d["components"],
                 "samples_fnv": fnv(bytes(255 - v if invert else v for v in bytes.fromhex(d["samples"]))), "encoded_filter": codec, "encoded_length": len(enc), "encoded_fnv": fnv(enc)}, **extra)


def build(m) -> None:
    Pdf, add = m.Pdf, m.add
    jpeg = b"\xff\xd8 not a real codestream \xff\xd9"
    jbig = b"\x97JB2\r\n\x1a\n image segments"
    glob = b"\x00\x00\x00\x00\x30\x00\x01 global segments"
    req = ["interpret:decoders", "interpret:registry"]

    def image(pdf, extra, data, w=2, h=2, cs="/DeviceRGB", bpc=8):
        return pdf.stream(f"Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace {cs} /BitsPerComponent {bpc} {extra}", data)

    # register, replace, unregister and clone
    pdf = Pdf()
    x = image(pdf, "/Filter /DCTDecode", jpeg)
    pdf.content = b"q 40 0 0 30 10 10 cm /A Do Q\n"
    pdf.resources = f"/XObject << /A {x} 0 R >>"
    dA, dB = dec("A"), dec("B", samples="102030405060708090a0b0c0")
    enc = {"decoded": False, "encoded_filter": "DCTDecode", "encoded_length": len(jpeg), "encoded_fnv": fnv(jpeg), "width": 2, "height": 2}
    probe = lambda t="default", **k: dict({"op": "probe", "target": t}, **k)
    ops = [
        {"op": "has", "filter": "DCTDecode"},
        probe(),
        {"op": "register", "filter": "DCTDecode", "decoder": dA},
        {"op": "has", "filter": "DCTDecode"},
        probe(),
        {"op": "register", "filter": "DCTDecode", "decoder": dB},
        probe(),
        {"op": "clone", "to": "c1"},
        {"op": "unregister", "filter": "DCTDecode"},
        {"op": "unregister", "filter": "DCTDecode"},
        probe(),
        probe("c1"),
        {"op": "register", "target": "c1", "filter": "DCTDecode", "decoder": dA},
        {"op": "unregister", "target": "c1", "filter": "JPXDecode"},
        {"op": "register", "filter": "FlateDecode", "decoder": dA},
        {"op": "register", "filter": "JPXDecode", "decoder": dA},
        {"op": "has", "filter": "JPXDecode"},
        {"op": "has", "filter": "DCTDecode"},
    ]
    exp = [
        {"op": "has", "present": False},
        {"op": "probe", "images": [enc]},
        {"op": "register"},
        {"op": "has", "present": True},
        {"op": "probe", "images": [decoded(dA, enc=jpeg, codec="DCTDecode")]},
        {"op": "register"},
        {"op": "probe", "images": [decoded(dB, enc=jpeg, codec="DCTDecode")]},
        {"op": "clone"},
        {"op": "unregister", "removed": True},
        {"op": "unregister", "removed": False},
        {"op": "probe", "images": [enc]},
        {"op": "probe", "images": [decoded(dB, enc=jpeg, codec="DCTDecode")]},
        {"op": "register"},
        {"op": "unregister", "removed": False},
        {"op": "register", "error": "argument"},
        {"op": "register"},
        {"op": "has", "present": True},
        {"op": "has", "present": False},
    ]
    add("image/registry-lifecycle", "interpret.image.decoders",
        ["library docs: PdfImageDecoderRegistry registers or replaces the decoder of one codec, Unregister answers whether one was removed, "
         "Clone copies the registrations and is independent afterwards; a filter that is not an image codec is refused",
         f"{S32} 7.4.1 (the image codec filters DCTDecode, JPXDecode and JBIG2Decode)"], pdf,
        args={"registry_ops": ops}, expect_extra={"registry_results": exp}, requires=req, isolate=True)

    # PreferEncoded
    pdf = Pdf()
    jx = b"\x00\x00\x00\x0cjP  \r\n\x87\n jpeg 2000"
    sm = pdf.stream("Type /XObject /Subtype /Image /Width 2 /Height 2 /ColorSpace /DeviceGray /BitsPerComponent 8", bytes([0, 85, 170, 255]))
    flated = zlib.compress(jpeg)
    a = image(pdf, "/Filter /DCTDecode /Interpolate true /Intent /Saturation", jpeg)
    b = image(pdf, "/Filter /JPXDecode", jx)
    c = image(pdf, "/Filter [/FlateDecode /DCTDecode]", flated)
    d = image(pdf, "/Filter /DCTDecode /Decode [1 0 1 0 1 0]", jpeg)
    e = image(pdf, f"/Filter /DCTDecode /SMask {sm} 0 R", jpeg)
    plain = bytes(range(12))
    f = image(pdf, "", plain)
    pdf.content = b"".join(b"q 40 0 0 30 %d 10 cm /%s Do Q\n" % (10 + 45 * i, n.encode()) for i, n in enumerate("ABCDEF"))
    pdf.resources = "/XObject << " + " ".join(f"/{n} {o} 0 R" for n, o in zip("ABCDEF", (a, b, c, d, e, f))) + " >>"
    dd = dec("D")
    dj = dec("J", samples="0a0b0c0d0e0f101112131415")
    decs = [dict(dd, filter="DCTDecode"), dict(dj, filter="JPXDecode")]
    dctx = lambda n, **k: dict({"name": n, "decoded": False, "width": 2, "height": 2, "encoded_filter": "DCTDecode", "encoded_length": len(jpeg),
                                 "encoded_fnv": fnv(jpeg)}, **k)
    nat = [decoded(dd, "A", jpeg, "DCTDecode", interpolate=True, intent="Saturation"), decoded(dj, "B", jx, "JPXDecode"), decoded(dd, "C", jpeg, "DCTDecode"),
           decoded(dd, "D", jpeg, "DCTDecode", invert=True), decoded(dd, "E", jpeg, "DCTDecode", alpha=True), {"name": "F", "decoded": True, "encoded_filter": "", "encoded_length": 12, "encoded_fnv": fnv(plain),
                                                           "samples_fnv": fnv(plain), "components": 3}]
    pre = [dctx("A", interpolate=True, intent="Saturation"),
           {"name": "B", "decoded": False, "encoded_filter": "JPXDecode", "encoded_length": len(jx), "encoded_fnv": fnv(jx)},
           dctx("C"), dctx("D"), dctx("E", alpha=True), nat[5]]
    add("image/prefer-encoded", ["interpret.image.encoded", "interpret.image.decoders"],
        ["library docs: PreferEncoded leaves DCTDecode and JPXDecode images undecoded and carries the original bytes in EncodedData, the codec in "
         "EncodedFilter and the PDF semantics (Interpolate, Intent, masks that are not themselves DCT or JPX) as data; other images are unaffected",
         f"{S32} 7.4.1, 8.9.5.1 (image dictionary), 11.6.5.3 (soft-mask images)"], pdf,
        args={"decoders": decs, "registry_ops": [probe(prefer_encoded=False), probe(prefer_encoded=True)]},
        expect_extra={"registry_results": [{"op": "probe", "images": nat}, {"op": "probe", "images": pre}]}, requires=req, isolate=True)

    # what a decoder is asked: filter, encoded data after the preceding filters, declared size, colour transform, JBIG2 globals
    pdf = Pdf()
    g = pdf.stream("", glob)
    g2 = pdf.stream("", glob + b" more", flate=True)
    x1 = image(pdf, "/Filter /DCTDecode /DecodeParms << /ColorTransform 0 >>", jpeg, 3, 5, "/DeviceRGB", 8)
    x2 = image(pdf, "/Filter /DCTDecode /DecodeParms << /ColorTransform 1 >>", jpeg)
    x3 = image(pdf, "/Filter /DCTDecode", jpeg, 4, 1, "/DeviceRGB", 8)
    x4 = image(pdf, "/Filter [/FlateDecode /DCTDecode]", flated)
    x5 = pdf.stream(f"Type /XObject /Subtype /Image /Width 8 /Height 2 /ColorSpace /DeviceGray /BitsPerComponent 1 /Filter /JBIG2Decode /DecodeParms << /JBIG2Globals {g} 0 R >>", jbig)
    x6 = pdf.stream(f"Type /XObject /Subtype /Image /Width 8 /Height 2 /ColorSpace /DeviceGray /BitsPerComponent 1 /Filter [/FlateDecode /JBIG2Decode] /DecodeParms [null << /JBIG2Globals {g2} 0 R >>]", zlib.compress(jbig))
    x7 = pdf.stream("Type /XObject /Subtype /Image /Width 8 /Height 2 /ColorSpace /DeviceGray /BitsPerComponent 1 /Filter /JBIG2Decode", jbig)
    pdf.content = b"".join(b"q 20 0 0 20 %d %d cm /%s Do Q\n" % (10 + 45 * (i % 4), 10 + 45 * (i // 4), n.encode()) for i, n in enumerate(["X1", "X2", "X3", "X4", "X5", "X6", "X7"])) + \
        b"q 20 0 0 20 10 150 cm BI /W 2 /H 2 /CS /RGB /BPC 8 /F /DCT ID " + jpeg + b"\nEI Q\n"
    pdf.resources = "/XObject << " + " ".join(f"/{n} {o} 0 R" for n, o in zip(["X1", "X2", "X3", "X4", "X5", "X6", "X7"], (x1, x2, x3, x4, x5, x6, x7))) + " >>"
    dj2 = dec("J", w=8, h=2, comps=1, bits=1, samples="a53c")
    decs = [dict(dd, filter="DCTDecode"), dict(dj2, filter="JBIG2Decode")]
    base = {"filter": "DCTDecode", "data_length": len(jpeg), "data_fnv": fnv(jpeg), "globals_length": 0, "declared_width": 2, "declared_height": 2, "declared_bits": 8}
    calls = [dict(base, decoder="D", declared_width=3, declared_height=5, color_transform=0),
             dict(base, decoder="D", color_transform=1),
             dict(base, decoder="D", declared_width=4, declared_height=1),
             dict(base, decoder="D"),
             dict(base, decoder="J", filter="JBIG2Decode", data_length=len(jbig), data_fnv=fnv(jbig), globals_length=len(glob), globals_fnv=fnv(glob),
                  declared_width=8, declared_bits=1),
             dict(base, decoder="J", filter="JBIG2Decode", data_length=len(jbig), data_fnv=fnv(jbig), globals_length=len(glob) + 5, globals_fnv=fnv(glob + b" more"),
                  declared_width=8, declared_bits=1),
             dict(base, decoder="J", filter="JBIG2Decode", data_length=len(jbig), data_fnv=fnv(jbig), declared_width=8, declared_bits=1),
             dict(base, decoder="D", declared_bits=8)]
    add("image/decoder-requests", "interpret.image.decoders",
        ["library docs: PdfImageDecodeRequest carries the filter name (abbreviations expanded), the data after the filters that precede the codec, "
         "the declared width, height and bits, the DCT /ColorTransform parameter and the JBIG2 globals bytes",
         f"{S32} 7.4.8 (DCTDecode ColorTransform), 7.4.7 (JBIG2Decode, JBIG2Globals), 8.9.7 (inline image abbreviations)"], pdf,
        args={"decoders": decs, "decoder_calls": True}, expect_extra={"decoder_calls": calls}, requires=req, isolate=True)

    # the globals reach the encoded answer and a replaced decoder sees them on the next call
    pdf = Pdf()
    g = pdf.stream("", glob)
    x = pdf.stream(f"Type /XObject /Subtype /Image /Width 8 /Height 2 /ColorSpace /DeviceGray /BitsPerComponent 1 /Filter /JBIG2Decode /DecodeParms << /JBIG2Globals {g} 0 R >>", jbig)
    pdf.content = b"q 40 0 0 30 10 10 cm /A Do Q\n"
    pdf.resources = f"/XObject << /A {x} 0 R >>"
    e1 = {"name": "A", "decoded": False, "encoded_filter": "JBIG2Decode", "encoded_length": len(jbig), "encoded_fnv": fnv(jbig),
          "globals_length": len(glob), "globals_fnv": fnv(glob), "width": 8, "height": 2}
    # the decoder's bits, inverted (1 is black), as 8-bit gray samples
    e2 = dict(e1, decoded=True, components=1, samples_fnv=fnv(bytes(255 if (v >> (7 - i)) & 1 == 0 else 0 for v in bytes.fromhex("a53c") for i in range(8))))
    add("image/jbig2-globals", ["interpret.image.decoders", "interpret.image.encoded"],
        ["library docs: PdfImageData.EncodedGlobals holds the JBIG2 globals stream and EncodedFilter names JBIG2Decode when the image is not decoded",
         f"{S32} 7.4.7 (JBIG2Decode)"], pdf,
        args={"registry_ops": [probe(), {"op": "register", "filter": "JBIG2Decode", "decoder": dj2}, probe(), probe(prefer_encoded=True)], "decoder_calls": True},
        expect_extra={"registry_results": [{"op": "probe", "images": [e1]}, {"op": "register"}, {"op": "probe", "images": [e2]},
                                           {"op": "probe", "images": [e2]}],
                      "decoder_calls": [dict(base, decoder="J", filter="JBIG2Decode", data_length=len(jbig), data_fnv=fnv(jbig), globals_length=len(glob),
                                            globals_fnv=fnv(glob), declared_width=8, declared_bits=1)] * 2},
        requires=req, isolate=True)
