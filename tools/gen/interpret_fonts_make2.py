#!/usr/bin/env python3
"""Builds the TrueType test fonts that differ only in their cmap subtables (suites/interpret/fonts/). Run it with a Python that has fontTools:

    $KIT_CACHE/venv/bin/python tools/gen/interpret_fonts_make2.py

The glyphs are those of interpret_fonts_make.py; each file keeps the glyph names in its `post` table. The files are CC0.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from interpret_fonts_make import OUT, ttf  # noqa: E402

LATIN = {0x20: "space", 0x41: "A", 0x42: "B", 0x43: "C"}


def shifted(base: int, m: dict) -> dict:
    return {base + c: n for c, n in m.items()}


if __name__ == "__main__":
    mac = {**LATIN, 0x8E: "eacute", 0xA5: "bullet"}
    win_nobullet = {**LATIN, 0xE9: "eacute"}
    # (3,0) subtables: the high byte of the range is 0x00, 0xF0, 0xF1 or 0xF2 (ISO 32000-2 9.6.6.4)
    ttf(OUT / "kit-tt-sym-00.ttf", {(3, 0): shifted(0x0000, LATIN)})
    ttf(OUT / "kit-tt-sym-f1.ttf", {(3, 0): shifted(0xF100, LATIN)})
    ttf(OUT / "kit-tt-sym-f2.ttf", {(3, 0): shifted(0xF200, LATIN)})
    # a (3,0) subtable and a (1,0) subtable that disagree: the (3,0) one decides
    ttf(OUT / "kit-tt-sym-30-and-10.ttf", {(3, 0): shifted(0xF000, {0x41: "A", 0x42: "B"}), (1, 0): {0x41: "C", 0x42: "bullet"}})
    # a (3,1) and a (3,0) subtable that disagree
    ttf(OUT / "kit-tt-31-and-30.ttf", {(3, 1): {0x20: "space", 0x41: "A", 0x42: "B"}, (3, 0): shifted(0xF000, {0x41: "C", 0x42: "bullet"})})
    ttf(OUT / "kit-tt-31-only.ttf", {(3, 1): {0x20: "space", 0x41: "A", 0x42: "B", 0x43: "C", 0xE9: "eacute", 0x2022: "bullet"}})
    ttf(OUT / "kit-tt-10-only.ttf", {(1, 0): mac})
    # no Unicode value for the bullet: the glyph name has to be found in `post`
    ttf(OUT / "kit-tt-31-no-bullet.ttf", {(3, 1): win_nobullet})
    ttf(OUT / "kit-tt-no-cmap.ttf", {})
    print("fonts written")
