"""From glyphs shown (extract_sim) to the extraction every library must give: the clean-up rules of the text-layout
page (exclusions, /ActualText, ligatures, folding, duplicates), and the word, line and block structure the case
author states by naming the glyphs that belong together."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

from .extract_sim import G, r3

LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl"}

BIDI_CONTROLS = set("‪‫‬‭‮⁦⁧⁨⁩‎‏؜")

DEFAULTS = {"collapseDuplicates": True, "decomposeLigatures": True, "foldCompatibilityForms": True,
            "includeClippedAndOffPage": False, "removeBidiControls": False}


def fold(text: str) -> str:
    """The compatibility decomposition of the ranges the options page names (UnicodeData.txt decomposition)."""
    out = []
    for ch in text:
        cp = ord(ch)
        if (0x2E80 <= cp <= 0x2FDF) or (0xF900 <= cp <= 0xFAFF) or (0x2F800 <= cp <= 0x2FA1F) or \
           (0xFB1D <= cp <= 0xFB4F) or (0xFB50 <= cp <= 0xFDFF) or (0xFE70 <= cp <= 0xFEFF):
            out.append(unicodedata.normalize("NFKD", ch))
        else:
            out.append(ch)
    return "".join(out)


def processed(glyphs: list[G], opts: dict, size: tuple[float, float]):
    """The glyphs that take part in extraction, as (original index, text) in content order."""
    o = dict(DEFAULTS)
    o.update(opts)
    keep: list[tuple[int, str]] = []
    for i, g in enumerate(glyphs):
        if not o["includeClippedAndOffPage"] and (g.clipped or g.offpage):
            continue
        text = g.text
        if g.span:
            text = g.actual if g.actual is not None else ""
        text = "".join("\ufffd" if 0xD800 <= ord(ch) <= 0xDFFF else ch for ch in text)      # unpaired surrogates (pairs are one code point in a Python string)
        if o["decomposeLigatures"]:
            text = "".join(LIGATURES.get(ch, ch) for ch in text)
        if o["foldCompatibilityForms"]:
            text = fold(text)
        keep.append((i, text))
    if o["collapseDuplicates"]:
        kept: list[tuple[int, str]] = []
        for i, text in keep:
            g = glyphs[i]
            dup = False
            for j, t2 in kept:
                h = glyphs[j]
                if t2 == text and h.vertical == g.vertical and abs(h.size - g.size) <= 0.05 * max(h.size, g.size) and \
                   abs(h.matrix[4] - g.matrix[4]) <= 0.1 * g.size and abs(h.matrix[5] - g.matrix[5]) <= 0.1 * g.size:
                    dup = True
                    break
            if not dup:
                kept.append((i, text))
        keep = kept
    return keep


def glyph_json(g: G, text: str) -> dict:
    col = None if g.color < 0 else "#%06x" % g.color
    return {"text": text, "font": g.font.name_out, "size": r3(g.size), "matrix": [r3(v) for v in g.matrix],
            "advance": r3(g.advance), "bounds": [r3(v) for v in g.bounds()], "vertical": g.vertical, "color": col,
            "renderMode": g.mode, "visible": g.visible, "mcid": g.mcid}


def glyph_extras(g: G) -> dict:
    x, y = g.matrix[4], g.matrix[5]
    q = g.box()
    from .extract_sim import apply
    ax, ay = apply(g.matrix, 0.25, 0.5)
    return {"applied": [r3(ax), r3(ay)], "ascent": -0.0 + (0.9 if not g.vertical else 0.9), "descent": -0.2 if not g.vertical else -0.2,
            "origin": [r3(x), r3(y)], "quad": [r3(v) for p in q for v in p], "clipped": g.clipped,
            "fillColor": g.color}


@dataclass
class Ln:
    """A line the author states: words are lists of glyph indices (as shown), cells the word indices that start a cell."""
    words: list
    cells: list | None = None
    direction: str = "ltr"
    vertical: bool = False
    texts: list | None = None        # word texts when the logical order differs from the order the glyphs were shown in


@dataclass
class Bk:
    lines: list
    role: str = "body"
    table: bool = False


def _union(bs):
    return [min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)]


def structure(glyphs: list[G], blocks: list[Bk], opts: dict, size, bounds=True) -> list[dict]:
    keep = processed(glyphs, opts, size)
    pos = {i: (n, t) for n, (i, t) in enumerate(keep)}
    out = []
    for b in blocks:
        lines = []
        for ln in b.lines:
            words, wtexts = [], []
            strip = opts.get("removeBidiControls")
            for wi, w in enumerate(ln.words):
                idx = [pos[i][0] for i in w if i in pos]
                if not idx:
                    continue
                text = "".join(pos[i][1] for i in w if i in pos) if not (ln.texts and ln.texts[wi] is not None) else ln.texts[wi]
                if strip:
                    text = "".join(ch for ch in text if ch not in BIDI_CONTROLS)
                    if not text:
                        continue
                wb = _union([[r3(v) for v in glyphs[i].bounds()] for i in w if i in pos])
                words.append({"text": text, "bounds": wb, "visible": any(glyphs[i].visible for i in w if i in pos), "glyphs": idx})
                wtexts.append(text)
            if not words:
                continue
            cells = ln.cells if ln.cells is not None else [0]
            # a cell list names words by their position among the stated words; dropped words shift it
            parts = []
            for k, wd in enumerate(words):
                if k and k in cells:
                    parts.append("\t")
                elif k:
                    parts.append(" ")
                parts.append(wd["text"])
            lines.append({"text": "".join(parts), "direction": ln.direction, "vertical": ln.vertical, "cells": cells,
                          "bounds": _union([w["bounds"] for w in words]), "words": words})
        if lines:
            out.append({"role": b.role, "table": b.table, "bounds": _union([l["bounds"] for l in lines]), "lines": lines})
    return out


def reading_text(blocks: list[dict]) -> str:
    return "\n\n".join("\n".join(l["text"] for l in b["lines"]) for b in blocks)


def strip_geometry(blocks: list[dict], keep_bounds=True) -> list[dict]:
    if keep_bounds:
        return blocks
    out = []
    for b in blocks:
        b = dict(b)
        b.pop("bounds", None)
        b["lines"] = []
        out.append(b)
    return out
