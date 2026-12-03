"""Glyph names to Unicode (the Adobe Glyph List and its naming rules) and the Annex D encodings, from checked-in data."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


@lru_cache(None)
def agl() -> dict:
    out = {}
    for line in (DATA / "glyphlist.txt").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        name, cps = line.split(";")
        out[name] = "".join(chr(int(c, 16)) for c in cps.split())
    return out


@lru_cache(None)
def tables() -> dict:
    return json.loads((DATA / "encodings.json").read_text(encoding="utf-8"))


def is_pua(text: str) -> bool:
    return any(0xE000 <= ord(c) <= 0xF8FF for c in text)


def name_to_text(name: str) -> str | None:
    """AGL specification 'Mapping glyph names to Unicode': strip a suffix, split ligature components, then the
    list, `uniXXXX` and `uXXXX[XX]` forms."""
    base = name.split(".", 1)[0]
    if base == "":
        return None
    out = []
    for comp in base.split("_"):
        if comp in agl():
            out.append(agl()[comp])
        elif comp.startswith("uni") and len(comp) >= 7 and (len(comp) - 3) % 4 == 0 and all(c in "0123456789ABCDEF" for c in comp[3:]):
            out.append("".join(chr(int(comp[i:i + 4], 16)) for i in range(3, len(comp), 4)))
        elif comp.startswith("u") and 5 <= len(comp) <= 7 and all(c in "0123456789ABCDEF" for c in comp[1:]):
            out.append(chr(int(comp[1:], 16)))
        else:
            return None
    return "".join(out)


def latin_table(enc: str) -> dict[int, str]:
    """Code to text for StandardEncoding (`std`), MacRomanEncoding (`mac`) or WinAnsiEncoding (`win`), by the names of
    ISO 32000-1 Table D.2 and the Adobe Glyph List."""
    out = {}
    for name, codes in tables()["latin"].items():
        c = codes[enc]
        if c is not None:
            t = name_to_text(name)
            if t is not None:
                out[c] = t
    return out


def symbol_table() -> dict[int, str]:
    return {int(c): name_to_text(n) for c, n in tables()["symbol"].items() if name_to_text(n) is not None}


def zapf_table() -> dict[int, str]:
    return {int(c): v[1] for c, v in tables()["zapf"].items()}


def macexpert_table() -> dict[int, str]:
    return {c: name_to_text(n) for n, c in tables()["macexpert"].items() if name_to_text(n) is not None}
