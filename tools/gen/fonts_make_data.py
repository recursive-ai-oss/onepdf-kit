"""The advances of the test font (tools/gen/fonts_make.py), for the cases' expectations: glyph order is .notdef, space, A-Z, a-z, 0-9, ..."""

ORDER = [".notdef", "space"] + list("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz") + ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "period", "comma", "hyphen", "acute", "eacute", "bullet"]


def adv(ch: str) -> int:
    name = ch if ch.isalpha() else {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine"}.get(ch, ch)
    if name == "space":
        return 300
    return 500 + (ORDER.index(name) % 7) * 50
