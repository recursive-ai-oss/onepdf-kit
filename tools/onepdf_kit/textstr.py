"""PDF text strings (ISO 32000-2 7.9.2.2) as text."""

from __future__ import annotations

PDFDOC_HIGH = {0x80: "\u2022", 0x81: "\u2020", 0x82: "\u2021", 0x83: "\u2026", 0x84: "\u2014", 0x85: "\u2013",
               0x86: "\u0192", 0x87: "\u2044", 0x88: "\u2039", 0x89: "\u203a", 0x8A: "\u2212", 0x8B: "\u2030",
               0x8C: "\u201e", 0x8D: "\u201c", 0x8E: "\u201d", 0x8F: "\u2018", 0x90: "\u2019", 0x91: "\u201a",
               0x92: "\u2122", 0x93: "\ufb01", 0x94: "\ufb02", 0x95: "\u0141", 0x96: "\u0152", 0x97: "\u0160",
               0x98: "\u0178", 0x99: "\u017d", 0x9A: "\u0131", 0x9B: "\u0142", 0x9C: "\u0153", 0x9D: "\u0161",
               0x9E: "\u017e", 0xA0: "\u20ac"}


def text_of(raw: bytes) -> str | None:
    """A PDF text string (ISO 32000-2 7.9.2.2) as text, or None when some byte has no meaning in it."""
    if raw[:2] == b"\xfe\xff":
        return raw[2:].decode("utf-16-be", "replace")
    if raw[:2] == b"\xff\xfe":
        return raw[2:].decode("utf-16-le", "replace")
    if raw[:3] == b"\xef\xbb\xbf":
        return raw[3:].decode("utf-8", "replace")
    out = []
    for b in raw:
        if b in PDFDOC_HIGH:
            out.append(PDFDOC_HIGH[b])
        elif 0x18 <= b <= 0x1F:
            out.append("\u02d8\u02c7\u02c6\u02d9\u02dd\u02db\u02da\u02dc"[b - 0x18])
        elif b in (0x7F, 0x9F, 0xAD):
            return None
        else:
            out.append(chr(b))
    return "".join(out)
