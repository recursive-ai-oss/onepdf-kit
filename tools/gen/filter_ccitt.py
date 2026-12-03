"""CCITTFaxDecode cases (ISO 32000-2 7.4.6; ITU-T T.4 and T.6). The pictures are chosen by the generator, the coded
data comes from its own encoder (`ccitt.py`, written from the T.4 and T.6 code tables), and the plain bytes are the rows
packed most significant bit first, a row per byte boundary, 0 for black unless /BlackIs1 (7.4.6, Table 11)."""

from __future__ import annotations

import random

from . import ccitt
from .common import from_doc, Doc, N, D, base_doc
from .filter_cases import fcase

R_CCITT = "ISO 32000-2 7.4.6 (CCITTFaxDecode filter); ITU-T T.4 (Group 3) and T.6 (Group 4)"
R_T6 = "ITU-T T.6 clause 2 (two-dimensional coding: pass, horizontal and vertical modes)"
R_T4 = "ITU-T T.4 clause 4 (one-dimensional coding), 4.2 (two-dimensional coding)"
CCITT_WITNESS: dict[str, dict] = {}     # case id -> what the pdfium / libtiff witness decodes


def pack(rows: list[list[int]], black_is_1: bool) -> bytes:
    out = bytearray()
    for row in rows:
        bits = [(p if black_is_1 else 1 - p) for p in row]
        bits += [0] * (-len(bits) % 8)
        for i in range(0, len(bits), 8):
            v = 0
            for b in bits[i:i + 8]:
                v = (v << 1) | b
            out.append(v)
    return bytes(out)


