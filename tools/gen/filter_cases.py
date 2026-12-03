"""Filter cases: a stream written with a chosen filter chain whose plain bytes we hold (ISO 32000-2 7.4)."""

from __future__ import annotations

import random
import zlib

from . import common, enc, ccitt
from .common import from_doc, Doc, N, S, Ref, D, base_doc
from .pdfb import Rl, Dm

R_FILTERS = "ISO 32000-2 7.4.1 (filters)"
R_FLATE = "ISO 32000-2 7.4.4 (LZWDecode and FlateDecode filters); RFC 1950, RFC 1951"
R_LZW = "ISO 32000-2 7.4.4.2 (details of LZW encoding)"
R_PRED = "ISO 32000-2 7.4.4.4 (LZW and Flate predictor functions); PNG 1.2 section 9; TIFF 6.0 section 14"
R_AHX = "ISO 32000-2 7.4.2 (ASCIIHexDecode filter)"
R_A85 = "ISO 32000-2 7.4.3 (ASCII85Decode filter)"
R_RL = "ISO 32000-2 7.4.5 (RunLengthDecode filter)"
R_CCITT = "ISO 32000-2 7.4.6 (CCITTFaxDecode filter); ITU-T T.4 and T.6"
R_CRYPT = "ISO 32000-2 7.4.10 (Crypt filter)"
R_IMAGE = "ISO 32000-2 7.4.8 (DCTDecode), 7.4.9 (JBIG2Decode), 7.4.9 (JPXDecode)"

TEXT = b"The quick brown fox jumps over the lazy dog. 0123456789\n" * 12
NAMES = {"flate": "FlateDecode", "lzw": "LZWDecode", "ahx": "ASCIIHexDecode", "a85": "ASCII85Decode", "rl": "RunLengthDecode"}


def rnd(n: int, seed: int, alphabet: int = 256) -> bytes:
    r = random.Random(seed)
    return bytes(r.randrange(alphabet) for _ in range(n))


def mixed(n: int, seed: int) -> bytes:
    """Runs and noise, so that compressors use every kind of code."""
    r = random.Random(seed)
    out = bytearray()
    while len(out) < n:
        k = r.randrange(4)
        if k == 0:
            out += bytes([r.randrange(256)]) * r.randrange(1, 300)
        elif k == 1:
            out += bytes(r.randrange(256) for _ in range(r.randrange(1, 80)))
        elif k == 2:
            out += TEXT[: r.randrange(1, 200)]
        else:
            out += bytes(range(r.randrange(256))) 
    return bytes(out[:n])


def fcase(cid, rows, refs, filt, parms, raw, plain, names, *, undecoded=None, extra=None, witness=True, provenance=None, more=None):
    d = Doc("1.7")
    base_doc(d)
    body = dict(extra or {})
    if filt is not None:
        body["Filter"] = filt
    if parms is not None:
        body["DecodeParms"] = parms
    d.put_stream(5, 0, body, raw, plain, names, undecoded)
    for num, value in (more or {}).items():
        d.put(num, 0, value)
    d.xref_table()
    return from_doc(cid, d, refs, rows, suite="filters", only=5, witness=witness, provenance=provenance)


def single(cid, fname, rows, refs, raw, plain, parms=None, **kw):
    return fcase(cid, rows, refs, N(fname), parms, raw, plain, [fname], **kw)


