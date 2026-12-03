"""The `barcode` check of the `layout_media` judge.

A barcode is read back from the page: its dark rectangles become a module grid (QR Code) or a bar and space string
(linear symbologies). What is judged, from the symbology standards:

  QR Code (ISO/IEC 18004)   size 17 + 4 x version modules; the quiet zone; finder and timing patterns (7.3); the two copies of
                            the format information (7.9) agree and name the level and the mask the case expects; the chosen mask
                            has the lowest penalty of the eight (7.8.3: runs, 2x2 blocks, 1:1:3:1:1 patterns, dark share).
  EAN-13, EAN-8, UPC-A      the 95 or 67 modules from the L, G and R code tables and the parity table of ISO/IEC 15420, guard bars
                            lower than the others, the digits under the bars.
  Code 128, Code 39         the symbol's width in modules (ISO/IEC 15417: 11 per symbol character and 2 more for the stop; ISO/IEC
                            16388: 15 per character and 1 between), bar height, quiet zone.

Every symbol is also rendered with pdfium and decoded by an independent decoder (tools/onepdf_kit/barcodewitness.py, ZXing-C++);
the decoded text must be the value the symbol was asked to carry.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TOL = 0.02


def _cache() -> Path:
    return Path(os.environ.get("KIT_CACHE") or ROOT / "out" / "cache")


def decode_with_witness(pdf: bytes, page: int, scale: float) -> list:
    py = _cache() / "venv" / "bin" / "python"
    if not py.exists():
        raise RuntimeError(f"the barcode witness needs {py} (tools/fetch-tools.sh installs pdfium and ZXing-C++ there)")
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d:
        p = Path(d) / "page.pdf"
        p.write_bytes(pdf)
        r = subprocess.run([str(py), str(ROOT / "tools" / "onepdf_kit" / "barcodewitness.py"), str(p), str(page), str(scale)],
                           capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError("the barcode witness failed: " + r.stderr[-400:])
    return json.loads(r.stdout)


# -- rectangles -------------------------------------------------------------------------------------------------------


def dark_rects(page, color) -> list:
    out = []
    for it in page.items:
        if it["op"] not in ("fill", "fillstroke") or it.get("color") != color:
            continue
        for sp in it.get("polys", []):
            if len(sp) < 4:
                continue
            xs = [p[0] for p in sp]
            ys = [p[1] for p in sp]
            b = (min(xs), min(ys), max(xs), max(ys))
            area = (b[2] - b[0]) * (b[3] - b[1])
            poly_area = abs(sum(sp[i][0] * sp[(i + 1) % len(sp)][1] - sp[(i + 1) % len(sp)][0] * sp[i][1] for i in range(len(sp)))) / 2
            if area > 0 and abs(area - poly_area) <= 1e-6 * max(area, 1):
                out.append(b)
    return out


def _close(a, b, tol=TOL):
    return abs(a - b) <= tol


# -- QR Code ------------------------------------------------------------------------------------------------------------

EC_BITS = {"L": 1, "M": 0, "Q": 3, "H": 2}


def _format_word(ec: str, mask: int) -> int:
    data = (EC_BITS[ec] << 3) | mask
    rem = data << 10
    for i in range(14, 9, -1):
        if (rem >> i) & 1:
            rem ^= 0x537 << (i - 10)
    return ((data << 10) | rem) ^ 0x5412


def _mask_bit(k: int, r: int, c: int) -> bool:
    return [(r + c) % 2 == 0, r % 2 == 0, c % 3 == 0, (r + c) % 3 == 0, (r // 2 + c // 3) % 2 == 0,
            (r * c) % 2 + (r * c) % 3 == 0, ((r * c) % 2 + (r * c) % 3) % 2 == 0, ((r + c) % 2 + (r * c) % 3) % 2 == 0][k]


def _align_positions(v: int) -> list:
    if v == 1:
        return []
    n = v // 7 + 2
    size = 4 * v + 17
    last = size - 7
    raw = -(-(last - 6) // (n - 1))
    step = 26 if v == 32 else raw + (raw & 1)    # version 32 is the one irregular row of ISO/IEC 18004 Annex E
    return [6] + [last - step * (n - 2 - i) for i in range(n - 1)]


def _function(v: int) -> list:
    size = 4 * v + 17
    f = [[False] * size for _ in range(size)]
    for r in range(size):
        for c in range(size):
            if (r < 8 and c < 8) or (r < 8 and c >= size - 8) or (r >= size - 8 and c < 8):
                f[r][c] = True
            elif r == 8 and (c < 9 or c >= size - 8) or c == 8 and (r < 9 or r >= size - 8):
                f[r][c] = True
            elif r == 6 or c == 6:
                f[r][c] = True
    pos = _align_positions(v)
    for a in pos:
        for b in pos:
            if (a < 8 and b < 8) or (a < 8 and b > size - 9) or (a > size - 9 and b < 8):
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    f[a + dr][b + dc] = True
    if v >= 7:
        for i in range(6):
            for j in range(3):
                f[i][size - 11 + j] = True
                f[size - 11 + j][i] = True
    return f


def _read_format(g) -> tuple[int, int]:
    size = len(g)
    a = sum(g[i][8] << i for i in range(6)) | g[7][8] << 6 | g[8][8] << 7 | g[8][7] << 8 | sum(g[8][14 - i] << i for i in range(9, 15))
    b = sum(g[8][size - 1 - i] << i for i in range(8)) | sum(g[size - 15 + i][8] << i for i in range(8, 15))
    return a, b


def _put_format(g, ec: str, mask: int):
    size = len(g)
    w = _format_word(ec, mask)
    bit = lambda i: (w >> i) & 1  # noqa: E731
    for i in range(6):
        g[i][8] = bit(i)
    g[7][8], g[8][8], g[8][7] = bit(6), bit(7), bit(8)
    for i in range(9, 15):
        g[8][14 - i] = bit(i)
    for i in range(8):
        g[8][size - 1 - i] = bit(i)
    for i in range(8, 15):
        g[size - 15 + i][8] = bit(i)
    g[size - 8][8] = 1


def _penalty(g) -> int:
    n = len(g)
    p = 0
    for rows in (g, [list(col) for col in zip(*g)]):
        for row in rows:
            run = 1
            for i in range(1, n):
                if row[i] == row[i - 1]:
                    run += 1
                else:
                    if run >= 5:
                        p += 3 + run - 5
                    run = 1
            if run >= 5:
                p += 3 + run - 5
            s = "".join("1" if x else "0" for x in row)
            for pat in ("10111010000", "00001011101"):
                i = s.find(pat)
                while i >= 0:
                    p += 40
                    i = s.find(pat, i + 1)
    for r in range(n - 1):
        for c in range(n - 1):
            if g[r][c] == g[r][c + 1] == g[r + 1][c] == g[r + 1][c + 1]:
                p += 3
    dark = sum(sum(row) for row in g)
    k = abs(dark * 100 - 50 * n * n) // (5 * n * n)
    return p + 10 * k


def qr_grid(rects, m):
    x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
    x1, y1 = max(r[2] for r in rects), max(r[3] for r in rects)
    dim = round((x1 - x0) / m)
    if abs(dim * m - (x1 - x0)) > 0.02 * m or abs(round((y1 - y0) / m) - dim) > 0 or (dim - 17) % 4 or not 21 <= dim <= 177:
        return None, (x0, y0, x1, y1)
    g = [[0] * dim for _ in range(dim)]
    for r in rects:
        c0, c1 = round((r[0] - x0) / m), round((r[2] - x0) / m)
        r0, r1 = round((r[1] - y0) / m), round((r[3] - y0) / m)
        for rr in range(r0, r1):
            for cc in range(c0, c1):
                g[rr][cc] = 1
    return g, (x0, y0, x1, y1)


def _check_qr(a, page, rects, m, origin):
    g, ext = qr_grid(rects, m)
    if g is None:
        return f"the dark rectangles do not form a QR Code of whole modules of {m} pt (extent {[round(v, 3) for v in ext]})"
    size = len(g)
    v = (size - 17) // 4
    if "version" in a and v != a["version"]:
        return f"QR Code version {v} ({size} modules), expected {a['version']}"
    quiet = a.get("quiet", [4, 4])[0]
    if not _close(ext[0] - origin[0], quiet * m) or not _close(ext[1] - origin[1], quiet * m):
        return f"the symbol starts {ext[0] - origin[0]:.3f} / {ext[1] - origin[1]:.3f} pt inside its box, expected a quiet zone of {quiet} modules = {quiet * m}"
    # Finder patterns (7.3.2) and timing patterns (7.3.4).
    for (r0, c0) in ((0, 0), (0, size - 7), (size - 7, 0)):
        for i in range(7):
            for j in range(7):
                want = i in (0, 6) or j in (0, 6) or (2 <= i <= 4 and 2 <= j <= 4)
                if bool(g[r0 + i][c0 + j]) != want:
                    return f"finder pattern at ({r0}, {c0}) is wrong at ({i}, {j})"
    for i in range(8, size - 8):
        if g[6][i] != (i + 1) % 2 or g[i][6] != (i + 1) % 2:
            return f"timing pattern is wrong at module {i}"
    f1, f2 = _read_format(g)
    table = {_format_word(ec, mk): (ec, mk) for ec in EC_BITS for mk in range(8)}
    got1, got2 = table.get(f1), table.get(f2)
    if got1 is None or got1 != got2:
        return f"format information {f1:015b} / {f2:015b} is not the same valid word twice"
    ec, mask = got1
    if "ec" in a and ec != a["ec"]:
        return f"error correction level {ec}, expected {a['ec']}"
    if "mask" in a and mask != a["mask"]:
        return f"mask {mask}, expected {a['mask']}"
    if not g[size - 8][8]:
        return "the dark module next to the lower-left finder is light"
    if a.get("mask_score", True):
        fun = _function(v)
        base = [[g[r][c] ^ (1 if (not fun[r][c] and _mask_bit(mask, r, c)) else 0) for c in range(size)] for r in range(size)]
        scores = []
        for k in range(8):
            t = [[base[r][c] ^ (1 if (not fun[r][c] and _mask_bit(k, r, c)) else 0) for c in range(size)] for r in range(size)]
            _put_format(t, ec, k)
            scores.append(_penalty(t))
        best = scores.index(min(scores))
        if best != mask:
            return f"mask {mask} was chosen, but the penalty scores of the eight masks are {scores}: the lowest (first on a tie) is {best}"
    return None


# -- linear symbols -----------------------------------------------------------------------------------------------------


def modules_of(rects, m, x_sym, total):
    bits = []
    for j in range(total):
        cx = x_sym + (j + 0.5) * m
        bits.append("1" if any(r[0] - 1e-6 <= cx <= r[2] + 1e-6 for r in rects) else "0")
    return "".join(bits)


def _check_linear(a, page, rects, m, origin):
    x_sym = min(r[0] for r in rects)
    x_end = max(r[2] for r in rects)
    total = round((x_end - x_sym) / m)
    if abs(total * m - (x_end - x_sym)) > 0.05 * m:
        return f"the bars are not a whole number of {m} pt modules wide ({x_end - x_sym:.3f} pt)"
    if "modules" in a and total != a["modules"]:
        return f"the symbol is {total} modules wide, expected {a['modules']}"
    ql = a.get("quiet", [10, 10])[0]
    if not _close(x_sym - origin[0], ql * m):
        return f"left quiet zone {(x_sym - origin[0]) / m:.3f} modules, expected {ql}"
    if "pattern" in a:
        got = modules_of(rects, m, x_sym, total)
        if got != a["pattern"]:
            return f"module pattern {got}, expected {a['pattern']}"
    top = min(r[1] for r in rects)
    if not _close(top, origin[1]):
        return f"the bars start at y={top:.3f}, expected {origin[1]}"
    hs = [r[3] - r[1] for r in rects]
    if "bar_height" in a and not _close(min(hs), a["bar_height"]):
        return f"bar height {min(hs):.3f}, expected {a['bar_height']}"
    if a.get("guards") and not max(hs) > min(hs) + 1e-6:
        return "the guard bars are not longer than the others"
    if a.get("guards"):
        # Guard bars of ISO/IEC 15420: the end guards and the centre guard run lower than the others; in a UPC-A symbol so do
        # the bars of the number system digit and of the check digit (GS1 General Specifications 5.2.3).
        pat = modules_of(rects, m, x_sym, total)
        n = len(pat)
        guards = list(range(0, 3)) + list(range(n - 3, n)) + (list(range(n // 2 - 2, n // 2 + 3)))
        if a["guards"] == "upc":
            guards += list(range(3, 10)) + list(range(n - 10, n - 3))
        for j in range(n):
            if pat[j] != "1":
                continue
            cx = x_sym + (j + 0.5) * m
            h = max(r[3] - r[1] for r in rects if r[0] - 1e-6 <= cx <= r[2] + 1e-6)
            if (j in guards) != (h > min(hs) + 1e-6):
                return f"module {j} is {'a guard' if j in guards else 'an ordinary'} bar but is {h:.3f} pt tall (ordinary bars {min(hs):.3f})"
    return None


def _check_text(a, page, rects, m, origin):
    """Human-readable characters: their text in order, size, and where each group sits relative to the bars."""
    hr = a["hr"]
    low = max(r[3] for r in rects)
    runs = [t for t in page.items if t["op"] == "text" and low - 1e-6 <= t["baseline"] <= low + 30]
    runs.sort(key=lambda t: t["x0"])
    s = "".join(t["text"] for t in runs)
    if s != hr["digits"]:
        return f"human-readable text {s!r}, expected {hr['digits']!r}"
    if "size" in hr and not all(_close(t["size"], hr["size"]) for t in runs):
        return f"human-readable text sizes {[t['size'] for t in runs]}, expected {hr['size']}"
    if "color" in hr and any(t["color"] != hr["color"] for t in runs):
        return f"human-readable text colours {[t['color'] for t in runs]}, expected {hr['color']}"
    x_sym = min(r[0] for r in rects)
    for gi, grp in enumerate(hr.get("groups", [])):
        # groups: [digits, first module, last module] relative to the first bar; the glyphs must lie inside that span
        i0, i1, a0, a1 = grp
        digits = s[i0:i1]
        xs = [(g["x"], g["x"] + g["adv"]) for t in runs for g in t["glyphs"]]
        k = i0
        lo = x_sym + a0 * m - 1e-3
        hi = x_sym + a1 * m + 1e-3
        for gx0, gx1 in xs[k:k + len(digits)]:
            if gx0 < lo or gx1 > hi:
                return f"digits {digits!r} are drawn outside modules {a0}..{a1} ({gx0:.2f}..{gx1:.2f} vs {lo:.2f}..{hi:.2f})"
    return None


def check_barcode(case, doc, a, pdf_bytes):
    pi = a.get("page", 0)
    page = doc.pages[pi]
    fg = a.get("fg", "#000000")
    rects = dark_rects(page, fg)
    sym = a["sym"]
    if sym == "qr":
        rects = [r for r in rects if (a.get("exclude") is None or not any(abs(r[0] - e[0]) < 1e-6 and abs(r[1] - e[1]) < 1e-6 for e in a["exclude"]))]
    if not rects:
        return f"no rectangles painted in {fg} on page {pi}"
    m = a["module"]
    origin = a.get("origin", [0, 0])
    if "bg" in a:
        bgr = dark_rects(page, a["bg"]) if a["bg"] else []
        box = a.get("box")
        if a["bg"] and box and not any(all(_close(x, y, 1e-3) for x, y in zip(r, box)) for r in bgr):
            return f"no background rectangle {box} in {a['bg']}; rectangles in that colour: {[[round(v, 3) for v in r] for r in bgr][:4]}"
        if a["bg"] is None and "bg_absent" in a and dark_rects(page, a["bg_absent"]):
            return "a background was painted where none was asked for"
    why = _check_qr(a, page, rects, m, origin) if sym == "qr" else _check_linear(a, page, rects, m, origin)
    if why:
        return f"{sym} {a.get('value', '')!r}: {why}"
    if "hr" in a:
        why = _check_text(a, page, rects, m, origin)
        if why:
            return f"{sym} {a.get('value', '')!r}: {why}"
    if a.get("witness", True):
        scale = max(2.0, min(8.0, 4.0 / m))
        try:
            found = decode_with_witness(pdf_bytes, pi, scale)
        except RuntimeError as e:
            return str(e)
        want = a.get("decoded", a.get("value"))
        texts = [f["text"] for f in found]
        if "decoded_bytes_hex" in a:
            if a["decoded_bytes_hex"] not in [f["bytes_hex"] for f in found]:
                return f"{sym}: the decoder reads the bytes {[f['bytes_hex'] for f in found]}, expected {a['decoded_bytes_hex']}"
            texts.append(want)
        if want not in texts and not any(f["bytes_hex"] == want.encode("latin-1", "replace").hex() for f in found):
            return f"{sym}: the decoder reads {texts} from the rendered page, expected {want!r}"
        fmt = next((f for f in found if f["text"] == want or f["bytes_hex"] == want.encode("latin-1", "replace").hex()), found[0] if found else {"format": None, "ec_level": None, "symbology_identifier": None})
        if "sid" in a and fmt["symbology_identifier"] != a["sid"]:
            return f"{sym}: the decoder reports symbology identifier {fmt['symbology_identifier']!r}, expected {a['sid']!r}"
        if "format" in a and fmt["format"] != a["format"]:
            return f"{sym}: the decoder names the symbology {fmt['format']}, expected {a['format']}"
        if sym == "qr" and "ec" in a and fmt["ec_level"] != a["ec"]:
            return f"qr: the decoder reads error correction {fmt['ec_level']!r}, expected {a['ec']}"
    return None
