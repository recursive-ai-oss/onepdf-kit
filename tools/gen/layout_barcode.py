"""Barcode cases of the `layout` suite (feature rows `layoutmedia.qr`, `.code128`, `.ean`, `.code39`, `.barcode.size`,
`.barcode.style`, `.barcode.errors`).

Expectations come from the symbology standards: QR Code ISO/IEC 18004 (sizes, capacities of versions 1 and 2, format
information, mask penalties), EAN/UPC ISO/IEC 15420 (the L, G and R code tables, the parity table of the first digit, guard
bars), Code 128 ISO/IEC 15417 (11 modules per symbol character, 13 for the stop), Code 39 ISO/IEC 16388 (1:3 bars, 15 modules
per character and one between). The kit's judge also decodes each page with an independent reader (docs/suite-layout.md).
"""

from __future__ import annotations

from .layout_common import *  # noqa: F401,F403
from .layout_common import COL, N, ROW, T, doc, item, page, text
from .layout_dyn import mcase

DREF = "onepdf-csharp docs/layout.md, Barcodes"
R_QR = [f"{DREF}: QR Code (ISO/IEC 18004), versions 1 to 40, levels L, M, Q and H, the smallest version that holds the data"]
R_C128 = [f"{DREF}: Code 128 (ISO/IEC 15417) with the fewest symbol characters; GS1-128 with application identifiers"]
R_EAN = [f"{DREF}: EAN-13, EAN-8, UPC-A (ISO/IEC 15420); the check digit is added or verified; guard bars run lower"]
R_C39 = [f"{DREF}: Code 39 (ISO/IEC 16388), 1:3 narrow to wide, start and stop added, optional modulo-43 check"]
R_SIZE = [f"{DREF}: size is measured in modules, never rounded; the quiet zone is part of the box"]

L_CODE = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"]
R_CODE = ["".join("1" if c == "0" else "0" for c in x) for x in L_CODE]
G_CODE = [x[::-1] for x in R_CODE]
PARITY = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]


def ean_check(digits: str, upc_like: bool) -> str:
    """Check digit: weights 3 and 1 from the right of the data (ISO/IEC 15420 / GS1 General Specifications 7.9.1)."""
    s = sum(int(d) * (3 if (len(digits) - i) % 2 == 1 else 1) for i, d in enumerate(digits))
    return str((10 - s % 10) % 10)


def ean13_pattern(d13: str) -> str:
    par = PARITY[int(d13[0])]
    left = "".join((L_CODE if p == "L" else G_CODE)[int(c)] for p, c in zip(par, d13[1:7]))
    right = "".join(R_CODE[int(c)] for c in d13[7:])
    return "101" + left + "01010" + right + "101"


def ean8_pattern(d8: str) -> str:
    return "101" + "".join(L_CODE[int(c)] for c in d8[:4]) + "01010" + "".join(R_CODE[int(c)] for c in d8[4:]) + "101"


def code128_symbols(data: list) -> int:
    """Fewest symbol characters: start, data, switches and shifts, check and stop. Items are character codes or "F" for FNC1."""
    return _code128_dp(data)


def _code128_dp(data: list) -> int:
    INF = 10 ** 9
    n = len(data)
    dp = [[INF] * 3 for _ in range(n + 1)]
    dp[0] = [1, 1, 1]
    for i in range(n + 1):
        for s in range(3):
            for t in range(3):
                if t != s:
                    dp[i][t] = min(dp[i][t], dp[i][s] + 1)
        if i == n:
            break
        c = data[i]
        for s in range(3):
            cur = dp[i][s]
            if cur >= INF:
                continue
            if c == "F":
                dp[i + 1][s] = min(dp[i + 1][s], cur + 1)
            elif s == 2:
                if i + 1 < n and data[i + 1] != "F" and 48 <= c <= 57 and 48 <= data[i + 1] <= 57:
                    dp[i + 2][s] = min(dp[i + 2][s], cur + 1)
            else:
                ok = (0 <= c <= 95) if s == 0 else (32 <= c <= 127)
                other = (32 <= c <= 127) if s == 0 else (0 <= c <= 95)
                if ok:
                    dp[i + 1][s] = min(dp[i + 1][s], cur + 1)
                elif other:
                    dp[i + 1][s] = min(dp[i + 1][s], cur + 2)
    return min(dp[n]) + 2        # the check character and the stop character