def cases() -> list:
    out = []
    add = out.append
    datasets = {"text": TEXT, "binary": rnd(3000, 1), "zeros": bytes(5000), "one-byte": b"x", "empty": b"",
                "mixed-60k": mixed(60_000, 7), "all-bytes": bytes(range(256)) * 4, "two-symbols": rnd(4000, 3, 2)}

    # -- Flate -------------------------------------------------------------------------------------
    for name in ("text", "binary", "zeros", "one-byte", "empty", "mixed-60k", "all-bytes"):
        add(single(f"own:filters/flate/dataset-{name}", "FlateDecode", ["filters.flate", "cos.stream.read"], [R_FLATE],
                   zlib.compress(datasets[name], 6), datasets[name]))
    plain = mixed(20_000, 11)
    for label, kw in (("level-0-stored-blocks", dict(level=0)), ("level-1", dict(level=1)), ("level-9", dict(level=9)),
                      ("fixed-huffman", dict(level=6, strategy=zlib.Z_FIXED)), ("huffman-only", dict(level=6, strategy=zlib.Z_HUFFMAN_ONLY)),
                      ("rle-strategy", dict(level=6, strategy=zlib.Z_RLE)), ("window-9-bits", dict(level=6, wbits=9)),
                      ("window-12-bits", dict(level=6, wbits=12))):
        add(single(f"own:filters/flate/{label}", "FlateDecode", ["filters.flate"], [R_FLATE + ": stored, fixed and dynamic blocks"],
                   enc.flate(plain, **kw), plain))
    # Several deflate blocks: a flush between pieces.
    c = zlib.compressobj(6)
    pieces = [mixed(3000, s) for s in range(5)]
    raw = b"".join(c.compress(p) + c.flush(zlib.Z_FULL_FLUSH) for p in pieces) + c.flush()
    add(single("own:filters/flate/several-blocks-with-flushes", "FlateDecode", ["filters.flate"], [R_FLATE], raw, b"".join(pieces)))
    big = rnd(100_000, 5, 90)
    add(single("own:filters/flate/hundred-kilobytes", "FlateDecode", ["filters.flate"], [R_FLATE], zlib.compress(big, 6), big))

    # -- LZW ----------------------------------------------------------------------------------------
    for name in ("text", "binary", "zeros", "one-byte", "empty", "mixed-60k", "two-symbols"):
        add(single(f"own:filters/lzw/dataset-{name}", "LZWDecode", ["filters.lzw"], [R_LZW], enc.lzw_encode(datasets[name], 1), datasets[name]))
    for early in (0, 1):
        for n in (300, 520, 1100, 2300, 4700, 9500, 30000):
            data = rnd(n, n + early, 200) if n % 2 else mixed(n, n)
            add(single(f"own:filters/lzw/early-change-{early}-bytes-{n}", "LZWDecode", ["filters.lzw"], [R_LZW + ": code width grows from 9 to 12 bits, one entry earlier when /EarlyChange is 1"],
                       enc.lzw_encode(data, early), data, parms=D(EarlyChange=early)))
    data = rnd(24_000, 99, 256)
    add(single("own:filters/lzw/table-reset", "LZWDecode", ["filters.lzw"], [R_LZW + ": the encoder emits a clear-table code when the table is full"],
               enc.lzw_encode(data, 1), data))
    add(single("own:filters/lzw/early-change-default", "LZWDecode", ["filters.lzw"], [R_LZW + ": /EarlyChange defaults to 1"],
               enc.lzw_encode(mixed(5000, 2), 1), mixed(5000, 2), parms=D()))
    # A stream whose end-of-data code is the last one before a width change.
    for n in range(250, 262):
        data = bytes((i * 7 + i // 3) % 251 for i in range(n))
        add(single(f"own:filters/lzw/width-boundary-{n}", "LZWDecode", ["filters.lzw"], [R_LZW], enc.lzw_encode(data, 1), data))

    # -- ASCIIHex -------------------------------------------------------------------------------------
    d = datasets
    add(single("own:filters/asciihex/lowercase", "ASCIIHexDecode", ["filters.asciihex"], [R_AHX], enc.ahx_encode(d["binary"]), d["binary"]))
    add(single("own:filters/asciihex/uppercase", "ASCIIHexDecode", ["filters.asciihex"], [R_AHX], enc.ahx_encode(d["binary"], upper=True), d["binary"]))
    add(single("own:filters/asciihex/wrapped-lines", "ASCIIHexDecode", ["filters.asciihex"], [R_AHX + ": white space between digits is ignored"], enc.ahx_encode(d["all-bytes"], width=64), d["all-bytes"]))
    add(single("own:filters/asciihex/every-white-space-character", "ASCIIHexDecode", ["filters.asciihex"], [R_AHX], enc.ahx_encode(b"\x01\x23\x45\x67\x89\xab\xcd\xef", junk_ws=b" \t\r\n"), b"\x01\x23\x45\x67\x89\xab\xcd\xef"))
    # qpdf does not skip NUL and form feed here; ISO 32000-2 7.2.3 lists both as white space, so the truth stands unwitnessed.
    add(single("own:filters/asciihex/nul-and-form-feed-are-white-space", "ASCIIHexDecode", ["filters.asciihex"], [R_AHX + "; ISO 32000-2 7.2.3 (white-space characters include NUL and form feed)"], enc.ahx_encode(b"\x01\x23\x45\x67", junk_ws=b"\x00\x0c"), b"\x01\x23\x45\x67", witness=False))
    add(single("own:filters/asciihex/odd-digit-count", "ASCIIHexDecode", ["filters.asciihex"], [R_AHX + ": a final lone digit is taken as followed by 0"], b"48656C6C6F7>", b"Hello\x70"))
    add(single("own:filters/asciihex/empty", "ASCIIHexDecode", ["filters.asciihex"], [R_AHX], b">", b""))
    add(single("own:filters/asciihex/data-after-eod-ignored", "ASCIIHexDecode", ["filters.asciihex"], [R_AHX + ": `>` ends the data"], b"4142>4344", b"AB"))

    # -- ASCII85 -------------------------------------------------------------------------------------------
    for name in ("text", "binary", "zeros", "one-byte", "empty", "all-bytes"):
        add(single(f"own:filters/ascii85/dataset-{name}", "ASCII85Decode", ["filters.ascii85"], [R_A85], enc.a85_encode(datasets[name]), datasets[name]))
    for n in (1, 2, 3, 4, 5, 6, 7, 8, 9):
        data = rnd(n, 40 + n)
        add(single(f"own:filters/ascii85/length-{n}", "ASCII85Decode", ["filters.ascii85"], [R_A85 + ": a final group of 1 to 3 bytes is written with 2 to 4 characters"], enc.a85_encode(data), data))
    z = b"\0\0\0\0" + b"abcd" + b"\0\0\0\0\0\0\0\0" + b"\0\0\0"
    add(single("own:filters/ascii85/z-for-zero-groups", "ASCII85Decode", ["filters.ascii85"], [R_A85 + ": `z` stands for four zero bytes"], enc.a85_encode(z), z))
    add(single("own:filters/ascii85/largest-group", "ASCII85Decode", ["filters.ascii85"], [R_A85], enc.a85_encode(b"\xff\xff\xff\xff\xff\xff\xff\xff"), b"\xff" * 8))
    add(single("own:filters/ascii85/wrapped-lines", "ASCII85Decode", ["filters.ascii85"], [R_A85 + ": white space is ignored"], enc.a85_encode(d["binary"], width=72), d["binary"]))
    body = enc.a85_encode(d["text"] if "text" in d else TEXT)
    spaced = b" ".join(body[i:i + 7] for i in range(0, len(body) - 2, 7)) + b"~>" if False else None
    add(single("own:filters/ascii85/data-after-eod-ignored", "ASCII85Decode", ["filters.ascii85"], [R_A85 + ": `~>` ends the data"], enc.a85_encode(b"Hello") + b"trailing", b"Hello"))

    # -- RunLength ----------------------------------------------------------------------------------------------
    for name in ("text", "binary", "zeros", "one-byte", "empty", "mixed-60k", "all-bytes"):
        add(single(f"own:filters/runlength/dataset-{name}", "RunLengthDecode", ["filters.runlength"], [R_RL], enc.rl_encode(datasets[name]), datasets[name]))
    add(single("own:filters/runlength/literal-run-of-128", "RunLengthDecode", ["filters.runlength"], [R_RL + ": length byte 0-127 copies the next length+1 bytes"], bytes([127]) + bytes(range(128)) + b"\x80", bytes(range(128))))
    add(single("own:filters/runlength/repeat-run-of-128", "RunLengthDecode", ["filters.runlength"], [R_RL + ": length byte 129-255 repeats the next byte 257-length times"], bytes([129, 0x41, 128]), b"A" * 128))
    add(single("own:filters/runlength/repeat-run-of-2", "RunLengthDecode", ["filters.runlength"], [R_RL], bytes([255, 0x42, 128]), b"BB"))
    add(single("own:filters/runlength/literal-of-one", "RunLengthDecode", ["filters.runlength"], [R_RL], bytes([0, 0x43, 128]), b"C"))
    add(single("own:filters/runlength/data-after-eod-ignored", "RunLengthDecode", ["filters.runlength"], [R_RL + ": 128 ends the data"], bytes([1, 0x44, 0x45, 128, 0, 0x46]), b"DE",
               witness=False))  # qpdf keeps decoding after 128; ISO 32000-2 7.4.5 makes 128 the end of the data
    add(single("own:filters/runlength/only-end-marker", "RunLengthDecode", ["filters.runlength"], [R_RL], bytes([128]), b""))

    # -- predictors -----------------------------------------------------------------------------------------------
    def image(columns, colors, bpc, rows, seed):
        rowlen = (columns * colors * bpc + 7) // 8
        r = random.Random(seed)
        out = bytearray()
        for y in range(rows):
            # smooth in one direction and noisy in the other, so that every filter type has something to do
            base = r.randrange(256)
            for x in range(rowlen):
                out.append((base + x * 3 + (y * 5) + r.randrange(6)) & 0xFF)
        return bytes(out)

    def pred_case(cid, rowsx, predictor, columns, colors, bpc, rows, carrier="flate", tags=None):
        plain = image(columns, colors, bpc, rows, columns * 31 + colors * 7 + bpc + predictor)
        rowlen = (columns * colors * bpc + 7) // 8
        if predictor == 2:
            pre = enc.tiff_predict(plain, columns, colors, bpc)
        else:
            pre = enc.png_predict(plain, rowlen, colors, bpc, None, predictor)
        raw = zlib.compress(pre, 6) if carrier == "flate" else enc.lzw_encode(pre, 1)
        parms = {"Predictor": predictor}
        if colors != 1:
            parms["Colors"] = colors
        if bpc != 8:
            parms["BitsPerComponent"] = bpc
        if columns != 1:
            parms["Columns"] = columns
        name = NAMES[carrier]
        return fcase(cid, rowsx, [R_PRED], N(name), D(**parms), raw, plain, [name])

    for p in range(10, 16):
        add(pred_case(f"own:filters/predictor-png/predictor-{p}-rgb-8-bit", ["filters.predictor.png"], p, 13, 3, 8, 9))
    for colors in (1, 2, 3, 4):
        for bpc in (1, 2, 4, 8, 16):
            add(pred_case(f"own:filters/predictor-png/optimum-colors-{colors}-bpc-{bpc}", ["filters.predictor.png"], 15, 16, colors, bpc, 10))
    for cols in (1, 2, 7, 100):
        add(pred_case(f"own:filters/predictor-png/columns-{cols}", ["filters.predictor.png"], 15, cols, 1, 8, 8))
    add(pred_case("own:filters/predictor-png/lzw-carrier-predictor-15", ["filters.predictor.png", "filters.lzw"], 15, 20, 3, 8, 12, carrier="lzw"))
    add(pred_case("own:filters/predictor-png/one-row", ["filters.predictor.png"], 15, 16, 3, 8, 1))
    for colors in (1, 2, 3, 4):
        for bpc in (1, 2, 4, 8, 16):
            add(pred_case(f"own:filters/predictor-tiff/colors-{colors}-bpc-{bpc}", ["filters.predictor.tiff"], 2, 16, colors, bpc, 7))
    add(pred_case("own:filters/predictor-tiff/lzw-carrier", ["filters.predictor.tiff", "filters.lzw"], 2, 20, 3, 8, 9, carrier="lzw"))
    plain = image(16, 3, 8, 6, 5)
    add(fcase("own:filters/predictor/predictor-1-means-none", ["filters.predictor.png"], [R_PRED + ": predictor 1 is no prediction"], N("FlateDecode"),
              D(Predictor=1, Colors=3, Columns=16), zlib.compress(plain), plain, ["FlateDecode"]))

    # -- parameters and chains --------------------------------------------------------------------------------------
    plain = TEXT
    a85_of_flate = enc.a85_encode(zlib.compress(plain, 6))
    add(fcase("own:filters/chain/ascii85-then-flate", ["filters.chain", "filters.ascii85", "filters.flate"], [R_FILTERS + ": a filter array lists the filters in the order a reader applies them"],
              [N("ASCII85Decode"), N("FlateDecode")], None, a85_of_flate, plain, ["ASCII85Decode", "FlateDecode"]))
    add(fcase("own:filters/chain/asciihex-then-lzw", ["filters.chain"], [R_FILTERS], [N("ASCIIHexDecode"), N("LZWDecode")], None,
              enc.ahx_encode(enc.lzw_encode(plain, 1)), plain, ["ASCIIHexDecode", "LZWDecode"]))
    add(fcase("own:filters/chain/three-filters", ["filters.chain"], [R_FILTERS], [N("ASCII85Decode"), N("LZWDecode"), N("RunLengthDecode")], None,
              enc.a85_encode(enc.lzw_encode(enc.rl_encode(mixed(5000, 3)), 1)), mixed(5000, 3), ["ASCII85Decode", "LZWDecode", "RunLengthDecode"]))
    add(fcase("own:filters/chain/one-filter-in-an-array", ["filters.chain", "filters.parms"], [R_FILTERS], [N("FlateDecode")], None,
              zlib.compress(plain), plain, ["FlateDecode"]))
    img = image(16, 3, 8, 6, 8)
    pre = enc.png_predict(img, 48, 3, 8, None, 15)
    add(fcase("own:filters/parms/array-aligned-with-filters", ["filters.parms", "filters.chain"], [R_FILTERS + ": /DecodeParms is an array with one entry per filter, null where a filter has none"],
              [N("ASCIIHexDecode"), N("FlateDecode")], [None, D(Predictor=15, Colors=3, Columns=16)], enc.ahx_encode(zlib.compress(pre)), img, ["ASCIIHexDecode", "FlateDecode"]))
    add(fcase("own:filters/parms/array-with-empty-dictionary", ["filters.parms"], [R_FILTERS], [N("ASCII85Decode"), N("FlateDecode")], [D(), D(Predictor=15, Colors=3, Columns=16)],
              enc.a85_encode(zlib.compress(pre)), img, ["ASCII85Decode", "FlateDecode"], witness=False))  # qpdf ignores the second entry here
    add(fcase("own:filters/parms/dictionary-for-single-filter", ["filters.parms"], [R_FILTERS], N("FlateDecode"), D(Predictor=15, Colors=3, Columns=16),
              zlib.compress(pre), img, ["FlateDecode"]))
    add(fcase("own:filters/parms/dictionary-for-one-filter-array", ["filters.parms"], [R_FILTERS], [N("FlateDecode")], D(Predictor=15, Colors=3, Columns=16),
              zlib.compress(pre), img, ["FlateDecode"]))
    add(fcase("own:filters/parms/array-of-one-dictionary", ["filters.parms"], [R_FILTERS], N("FlateDecode"), [D(Predictor=15, Colors=3, Columns=16)],
              zlib.compress(pre), img, ["FlateDecode"]))
    add(fcase("own:filters/parms/null-parms", ["filters.parms"], [R_FILTERS], N("FlateDecode"), None, zlib.compress(plain), plain, ["FlateDecode"],
              extra={"DecodeParms": None}))
    add(fcase("own:filters/parms/indirect-dictionary", ["filters.parms"], [R_FILTERS + ": a dictionary may be an indirect object"], N("FlateDecode"), Ref(6),
              zlib.compress(pre), img, ["FlateDecode"], more={6: D(Predictor=15, Colors=3, Columns=16)}))
    add(fcase("own:filters/parms/no-filter-key", ["cos.stream.read"], [R_FILTERS + ": a stream without /Filter is stored as is"], None, None, plain, plain, []))
    add(fcase("own:filters/chain/empty-filter-array", ["filters.chain"], [R_FILTERS], [], None, plain, plain, []))

    # Crypt with the Identity filter on an unencrypted file: the data is not touched (7.4.10).
    add(fcase("own:filters/crypt/identity-alone", ["filters.chain"], [R_CRYPT + ": the Identity crypt filter leaves the data as stored"], [N("Crypt")], D(Type=N("CryptFilterDecodeParms"), Name=N("Identity")),
              plain, plain, ["Crypt"]))
    add(fcase("own:filters/crypt/identity-without-parms", ["filters.chain"], [R_CRYPT + ": the default crypt filter name is Identity"], [N("Crypt")], None, plain, plain, ["Crypt"]))
    add(fcase("own:filters/crypt/identity-then-flate", ["filters.chain"], [R_CRYPT], [N("Crypt"), N("FlateDecode")], [D(Name=N("Identity")), None],
              zlib.compress(plain), plain, ["Crypt", "FlateDecode"]))

    # -- image filters: not decoded by the stream layer -----------------------------------------------------------------
    blob = bytes([0xFF, 0xD8, 0xFF, 0xE0]) + rnd(300, 9) + bytes([0xFF, 0xD9])
    add(single("own:filters/image/dct-alone", "DCTDecode", ["filters.image"], [R_IMAGE + ": the stream layer leaves image-codec data undecoded"], blob, blob, undecoded="DCTDecode", extra={"Type": N("XObject"), "Subtype": N("Image")}))
    add(single("own:filters/image/jpx-alone", "JPXDecode", ["filters.image"], [R_IMAGE], blob, blob, undecoded="JPXDecode"))
    add(single("own:filters/image/jbig2-alone", "JBIG2Decode", ["filters.image"], [R_IMAGE], blob, blob, undecoded="JBIG2Decode", parms=D()))
    add(fcase("own:filters/image/asciihex-then-dct", ["filters.image", "filters.chain"], [R_IMAGE + "; ISO 32000-2 7.4.1: filters before the image codec are applied"], [N("ASCIIHexDecode"), N("DCTDecode")], None,
              enc.ahx_encode(blob), blob, ["ASCIIHexDecode", "DCTDecode"], undecoded="DCTDecode"))
    add(fcase("own:filters/image/flate-then-dct", ["filters.image", "filters.chain"], [R_IMAGE], [N("FlateDecode"), N("DCTDecode")], None, zlib.compress(blob), blob, ["FlateDecode", "DCTDecode"], undecoded="DCTDecode"))
    add(fcase("own:filters/image/lzw-then-jpx", ["filters.image", "filters.chain"], [R_IMAGE], [N("LZWDecode"), N("JPXDecode")], None, enc.lzw_encode(blob, 1), blob, ["LZWDecode", "JPXDecode"], undecoded="JPXDecode"))
    return out
