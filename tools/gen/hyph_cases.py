"""Cases of the `hyphenation` suite (feature rows `hyphenation.*`).

Every expected break point is computed by the small Liang reference in `hyph_ref.py` from a pattern set: the bundled
languages' cases use the public pattern files (tools/gen/data/hyphenation), the custom cases use patterns written here.
A word's expectation never comes from the library under test.
"""

from __future__ import annotations

import unicodedata

from .casegen import Spec
from . import hyph_ref as ref

DOC = "onepdf-csharp docs/layout-text.md (Hyphenation patterns)"
XML = "package XML documentation of OnePdf.Hyphenation"
LIANG = "F. M. Liang, Word Hy-phen-a-tion by Com-put-er (1983)"
PROV_FILE = {"generator": "tools/gen/hyph_cases.py: every expected break point is computed by tools/gen/hyph_ref.py (Liang's algorithm) from the pattern files in tools/gen/data/hyphenation",
             "witness": "construction: the reference applies the language's public pattern and exception files (hyph-utf8 commit 5684c0f) with the minimums the file's header states"}
PROV_OWN = {"generator": "tools/gen/hyph_cases.py: the patterns, exceptions, words and expected break points are written by the generator",
            "witness": "construction: tools/gen/hyph_ref.py applies Liang's algorithm; the first example is worked by hand in the reference's self test"}
PROV_DOC = {"generator": "tools/gen/hyph_cases.py", "witness": "spec: the statements of the library's public documentation (layout-text.md, Hyphenation patterns) and the packages' XML documentation"}


def nfc(s):
    return unicodedata.normalize("NFC", s)


# A dozen ordinary words per language, in their native spelling (no apostrophes or hyphens).
WORDS = {
    "en-us": "hyphenation international programming extraordinary communication typography algorithm mathematics dictionary understanding beautiful",
    "en-gb": "organisation neighbourhood hyphenation development characteristic television archaeology photograph colourful",
    "de-1996": "Donaudampfschifffahrtsgesellschaft Zusammenarbeit Straßenbahn Silbentrennung Rechtsschutzversicherung Bundesregierung Freundschaft Entwicklung Wörterbuch Kindergarten",
    "de-1901": "Donaudampfschiffahrtsgesellschaft Zusammenarbeit Silbentrennung Stauballergie Bundesregierung Freundschaft Entwicklung Wörterbuch Kindergarten Zucker",
    "de-ch-1901": "Donaudampfschiffahrtsgesellschaft Zusammenarbeit Silbentrennung Bundesregierung Freundschaft Entwicklung Wörterbuch Kindergarten Zucker Strasse",
    "fr": "anticonstitutionnellement développement programmation information extraordinaire bibliothèque gouvernement éléphant ordinateur université",
    "es": "hipopótamo desarrollo extraordinario programación biblioteca comunicación ferrocarril pingüino universidad",
    "it": "internazionale programmazione straordinario biblioteca università elefante sviluppo scrivania ferrovia",
    "nl": "waterverf ontwikkeling programmeren internationaal bibliotheek verjaardag gelegenheid aardappel",
    "pt": "internacional desenvolvimento programação extraordinário biblioteca comunicação felicidade abacaxi universidade",
    "pl": "międzynarodowy programowanie rozwiązanie biblioteka przedszkole współpraca wyjątkowy uniwersytet",
    "da": "internationale udvikling programmering bibliotek forældre fødselsdag virksomhed universitet",
    "no": "internasjonal utvikling programmering bibliotek forelesning fødselsdag virksomhet universitet",
    "nb": "internasjonal utvikling programmering bibliotek forelesning fødselsdag virksomhet universitet",
    "nn": "internasjonal utvikling programmering bibliotek forelesing fødselsdag verksemd universitet",
    "bg": "международен програмиране библиотека развитие българският университет сътрудничество",
    "sk": "medzinárodný programovanie knižnica rozvoj predškolský spolupráca univerzita",
    "sl": "mednarodni programiranje knjižnica razvoj sodelovanje univerza računalnik",
    "lt": "tarptautinis programavimas biblioteka vystymasis bendradarbiavimas universitetas",
    "et": "rahvusvaheline programmeerimine raamatukogu arendus koostöö ülikool",
    "uk": "міжнародний програмування бібліотека розвиток університет співпраця",
    "gl": "internacional desenvolvemento programación biblioteca comunicación cooperación universidade",
    "la": "ecclesiasticus bibliotheca universitas scientia aequalitas temporibus fortunatus",
    "cy": "rhyngwladol datblygiad rhaglenni llyfrgell cydweithrediad prifysgol",
    "ga": "idirnáisiúnta forbairt ríomhchlárú leabharlann comhoibriú ollscoil",
    "el-monoton": "διεθνής προγραμματισμός βιβλιοθήκη ανάπτυξη πανεπιστήμιο συνεργασία",
}
LANGS = list(ref.LANGS)
assert set(WORDS) == set(LANGS) and len(LANGS) == 26


