#!/usr/bin/env python3
"""Reads the upstream fonts the Fonts package ships and writes data/substitute.json, the witness of the `fonts` suite's substitute cases.

Run with the witness venv (it has fontTools):  $KIT_CACHE/venv/bin/python tools/gen/substitute_data.py

The faces are fetched from their upstream releases (pinned by SHA-256 of the archive, listed in SOURCE.md), read once, and what the cases need is
kept: each face's SHA-256 (the package's copy must be byte-identical), and for the characters the cases show, the advance and outline box of
their glyphs. For Symbol and ZapfDingbats the table of Annex D (ISO 32000-1 D.5 and D.6, tools/gen/data/encodings.json) gives each code's
Unicode value, and the data says which face of the chain the docs name has a glyph for it. `--check` re-reads the fonts and reports whether the
committed file is current.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "substitute.json"
CACHE = Path(os.environ.get("KIT_CACHE") or HERE.parents[1] / "out" / "cache") / "downloads"
SOURCES = {
    "liberation": ("https://github.com/liberationfonts/liberation-fonts/files/7261482/liberation-fonts-ttf-2.1.5.tar.gz",
                   "7191c669bf38899f73a2094ed00f7b800553364f90e2637010a69c0e268f25d0"),
    "math": ("https://github.com/notofonts/math/releases/download/NotoSansMath-v3.000/NotoSansMath-v3.000.zip",
             "ac351837b41f8a897f020b97fb0f075ad574c1e9669fb5839ada1f92fd748356"),
    "symbols2": ("https://github.com/notofonts/symbols/releases/download/NotoSansSymbols2-v2.008/NotoSansSymbols2-v2.008.zip",
                 "346c930bbe8eb946701a05c54e9c11a2094dee1d93c387bf1771c0a3e335688f"),
    "symbols": ("https://github.com/notofonts/symbols/releases/download/NotoSansSymbols-v2.003/NotoSansSymbols-v2.003.zip",
                "0c113cdcf6c31d050b80dac39fba2d804a6985281012e76e9220c0a00da007f3"),
}
CHARS = "ABCDEFabcdef0123456789 .,-"          # what the font cases show
# Symbol glyphs the Adobe Glyph List puts in the private use area; Unicode's Miscellaneous Technical block (U+239B..U+23AE, U+23D0) names the
# same pieces (bracket, brace and parenthesis extensions, the integral extension, the arrow shafts).
SYMBOL_PUA = {189: 0x23D0, 190: 0x23AF, 230: 0x239B, 231: 0x239C, 232: 0x239D, 233: 0x23A1, 234: 0x23A2, 235: 0x23A3, 236: 0x23A7, 237: 0x23A8,
              238: 0x23A9, 239: 0x23AA, 244: 0x23AE, 246: 0x239E, 247: 0x239F, 248: 0x23A0, 249: 0x23A4, 250: 0x23A5, 251: 0x23A6,
              252: 0x23AB, 253: 0x23AC, 254: 0x23AD}
# the order the docs list the package's faces in: Sans, Serif, Mono (regular, bold, italic, bold italic), then the Noto faces
FACE_ORDER = [f"Liberation{fam}-{st}" for fam in ("Sans", "Serif", "Mono") for st in ("Regular", "Bold", "Italic", "BoldItalic")] + \
    ["NotoSansMath-Regular", "NotoSansSymbols2-Regular", "NotoSansSymbols-Regular"]
SYMBOL_CHAIN = ["NotoSansMath-Regular", "LiberationSerif-Regular"]
ZAPF_CHAIN = ["NotoSansSymbols2-Regular", "NotoSansMath-Regular", "NotoSansSymbols-Regular"]


def fetch(key: str) -> bytes:
    url, want = SOURCES[key]
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / url.rsplit("/", 1)[1]
    if not p.exists():
        with urllib.request.urlopen(url, timeout=120) as r:
            p.write_bytes(r.read())
    data = p.read_bytes()
    if hashlib.sha256(data).hexdigest() != want:
        raise SystemExit(f"{p.name}: SHA-256 differs from the pinned {want}")
    return data


def faces() -> dict[str, bytes]:
    out = {}
    with tarfile.open(fileobj=io.BytesIO(fetch("liberation"))) as t:
        for m in t.getmembers():
            if m.name.endswith(".ttf"):
                out[Path(m.name).stem] = t.extractfile(m).read()
    for key, member in (("math", "NotoSansMath/unhinted/ttf/NotoSansMath-Regular.ttf"),
                        ("symbols2", "NotoSansSymbols2/unhinted/ttf/NotoSansSymbols2-Regular.ttf"),
                        ("symbols", "NotoSansSymbols/unhinted/ttf/NotoSansSymbols-Regular.ttf")):
        out[Path(member).stem] = zipfile.ZipFile(io.BytesIO(fetch(key))).read(member)
    return out


def main() -> int:
    from fontTools.ttLib import TTFont
    sys.path.insert(0, str(HERE.parent))
    from gen import extract_enc as enc
    raw = faces()
    fonts = {n: TTFont(io.BytesIO(d)) for n, d in raw.items()}

    def glyph(face: str, cp: int):
        f = fonts[face]
        cm = f.getBestCmap()
        if cp not in cm:
            return None
        g = f["glyf"][cm[cp]]
        return {"adv": f["hmtx"][cm[cp]][0], "gid": f.getGlyphID(cm[cp]),
                "bounds": [g.xMin, g.yMin, g.xMax, g.yMax] if g.numberOfContours != 0 else None, "upem": f["head"].unitsPerEm}

    doc: dict = {"faces": {}, "symbol": {}, "zapf": {}}
    for n, d in sorted(raw.items()):
        doc["faces"][n] = {"sha256": hashlib.sha256(d).hexdigest(), "length": len(d), "glyph_count": len(fonts[n].getGlyphOrder()),
                           "upem": fonts[n]["head"].unitsPerEm, "chars": {c: glyph(n, ord(c)) for c in CHARS}}
    import unicodedata
    names = json.loads((HERE / "data" / "encodings.json").read_text())["symbol"]
    for code, text in sorted(enc.symbol_table().items()):
        cp = SYMBOL_PUA.get(code, ord(text) if len(text) == 1 else None)
        if cp is None or (0xE000 <= cp <= 0xF8FF):
            continue
        alt = ord(unicodedata.normalize("NFC", chr(cp)))        # U+2329 is canonically U+3008, U+2126 is U+03A9
        doc["symbol"][str(code)] = {"unicode": cp, "name": names[str(code)],
                                    "chain": [glyph(f, cp) or (glyph(f, alt) if alt != cp else None) for f in SYMBOL_CHAIN]}
    for code, text in sorted(enc.zapf_table().items()):
        cp = ord(text[0])
        doc["zapf"][str(code)] = {"unicode": cp, "chain": [glyph(f, cp) for f in ZAPF_CHAIN]}
    def norm(face, cp):
        g = glyph(face, cp) or (glyph(face, ord(unicodedata.normalize("NFC", chr(cp)))))
        return [round(v / g["upem"], 4) for v in g["bounds"]] if g and g["bounds"] else None
    for kind, table, chain in (("symbol", doc["symbol"], SYMBOL_CHAIN), ("zapf", doc["zapf"], ZAPF_CHAIN)):
        for v in table.values():
            v["boxes"] = {f: norm(f, v["unicode"]) for f in chain}
            if v["unicode"] == 0xB5:
                # Symbol's mu is the Greek letter (its glyph name mu is U+00B5 and U+03BC in the Adobe Glyph List): a face may draw either
                for f in chain:
                    v["boxes"][f + "@U+03BC"] = norm(f, 0x3BC)
    # which faces cover which codes, over every face, in the package's order (the library embeds one face per font)
    order = FACE_ORDER
    doc["order"] = order
    for kind, table in (("symbol", doc["symbol"]), ("zapf", doc["zapf"])):
        cov = {}
        for n in order:
            cov[n] = [int(c) for c, v in table.items() if glyph(n, v["unicode"]) or glyph(n, ord(unicodedata.normalize("NFC", chr(v["unicode"]))))]
        doc[kind + "_coverage"] = cov
    doc["chains"] = {"symbol": SYMBOL_CHAIN, "zapf": ZAPF_CHAIN}
    text = json.dumps(doc, indent=0, sort_keys=True) + "\n"
    if "--check" in sys.argv:
        print("0 differ" if OUT.exists() and OUT.read_text() == text else "differs")
        return 0 if OUT.exists() and OUT.read_text() == text else 1
    OUT.write_text(text)
    print(OUT, len(text), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
