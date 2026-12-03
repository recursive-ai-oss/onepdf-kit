"""A small reference for Liang's hyphenation algorithm, written from the published description.

F. M. Liang, "Word Hy-phen-a-tion by Com-put-er" (Stanford, 1983), chapter 2, and the pattern semantics of TeX
(The TeXbook, appendix H): a pattern is letters with digits between them; `.` stands for the edge of a word. The word
is wrapped in dots, every pattern that occurs in it votes for the points between letters its digits name, the
largest vote at each point wins, and an odd result allows a hyphen there. An exception word with hyphens replaces
the patterns for that word. A hyphen is then kept only when at least `left_min` letters stand before it and
`right_min` after it, and words shorter than `min_word_length` or longer than 255 letters are left alone.

Break points are offsets in characters from the start of the word: a hyphen may be put before the character at each.
The data files are the pattern files of the hyph-utf8 collection (tools/gen/data/hyphenation).
"""

from __future__ import annotations

import re
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "hyphenation"
MAX_WORD = 255

# Each bundled language: its id, the pattern file stem, the exception files that apply (default: the language's own,
# when there is one), and the typesetting minimums its pattern file's header states (`hyphenmins`); a file that
# gives none for typesetting (German, Lithuanian) is taken as 2 and 2. The three Norwegian variants share one
# pattern set; the variants add their own exceptions to the common list.
LANGS = {
    "en-us": ("en-us", [], 2, 3), "en-gb": ("en-gb", [], 2, 3),
    "de-1996": ("de-1996", [], 2, 2), "de-1901": ("de-1901", [], 2, 2), "de-ch-1901": ("de-ch-1901", [], 2, 2),
    "fr": ("fr", [], 2, 2), "es": ("es", [], 2, 2), "it": ("it", [], 2, 2), "nl": ("nl", [], 2, 2),
    "pt": ("pt", [], 2, 3), "pl": ("pl", [], 2, 2), "da": ("da", [], 2, 2),
    "no": ("nb", ["no"], 2, 2), "nb": ("nb", ["no", "nb"], 2, 2), "nn": ("nb", ["no", "nn"], 2, 2),
    "bg": ("bg", [], 2, 2), "sk": ("sk", [], 2, 3), "sl": ("sl", [], 2, 2), "lt": ("lt", [], 2, 2),
    "et": ("et", [], 2, 3), "uk": ("uk", [], 2, 2), "gl": ("gl", [], 2, 2), "la": ("la", [], 2, 2),
    "cy": ("cy", [], 2, 3), "ga": ("ga", [], 2, 3), "el-monoton": ("el-monoton", [], 1, 1),
}


class Hyphenator:
    def __init__(self, patterns, exceptions=(), left_min=2, right_min=2, min_word_length=5):
        self.table = {}
        self.longest = 1
        for p in patterns:
            letters = re.sub(r"[0-9]", "", p)
            if not letters:
                continue
            votes = [0] * (len(letters) + 1)
            k = 0
            for ch in p:
                if ch.isdigit():
                    votes[k] = int(ch)
                else:
                    k += 1
            # TeX refuses a second pattern with the same letters; the cases never rely on how a library merges them.
            assert letters not in self.table, f"two patterns with the letters {letters!r}"
            self.table[letters] = votes
            self.longest = max(self.longest, len(letters))
        self.exceptions = {}
        for e in exceptions:
            e = e.strip()
            if not e:
                continue
            pts, k = [], 0
            for ch in e:
                if ch == "-":
                    pts.append(k)
                else:
                    k += 1
            self.exceptions[e.replace("-", "").lower()] = pts
        self.left_min, self.right_min, self.min_word_length = left_min, right_min, min_word_length

    def breaks(self, word: str) -> list[int]:
        w = word.lower()
        n = len(w)
        if n < self.min_word_length or n > MAX_WORD:
            return []
        if w in self.exceptions:
            pts = self.exceptions[w]
        else:
            wrapped = "." + w + "."
            votes = [0] * (len(wrapped) + 1)          # votes[i]: the point before wrapped[i]
            for i in range(len(wrapped)):
                for j in range(i + 1, min(len(wrapped), i + self.longest) + 1):
                    v = self.table.get(wrapped[i:j])
                    if v is not None:
                        for k, d in enumerate(v):
                            if d > votes[i + k]:
                                votes[i + k] = d
            # word letter m sits at wrapped[m + 1]; the point before it is votes[m + 1]
            pts = [m for m in range(1, n) if votes[m + 1] % 2 == 1]
        return [p for p in pts if p >= self.left_min and n - p >= self.right_min]


def read_lines(path: Path) -> list[str]:
    return [l.strip() for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


_cache: dict = {}


def bundled(lang: str, left_min=None, right_min=None, min_word_length=5) -> Hyphenator:
    stem, extra, left, right = LANGS[lang]
    pats = _cache.get(stem)
    if pats is None:
        pats = _cache[stem] = read_lines(DATA / f"hyph-{stem}.pat.txt")
    exc = []
    for s in _exception_files(lang):
        exc += read_lines(DATA / f"hyph-{s}.hyp.txt")
    return Hyphenator(pats, exc, left if left_min is None else left_min, right if right_min is None else right_min, min_word_length)


def _exception_files(lang: str) -> list[str]:
    extra = LANGS[lang][1]
    if extra:
        return extra
    return [lang] if (DATA / f"hyph-{lang}.hyp.txt").exists() else []


def exception_words(lang: str) -> list[str]:
    """The exception entries (with their hyphens) of a language's files."""
    out = []
    for s in _exception_files(lang):
        out += read_lines(DATA / f"hyph-{s}.hyp.txt")
    return out


def self_test() -> None:
    """Liang's own running example, worked by hand: the points of `hyphenation` are hy-phen-ation."""
    h = Hyphenator(["hy3ph", "he2n", "hena4", "hen5at", "1na", "n2at", "1tio", "2io", "o2n"], left_min=1, right_min=1, min_word_length=1)
    assert h.breaks("hyphenation") == [2, 6], h.breaks("hyphenation")


self_test()