def spec(path, rows, refs, args, expect, prov):
    rows = [rows] if isinstance(rows, str) else rows
    return Spec(id=f"own:hyphenation/{path}", suite="hyphenation", refs=list(refs), expect=expect, args=args, op="hyphenate",
                tags=[f"feature:{r}" for r in rows], provenance=prov)


def breaks_of(h, words):
    return {w: h.breaks(w) for w in words}


def options_arg(left=None, right=None, minlen=None):
    o = {}
    if minlen is not None:
        o["min_word_length"] = minlen
    if left is not None:
        o["left_min"] = left
    if right is not None:
        o["right_min"] = right
    return o


def bundled_case(path, rows, refs, lang, words, left=None, right=None, minlen=None, prov=PROV_FILE, extra=None):
    h = ref.bundled(lang, left, right, 5 if minlen is None else minlen)
    args = {"action": "breaks", "language": lang, "words": words}
    o = options_arg(left, right, minlen)
    if o:
        args["options"] = o
    value = {"language": lang, "left_min": h.left_min, "right_min": h.right_min, "breaks": breaks_of(h, words)}
    if h.min_word_length >= 2:     # a minimum of 1 and 2 hyphenate the same words (a break needs two letters)
        value["min_word_length"] = h.min_word_length
    return spec(path, rows, refs, args, {"value": value}, prov)


def custom_case(path, rows, refs, patterns, words, exceptions=(), left=None, right=None, minlen=None, prov=PROV_OWN):
    h = ref.Hyphenator(patterns, exceptions, 2 if left is None else left, 2 if right is None else right, 5 if minlen is None else minlen)
    args = {"action": "custom", "patterns": list(patterns), "exceptions": list(exceptions), "words": words}
    o = options_arg(left, right, minlen)
    if o:
        args["options"] = o
    value = {"breaks": breaks_of(h, words)}
    if left is not None:
        value["left_min"] = left
    if right is not None:
        value["right_min"] = right
    if minlen is not None and minlen >= 2:
        value["min_word_length"] = minlen
    return spec(path, rows, refs, args, {"value": value}, prov)


def cases() -> list:
    from . import hyph_layout
    return languages_cases() + pattern_cases() + option_cases() + custom_cases() + auto_cases() + hyph_layout.cases()


# -- hyphenation.languages -------------------------------------------------------------------------------------------

