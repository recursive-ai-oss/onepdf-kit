"""Filter cases that finish the `filters.parms` row: abbreviated filter names, `/DP` for `/DecodeParms`, and the external
file's `/FFilter` and `/FDecodeParms`. Abbreviations belong to inline images (ISO 32000-2 8.9.7, Table 91); readers also
accept them in a stream dictionary, where the same names mean the same filters."""

from __future__ import annotations

import random
import zlib

from . import enc, ccitt
from .casegen import Spec
from .common import from_doc, tags, Doc, N, S, Ref, D, base_doc, PROV
from .filter_cases import fcase, TEXT, mixed
from .filter_ccitt import pack
from .pdfb import stream_truth

R_ABBR = "ISO 32000-2 8.9.7 (inline images), Table 6 and Table 91: the abbreviations of the filter names and of /DecodeParms"
R_FILE = "ISO 32000-2 7.11.4 (external file streams): /FFilter and /FDecodeParms describe the data of the external file, not of the stream"


def smooth(columns, colors, rows, seed):
    r = random.Random(seed)
    out = bytearray()
    for y in range(rows):
        base = r.randrange(256)
        for x in range(columns * colors):
            out.append((base + x * 3 + y * 5 + r.randrange(6)) & 0xFF)
    return bytes(out)


def cases() -> list:
    out = []
    add = out.append
    plain = TEXT
    rows = ["filters.parms"]

    # An abbreviation stands for the full name, whatever the number of filters.
    for abbr, full, stored in (("AHx", "ASCIIHexDecode", enc.ahx_encode(plain)), ("A85", "ASCII85Decode", enc.a85_encode(plain)),
                               ("LZW", "LZWDecode", enc.lzw_encode(plain, 1)), ("Fl", "FlateDecode", zlib.compress(plain, 6)),
                               ("RL", "RunLengthDecode", enc.rl_encode(plain))):
        add(fcase(f"own:filters/parms/abbreviated-{abbr.lower()}", rows, [R_ABBR], N(abbr), None, stored, plain, [full]))
        add(fcase(f"own:filters/parms/abbreviated-{abbr.lower()}-in-an-array", rows, [R_ABBR], [N(abbr)], None, stored, plain, [full]))
    add(fcase("own:filters/parms/abbreviated-chain", rows + ["filters.chain"], [R_ABBR], [N("A85"), N("LZW"), N("RL")], None,
              enc.a85_encode(enc.lzw_encode(enc.rl_encode(mixed(5000, 3)), 1)), mixed(5000, 3), ["ASCII85Decode", "LZWDecode", "RunLengthDecode"]))
    add(fcase("own:filters/parms/abbreviated-and-full-names-mixed", rows + ["filters.chain"], [R_ABBR], [N("AHx"), N("FlateDecode")], None,
              enc.ahx_encode(zlib.compress(plain)), plain, ["ASCIIHexDecode", "FlateDecode"]))
    blob = bytes([0xFF, 0xD8, 0xFF, 0xE0]) + bytes(range(200)) + bytes([0xFF, 0xD9])
    add(fcase("own:filters/parms/abbreviated-dct-is-undecoded", rows + ["filters.image"], [R_ABBR], N("DCT"), None, blob, blob, ["DCTDecode"], undecoded="DCTDecode"))
    add(fcase("own:filters/parms/abbreviated-ahx-then-dct", rows + ["filters.image", "filters.chain"], [R_ABBR], [N("AHx"), N("DCT")], None,
              enc.ahx_encode(blob), blob, ["ASCIIHexDecode", "DCTDecode"], undecoded="DCTDecode"))
    picture = [[((x // 8) + (y // 8)) & 1 for x in range(64)] for y in range(16)]
    add(fcase("own:filters/parms/abbreviated-ccf-with-parms", rows, [R_ABBR + "; ISO 32000-2 7.4.6", "ITU-T T.6"], N("CCF"), D(K=-1, Columns=64, Rows=16),
              ccitt.encode(picture, k=-1), pack(picture, False), ["CCITTFaxDecode"], witness=False,
              provenance={"generator": "tools/gen (the picture is chosen by the generator, coded by its own T.6 encoder)",
                          "witness": "the same stream under its full name is decoded by pdfium in the ccitt-g4 cases; qpdf does not decode CCITT"}))

    # /DP is the inline-image abbreviation of /DecodeParms (8.9.7, Table 91); a stream dictionary has no /DP entry (7.3.8.2,
    # Table 5), so its parameters are not applied and the Flate output is what the stream decodes to.
    img = smooth(16, 3, 8, 5)
    pre = enc.png_predict(img, 48, 3, 8, None, 15)
    parm = D(Predictor=15, Colors=3, Columns=16)
    r_dp = R_ABBR + "; ISO 32000-2 7.3.8.2, Table 5: /DP is not an entry of a stream dictionary, so it changes nothing there"
    add(fcase("own:filters/parms/dp-in-a-stream-dictionary-is-not-applied", rows, [r_dp], N("FlateDecode"), None, zlib.compress(pre), pre, ["FlateDecode"], extra={"DP": parm}))
    add(fcase("own:filters/parms/dp-in-a-stream-dictionary-is-not-applied-abbreviated", rows, [r_dp], N("Fl"), None, zlib.compress(pre), pre, ["FlateDecode"], extra={"DP": parm}))
    add(fcase("own:filters/parms/dp-array-in-a-stream-dictionary-is-not-applied", rows + ["filters.chain"], [r_dp], [N("AHx"), N("Fl")], None, enc.ahx_encode(zlib.compress(pre)), pre,
              ["ASCIIHexDecode", "FlateDecode"], extra={"DP": [None, parm]}))
    add(fcase("own:filters/parms/decodeparms-wins-over-dp", rows, [r_dp], N("FlateDecode"), parm, zlib.compress(pre), img, ["FlateDecode"], extra={"DP": D(Predictor=1)}))

    # The external file's filter entries change nothing in a stream whose file is never read.
    for name, extra in (("ffilter", {"FFilter": N("FlateDecode")}),
                        ("ffilter-with-parms", {"FFilter": N("FlateDecode"), "FDecodeParms": D(Predictor=12, Columns=4)}),
                        ("ffilter-array", {"FFilter": [N("ASCII85Decode"), N("FlateDecode")], "FDecodeParms": [None, D(Predictor=12, Columns=4)]})):
        d = Doc("1.7")
        base_doc(d)
        fs = D(Type=N("Filespec"), F=S(b"outside.bin"))
        d.put_stream(5, 0, {"F": fs, **extra}, b"", None, [])
        d.xref_table()
        last = d.revisions[-1]["objects"]
        e5 = [e for e in last if e["number"] == 5][0]
        add(Spec(id=f"own:filters/parms/external-{name}", suite="filters", refs=[R_FILE],
                 expect={"status": "ok", "version": "1.7", "objects": [e5]}, args={"probe": [5, 5]}, op="dump", files={"input.pdf": d.finish()},
                 tags=tags("filters.parms", "cos.stream.external"), requires=["dump"],
                 provenance={"generator": "tools/gen (a stream with /F is empty for a library that never opens other files)", "witness": "none: qpdf does not report external streams as empty"}))
    return out
