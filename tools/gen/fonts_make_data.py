"""The advances of the test font (tools/gen/fonts_make.py), for the cases' expectations: glyph order is .notdef, space, A-Z, a-z, 0-9, ..."""

ORDER = [".notdef", "space"] + list("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz") + ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "period", "comma", "hyphen", "acute", "eacute", "bullet"]


def adv(ch: str) -> int:
    name = ch if ch.isalpha() else {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine"}.get(ch, ch)
    if name == "space":
        return 300
    return 500 + (ORDER.index(name) % 7) * 50


def gid(name: str) -> int:
    """The glyph id of a glyph (or of a character) in the test font."""
    return ORDER.index(name if name in ORDER else {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine", " ": "space"}.get(name, name))


def bounds(ch: str, grow: int = 0) -> list:
    """The outline box of a glyph of the test font: a rectangle whose size depends on the glyph id (fonts_make.rect)."""
    name = ch if ch in ORDER else {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine"}[ch]
    i = ORDER.index(name)
    if name == "acute":
        return [0, 0, 120, 120]
    if name == "eacute":
        e = bounds("e", grow)
        return [min(e[0], 150), min(e[1], 520), max(e[2], 270), max(e[3], 640)]
    return [30, 0, 30 + 40 + (i % 5) * 60 + grow, 300 + (i % 9) * 50]