def languages_cases():
    out = []
    r = [DOC + ": Hyphenators.Languages lists the 26 bundled ids"]
    out.append(spec("languages/list", "hyphenation.languages", r, {"action": "languages"}, {"value_set": sorted(LANGS)}, PROV_DOC))
    out.append(spec("languages/every-id-is-supported", "hyphenation.languages", r, {"action": "supported", "tags": LANGS}, {"value": {l: True for l in LANGS}}, PROV_DOC))
    gone = ["xx", "sv", "fi", "is", "ca", "hr", "ru", "tr", "eo", "cs", "hu", "lv", "ro"]
    out.append(spec("languages/not-bundled-are-unsupported", "hyphenation.languages",
                    [DOC + ": not bundled for licence reasons: Swedish, Finnish, Icelandic, Catalan, Croatian, Russian, Turkish, Esperanto, Czech, Hungarian, Latvian and Romanian"],
                    {"action": "supported", "tags": gone}, {"value": {t: False for t in gone}}, PROV_DOC))
    out.append(spec("languages/every-id-resolves-to-itself", "hyphenation.languages", r, {"action": "resolve", "tags": LANGS}, {"value": {l: l for l in LANGS}}, PROV_DOC))
    rr = [DOC + ": Resolve maps a tag to one of them (`en` is American unless the region is GB, AU, NZ, IE, ZA, IN, SG or HK; `de` is the 1996 spelling, `de-1901` the traditional one, `de-CH` the Swiss traditional patterns; `pt-BR` is `pt`)"]
    gb = ["en-GB", "en-AU", "en-NZ", "en-IE", "en-ZA", "en-IN", "en-SG", "en-HK"]
    out.append(spec("languages/resolve-english-regions", "hyphenation.languages", rr, {"action": "resolve", "tags": ["en", "en-US", "en-CA"] + gb},
                    {"value": {"en": "en-us", "en-US": "en-us", "en-CA": "en-us", **{t: "en-gb" for t in gb}}}, PROV_DOC))
    out.append(spec("languages/resolve-german-and-portuguese", "hyphenation.languages", rr, {"action": "resolve", "tags": ["de", "de-DE", "de-AT", "de-1901", "de-CH", "pt", "pt-BR"]},
                    {"value": {"de": "de-1996", "de-DE": "de-1996", "de-AT": "de-1996", "de-1901": "de-1901", "de-CH": "de-ch-1901", "pt": "pt", "pt-BR": "pt"}}, PROV_DOC))
    xr = [XML + ": Tags are case-insensitive and may use _; every other tag is matched by its primary subtag; de-CH-1996 is reformed; el is monotonic Greek"]
    out.append(spec("languages/resolve-tag-spelling", "hyphenation.languages", xr,
                    {"action": "resolve", "tags": ["EN-gb", "en_GB", "De_ch", "PT_br", "FR", "fr-FR", "fr-CA", "es-MX", "nb-NO", "nn-NO", "pl-PL", "de-CH-1996", "el", "el-GR", "uk-UA"]},
                    {"value": {"EN-gb": "en-gb", "en_GB": "en-gb", "De_ch": "de-ch-1901", "PT_br": "pt", "FR": "fr", "fr-FR": "fr", "fr-CA": "fr", "es-MX": "es", "nb-NO": "nb",
                               "nn-NO": "nn", "pl-PL": "pl", "de-CH-1996": "de-1996", "el": "el-monoton", "el-GR": "el-monoton", "uk-UA": "uk"}}, PROV_DOC))
    out.append(spec("languages/supported-tag-spelling", "hyphenation.languages", xr,
                    {"action": "supported", "tags": ["en", "EN-us", "en_GB", "pt_BR", "de-CH", "", "x", "english"]},
                    {"value": {"en": True, "EN-us": True, "en_GB": True, "pt_BR": True, "de-CH": True, "": False, "x": False, "english": False}}, PROV_DOC))
    out.append(spec("languages/resolve-unsupported-is-null", "hyphenation.languages", [DOC + ": For gives null when none is bundled"],
                    {"action": "resolve", "tags": ["xx", "sv", "ru", ""]}, {"value": {"xx": None, "sv": None, "ru": None, "": None}}, PROV_DOC))
    out.append(spec("languages/for-unsupported-gives-nothing", "hyphenation.languages", [DOC + ": Hyphenators.For gives null when none is bundled"],
                    {"action": "breaks", "language": "xx", "words": ["hyphenation"]}, {"value": None}, PROV_DOC))
    return out


# -- hyphenation.pattern ---------------------------------------------------------------------------------------------

def pattern_cases():
    out = []
    r = [LIANG, "hyph-utf8 pattern files (tools/gen/data/hyphenation)", DOC + ": Words under 5 characters are not hyphenated; the minimums are the language's own"]
    for lang in LANGS:
        words = [nfc(w) for w in WORDS[lang].split()]
        out.append(bundled_case(f"pattern/{lang}", "hyphenation.pattern", r, lang, words))
    # the exception lists of the pattern files: they replace the patterns for that word
    for lang in LANGS:
        exc = ref.exception_words(lang)
        if not exc:
            continue
        words = [e.replace("-", "") for e in exc]
        words = words[:40]
        h = ref.bundled(lang)
        plain = ref.Hyphenator([l for l in ref.read_lines(ref.DATA / f"hyph-{ref.LANGS[lang][0]}.pat.txt")], [], h.left_min, h.right_min, 5)
        assert any(h.breaks(w) != plain.breaks(w) for w in words), f"{lang}: the exceptions never differ from the patterns"
        out.append(bundled_case(f"pattern/exceptions/{lang}", ["hyphenation.pattern"], r + ["the language's \\hyphenation list: the entry replaces the patterns"], lang, words))
    # the letter case of the word does not matter
    base = ["hyphenation", "Hyphenation", "HYPHENATION", "hYpHeNaTiOn", "international", "INTERNATIONAL", "International"]
    out.append(bundled_case("pattern/letter-case-is-folded", "hyphenation.pattern", r + ["The TeXbook, appendix H: words are matched in lower case"], "en-us", base))
    out.append(bundled_case("pattern/letter-case-is-folded-german", "hyphenation.pattern", r + ["The TeXbook, appendix H: words are matched in lower case"], "de-1996",
                            [nfc(w) for w in ("Straßenbahn", "STRASSENBAHN", "Wörterbuch", "WÖRTERBUCH", "Äpfelkuchen", "ÄPFELKUCHEN")]))
    # words the language has nothing to say about, very short words, words with unknown letters
    odd = ["a", "ab", "abcd", "xyzzy", "qqqqqqqq", "zzzzzzzzzz", "12345678", "hyphenation2", "table", "tables"]
    out.append(bundled_case("pattern/short-and-unusual-words", "hyphenation.pattern", r, "en-us", odd))
    return out


