#!/usr/bin/env python3
"""Reads one embedded font program with fontTools and prints what the cases judge, as JSON.

Run by the kit with the witness venv's Python (`$KIT_CACHE/venv/bin/python`, installed by tools/fetch-tools.sh):

    fontinspect.py < program-bytes

Output: `kind` (`truetype`, `cff-otf`, `cff`), `tables`, `glyph_count`, `units_per_em`, `fs_type`, `advances` (hmtx, in glyph
order, for sfnt programs), `nonempty` (glyph ids that have an outline), `bounds` (the box of each glyph, from `glyf`), `cff_widths` (glyph name -> advance of a bare CFF), `glyph_names`, `cmap` (platform/encoding keys with
their code -> glyph id maps), `has_name`, `postscript_name` (the name table's, if any, or the CFF's).
"""

from __future__ import annotations

import io
import json
import sys


def main() -> int:
    data = sys.stdin.buffer.read()
    from fontTools.ttLib import TTFont
    out: dict = {}
    try:
        if data[:4] in (b"\x00\x01\x00\x00", b"true", b"OTTO", b"ttcf"):
            f = TTFont(io.BytesIO(data), lazy=False)
            tables = sorted(f.keys())
            out["kind"] = "cff-otf" if "CFF " in tables else "truetype"
            out["tables"] = [t for t in tables if t != "GlyphOrder"]
            order = f.getGlyphOrder()
            out["glyph_count"] = len(order)
            out["units_per_em"] = f["head"].unitsPerEm if "head" in f else None
            out["fs_type"] = f["OS/2"].fsType if "OS/2" in f else None
            if "hmtx" in f:
                out["advances"] = [f["hmtx"][g][0] for g in order]
            if "glyf" in f:
                out["nonempty"] = [i for i, g in enumerate(order) if f["glyf"][g].numberOfContours != 0]
            out["glyph_names"] = order
            if "glyf" in f:
                gl = f["glyf"]
                out["bounds"] = [[getattr(gl[g], k, 0) for k in ("xMin", "yMin", "xMax", "yMax")] if gl[g].numberOfContours != 0 else None for g in order]
            out["has_name"] = "name" in f
            out["postscript_name"] = f["name"].getDebugName(6) if "name" in f else None
            cm = {}
            if "cmap" in f:
                for t in f["cmap"].tables:
                    cm[f"{t.platformID},{t.platEncID}"] = {str(k): order.index(v) for k, v in sorted(t.cmap.items())}
            out["cmap"] = cm
        else:
            from fontTools.cffLib import CFFFontSet
            from fontTools.pens.basePen import NullPen
            c = CFFFontSet()
            c.decompile(io.BytesIO(data), None)
            out["kind"] = "cff"
            out["glyph_count"] = len(c[c.fontNames[0]].charset)
            out["postscript_name"] = c.fontNames[0]
            top = c[c.fontNames[0]]
            out["cid_keyed"] = hasattr(top, "ROS")
            out["charset"] = list(top.charset)
            out["defaults"] = [getattr(top.Private, "defaultWidthX", 0), getattr(top.Private, "nominalWidthX", 0)] if hasattr(top, "Private") else None
            widths = {}
            for g in top.charset:
                cs = top.CharStrings[g]
                cs.draw(NullPen())        # running the charstring sets its width (the first operand, or defaultWidthX)
                widths[g] = cs.width
            out["cff_widths"] = widths
    except Exception as e:  # noqa: BLE001
        out = {"error": f"{type(e).__name__}: {e}"}
    json.dump(out, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