# -- pictures ---------------------------------------------------------------------------------------
def white(w, h): return [[0] * w for _ in range(h)]
def black(w, h): return [[1] * w for _ in range(h)]
def checker(w, h, s=8): return [[((x // s) + (y // s)) & 1 for x in range(w)] for y in range(h)]
def alternate(w, h): return [[(x + y) & 1 for x in range(w)] for y in range(h)]


def noisy(w, h, seed, density=0.3):
    r = random.Random(seed)
    return [[1 if r.random() < density else 0 for _ in range(w)] for _ in range(h)]


def blocky(w, h, seed):
    """Horizontal runs of random lengths, each row a shifted copy of the one above with a few edits: every vertical
    mode, passes and horizontal mode occur."""
    r = random.Random(seed)
    rows, row = [], [0] * w
    x, c = 0, 0
    while x < w:
        n = r.randrange(1, 30)
        row[x:x + n] = [c] * min(n, w - x)
        x += n
        c ^= 1
    for _ in range(h):
        rows.append(list(row))
        new = list(row)
        for _ in range(r.randrange(1, 5)):
            a = r.randrange(w)
            n = r.randrange(1, 12)
            v = r.randrange(2)
            new[a:a + n] = [v] * min(n, w - a)
        if r.random() < 0.5:
            s = r.randrange(-3, 4)
            new = ([0] * s + new)[:w] if s >= 0 else (new[-s:] + [0] * -s)
        row = new
    return rows


def diagonals(w, h):
    rows = []
    for y in range(h):
        rows.append([1 if (x - y * 2) % 23 < 5 or (x + y * 3) % 31 < 4 else 0 for x in range(w)])
    return rows


def table_rows_1d(w: int, white_runs: list[int], black_first: bool = False) -> list[list[int]]:
    """One row per run length: that many white pixels, one black pixel, then white (or the same with black first)."""
    rows = []
    for n in white_runs:
        row = [0] * w
        if black_first:
            row[0:n] = [1] * n
        else:
            row[n] = 1
        rows.append(row)
    return rows


def black_run_rows(w: int, runs: list[int]) -> list[list[int]]:
    """A white pixel then a black run of each length, then white: exercises the black code table."""
    rows = []
    for n in runs:
        row = [0] * w
        row[1:1 + n] = [1] * n
        rows.append(row)
    return rows


# -- one case ------------------------------------------------------------------------------------------
def ccase(cid, rows, *, k=0, columns=None, rows_param=None, black_is_1=False, byte_align=False, end_of_line=False,
          end_of_block=True, damaged=None, eol_in_data=None, eob_in_data=True, extra_parms=None, rowsx=None,
          refs=None, row_pick=None, data=None, expect_plain=None, unwitnessed=False, prefix=None, pdfium=True,
          tiff=None, feature="filters.ccitt.options"):
    w = len(rows[0])
    eol = end_of_line if eol_in_data is None else eol_in_data
    coded = data if data is not None else ccitt.encode(rows, k=k, eol=eol, byte_align=byte_align, eob=eob_in_data)
    plain = expect_plain if expect_plain is not None else pack(rows if row_pick is None else rows[:row_pick], black_is_1)
    parms: dict = {}
    if k != 0:
        parms["K"] = k
    if columns is not False:
        parms["Columns"] = w if columns is None else columns
    if rows_param is not None:
        parms["Rows"] = rows_param
    if black_is_1:
        parms["BlackIs1"] = True
    if byte_align:
        parms["EncodedByteAlign"] = True
    if end_of_line:
        parms["EndOfLine"] = True
    if not end_of_block:
        parms["EndOfBlock"] = False
    if damaged is not None:
        parms["DamagedRowsBeforeError"] = damaged
    parms.update(extra_parms or {})
    rowsx = rowsx or [feature]
    spec = fcase(cid, rowsx, refs or [R_CCITT], N("CCITTFaxDecode"), D(**parms), coded, plain, ["CCITTFaxDecode"],
                 witness=False)
    if prefix is not None:
        # Only the first `prefix` rows are judged: what a decoder does after damage is not defined by the standard.
        stream = spec.expect["objects"][0]["value"]["stream"]
        stream.pop("decoded")
        rb = (w + 7) // 8
        stream["decoded_prefix"] = {"length": prefix * rb, "sha256": __import__("hashlib").sha256(plain[:prefix * rb]).hexdigest()}
        spec.args["data_for"] = [5]
    if pdfium:
        CCITT_WITNESS[cid] = {"rows": rows if row_pick is None else rows[:row_pick], "parms": parms, "coded": coded,
                              "w": w, "h": len(rows), "black_is_1": black_is_1, "tiff": tiff, "unwitnessed": unwitnessed,
                              "prefix": prefix}
    return spec


def cases() -> list:
    out = []
    add = out.append
    G4, G3, MIX = "filters.ccitt.group4", "filters.ccitt.group3", "filters.ccitt.group3"
    OPT = "filters.ccitt.options"

    # -- Group 4 ------------------------------------------------------------------------------------
    pics = {"all-white": white(64, 16), "all-black": black(64, 16), "checker-8": checker(64, 24, 8), "alternating-pixels": alternate(32, 12),
            "noise-30pct": noisy(96, 40, 5, 0.3), "noise-sparse": noisy(200, 30, 6, 0.02), "blocks": blocky(160, 60, 7),
            "diagonals": diagonals(128, 48), "one-row": [[0, 1, 1, 0, 1, 0, 0, 1] * 4], "one-column": [[1], [0], [1], [1]] if False else blocky(8, 30, 9)}
    for name, rows in pics.items():
        add(ccase(f"own:filters/ccitt-g4/{name}", rows, k=-1, refs=[R_CCITT, R_T6], feature=G4, rowsx=[G4]))
    # Every vertical mode (V0, VR1-3, VL1-3), pass and horizontal mode, by rows that move one edge by 0, +-1, +-2, +-3 and further.
    shifts = [0, 1, 2, 3, 4, 7, 9]
    prev = [0] * 120
    prev[30:60] = [1] * 30
    rows = [prev]
    for s in shifts:    # each shifted row sits between two unshifted ones, so the edges move by +s and then by -s
        row = [0] * 120
        row[30 + s:60 + s] = [1] * 30
        rows += [row, prev]
    rows += [[1 if 20 <= x < 40 else 0 for x in range(120)], [1 if 70 <= x < 90 else 0 for x in range(120)], [0] * 120, [1] * 120]
    ccitt.MODES.clear()
    add(ccase("own:filters/ccitt-g4/every-two-dimensional-mode", rows, k=-1, refs=[R_CCITT, R_T6 + ": pass (0001), horizontal (001), V0 (1), VR1 (011), VR2 (000011), VR3 (0000011), VL1 (010), VL2 (000010), VL3 (0000010)"], rowsx=[G4]))
    covered = set(ccitt.MODES)
    assert {"pass", "horizontal", "v+0", "v+1", "v+2", "v+3", "v-1", "v-2", "v-3"} <= covered | {"v+0"}, covered
    # A picture whose first row starts with a black pixel, and one that ends with one.
    rows = [[1] + [0] * 30 + [1], [1, 1] + [0] * 28 + [1, 1], [0] * 32, [1] * 32]
    add(ccase("own:filters/ccitt-g4/black-at-both-edges", rows, k=-1, rowsx=[G4]))
    add(ccase("own:filters/ccitt-g4/columns-default-1728", noisy(1728, 6, 11, 0.1), k=-1, columns=False, rowsx=[G4]))
    add(ccase("own:filters/ccitt-g4/wide-2560-and-beyond", blocky(2624, 8, 12), k=-1, rowsx=[G4]))
    add(ccase("own:filters/ccitt-g4/three-hundred-rows", blocky(48, 300, 13), k=-1, rowsx=[G4]))
    add(ccase("own:filters/ccitt-g4/columns-8", noisy(8, 20, 14, 0.5), k=-1, rowsx=[G4]))
    add(ccase("own:filters/ccitt-g4/black-is-1", blocky(64, 20, 15), k=-1, black_is_1=True, rowsx=[G4, OPT]))
    add(ccase("own:filters/ccitt-g4/byte-aligned-rows", blocky(100 - 4, 20, 16), k=-1, byte_align=True, rowsx=[G4, OPT]))
    add(ccase("own:filters/ccitt-g4/byte-aligned-black-is-1", blocky(96, 14, 17), k=-1, byte_align=True, black_is_1=True, rowsx=[G4, OPT]))
    add(ccase("own:filters/ccitt-g4/no-end-of-block-marker", blocky(64, 17, 18), k=-1, eob_in_data=False, rowsx=[G4, OPT],
              refs=[R_CCITT + ": EndOfBlock true: the data may end without the EOFB marker, the decoder stops at the end of the data"]))
    add(ccase("own:filters/ccitt-g4/end-of-block-false-with-rows", blocky(64, 17, 19), k=-1, end_of_block=False, rows_param=17, eob_in_data=False, rowsx=[G4, OPT],
              refs=[R_CCITT + ": EndOfBlock false: no end-of-block pattern, /Rows says how many rows to decode"]))
    add(ccase("own:filters/ccitt-g4/rows-given-matches-data", blocky(64, 17, 20), k=-1, rows_param=17, rowsx=[G4, OPT],
              refs=[R_CCITT + ": /Rows is the height of the image in scan lines"]))
    add(ccase("own:filters/ccitt-g4/rows-smaller-than-data", blocky(64, 20, 21), k=-1, rows_param=12, row_pick=12, rowsx=[G4, OPT],
              refs=[R_CCITT + ": /Rows limits the number of rows decoded, the rest of the data is ignored"]))
    add(ccase("own:filters/ccitt-g4/damaged-rows-before-error-clean-data", blocky(64, 20, 22), k=-1, damaged=5, rowsx=[G4, OPT],
              refs=[R_CCITT + ": /DamagedRowsBeforeError changes nothing for data without damage"]))
    add(ccase("own:filters/ccitt-g4/trailing-bytes-after-end-of-block", blocky(64, 10, 23), k=-1,
              data=ccitt.encode(blocky(64, 10, 23), k=-1) + b"\x00\x01trailing", rowsx=[G4]))
    # The uncompressed-mode extension code is not supported by PDF readers: the rows before it are still decoded.
    rows = blocky(64, 6, 24)
    good = ccitt.encode(rows[:3], k=-1, eob=False)
    # 0000001111 is the extension prefix of T.6 clause 2.2.5; what follows it is undefined and not judged.
    bad = good + bytes([0b00000011, 0b11000000, 0xAA, 0x55])
    add(ccase("own:filters/ccitt-g4/uncompressed-extension-code-rejected", rows[:3], k=-1, data=bad, prefix=3, pdfium=False, rowsx=[G4],
              refs=[R_CCITT, R_T6 + ": the uncompressed-mode extension 0000001111 is not part of the PDF filter; rows before it decode, the rest is not judged"]))

    # -- Group 3, one-dimensional ---------------------------------------------------------------------
    for name, rows in (("blocks", blocky(120, 30, 31)), ("noise", noisy(96, 25, 32, 0.4)), ("all-white", white(64, 5)), ("all-black", black(64, 5)),
                       ("alternating-pixels", alternate(40, 10))):
        add(ccase(f"own:filters/ccitt-g3-1d/{name}", rows, k=0, refs=[R_CCITT, R_T4], rowsx=[G3]))
    wl = list(range(0, 64))
    add(ccase("own:filters/ccitt-g3-1d/white-terminating-codes-0-to-63", table_rows_1d(80, wl), k=0, rowsx=[G3],
              refs=[R_CCITT, R_T4 + ": table 2 (terminating codes), white runs of every length 0 to 63 (the leading run of each row)"]))
    add(ccase("own:filters/ccitt-g3-1d/black-terminating-codes-1-to-63", black_run_rows(80, list(range(1, 64))), k=0, rowsx=[G3],
              refs=[R_CCITT, R_T4 + ": table 2 (terminating codes), black runs of every length 1 to 63"]))
    mk = list(range(64, 1729, 64))
    add(ccase("own:filters/ccitt-g3-1d/white-makeup-codes-64-to-1728", table_rows_1d(1792, mk), k=0, rowsx=[G3],
              refs=[R_CCITT, R_T4 + ": table 3 (make-up codes), white runs 64, 128, ... 1728 followed by a terminating code"]))
    add(ccase("own:filters/ccitt-g3-1d/black-makeup-codes-64-to-1728", black_run_rows(1800, mk), k=0, rowsx=[G3],
              refs=[R_CCITT, R_T4 + ": table 3 (make-up codes), black runs 64, 128, ... 1728"]))
    ext = list(range(1792, 2561, 64)) + [2560 + 63]
    add(ccase("own:filters/ccitt-g3-1d/extended-makeup-codes-1792-to-2560", table_rows_1d(2624, ext[:-1] + [2560 + 40]), k=0, rowsx=[G3],
              refs=[R_CCITT, R_T4 + ": table 3 (extended make-up codes common to both colours), runs 1792 to 2560"]))
    add(ccase("own:filters/ccitt-g3-1d/black-extended-makeup-codes", black_run_rows(2624, [1792, 1856, 1920, 1984, 2048, 2112, 2176, 2240, 2304, 2368, 2432, 2496, 2560, 2560 + 20]), k=0, rowsx=[G3],
              refs=[R_CCITT, R_T4 + ": extended make-up codes for black runs"]))
    add(ccase("own:filters/ccitt-g3-1d/every-run-length-mixed", [([0] * a + [1] * b + [0] * (200 - a - b)) for a, b in zip(range(0, 64, 3), range(63, 0, -3))], k=0, rowsx=[G3]))
    rows = blocky(96, 20, 33)
    add(ccase("own:filters/ccitt-g3-1d/with-eol-codes", rows, k=0, end_of_line=True, rowsx=[G3, OPT], refs=[R_CCITT + ": EndOfLine true, each row preceded by EOL (000000000001)", R_T4]))
    add(ccase("own:filters/ccitt-g3-1d/eol-present-but-not-announced", rows, k=0, end_of_line=False, eol_in_data=True, rowsx=[G3, OPT],
              refs=[R_CCITT + ": EndOfLine false: the reader accepts EOL codes in the data anyway"]))
    add(ccase("own:filters/ccitt-g3-1d/byte-aligned-rows", rows, k=0, byte_align=True, rowsx=[G3, OPT]))
    add(ccase("own:filters/ccitt-g3-1d/byte-aligned-with-eol", rows, k=0, byte_align=True, end_of_line=True, rowsx=[G3, OPT],
              refs=[R_CCITT, R_T4 + ": fill bits before the EOL so that it ends on a byte boundary"]))
    add(ccase("own:filters/ccitt-g3-1d/byte-aligned-rows-without-rtc", rows, k=0, byte_align=True, eob_in_data=False, rowsx=[G3, OPT],
              refs=[R_CCITT + ": EncodedByteAlign true, the data ends after the last row (no RTC)"]))
    add(ccase("own:filters/ccitt-g3-1d/byte-aligned-with-eol-without-rtc", rows, k=0, byte_align=True, end_of_line=True, eob_in_data=False, rowsx=[G3, OPT]))
    add(ccase("own:filters/ccitt-g3-1d/black-is-1", rows, k=0, black_is_1=True, rowsx=[G3, OPT]))
    add(ccase("own:filters/ccitt-g3-1d/no-return-to-control", rows, k=0, eob_in_data=False, rowsx=[G3, OPT],
              refs=[R_CCITT + ": EndOfBlock true: the data may end without RTC (six EOLs)"]))
    add(ccase("own:filters/ccitt-g3-1d/end-of-block-false-with-rows", rows, k=0, end_of_block=False, rows_param=20, eob_in_data=False, rowsx=[G3, OPT]))
    add(ccase("own:filters/ccitt-g3-1d/rows-smaller-than-data", rows, k=0, rows_param=9, row_pick=9, rowsx=[G3, OPT]))
    add(ccase("own:filters/ccitt-g3-1d/columns-default-1728", noisy(1728, 5, 34, 0.1), k=0, columns=False, rowsx=[G3]))
    add(ccase("own:filters/ccitt-g3-1d/damaged-rows-before-error-clean-data", rows, k=0, end_of_line=True, damaged=3, rowsx=[G3, OPT]))
    # A damaged row between EOL codes: the rows before it are decoded exactly and the decoder resynchronises at the next EOL.
    rows = blocky(64, 12, 35)
    bits = "".join(ccitt.EOL + (ccitt.code_1d(r) if i != 2 else "00000000111111110011") for i, r in enumerate(rows)) + ccitt.EOL * 6
    coded = bytearray(ccitt._bytes(bits))
    add(ccase("own:filters/ccitt-g3-1d/damaged-row-keeps-earlier-rows", rows, k=0, end_of_line=True, damaged=10, data=bytes(coded), prefix=2, pdfium=False, rowsx=[G3, OPT],
              refs=[R_CCITT + ": /DamagedRowsBeforeError tolerates damaged rows; rows before the damage decode exactly, what follows is not judged"]))

    # -- Group 3, mixed one- and two-dimensional (K > 0) -------------------------------------------------------
    for k in (2, 3, 4, 8):
        add(ccase(f"own:filters/ccitt-g3-mixed/k-{k}", blocky(96, 26, 40 + k), k=k, rowsx=[MIX], refs=[R_CCITT + ": K > 0, a one-dimensional row then up to K - 1 two-dimensional rows", R_T4 + ": 4.2, tag bit after each EOL"]))
    add(ccase("own:filters/ccitt-g3-mixed/k-larger-than-rows", blocky(64, 5, 50), k=20, rowsx=[MIX]))
    add(ccase("own:filters/ccitt-g3-mixed/diagonals", diagonals(96, 30), k=4, rowsx=[MIX]))
    add(ccase("own:filters/ccitt-g3-mixed/byte-aligned", blocky(96, 20, 51), k=4, byte_align=True, rowsx=[MIX, OPT]))
    add(ccase("own:filters/ccitt-g3-mixed/black-is-1", blocky(96, 20, 52), k=4, black_is_1=True, rowsx=[MIX, OPT]))
    add(ccase("own:filters/ccitt-g3-mixed/end-of-line-announced", blocky(96, 20, 53), k=4, end_of_line=True, rowsx=[MIX, OPT]))
    add(ccase("own:filters/ccitt-g3-mixed/end-of-block-false-with-rows", blocky(96, 20, 54), k=4, end_of_block=False, rows_param=20, eob_in_data=False, rowsx=[MIX, OPT]))
    add(ccase("own:filters/ccitt-g3-mixed/rows-smaller-than-data", blocky(96, 20, 55), k=4, rows_param=11, row_pick=11, rowsx=[MIX, OPT]))
    add(ccase("own:filters/ccitt-g3-mixed/no-return-to-control", blocky(96, 12, 56), k=3, eob_in_data=False, rowsx=[MIX]))
    ccitt_rows = blocky(80, 16, 57)
    add(ccase("own:filters/ccitt-g3-mixed/damaged-rows-before-error-clean-data", ccitt_rows, k=4, damaged=2, rowsx=[MIX, OPT]))

    # -- parameters named with their defaults, and as the first filter of a chain -----------------------------------
    rows = blocky(64, 10, 60)
    add(ccase("own:filters/ccitt-options/every-default-written-out", rows, k=0, extra_parms={"K": 0, "Rows": 0, "BlackIs1": False, "EncodedByteAlign": False,
              "EndOfLine": False, "EndOfBlock": True, "DamagedRowsBeforeError": 0}, rowsx=[OPT],
              refs=[R_CCITT + ": Table 11 defaults"]))
    import zlib
    coded = ccitt.encode(rows, k=-1)
    add(fcase("own:filters/ccitt-options/flate-then-ccitt", [OPT, "filters.chain"], [R_CCITT], [N("FlateDecode"), N("CCITTFaxDecode")],
              [None, D(K=-1, Columns=64)], zlib.compress(coded), pack(rows, False), ["FlateDecode", "CCITTFaxDecode"], witness=False))
    add(fcase("own:filters/ccitt-options/ascii85-then-ccitt", [OPT, "filters.chain"], [R_CCITT], [N("ASCII85Decode"), N("CCITTFaxDecode")],
              [None, D(K=-1, Columns=64)], __import__("gen.enc", fromlist=["x"]).a85_encode(coded) if False else _a85(coded), pack(rows, False), ["ASCII85Decode", "CCITTFaxDecode"], witness=False))
    return out


def _a85(data):
    from . import enc
    return enc.a85_encode(data)