# -- hyphenation.options ---------------------------------------------------------------------------------------------

def option_cases():
    out = []
    r = [DOC + ": Words under 5 characters are not hyphenated; at least LeftMin letters stay before a hyphen and RightMin after it; all three are set through HyphenationOptions", XML]
    ladder = ["tab", "table", "tablet", "tabulate", "hyphenation", "recognition", "mathematics", "typography", "understanding", "internationalization", "electroencephalography"]
    for lang, words in (("en-us", ladder), ("de-1996", [nfc(w) for w in ("Tat", "Tafel", "Tische", "Bücherei", "Silbentrennung", "Kindergarten", "Zusammenarbeit", "Rechtsschutzversicherung", "Wörterbuch")])):
        for n in (1, 3, 5, 6, 8, 12, 30):
            out.append(bundled_case(f"options/{lang}/min-word-length-{n}", "hyphenation.options", r, lang, words, minlen=n))
        for n in (1, 2, 3, 4, 5):
            out.append(bundled_case(f"options/{lang}/left-min-{n}", "hyphenation.options", r, lang, words, left=n))
            out.append(bundled_case(f"options/{lang}/right-min-{n}", "hyphenation.options", r, lang, words, right=n))
        out.append(bundled_case(f"options/{lang}/all-three", "hyphenation.options", r, lang, words, left=3, right=4, minlen=7))
    # the defaults come from the pattern file: Greek 1 and 1, American English 2 and 3
    out.append(bundled_case("options/el-monoton/left-min-and-right-min-of-one", "hyphenation.options", r, "el-monoton", [nfc(w) for w in WORDS["el-monoton"].split()], minlen=3))
    out.append(bundled_case("options/el-monoton/larger-minimums", "hyphenation.options", r, "el-monoton", [nfc(w) for w in WORDS["el-monoton"].split()], left=3, right=3))
    out.append(bundled_case("options/en-gb/left-min-and-right-min-swapped", "hyphenation.options", r, "en-gb", WORDS["en-gb"].split(), left=3, right=2))
    # a minimum is a limit on the exception words as well
    exc = [e.replace("-", "") for e in ref.exception_words("en-us")]
    out.append(bundled_case("options/en-us/exceptions-obey-the-minimums", "hyphenation.options", r + ["Exceptions in the pattern files replace the patterns for that word, and are held to the same minimums"], "en-us", exc, left=3, right=4))
    out.append(bundled_case("options/en-us/exceptions-shorter-than-the-minimum-length", "hyphenation.options", r, "en-us", exc, minlen=9))
    return out


# -- hyphenation.custom ----------------------------------------------------------------------------------------------

THESIS = ["hy3ph", "he2n", "hena4", "hen5at", "1na", "n2at", "1tio", "2io", "o2n"]


