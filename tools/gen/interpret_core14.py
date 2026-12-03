#!/usr/bin/env python3
"""Reduces the Adobe Core 14 AFM files to the table the recorder reads (suites/interpret/fonts/core14-widths.json).

    python3 tools/gen/interpret_core14.py <directory holding the 14 .afm files>

For each face: `codes` (character code to advance width in 1/1000 em, from the `C` lines, the font's built-in encoding) and `names`
(glyph name to advance width). The AFM files themselves are not redistributed; the notice that goes with them is in SOURCE.md.
"""

import json
import sys
from pathlib import Path

FACES = ["Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique", "Helvetica", "Helvetica-Bold", "Helvetica-Oblique",
         "Helvetica-BoldOblique", "Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic", "Symbol", "ZapfDingbats"]


def main(src: Path) -> None:
    out = {}
    for f in FACES:
        codes, names = {}, {}
        for line in (src / f"{f}.afm").read_text("latin-1").splitlines():
            if not line.startswith("C "):
                continue
            parts = [p.strip() for p in line.split(";")]
            c = int(parts[0].split()[1])
            wx = float(parts[1].split()[1])
            n = parts[2].split()[1]
            wx = int(wx) if wx == int(wx) else wx
            names[n] = wx
            if c >= 0:
                codes[str(c)] = wx
        out[f] = {"codes": codes, "names": names}
    dest = Path(__file__).resolve().parents[2] / "suites" / "interpret" / "fonts" / "core14-widths.json"
    dest.write_text(json.dumps(out, sort_keys=True, separators=(",", ":")) + "\n")
    print("written", dest, dest.stat().st_size)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
