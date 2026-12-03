#!/usr/bin/env python3
"""Records HarfBuzz's shaping of the layout suite's samples: the witness for glyph advances and offsets.

    $KIT_CACHE/venv/bin/python tools/record/layout_shape.py [--write | --check]

HarfBuzz is used as a black box through its published Python binding (uharfbuzz, pinned in tools/fetch-tools.sh): each sample is a
font of the suite, a text, and the buffer properties a layout engine sets (direction, script, language, features). The answer is the
glyph list in visual order (left to right), each with its advance and offset in font units. The cases turn it into glyph origins
at a font size. Recorders are total: an unknown font file or text records an empty list.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
OUT = KIT / "tools" / "gen" / "data" / "layout_shape.json"
FONTS = {
    "arabic": "suites/layout/fonts/noto/NotoSansArabic-Subset-Regular.ttf",
    "deva": "suites/layout/fonts/noto/NotoSansDevanagari-Subset-Regular.ttf",
    "hebrew": "suites/layout/fonts/noto/NotoSansHebrew-Subset-Regular.ttf",
    "thai": "suites/layout/fonts/noto/NotoSansThai-Subset-Regular.ttf",
    "bengali": "suites/layout/fonts/noto/NotoSansBengali-Subset-Regular.ttf",
    "tamil": "suites/layout/fonts/noto/NotoSansTamil-Subset-Regular.ttf",
    "mark": "suites/layout/fonts/kit-hb-mark.ttf",
    "serif": "suites/layout/fonts/kit-serif.ttf",
}
# id -> (font, text, direction, script, language, features)
SAMPLES = {
    "ar-word": ("arabic", "\u0645\u0631\u062d\u0628\u0627", "rtl", "Arab", "ar", []),
    "ar-lam-alef": ("arabic", "\u0644\u0627", "rtl", "Arab", "ar", []),
    "ar-two-words": ("arabic", "\u0628\u0633\u0645 \u0627\u0644\u0644\u0647", "rtl", "Arab", "ar", []),
    "ar-forms": ("arabic", "\u0628\u0628\u0628", "rtl", "Arab", "ar", []),
    "ar-isolated": ("arabic", "\u0628", "rtl", "Arab", "ar", []),
    "ar-marks": ("arabic", "\u0645\u064f\u062d\u064e\u0645\u0651\u064e\u062f", "rtl", "Arab", "ar", []),
    "ar-digits": ("arabic", "\u0661\u0662\u0663", "ltr", "Arab", "ar", []),
    "deva-conjunct": ("deva", "\u0928\u092e\u0938\u094d\u0924\u0947", "ltr", "Deva", "hi", []),
    "deva-hindi": ("deva", "\u0939\u093f\u0928\u094d\u0926\u0940", "ltr", "Deva", "hi", []),
    "deva-ksha": ("deva", "\u0915\u094d\u0937", "ltr", "Deva", "hi", []),
    "deva-matra": ("deva", "\u0915\u093f", "ltr", "Deva", "hi", []),
    "deva-reph": ("deva", "\u0930\u094d\u0915", "ltr", "Deva", "hi", []),
    "deva-plain": ("deva", "\u0915\u0916\u0917", "ltr", "Deva", "hi", []),
    "bn-word": ("bengali", "\u09ac\u09be\u0982\u09b2\u09be", "ltr", "Beng", "bn", []),
    "bn-conjunct": ("bengali", "\u0995\u09cd\u09b7", "ltr", "Beng", "bn", []),
    "bn-matra": ("bengali", "\u0995\u09bf", "ltr", "Beng", "bn", []),
    "ta-word": ("tamil", "\u0ba4\u0bae\u0bbf\u0bb4\u0bcd", "ltr", "Taml", "ta", []),
    "ta-split-vowel": ("tamil", "\u0b95\u0bca", "ltr", "Taml", "ta", []),
    "thai-word": ("thai", "\u0e2a\u0e27\u0e31\u0e2a\u0e14\u0e35", "ltr", "Thai", "th", []),
    "thai-plain": ("thai", "\u0e01\u0e02\u0e04", "ltr", "Thai", "th", []),
    "he-word": ("hebrew", "\u05e9\u05dc\u05d5\u05dd", "rtl", "Hebr", "he", []),
    "mark-acute": ("mark", "a\u0301o\u0301", "ltr", "Latn", "en", []),
    "serif-fi": ("serif", "fi", "ltr", "Latn", "en", []),
    "serif-av": ("serif", "AV", "ltr", "Latn", "en", []),
}


def shape(font: str, text: str, direction: str, script: str, language: str, features: list) -> dict:
    import uharfbuzz as hb
    path = KIT / FONTS.get(font, "")
    if not path.is_file():
        return {"upem": 0, "glyphs": []}
    blob = hb.Blob.from_file_path(str(path))
    face = hb.Face(blob)
    f = hb.Font(face)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.direction, buf.script, buf.language = direction, script, language
    hb.shape(f, buf, dict(features))
    out = []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        out.append([f.glyph_to_string(info.codepoint), info.cluster, pos.x_advance, pos.y_advance, pos.x_offset, pos.y_offset])
    return {"upem": face.upem, "glyphs": out}


def build() -> dict:
    import uharfbuzz as hb
    data = {"witness": {"harfbuzz": hb.version_string(), "uharfbuzz": hb.__version__}, "samples": {}}
    for k, (font, text, d, sc, lang, feat) in SAMPLES.items():
        data["samples"][k] = {"font": font, "text": text, "direction": d, "script": sc, "language": lang, **shape(font, text, d, sc, lang, feat)}
    return data


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    want = json.dumps(build(), ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    if a.write:
        OUT.write_text(want, encoding="utf-8")
        print(f"wrote {OUT.relative_to(KIT)}")
        return 0
    have = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
    print(f"{len(SAMPLES)} samples, {0 if have == want else 1} differ")
    return 0 if have == want else 1


if __name__ == "__main__":
    sys.exit(main())
