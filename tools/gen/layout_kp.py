"""Knuth-Plass cases of the `layout` suite (rows `layouttext.linebreak.optimal` and the option rows).

The expected breaks come from a small reference implementation of the algorithm as the paper and the library's public notes state it
(boxes, glue stretching by half and shrinking by a third of a space, penalties for hyphenation points; badness 100*|r|^3;
demerits (linePenalty + badness)^2 +- penalty^2 with the consecutive-hyphen, final-hyphen and adjacent-fitness additions; passes at
the pre-tolerance without hyphens, then at the tolerance, then with emergency stretch). It keeps every (break, fitness class, line
count) state, so it finds the true optimum that the paper's pruned search approximates. Kit Mono at 10 pt advances 6 per character.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .layout_common import pa
from .layout_text import DR

INF = 10 ** 9
CH = 6.0
SH = "\u00ad"
DEFAULT = dict(tolerance=200, pre_tolerance=100, line_penalty=10, hyphen_penalty=50, explicit_hyphen_penalty=50, consecutive_hyphen_demerits=10000,
               final_hyphen_demerits=5000, adjacent_fitness_demerits=10000, looseness=0, emergency_stretch=0.1)


@dataclass
class Item:
    kind: str                # box, glue, pen
    width: float = 0.0
    stretch: float = 0.0
    shrink: float = 0.0
    penalty: float = 0.0
    flagged: bool = False
    text: str = ""
    hyphen: bool = False     # a hyphenation point (only used from the second pass)


def items_of(text: str) -> list:
    out: list = []
    for wi, word in enumerate(text.split(" ")):
        if wi:
            out.append(Item("glue", CH, CH / 2, CH / 3, text=" "))
        pieces = word.split(SH)
        for pi, piece in enumerate(pieces):
            if pi:
                out.append(Item("pen", CH, penalty=-1, flagged=True, hyphen=True))
            # an explicit hyphen inside a piece splits it into boxes with a zero-width penalty
            parts = piece.split("-")
            for k, part in enumerate(parts):
                last = k == len(parts) - 1
                out.append(Item("box", CH * (len(part) + (0 if last else 1)), text=part + ("" if last else "-")))
                if not last:
                    out.append(Item("pen", 0.0, penalty=-2, flagged=True))
    out.append(Item("glue", 0.0, 10 ** 6, 0.0, text=""))
    out.append(Item("pen", 0.0, penalty=-INF))
    return out


def solve(text: str, width: float, **opt):
    """(lines, hyphen flags). `solve.last_pass` is the pass that found the breaks (1-3), or 4 when none fitted: the last resort is not
    specified closely enough to judge, so the cases keep to paragraphs that the first three passes solve."""
    o = dict(DEFAULT, **opt)
    items = items_of(text)
    has_hyph = any(i.hyphen or (i.kind == "pen" and i.penalty == -2) for i in items)
    for tol, hyph, emerg in ((o["pre_tolerance"], False, 0.0), (o["tolerance"], True, 0.0), (o["tolerance"], True, o["emergency_stretch"] * width)):
        if tol == o["pre_tolerance"] and (not has_hyph or o["pre_tolerance"] < 0):
            continue
        res = run(items, width, o, tol, hyph, emerg)
        solve.last_pass = 1 + (0 if tol == o["pre_tolerance"] and not hyph else 1 if emerg == 0 else 2)
        if res:
            return lines_text(items, res)
    res = run(items, width, o, 10 ** 9, True, 0.0, lenient=True)
    solve.last_pass = 4
    if res is None:
        solve.last_pass = 5
        return [], []
    return lines_text(items, res)


def pen_value(it: Item, o) -> float:
    if it.kind != "pen":
        return 0.0
    if it.penalty == -INF:
        return -INF
    if it.hyphen:
        return o["hyphen_penalty"]
    if it.penalty == -2:
        return o["explicit_hyphen_penalty"]
    return it.penalty


def breakpoints(items, hyph):
    bp = []
    for i, it in enumerate(items):
        if it.kind == "glue" and i > 0 and items[i - 1].kind == "box":
            bp.append(i)
        elif it.kind == "pen" and (hyph or not (it.hyphen or it.penalty == -2)):
            bp.append(i)
        elif it.kind == "pen" and it.penalty == -INF:
            bp.append(i)
    return bp


def run(items, width, o, tol, hyph, emerg, lenient=False):
    bps = breakpoints(items, hyph)
    # prefix sums over everything after a break up to the next break
    n = len(items)
    pw = [0.0] * (n + 1); ps = [0.0] * (n + 1); pk = [0.0] * (n + 1)
    for i, it in enumerate(items):
        pw[i + 1] = pw[i] + (it.width if it.kind != "pen" else 0); ps[i + 1] = ps[i] + it.stretch; pk[i + 1] = pk[i] + it.shrink
    states = {(-1, 1, 0): (0.0, None, False)}  # (break position, fitness, lines) -> (demerits, prev, flagged)
    order = [(-1)] + bps
    for bi, b in enumerate(order[1:], 1):
        it = items[b]
        forced = it.kind == "pen" and it.penalty == -INF
        for (a, fit, ln), (dem, prev, aflag) in list(states.items()):
            if a >= b:
                continue
            start = a + 1
            # skip glue at the start of the line (discardable)
            while start < b and items[start].kind in ("glue", "pen") and start != b:
                start += 1
            w = pw[b] - pw[start] + (it.width if it.kind == "pen" and not forced else 0)
            st = ps[b] - ps[start] + emerg
            sk = pk[b] - pk[start]
            if forced:
                st = 10 ** 9
            if w < width:
                r = (width - w) / st if st > 0 else math.inf
            elif w > width:
                r = (width - w) / sk if sk > 0 else -math.inf
            else:
                r = 0.0
            if r < -1:
                continue
            bad = min(100 * abs(r) ** 3, 10000) if r != math.inf else 10000
            if bad > tol and not lenient:
                continue
            if r == math.inf and not lenient:
                continue
            pv = pen_value(it, o)
            d = (o["line_penalty"] + bad) ** 2
            d += (pv ** 2 if pv >= 0 else (-(pv ** 2) if pv > -INF else 0)) if it.kind == "pen" else 0
            flagged = it.kind == "pen" and it.flagged
            if flagged and aflag:
                d += o["consecutive_hyphen_demerits"]
            if forced and aflag:
                d += o["final_hyphen_demerits"]
            cls = 0 if r < -0.5 else 1 if r <= 0.5 else 2 if r <= 1 else 3
            if abs(cls - fit) > 1:
                d += o["adjacent_fitness_demerits"]
            key = (b, cls, ln + 1)
            tot = dem + d
            if key not in states or tot < states[key][0]:
                states[key] = (tot, (a, fit, ln), flagged)
    finals = [(k, v) for k, v in states.items() if k[0] == order[-1]]
    if not finals:
        return None
    best_dem = min(v[0] for k, v in finals)
    base = min((k for k, v in finals if v[0] == best_dem), key=lambda k: k[2])
    target = base[2]
    if o["looseness"]:
        want = base[2] + o["looseness"]
        cand = sorted({k[2] for k, v in finals}, key=lambda c: (abs(c - want), -c if o["looseness"] > 0 else c))
        target = cand[0]
    pick = min(((v[0], k) for k, v in finals if k[2] == target))[1]
    path = []
    key = pick
    while key and key[0] != -1:
        path.append(key[0])
        key = states[key][1]
    return list(reversed(path))


def lines_text(items, path):
    out, a = [], -1
    for b in path:
        s = []
        for i in range(a + 1, b):
            it = items[i]
            if it.kind in ("box", "glue"):
                s.append(it.text)
        out.append(("".join(s)).strip(" "))
        a = b
    return out, [items[b].hyphen for b in path]


def kp(path, row, refs, text, width, opts=None, para=None, expect_lines=None, **kw):
    from .layout_break import MONO, L
    lines, hy = solve(text, width, **(opts or {}))
    exp = [L(t.replace(SH, ""), ends_with_hyphen=h) for t, h in zip(lines, hy)]
    par = {"alignment": "justify", "line_break_mode": "knuth_plass"}
    if opts:
        par["knuth_plass"] = {k: v for k, v in opts.items()}
    if para:
        par.update(para)
    return pa(path, row, refs, [(text, MONO)], width, {"lines": exp}, paragraph=par, **kw)


# (text, width, options) found by searching random paragraphs for ones whose optimum depends on the option and that the first three passes
# solve; the lines come from solve().
SEARCHED = {
    'default': [
        ('aa aaaaaaa\xadaa a aaa aaaa\xadaaaaa aa aaa a aa aaaaa aa\xadaaaa aaa aaaaa aaa', 72, {}),
        ('aa a aaaa aa a a a aaa aaa a aaa aaaaaa aa\xadaaaa aaa aa aaaa aa aaaa aa aaaa aaa aaa\xadaaa', 72, {}),
    ],
    'hyph0': [
        ('aaa aaaaaa\xadaaa aaa aa a aa aaa aaa aaa aaa aaa aaaaa aaaa aa aaaaaa aa aaa aa aaa', 66, {'hyphen_penalty': 0}),
    ],
    'lp_hi': [
        ('aa aaaa aa aaa aa aaa aaaa aaa aa a aaaaa aaa aaa aa-aaa aaa aa aaa a aaaaaaaaa a aa aa\xadaaaa a', 66, {'line_penalty': 1000}),
        ('aaa aaaaaa\xadaaa aaa aa a aa aaa aaa aaa aaa aaa aaaaa aaaa aa aaaaaa aa aaa aa aaa', 66, {'line_penalty': 1000}),
    ],
    'adj0': [
        ('aaa aaa a aa aaa\xadaaa aaa aaaaaa\xadaa aa aaaa aaa aa aaaa aaaaaa aaaa aaa-aa a aaaa aaaa aaa\xadaaaaa aaaaa aa aaaaa\xadaaaa aa a', 66, {'adjacent_fitness_demerits': 0}),
        ('aa a aaaa\xadaa a aaaa\xadaaaaa aaaa aaaa\xadaa aaa a aaaaa aa aaaaa aaa aaa aa aa', 66, {'adjacent_fitness_demerits': 0}),
    ],
    'final0': [
        ('aaaaaaaa a aaaaaa aa aaaa aaa aa a aa aa aa aaaaa aaa\xadaaaaaa aaaa', 66, {'final_hyphen_demerits': 0}),
        ('aa\xadaaaaaaa aaaa\xadaa aaa aaa aaaaa aa aaaaaa aa aaaaaa a aa aaa aaaaa aa\xadaaaaaaa aa', 60, {'final_hyphen_demerits': 0}),
    ],
    'consec0': [
        ('aaa aaa\xadaaa aaa aa aa-aaa aaaa\xadaa aaaaa\xadaaaa aaaa a aa a aaa aa aaaaa', 60, {'consecutive_hyphen_demerits': 0}),
        ('aaa a aaa a aaaa\xadaa a a aaaaaaaa a aaa aaaa\xadaa aaaaaa-aa aaa aa aaa', 60, {'consecutive_hyphen_demerits': 0}),
    ],
    'tol_lo': [
        ('aaa aaa\xadaaa aaa aa aa-aaa aaaa\xadaa aaaaa\xadaaaa aaaa a aa a aaa aa aaaaa', 60, {'tolerance': 40, 'pre_tolerance': 20}),
        ('aa aaaaaaaa aaa aaa aaa aaaaaa aaa a aaa aaaaa aaaa a aaaa aaaa aaaa\xadaa aaaaaaa-aa aa aaa', 66, {'tolerance': 40, 'pre_tolerance': 20}),
    ],
    'tol_hi': [
        ('a aaaa aaa aaaa a aa aaa a aaa aaa aaaa\xadaa aa aaaa aaa aa aa aaaaaa aaa', 60, {'tolerance': 10000, 'pre_tolerance': 10000}),
        ('aa a aa\xadaaaa aa aaaa a a aaa aaaa\xadaa a aa-aaa aa aaaaa a a', 72, {'tolerance': 10000, 'pre_tolerance': 10000}),
    ],
    'loose-1': [
        ('aa aaaa aa aaa aa aaa aaaa aaa aa a aaaaa aaa aaa aa-aaa aaa aa aaa a aaaaaaaaa a aa aa\xadaaaa a', 66, {'looseness': -1}),
        ('aaaaaaaa a aaaaaa aa aaaa aaa aa a aa aa aa aaaaa aaa\xadaaaaaa aaaa', 66, {'looseness': -1}),
    ],
    'loose-2': [
        ('aa aaaa aa aaa aa aaa aaaa aaa aa a aaaaa aaa aaa aa-aaa aaa aa aaa a aaaaaaaaa a aa aa\xadaaaa a', 66, {'looseness': -2}),
        ('aaaaaaaa a aaaaaa aa aaaa aaa aa a aa aa aa aaaaa aaa\xadaaaaaa aaaa', 66, {'looseness': -2}),
    ],
    'emerg_hi': [
        ('aa a aaaa aa a a a aaa aaa a aaa aaaaaa aa\xadaaaa aaa aa aaaa aa aaaa aa aaaa aaa aaa\xadaaa', 72, {'emergency_stretch': 0.5, 'tolerance': 20, 'pre_tolerance': 10}),
        ('aaa aa\xadaaaa a aaaaaaaa aaa a aaaa\xadaaaaa aaa aaa aa a aaa aaa aa aa aaaa aaa\xadaaa a aaaaa\xadaaa aaa aa aaa\xadaaaaaa', 72, {'emergency_stretch': 0.5, 'tolerance': 20, 'pre_tolerance': 10}),
    ],
    'hyph_hi': [
        ('aaaaa aa aa a aa aa a aaaa a aa aa a aaa aaa aaaaaa aaa aaaaaa\xadaa', 72, {'hyphen_penalty': 10000}),
        ('aaaaa\xadaaa a a aa aa-aaa aa aa aaaaa aa aaaaa aaaa aaa aaaaaa\xadaa aaaaa', 72, {'hyphen_penalty': 10000}),
    ],
    'expl_hi': [
        ('aaa\xadaaa aaa aa aaaaaa-aa aa a aaa aaaa aa-aaa aaa\xadaaa aaaa a aa aaaa aa aaaa a aaaa aa a', 72, {'explicit_hyphen_penalty': 10000}),
        ('aa aaaa aa aaaaa aaa aa aaaa a a aa aaa aa aa aaaaa\xadaaaa a aa aa a aa-aaaa', 66, {'explicit_hyphen_penalty': 10000}),
    ],
    'loose+1': [
        ('aaaa aa\xadaaaa aaa aaaaaa aaa aaa-aa aaa a aaa\xadaaa aaaaa\xadaaa aa aaaa aa aaa aaa aa aa a aaaa aaa aaaaaa\xadaaa', 72, {'looseness': 1}),
        ('aa aaa aaa aa aaa\xadaaa aa aaa aaa a aaaaaa\xadaaa aaa a aaaaa aaaa aaa', 66, {'looseness': 1}),
    ],
    'loose+2': [
        ('aaaa aa\xadaaaa aaa aaaaaa aaa aaa-aa aaa a aaa\xadaaa aaaaa\xadaaa aa aaaa aa aaa aaa aa aa a aaaa aaa aaaaaa\xadaaa', 72, {'looseness': 2}),
        ('aa aaa aaa aa aaa\xadaaa aa aaa aaa a aaaaaa\xadaaa aaa a aaaaa aaaa aaa', 66, {'looseness': 2}),
    ],
}


K = f"{DR}, Knuth-Plass line breaking"

# option -> (row, what it does, option names shown in the case id)
ROWS = {
    "default": ("layouttext.linebreak.optimal", "the default options (TeX's plain values)"),
    "hyph0": ("layouttext.linebreak.penalties", "HyphenPenalty 0: a soft hyphen costs nothing"),
    "hyph_hi": ("layouttext.linebreak.penalties", "HyphenPenalty 10000: hyphenating is avoided"),
    "expl0": ("layouttext.linebreak.penalties", "ExplicitHyphenPenalty 0: a break after a hyphen in the text is free"),
    "expl_hi": ("layouttext.linebreak.penalties", "ExplicitHyphenPenalty 10000: a break after a hyphen in the text is avoided"),
    "lp_hi": ("layouttext.linebreak.penalties", "LinePenalty 1000: fewer lines"),
    "adj0": ("layouttext.linebreak.demerits", "AdjacentFitnessDemerits 0"),
    "final0": ("layouttext.linebreak.demerits", "FinalHyphenDemerits 0"),
    "consec0": ("layouttext.linebreak.demerits", "ConsecutiveHyphenDemerits 0"),
    "tol_hi": ("layouttext.linebreak.tolerance", "Tolerance and PreTolerance 10000: any badness accepted"),
    "tol_lo": ("layouttext.linebreak.tolerance", "a low Tolerance and PreTolerance"),
    "tol_lo2": ("layouttext.linebreak.tolerance", "Tolerance 100 and PreTolerance 50"),
    "pre_neg": ("layouttext.linebreak.tolerance", "a negative PreTolerance: hyphens are always considered"),
    "loose+1": ("layouttext.linebreak.looseness", "Looseness 1: one line more than the optimum"),
    "loose+2": ("layouttext.linebreak.looseness", "Looseness 2: two lines more than the optimum"),
    "loose-1": ("layouttext.linebreak.looseness", "Looseness -1: one line fewer than the optimum"),
    "loose-2": ("layouttext.linebreak.looseness", "Looseness -2: two lines fewer than the optimum"),
    "emerg0": ("layouttext.linebreak.emergency", "EmergencyStretch 0"),
    "emerg_hi": ("layouttext.linebreak.emergency", "EmergencyStretch 0.5 of the width"),
}
SLUG = {"hyph0": "hyphen-penalty-zero", "hyph_hi": "hyphen-penalty-high", "expl0": "explicit-hyphen-penalty-zero", "expl_hi": "explicit-hyphen-penalty-high",
        "lp_hi": "line-penalty-high", "adj0": "adjacent-fitness-demerits-zero", "final0": "final-hyphen-demerits-zero", "consec0": "consecutive-hyphen-demerits-zero",
        "tol_hi": "tolerance-high", "tol_lo": "tolerance-low", "tol_lo2": "tolerance-100", "pre_neg": "pre-tolerance-negative", "loose+1": "looseness-plus-one",
        "loose+2": "looseness-plus-two", "loose-1": "looseness-minus-one", "loose-2": "looseness-minus-two", "emerg0": "emergency-stretch-zero",
        "emerg_hi": "emergency-stretch-half", "default": "default"}


def cases():
    from .layout_break import MONO, L
    out = []
    for key, items in SEARCHED.items():
        row, what = ROWS[key]
        for n, (text, width, opts) in enumerate(items, 1):
            out.append(kp(f"break/knuth-plass/{SLUG[key]}-{n}", row, [K, f"Knuth-Plass: {what}"], text, width, opts))
    # The breaker takes the whole paragraph into account: the greedy answer for the first of these differs.
    gtext, gw, _ = differing()
    out.append(pa("break/knuth-plass/greedy-is-the-default", "layouttext.linebreak.greedy", [K, f"{DR}, Knuth-Plass: greedy stays the default and its output does not change"],
                  [(gtext, MONO)], gw, {"lines": [L(t) for t in greedy_lines(gtext, gw)]}, paragraph={"alignment": "justify"}))
    return out + element_cases() + limit_cases()


def greedy_lines(text, width):
    """First fit over the same material: words, soft hyphens (a break costs the hyphen's width) and breaks after a hyphen in the text."""
    def w(x):
        return len(x.replace(SH, "")) * CH

    out, line = [], ""
    pending = text.split(" ")
    while pending:
        word = pending.pop(0)
        cand = (line + " " + word) if line else word
        if w(cand) <= width + 1e-9:
            line = cand
            continue
        # The longest head of this word (cut at a soft hyphen) that still fits on the line with a hyphen.
        head_at, parts = -1, word.split(SH)
        for k in range(1, len(parts)):
            head = SH.join(parts[:k])
            if w((line + " " if line else "") + head) + CH <= width + 1e-9:
                head_at = k
        if head_at > 0:
            out.append(((line + " " if line else "") + SH.join(parts[:head_at])).replace(SH, ""))
            line = ""
            pending.insert(0, SH.join(parts[head_at:]))
        elif line:
            out.append(line.replace(SH, ""))
            line = ""
            pending.insert(0, word)
        else:
            line = word
    out.append(line.replace(SH, ""))
    return out


def differing(plain=False):
    """The first searched paragraph (default options) whose optimal breaks differ from the first-fit breaks; `plain` drops the soft hyphens first."""
    for text, width, _ in SEARCHED["default"] + [x for k, v in SEARCHED.items() if k != "default" for x in v]:
        if plain:
            text = text.replace(SH, "")
        if solve.__call__(text, width)[0] != greedy_lines(text, width) and (solve(text, width), solve.last_pass)[1] < 4:
            return text, width, {}
    raise AssertionError("no searched paragraph separates the two breakers")


def element_cases():
    from .layout_text import TX, tc
    from .layout_common import text as T_
    out = []
    t, tw, _ = differing(plain=True)
    e = [K, f"{DR}, Knuth-Plass: opt in per text with OptimalLineBreaks (GreedyLineBreaks opts out), or for every text of the document"]
    lines_kp, _ = solve(t, tw)
    lines_gr = greedy_lines(t, tw)
    assert lines_kp != lines_gr, (lines_kp, lines_gr)
    mk = lambda ls: [T_(x, 0, 8 + 10 * i, line=True, **({"x1": tw} if " " in x else {"x1": CH * len(x)})) for i, x in enumerate(ls[:-1])] + [T_(ls[-1], 0, 8 + 10 * (len(ls) - 1), line=True)]  # noqa: E731
    out.append(tc("break/knuth-plass/text-opt-in", "layouttext.linebreak.optimal", e, TX(t, ["optimal_line_breaks"], ["justify"], decorate=[("width", tw)]), mk(lines_kp), extra_expect={"overlap_ok": False}))
    out.append(tc("break/knuth-plass/text-is-greedy-without-it", "layouttext.linebreak.greedy", e, TX(t, ["justify"], decorate=[("width", tw)]), mk(lines_gr)))
    out.append(tc("break/knuth-plass/text-opts-out-of-the-document", "layouttext.linebreak.greedy", e, TX(t, ["greedy_line_breaks"], ["justify"], decorate=[("width", tw)]), mk(lines_gr), docprops={"line_breaking": "knuth_plass"}))
    out.append(tc("break/knuth-plass/document-wide", "layouttext.linebreak.optimal", e, TX(t, ["justify"], decorate=[("width", tw)]), mk(lines_kp), docprops={"line_breaking": "knuth_plass"}))
    return out


def limit_cases():
    from .layout_break import MONO, L
    out = []
    r = [f"{DR}, Knuth-Plass: a hard line of more than 500000 clusters (KnuthPlassOptions.MaxItems) is broken greedily and ShapedParagraph.Warnings says so"]
    par = {"alignment": "justify", "line_break_mode": "knuth_plass"}
    out.append(pa("break/knuth-plass/limit-default-item-bound-falls-back-to-greedy", "layouttext.linebreak.maxitems", r, [("ab ", MONO)], 60, {"warnings": True, "line_count": 56667}, paragraph=par, repeat=170000))
    out.append(pa("break/knuth-plass/limit-just-under-the-bound-no-warning", "layouttext.linebreak.maxitems", r, [("ab ", MONO)], 60, {"warnings": False, "line_count": 41667}, paragraph=par, repeat=166666))
    out.append(pa("break/knuth-plass/limit-under-the-bound-no-warning", "layouttext.linebreak.maxitems", r, [("ab ", MONO)], 60, {"warnings": False, "line_count": 2501}, paragraph=par, repeat=10001))
    return out
