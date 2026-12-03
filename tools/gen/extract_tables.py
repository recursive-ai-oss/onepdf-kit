"""Reads the encoding tables of ISO 32000-1 Annex D (text of the published PDF, `pdftotext -layout`) into
`data/encodings.json`: for each glyph name its code in StandardEncoding, MacRomanEncoding, WinAnsiEncoding and
PDFDocEncoding, the MacExpertEncoding and Symbol and ZapfDingbats built-in encodings by code.

    python3 tools/gen/extract_tables.py SPEC.txt

The output is checked in; generating cases needs only the checked-in file."""

import json
import re
import sys
from pathlib import Path


def main(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("D.2 Latin Character Set and Encodings"))
    d3 = next(i for i, l in enumerate(lines) if i > start and l.startswith("D.3 PDFDocEncoding")) if any(l.startswith("D.3 PDFDocEncoding") for l in lines[start:]) else None
    d4 = next(i for i, l in enumerate(lines) if i > start and l.startswith("D.4 Expert Set and MacExpertEncoding"))
    d5 = next(i for i, l in enumerate(lines) if i > d4 and l.startswith("D.5 Symbol Set and Encoding"))
    d6 = next(i for i, l in enumerate(lines) if i > d5 and l.startswith("D.6 ZapfDingbats Set and Encoding"))
    end6 = next(i for i, l in enumerate(lines) if i > d6 and l.strip().startswith("Annex E"))
    code = r"(—|[0-7]{3})"
    latin = re.compile(r"([A-Za-z][A-Za-z0-9]*)(?: [0-9])?\s+" + r"\s+".join([code] * 4))
    enc = {}
    for l in lines[start:(d3 or d4)]:
        for m in latin.finditer(l):
            name, *codes = m.groups()
            enc[name] = {k: (None if c == "—" else int(c, 8)) for k, c in zip(("std", "mac", "win", "pdf"), codes)}
    pair = re.compile(r"([A-Za-z][A-Za-z0-9]*)\s+([0-7]{3})(?![0-9])")
    expert = {}
    for l in lines[d4:d5]:
        for m in pair.finditer(l):
            expert[m.group(1)] = int(m.group(2), 8)
    symbol = {}
    for l in lines[d5:d6]:
        for m in pair.finditer(l):
            symbol[int(m.group(2), 8)] = m.group(1)
    zapf = {}
    zrow = re.compile(r"(\S)\s+(a\d+)\s+([0-7]{3})(?![0-9])")
    for l in lines[d6:end6]:
        for m in zrow.finditer(l):
            zapf[int(m.group(3), 8)] = [m.group(2), m.group(1)]
    out = {"latin": enc, "macexpert": expert, "symbol": {str(k): v for k, v in sorted(symbol.items())}, "zapf": {str(k): v for k, v in sorted(zapf.items())}}
    Path(__file__).with_name("data").joinpath("encodings.json").write_text(json.dumps(out, indent=0, sort_keys=True) + "\n")
    print(len(enc), len(expert), len(symbol), len(zapf))


if __name__ == "__main__":
    main(sys.argv[1])