def code128_modules(data: list) -> int:
    return 11 * (code128_symbols(data) - 1) + 13


C39 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. $/+%"


def code39_modules(value: str, check: bool) -> int:
    n = len(value) + 2 + (1 if check else 0)
    return 15 * n + (n - 1)


def code39_check(value: str) -> str:
    return C39[sum(C39.index(c) for c in value) % 43]


def bc(sym, value, calls=(), **kw):
    """A barcode node: `sym` is a symbology name ("qr" uses QrCode)."""
    c = [list(x) if isinstance(x, (list, tuple)) else [x] for x in calls]
    if sym == "qr":
        return N(qr={"value": value, "calls": c}, **kw)
    return N(barcode={"symbology": sym, "value": value, "calls": c}, **kw)


def barcode_checks(sym, value, m, **kw):
    d = {"sym": sym, "value": value, "module": m}
    d.update(kw)
    return {"barcode": d}


def one(path, rows, refs, node, checks, w=200, h=200, **kw):
    return mcase(path, rows, refs, doc([page(COL(node), w, h, 0)]), checks, pages=1, **kw)


def cases():
    return qr_cases() + code128_cases() + ean_cases() + code39_cases() + size_cases() + style_cases() + error_cases()


# -- QR Code ------------------------------------------------------------------------------------------------------------