def custom_cases():
    out = []
    rows = "hyphenation.custom"
    r = [LIANG, "The TeXbook, appendix H (\\patterns, \\hyphenation)", XML + ": PatternHyphenator.FromPatterns"]
    out.append(custom_case("custom/liang-example", rows, r, THESIS, ["hyphenation"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/liang-example-with-minimums", rows, r, THESIS, ["hyphenation", "Hyphenation", "HYPHENATION"], left=3, right=3))
    out.append(custom_case("custom/liang-example-default-minimum-length", rows, r, THESIS, ["hyphenation", "hena", "henat", "phena"], left=1, right=1))
    out.append(custom_case("custom/no-patterns-no-breaks", rows, r, [], ["hyphenation", "international"]))
    out.append(custom_case("custom/word-without-a-match", rows, r, THESIS, ["quizzical", "xxxxxxxxx"], left=1, right=1))
    # a pattern's digits: the largest vote at a point wins, odd allows, even forbids
    out.append(custom_case("custom/odd-digit-allows", rows, r, ["a1b"], ["aabaa", "abab", "babab"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/even-digit-forbids", rows, r + ["Liang 1983, chapter 2: even values inhibit"], ["a1b", "ca2b"], ["aabaa", "abab", "cabab", "dabab"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/largest-vote-wins", rows, r, ["a1b", "ca2b", "a3bc"], ["cabcd", "cabdd", "abcdd", "abddd"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/higher-odd-over-lower-even", rows, r, ["a3b", "b2c", "cd5e", "2bcd"], ["abcde", "abcdd", "xbcdexx"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/zero-digit-changes-nothing", rows, r, ["a0b", "b1c", "c0d1e"], ["aabcdea", "abcde"], left=1, right=1, minlen=1))
    # a dot is the edge of the word
    out.append(custom_case("custom/start-anchor", rows, r, [".ab1c", "ab1d"], ["abcab", "xabcab", "abdab", "xabdab"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/end-anchor", rows, r, ["b1c.", "b1d"], ["abbc", "abcbc", "abbd", "abdbd"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/both-anchors", rows, r, [".a1b.", "1c"], ["ab", "abab", "abc"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/anchor-votes-before-the-first-letter-are-never-points", rows, r, [".1ab", "ab1."], ["abab", "abcab"], left=1, right=1, minlen=1))
    # overlapping and nested patterns
    out.append(custom_case("custom/nested-patterns", rows, r, ["a1b", "ca1bd", "c2a", "bd3e"], ["cabde", "xcabdexx", "cabdecabde"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/repeated-letters", rows, r, ["a1a", "aa2a", "aaa3a"], ["aaaaaa", "aaaaaaaa", "baaaaab"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/non-ascii-letters", rows, r, ["ä1ö", "ö2ß", "ß1y", ".ü3"], [nfc(w) for w in ("äöäöäö", "öäßyöä", "üäöäß", "ÄÖÄÖÄÖ")], left=1, right=1, minlen=1))
    out.append(custom_case("custom/cyrillic-and-greek-letters", rows, r, ["а1б", "б1в", "α1β", "β2γ"], [nfc(w) for w in ("абвабв", "αβγαβγ", "АБВАБВ")], left=1, right=1, minlen=1))
    # exceptions
    exc = ["hy-phen-ation", "ex-am-ple"]
    out.append(custom_case("custom/exception-replaces-the-patterns", rows, r + ["The TeXbook, appendix H: a \\hyphenation entry overrides the patterns"], THESIS, ["hyphenation", "example"], exceptions=exc, left=1, right=1, minlen=1))
    out.append(custom_case("custom/exception-differs-from-patterns", rows, r, THESIS, ["hyphenation"], exceptions=["hyphen-ation"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/exception-without-hyphens-forbids-all-breaks", rows, r, THESIS, ["hyphenation"], exceptions=["hyphenation"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/exception-with-many-hyphens", rows, r, [], ["abcdefgh"], exceptions=["a-b-c-d-e-f-g-h"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/exception-is-case-folded", rows, r, [], ["abcdef", "Abcdef", "ABCDEF"], exceptions=["abc-def"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/exception-obeys-the-minimums", rows, r + ["Exceptions in the pattern files replace the patterns for that word, and are held to the same minimums"], [],
                           ["abcdefgh", "abcdefghij"], exceptions=["a-bc-def-gh", "ab-cdefgh-ij"], left=2, right=3))
    out.append(custom_case("custom/exception-obeys-the-minimum-length", rows, r, [], ["abcdef", "abcdefgh"], exceptions=["abc-def", "abcd-efgh"], left=1, right=1, minlen=7))
    out.append(custom_case("custom/exception-only-for-its-own-word", rows, r, ["a1b"], ["abab", "ababa", "xabab"], exceptions=["ab-ab"], left=1, right=1, minlen=1))
    out.append(custom_case("custom/several-exceptions", rows, r, [], ["alpha", "beta", "gamma", "delta", "epsilon"], exceptions=["al-pha", "be-ta", "gam-ma", "del-ta", "ep-si-lon"], left=1, right=1, minlen=1))
    # length limits
    out.append(custom_case("custom/word-of-255-characters", rows, r + [DOC + ": Words over 255 characters are left alone"], ["a1a"], ["a" * 255], left=2, right=2, minlen=1))
    out.append(custom_case("custom/word-of-256-characters-is-left-alone", rows, r + [DOC + ": Words over 255 characters are left alone"], ["a1a"], ["a" * 256], left=2, right=2, minlen=1))
    # defaults for a hyphenator the caller built: the minimum length is 5
    out.append(custom_case("custom/default-minimum-length-is-five", rows, r + [DOC + ": Words under 5 characters are not hyphenated"], ["a1b"], ["abab", "ababa", "ababab"], left=1, right=1))
    return out


# -- hyphenation.auto ------------------------------------------------------------------------------------------------

def auto_cases():
    out = []
    rows = "hyphenation.auto"
    r = [DOC + ": Hyphenators.Auto(options, defaultLanguage) dispatches on the language of each word's style; no language, no hyphenation", XML]

    def case(path, calls, default=None, left=None, right=None, minlen=None, refs=None):
        resolved = {"en": "en-us", "en-US": "en-us", "en-GB": "en-gb", "de": "de-1996", "de-DE": "de-1996", "de-1901": "de-1901", "de-CH": "de-ch-1901", "pt-BR": "pt", "fr": "fr",
                    "es": "es", "nl": "nl", "nb": "nb", "no": "no", "nn": "nn", "el": "el-monoton", "en-us": "en-us", "pl": "pl", "uk": "uk"}
        res = []
        for c in calls:
            lang = c.get("language") or default
            tag = resolved.get(lang) if lang else None
            if tag is None:
                res.append([])
            else:
                res.append(ref.bundled(tag, left, right, 5 if minlen is None else minlen).breaks(c["word"]))
        args = {"action": "auto", "calls": calls}
        if default is not None:
            args["default_language"] = default
        o = options_arg(left, right, minlen)
        if o:
            args["options"] = o
        out.append(spec(f"auto/{path}", rows, r + (refs or []), args, {"value": res}, PROV_FILE))

    w = ["hyphenation", "international", "Straßenbahn", "développement", "programmeren"]
    case("each-call-picks-its-language", [{"word": "hyphenation", "language": "en"}, {"word": "hyphenation", "language": "de"}, {"word": "hyphenation", "language": "fr"},
                                          {"word": "développement", "language": "fr"}, {"word": "Straßenbahn", "language": "de"}, {"word": "programmeren", "language": "nl"},
                                          {"word": "hipopótamo", "language": "es"}, {"word": "międzynarodowy", "language": "pl"}])
    case("regions-resolve-like-the-resolver", [{"word": x, "language": t} for x in ("organisation", "neighbourhood", "Bundesregierung", "Zusammenarbeit") for t in ("en", "en-US", "en-GB", "de", "de-DE", "de-1901", "de-CH")] +
         [{"word": "internacional", "language": "pt-BR"}, {"word": "internasjonal", "language": "nb"}, {"word": "internasjonal", "language": "no"}, {"word": "διεθνής", "language": "el"}])
    case("no-language-no-default-means-no-breaks", [{"word": "hyphenation"}, {"word": "international"}, {"word": "hyphenation", "language": None}])
    case("default-language-serves-calls-without-one", [{"word": "hyphenation"}, {"word": "international"}, {"word": "hyphenation", "language": "de"}, {"word": "Bundesregierung"}], default="en")
    case("default-language-with-a-region", [{"word": "organisation"}, {"word": "neighbourhood"}], default="en-GB")
    case("unsupported-language-gets-no-breaks", [{"word": "hyphenation", "language": "xx"}, {"word": "hyphenation", "language": "sv"}, {"word": "hyphenation", "language": "en"}], default="en")
    case("options-apply-to-every-language", [{"word": x, "language": t} for x in ("hyphenation", "Bundesregierung") for t in ("en", "de")], left=3, right=4, minlen=8)
    case("minimum-length-option", [{"word": x, "language": "en"} for x in ("table", "tablet", "tabulate", "hyphenation")], minlen=7)
    case("language-minimums-are-each-languages-own", [{"word": "hyphenation", "language": "en"}, {"word": "hyphenation", "language": "de"}, {"word": "διεθνής", "language": "el"}, {"word": "προγραμματισμός", "language": "el"}], minlen=5)
    return out