def qr_cases():
    out = []
    rows = "layoutmedia.qr"
    W = 400
    # Version selection by the capacities of ISO/IEC 18004 Table 7 (versions 1 and 2): numeric, alphanumeric and byte segments.
    cap = {"L": (41, 25, 17, 77, 47, 32), "M": (34, 20, 14, 63, 38, 26), "Q": (27, 16, 11, 48, 29, 20), "H": (17, 10, 7, 34, 20, 14)}
    lvl = {"L": "low", "M": "medium", "Q": "quartile", "H": "high"}
    for ec, (n1, a1, b1, n2, a2, b2) in cap.items():
        for kind, v1, v2, gen in (("numeric", n1, n2, lambda n: ("0123456789" * 9)[:n]),
                                  ("alphanumeric", a1, a2, lambda n: ("ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:" * 3)[:n]),
                                  ("byte", b1, b2, lambda n: ("abcdefghijklmnopqrstuvwxyz" * 2)[:n])):
            for ver, ln in ((1, v1), (2, v1 + 1)):
                val = gen(ln)
                out.append(one(f"media/qr/capacity/{ec.lower()}-{kind}-{ln}", rows, R_QR + [f"ISO/IEC 18004 Table 7: version 1-{ec} holds {v1} {kind} characters, version 2-{ec} {v2}"],
                               bc("qr", val, [("error_correction", lvl[ec]), ("module_size", 3)]),
                               [barcode_checks("qr", val, 3.0, version=ver, ec=ec, quiet=[4, 4], format="QRCode")], w=W, h=W))
    # Every mask is reachable: many different data, each judged against the penalty scores of all eight masks.
    samples = ["https://example.com/invoice/1042", "HELLO WORLD", "0123456789012345678901234567890123456789", "The quick brown fox jumps over the lazy dog",
               "ISO/IEC 18004:2015", "A", "Zażółć gęślą jaźń \u65e5\u672c\u8a9e", "BEGIN:VCARD\nVERSION:3.0\nN:Doe;Jane\nEND:VCARD", "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "1234567890ABCDEFGH", "x" * 120, "0" * 300]
    for i, val in enumerate(samples):
        for ec in "LMQH" if i < 4 else "M":
            out.append(one(f"media/qr/masks/sample-{i:02d}-{ec.lower()}", "layoutmedia.qr", R_QR + ["ISO/IEC 18004 7.8.3: all eight masks are scored and the lowest penalty wins (the first on a tie)"],
                           bc("qr", val, [("error_correction", lvl[ec]), ("module_size", 2)]),
                           [barcode_checks("qr", val, 2.0, ec=ec, mask_score=True, format="QRCode")], w=W, h=W))
    # Versions: Version(n) is exact, MinVersion raises the smallest, MaxVersion bounds it.
    out.append(one("media/qr/version/exact", rows, R_QR + [f"{DREF}: Version(n) uses exactly this version"], bc("qr", "AB", [("version", 5), ("module_size", 2)]),
                   [barcode_checks("qr", "AB", 2.0, version=5)], w=W, h=W))
    out.append(one("media/qr/version/forty", rows, R_QR, bc("qr", "AB", [("version", 40), ("module_size", 2)]),
                   [barcode_checks("qr", "AB", 2.0, version=40, mask_score=True)], w=400, h=400))
    out.append(one("media/qr/version/min-version-raises-the-smallest", rows, R_QR, bc("qr", "AB", [("min_version", 3), ("module_size", 2)]),
                   [barcode_checks("qr", "AB", 2.0, version=3)], w=W, h=W))
    out.append(one("media/qr/version/min-version-below-what-the-data-needs", rows, R_QR + ["MinVersion: a larger version is chosen if the data needs it"], bc("qr", "a" * 15, [("min_version", 1), ("module_size", 2)]),
                   [barcode_checks("qr", "a" * 15, 2.0, version=2)], w=W, h=W))
    out.append(one("media/qr/version/max-version-that-suffices", rows, R_QR, bc("qr", "a" * 15, [("max_version", 2), ("module_size", 2)]),
                   [barcode_checks("qr", "a" * 15, 2.0, version=2)], w=W, h=W))
    out.append(one("media/qr/version/max-version-too-small", "layoutmedia.barcode.errors", R_QR + [f"{DREF}: Errors: a QR version too small raises PdfBarcodeException"], bc("qr", "a" * 15, [("max_version", 1)]), [], status="error"))
    out.append(one("media/qr/version/exact-version-too-small", "layoutmedia.barcode.errors", R_QR, bc("qr", "a" * 40, [("version", 1)]), [], status="error"))
    out.append(one("media/qr/version/data-fills-version-40-low", rows, R_QR + ["ISO/IEC 18004 Table 7: version 40-L holds 7089 numeric characters, 40-H 3057"],
                   bc("qr", "7" * 7089, [("error_correction", "low"), ("module_size", 2)]), [barcode_checks("qr", "7" * 7089, 2.0, version=40, ec="L", mask_score=False)], w=400, h=400))
    out.append(one("media/qr/version/too-much-data", "layoutmedia.barcode.errors", R_QR + [f"{DREF}: Errors: too much data raises PdfBarcodeException"],
                   bc("qr", "7" * 7090, [("error_correction", "low")]), [], status="error"))
    out.append(one("media/qr/version/too-much-data-at-high", "layoutmedia.barcode.errors", R_QR, bc("qr", "7" * 3058, [("error_correction", "high")]), [], status="error"))
    # Character sets.
    out.append(one("media/qr/charset/utf8-default", rows, R_QR, bc("qr", "caf\u00e9 \u00fcber", [("module_size", 3)]), [barcode_checks("qr", "caf\u00e9 \u00fcber", 3.0)], w=W, h=W))
    out.append(one("media/qr/charset/utf8-with-eci", rows, R_QR + ["ISO/IEC 18004 7.4.2: ECI 26 announces UTF-8"], bc("qr", "caf\u00e9 \u00fcber", [("character_set", "utf8_with_eci"), ("module_size", 3)]),
                   [barcode_checks("qr", "caf\u00e9 \u00fcber", 3.0)], w=W, h=W))
    out.append(one("media/qr/charset/latin1", rows, R_QR, bc("qr", "caf\u00e9 \u00fcber", [("character_set", "latin1"), ("module_size", 3)]), [barcode_checks("qr", "caf\u00e9 \u00fcber", 3.0)], w=W, h=W))
    out.append(one("media/qr/charset/latin1-is-smaller-than-utf8", rows, R_QR + ["ISO 8859-1 uses one byte for a character above U+007F where UTF-8 uses two: 13 such characters fit version 1-M as Latin-1 only"],
                   bc("qr", "\u00e9" * 13, [("character_set", "latin1"), ("module_size", 3)]), [barcode_checks("qr", "\u00e9" * 13, 3.0, version=1, decoded_bytes_hex="e9" * 13)], w=W, h=W))
    out.append(one("media/qr/charset/utf8-needs-more-room", rows, R_QR, bc("qr", "\u00e9" * 13, [("module_size", 3)]), [barcode_checks("qr", "\u00e9" * 13, 3.0, version=2)], w=W, h=W))
    out.append(one("media/qr/charset/eci-header-costs-twelve-bits", rows, R_QR + ["ISO/IEC 18004 Table 2 and 7.4.2: the ECI header is 4 + 8 bits; 14 bytes fill version 1-M exactly, so with the header the symbol needs version 2"],
                   bc("qr", "a" * 14, [("character_set", "utf8_with_eci"), ("module_size", 3)]), [barcode_checks("qr", "a" * 14, 3.0, version=2)], w=W, h=W))
    out.append(one("media/qr/charset/no-eci-header-fits-version-1", rows, R_QR, bc("qr", "a" * 14, [("module_size", 3)]), [barcode_checks("qr", "a" * 14, 3.0, version=1)], w=W, h=W))
    out.append(one("media/qr/charset/latin1-refuses-what-it-cannot-encode", "layoutmedia.barcode.errors", R_QR + [f"{DREF}: Latin-1: a character above U+00FF cannot be encoded"],
                   bc("qr", "\u65e5\u672c", [("character_set", "latin1")]), [], status="error"))
    return out


# -- Code 128 ---------------------------------------------------------------------------------------------------------------

def code128_cases():
    out = []
    rows = "layoutmedia.code128"
    vals = ["ORDER-2041", "Order-2041", "1234567890", "12345", "A1234567", "abc", "ABC\tdef", "AB\x01CD", "123456abcdef", "a12345678b", "0123456789abc9876"]
    for i, v in enumerate(vals):
        data = [ord(c) for c in v]
        mods = code128_modules(data)
        m = 1.0
        out.append(one(f"media/code128/value-{i:02d}", rows, R_C128 + ["ISO/IEC 15417: code sets A, B and C; SHIFT and CODE switches; 11 modules per symbol character, the stop 13"],
                       bc("code128", v, [("module_size", m), ("bar_height", 30)]),
                       [barcode_checks("code128", v, m, modules=mods, quiet=[10, 10], bar_height=30.0, format="Code128")], w=300))
    # GS1-128: AIs in parentheses, FNC1 first and after variable-length data that is not last.
    g = "(01)09501101530003(17)150119(10)AB-123"
    flat = [ord(c) for c in "01095011015300031715011910AB-123"]
    out.append(one("media/code128/gs1-128", rows, R_C128 + ["GS1 General Specifications: FNC1 after the start character; AI 01 has 14 digits, 17 has 6, 10 is variable and last"],
                   bc("gs1128", g, [("module_size", 1), ("bar_height", 30)]),
                   [barcode_checks("gs1128", g, 1.0, modules=code128_modules(["F"] + flat), bar_height=30.0, decoded=g, sid="]C1")], w=300))
    g2 = "(10)ABC123(21)XYZ789"
    flat2 = [ord(c) for c in "10ABC123"] + ["F"] + [ord(c) for c in "21XYZ789"]
    out.append(one("media/code128/gs1-128-fnc1-after-a-variable-length-field", rows, R_C128, bc("gs1128", g2, [("module_size", 1), ("bar_height", 30)]),
                   [barcode_checks("gs1128", g2, 1.0, modules=code128_modules(["F"] + flat2), bar_height=30.0, decoded=g2, sid="]C1")], w=300))
    out.append(one("media/code128/gs1-128-fixed-length-check", "layoutmedia.barcode.errors", R_C128 + [f"{DREF}: the lengths of the fixed-length identifiers are checked"],
                   bc("gs1128", "(01)123(17)150119", []), [], status="error"))
    out.append(one("media/code128/characters-above-127-are-refused", "layoutmedia.barcode.errors", R_C128 + [f"{DREF}: Code 128 characters 0 to 127; FNC4 is not supported"], bc("code128", "caf\u00e9", []), [], status="error"))
    out.append(one("media/code128/empty-value-is-refused", "layoutmedia.barcode.errors", R_C128, bc("code128", "", []), [], status="error"))
    return out


# -- EAN and UPC ------------------------------------------------------------------------------------------------------------

def ean_cases():
    out = []
    rows = "layoutmedia.ean"
    m = 1.5
    for d12 in ("400638133393", "590123412345", "978020137962", "000000000000", "123456789012"):
        full = d12 + ean_check(d12, False)
        for given, how in ((d12, "check-added"), (full, "check-verified")):
            out.append(one(f"media/ean/ean13-{d12}-{how}", rows, R_EAN + ["ISO/IEC 15420: parity of digits 2 to 7 from the first digit, L, G and R codes, 101 / 01010 / 101 guards"],
                           bc("ean13", given, [("module_size", m), ("bar_height", 40)]),
                           [barcode_checks("ean13", given, m, modules=95, pattern=ean13_pattern(full), quiet=[11, 7], bar_height=40.0, guards="ean", decoded=full, format="EAN13",
                                           hr={"digits": full, "size": 9.0, "groups": [(1, 7, 3, 45), (7, 13, 50, 92)]})], w=300))
    for d7 in ("9638507", "0000000", "5512345"):
        full = d7 + ean_check(d7, True)
        for given, how in ((d7, "check-added"), (full, "check-verified")):
            out.append(one(f"media/ean/ean8-{d7}-{how}", rows, R_EAN, bc("ean8", given, [("module_size", m), ("bar_height", 40)]),
                           [barcode_checks("ean8", given, m, modules=67, pattern=ean8_pattern(full), quiet=[7, 7], bar_height=40.0, guards="ean", decoded=full, format="EAN8",
                                           hr={"digits": full, "size": 9.0, "groups": [(0, 4, 3, 31), (4, 8, 36, 64)]})], w=300))
    for d11 in ("03600029145", "01234567890", "12345678901"):
        full = d11 + ean_check(d11, True)
        for given, how in ((d11, "check-added"), (full, "check-verified")):
            out.append(one(f"media/ean/upca-{d11}-{how}", rows, R_EAN + ["ISO/IEC 15420: UPC-A is EAN-13 with a leading zero; the number system and check digits stand outside the bars"],
                           bc("upca", given, [("module_size", m), ("bar_height", 40)]),
                           [barcode_checks("upca", given, m, modules=95, pattern=ean13_pattern("0" + full), quiet=[9, 9], bar_height=40.0, guards="upc", decoded="0" + full,
                                           hr={"digits": full, "size": 9.0})], w=300))
    out.append(one("media/ean/human-readable-text-can-be-turned-off", rows, R_EAN + [f"{DREF}: HumanReadableText (on by default for EAN and UPC) or turned off"],
                   bc("ean13", "4006381333931", [("module_size", 1.5), ("bar_height", 40), ("human_readable_text", False)]),
                   [barcode_checks("ean13", "4006381333931", 1.5, modules=95, pattern=ean13_pattern("4006381333931"), quiet=[11, 7], bar_height=40.0, guards="ean"), {"absent": {"tokens": ["4006381333931", "006381"]}}], w=300))
    for bad, why in (("4006381333930", "wrong-check-digit-ean13"), ("40063813339", "wrong-length-ean13"), ("40063813339a", "non-digit-ean13")):
        out.append(one(f"media/ean/refused-{why}", "layoutmedia.barcode.errors", R_EAN + [f"{DREF}: a wrong length or check digit raises PdfBarcodeException"], bc("ean13", bad, []), [], status="error"))
    out.append(one("media/ean/refused-wrong-check-digit-ean8", "layoutmedia.barcode.errors", R_EAN, bc("ean8", "96385070", []), [], status="error"))
    out.append(one("media/ean/refused-wrong-check-digit-upca", "layoutmedia.barcode.errors", R_EAN, bc("upca", "036000291450", []), [], status="error"))
    out.append(one("media/ean/refused-wrong-length-upca", "layoutmedia.barcode.errors", R_EAN, bc("upca", "0360002914", []), [], status="error"))
    return out


# -- Code 39 ----------------------------------------------------------------------------------------------------------------

def code39_cases():
    out = []
    rows = "layoutmedia.code39"
    for v in ("HELLO", "CODE 39", "A-B.C $/+%", "0123456789"):
        mods = code39_modules(v, False)
        out.append(one(f"media/code39/plain-{v.replace(' ', '_').replace('/', 's').replace('$', 'd').replace('%', 'p').replace('+', 'a')}", rows, R_C39,
                       bc("code39", v, [("module_size", 1), ("bar_height", 30)]),
                       [barcode_checks("code39", v, 1.0, modules=mods, quiet=[10, 10], bar_height=30.0, format="Code39", decoded=v)], w=400))
        chk = v + code39_check(v)
        out.append(one(f"media/code39/check-digit-{v.replace(' ', '_').replace('/', 's').replace('$', 'd').replace('%', 'p').replace('+', 'a')}", rows, R_C39 + ["ISO/IEC 16388: the optional check character is the sum of the character values modulo 43"],
                       bc("code39", v, [("module_size", 1), ("bar_height", 30), ("code39_check_digit", True)]),
                       [barcode_checks("code39", v, 1.0, modules=code39_modules(v, True), quiet=[10, 10], bar_height=30.0, format="Code39", decoded=chk)], w=400))
    out.append(one("media/code39/check-digit-false-adds-none", rows, R_C39, bc("code39", "HELLO", [("module_size", 1), ("bar_height", 30), ("code39_check_digit", False)]),
                   [barcode_checks("code39", "HELLO", 1.0, modules=code39_modules("HELLO", False), bar_height=30.0, decoded="HELLO")], w=400))
    for bad, why in (("hello", "lowercase"), ("AB*C", "star"), ("caf\u00e9", "non-ascii")):
        out.append(one(f"media/code39/refused-{why}", "layoutmedia.barcode.errors", R_C39 + [f"{DREF}: Errors: a character the symbology cannot encode raises PdfBarcodeException"], bc("code39", bad, []), [], status="error"))
    return out


# -- size, style, errors ----------------------------------------------------------------------------------------------------

def size_cases():
    out = []
    rows = "layoutmedia.barcode.size"
    out.append(one("media/size/module-size-default-qr-is-two", rows, R_SIZE, bc("qr", "HELLO"), [barcode_checks("qr", "HELLO", 2.0, version=1)], w=300, h=300))
    out.append(one("media/size/module-size-default-linear-is-one", rows, R_SIZE, bc("code128", "HELLO", [("bar_height", 20)]),
                   [barcode_checks("code128", "HELLO", 1.0, modules=code128_modules([ord(c) for c in "HELLO"]), bar_height=20.0)], w=300))
    out.append(one("media/size/module-size-is-never-rounded", rows, R_SIZE, bc("qr", "HELLO", [("module_size", 2.37)]), [barcode_checks("qr", "HELLO", 2.37, version=1)], w=300, h=300))
    out.append(one("media/size/linear-module-size-three", rows, R_SIZE, bc("code39", "AB", [("module_size", 3), ("bar_height", 20)]),
                   [barcode_checks("code39", "AB", 3.0, modules=code39_modules("AB", False), bar_height=20.0, quiet=[10, 10])], w=400))
    # Contain: the largest module size at which the symbol, quiet zone included, fits the width (and for QR the height).
    for w, h in ((100, 300), (300, 100), (100, 100), (250, 250)):
        mod = min(w, h) / 29
        out.append(one(f"media/size/qr-contain-{w}x{h}", rows, R_SIZE, bc("qr", "HELLO", [("contain",)], decorate=[("width", w), ("height", h)]),
                       [barcode_checks("qr", "HELLO", mod, version=1)], w=300, h=300))
    n = code39_modules("AB", False) + 20
    out.append(one("media/size/linear-contain-takes-the-width", rows, R_SIZE, bc("code39", "AB", [("contain",), ("bar_height", 20)], decorate=[("width", 300)]),
                   [barcode_checks("code39", "AB", 300 / n, modules=code39_modules("AB", False), bar_height=20.0)], w=400))
    out.append(one("media/size/contain-is-ignored-when-a-module-size-is-set", rows, R_SIZE + ["Barcode.Contain: ignored when ModuleSize is set"],
                   bc("code39", "AB", [("contain",), ("module_size", 2), ("bar_height", 20)], decorate=[("width", 300)]),
                   [barcode_checks("code39", "AB", 2.0, modules=code39_modules("AB", False), bar_height=20.0)], w=400))
    out.append(one("media/size/linear-bar-height-in-points", rows, R_SIZE, bc("code39", "AB", [("module_size", 1), ("bar_height", 55)]),
                   [barcode_checks("code39", "AB", 1.0, modules=code39_modules("AB", False), bar_height=55.0)], w=400))
    out.append(one("media/size/linear-bar-height-default-is-forty-modules", rows, R_SIZE, bc("code39", "AB", [("module_size", 1.5)]),
                   [barcode_checks("code39", "AB", 1.5, modules=code39_modules("AB", False), bar_height=60.0)], w=400))
    out.append(one("media/size/too-wide-is-shrunk-with-a-note", rows, R_SIZE + [f"{DREF}: a symbol too wide or tall for its space is shrunk to fit, with a note"],
                   bc("code39", "ABCDEFGHIJ", [("module_size", 3), ("bar_height", 20)]),
                   [{"diagnostic": {"contains": ""}}, barcode_checks("code39", "ABCDEFGHIJ", 200 / (code39_modules("ABCDEFGHIJ", False) + 20), modules=code39_modules("ABCDEFGHIJ", False))], w=200))
    # Quiet zones: the standard's, overridden on every side, and zero.
    std = {"qr": 4, "code128": 10, "code39": 10}
    out.append(one("media/size/quiet-zone-override-qr", rows, R_SIZE + [f"{DREF}: QuietZone(modules) overrides it on every side"], bc("qr", "HELLO", [("module_size", 3), ("quiet_zone", 7)]),
                   [barcode_checks("qr", "HELLO", 3.0, version=1, quiet=[7, 7])], w=300, h=300))
    out.append(one("media/size/quiet-zone-zero-qr", rows, R_SIZE, bc("qr", "HELLO", [("module_size", 3), ("quiet_zone", 0)]), [barcode_checks("qr", "HELLO", 3.0, version=1, quiet=[0, 0])], w=300, h=300))
    for sym, v in (("code128", "AB"), ("code39", "AB")):
        mods = code128_modules([65, 66]) if sym == "code128" else code39_modules("AB", False)
        out.append(one(f"media/size/quiet-zone-override-{sym}", rows, R_SIZE, bc(sym, v, [("module_size", 2), ("quiet_zone", 3), ("bar_height", 20)]),
                       [barcode_checks(sym, v, 2.0, modules=mods, quiet=[3, 3], bar_height=20.0)], w=400))
        out.append(one(f"media/size/quiet-zone-zero-{sym}", rows, R_SIZE, bc(sym, v, [("module_size", 2), ("quiet_zone", 0), ("bar_height", 20)]),
                       [barcode_checks(sym, v, 2.0, modules=mods, quiet=[0, 0], bar_height=20.0)], w=400))
    # The box is the symbol and its quiet zone: a following item starts at the box's right edge.
    for sym, v, mods, q in (("code39", "AB", code39_modules("AB", False), 10), ("code128", "AB", code128_modules([65, 66]), 10), ("ean13", "4006381333931", 95, 18), ("qr", "HELLO", 21, 8)):
        wbox = {"qr": 29, "ean13": 113}.get(sym, mods + 20) * 2.0
        node = ROW(item(bc(sym, v, [("module_size", 2), ("bar_height", 20)])), item(T("|", 10)))
        out.append(mcase(f"media/size/box-includes-the-quiet-zone-{sym}", rows, R_SIZE + ["the margin the standard requires is part of the element's box: 4 modules for QR, 10 for Code 128 and Code 39, 11 left and 7 right for EAN-13"],
                         doc([page(node, 400, 400, 0)]), [{"text": {"text": "|", "x0": wbox, "run": True}}], pages=1))
    return out


def style_cases():
    out = []
    rows = "layoutmedia.barcode.style"
    R = [f"{DREF}: Colors(foreground, background): bars and text, and an optional fill for the whole box"]
    mods = code39_modules("AB", False)
    wbox = (mods + 20) * 2.0
    out.append(one("media/style/foreground-colour-qr", rows, R, bc("qr", "HELLO", [("module_size", 3), ("colors", "#cc0000")]), [barcode_checks("qr", "HELLO", 3.0, fg="#cc0000", version=1, witness=False)], w=300, h=300))
    out.append(one("media/style/foreground-and-background-linear", rows, R, bc("code39", "AB", [("module_size", 2), ("bar_height", 20), ("colors", "#003366", "#ffffcc")]),
                   [barcode_checks("code39", "AB", 2.0, fg="#003366", bg="#ffffcc", box=[0, 0, wbox, 20], modules=mods, bar_height=20.0, witness=False)], w=400))
    out.append(one("media/style/background-covers-the-quiet-zone-qr", rows, R, bc("qr", "HELLO", [("module_size", 3), ("colors", "#000000", "#e0e0ff")]),
                   [barcode_checks("qr", "HELLO", 3.0, bg="#e0e0ff", box=[0, 0, 87, 87], version=1)], w=300, h=300))
    out.append(one("media/style/no-background-paints-nothing", rows, R + ["Barcode.Background: null, the default, paints nothing, so the page shows through"], bc("qr", "HELLO", [("module_size", 3)]),
                   [barcode_checks("qr", "HELLO", 3.0, bg=None, version=1), {"area": {"color": "#ffffff", "value": 0.0, "abs": 0.001}}], w=300, h=300))
    # Human-readable text: Code 128 and Code 39 off by default; on sets the characters centred under the bars.
    out.append(one("media/style/human-readable-text-code128", rows, R + [f"{DREF}: HumanReadableText sets the encoded characters under a linear symbol (off by default for others); 9 pt default"],
                   bc("code128", "HELLO-42", [("module_size", 1.5), ("bar_height", 30), ("human_readable_text",)]),
                   [barcode_checks("code128", "HELLO-42", 1.5, modules=code128_modules([ord(c) for c in "HELLO-42"]), bar_height=30.0, hr={"digits": "HELLO-42", "size": 9.0})], w=300))
    out.append(one("media/style/human-readable-text-off-by-default", rows, R, bc("code128", "HELLO-42", [("module_size", 1.5), ("bar_height", 30)]),
                   [{"absent": {"tokens": ["HELLO"]}}, barcode_checks("code128", "HELLO-42", 1.5, bar_height=30.0)], w=300))
    out.append(one("media/style/text-font-size", rows, R, bc("code128", "HELLO-42", [("module_size", 1.5), ("bar_height", 30), ("human_readable_text",), ("text_font", "Kit Mono", 7)]),
                   [barcode_checks("code128", "HELLO-42", 1.5, bar_height=30.0, hr={"digits": "HELLO-42", "size": 7.0})], w=300))
    out.append(one("media/style/text-colour-is-the-foreground", rows, R, bc("code128", "HELLO-42", [("module_size", 1.5), ("bar_height", 30), ("human_readable_text",), ("colors", "#0044aa")]),
                   [barcode_checks("code128", "HELLO-42", 1.5, fg="#0044aa", bar_height=30.0, hr={"digits": "HELLO-42", "size": 9.0, "color": "#0044aa"}, witness=False)], w=300))
    out.append(one("media/style/text-shrinks-to-fit-under-the-bars", rows, R + [f"{DREF}: the size shrinks, for all groups alike, when the digits would not fit under the bars"],
                   bc("ean8", "96385074", [("module_size", 0.4), ("bar_height", 20), ("text_font", "Kit Mono", 12)]),
                   [{"text": {"size": 12, "count": 0, "run": True}}]))
    # Element properties: Foreground, Background, TextSize, FontName and Weight on the Barcode element itself.
    el = lambda props: N(element={"class": "Barcode", "props": props})  # noqa: E731
    out.append(one("media/style/element-properties", rows, R, el({"symbology": "code128", "value": "HELLO-42", "module_size": 1.5, "bar_height": 30, "human_readable_text": True,
                                                                  "foreground": "#aa3300", "background": "#eeeeee", "text_size": 8, "font_name": "Kit Mono", "weight": 700}),
                   [barcode_checks("code128", "HELLO-42", 1.5, fg="#aa3300", bg="#eeeeee", bar_height=30.0, hr={"digits": "HELLO-42", "size": 8.0, "color": "#aa3300"}, witness=False),
                    {"text": {"text": "HELLO-42", "font_contains": "Bold", "run": True}}], w=300))
    out.append(one("media/style/element-properties-qr", rows, R + [f"{DREF}: Element classes: Barcode (properties for everything above) can be put into a slot with slot.Element"],
                   el({"symbology": "qr_code", "value": "HELLO", "error_correction": "high", "min_version": 2, "module_size": 2.5, "quiet_zone": 5}),
                   [barcode_checks("qr", "HELLO", 2.5, version=2, ec="H", quiet=[5, 5])], w=300, h=300))
    return out


def error_cases():
    out = []
    R = [f"{DREF}: Errors: a character the symbology cannot encode, a wrong length or check digit, a QR version too small, or too much data raise PdfBarcodeException"]
    out.append(one("media/errors/the-message-names-the-symbology", "layoutmedia.barcode.errors", R, bc("ean13", "123", []), [], status="error", extra_expect={"error_contains": "EAN"}))
    out.append(one("media/errors/an-error-is-raised-when-the-document-is-laid-out-not-per-pixel", "layoutmedia.barcode.errors", R,
                   bc("code39", "bad value", []), [], status="error"))
    out.append(one("media/errors/nothing-partial-is-written", "layoutmedia.barcode.errors", R + ["the error is raised for the whole document: no symbol that does not read is drawn"],
                   bc("code128", "caf\u00e9", []), [], status="error"))
    return out
