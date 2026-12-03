# Suite `hyphenation` (pattern hyphenators)

The pattern hyphenators of the hyphenation package: the bundled language list, tag resolution, break points by
Liang's algorithm for every bundled language, the automatic hyphenator, the minimum-length and left/right options,
hyphenators built from caller patterns and exceptions, and a layout paragraph breaking at a hyphenator's points.

## Operation `hyphenate`

`args.action` (`tools/onepdf_kit/ops/hyphenate.py`):

- `languages`: the bundled ids (compared as a set; the order is not part of the contract).
- `supported` / `resolve` with `tags`: an object from each tag to a boolean, or to an id (null when none).
- `breaks` with `language`, `words`, optional `options` {`min_word_length`, `left_min`, `right_min`}: the bundled hyphenator; the answer is
  `{language, left_min, right_min, min_word_length, breaks: {word: [points]}}`, or null for a language with no patterns.
- `custom` with `patterns`, `exceptions`, `words`, optional `options`: a hyphenator from the caller's data, answered the same way.
- `auto` with `calls` [{`word`, `language`?}], optional `default_language` and `options`: the dispatching hyphenator; the answer is
  one point list per call.

A point is an offset in characters from the start of the word: a hyphen may be put before the character at it. The suite's words stay in
the Basic Multilingual Plane, so characters and UTF-16 code units agree. An option a case does not name keeps the library's default.

The `layout` operation carries the layout case: a text element with a custom hyphenator (`["hyphenator", {"words": {word: [points]}}]`
in its format calls); see `docs/suite-layout.md`.

## Expectations

- **Bundled languages** (`pattern/<language>`, `pattern/exceptions/<language>`, `options/*`, `auto/*`): `tools/gen/hyph_ref.py`, a reference of
  Liang's algorithm written from the thesis and TeX's pattern rules, applies each language's public pattern and exception files
  (`tools/gen/data/hyphenation`, hyph-utf8 at commit 5684c0f, SOURCE.md). The default left and right minimums are the ones the file's own
  header states. The reference's self test is Liang's worked example. Each language's exception words are asked as well, and the generator
  asserts that at least one of them differs from what the patterns alone give, so the exception lists are really exercised.
- **Custom data** (`custom/*`): patterns and exceptions written in the generator, expected points computed by the same reference. The patterns of one
  case never repeat a letter string (TeX refuses that, so a library's way of merging them is not judged).
- **Languages and tags** (`languages/*`): the statements of the library's public documentation (the list of 26 ids, the tag rules, the
  languages that are not bundled).
- **Layout** (`layout/*`): the lines of a paragraph laid out with a table hyphenator, worked out from the documented line-filling rule and the
  test font's fixed advance (`tools/gen/hyph_layout.py`); the hyphen's width counts at a hyphenation point and its text is U+00AD.

## Not judged

- How a library merges two patterns with the same letters, a minimum length of 1 against 2 (the echoed property; the breaks are judged),
  the minimums of a hyphenator built from custom patterns when no option is given (the documentation says 2 and 2; every case sets them),
  characters outside the Basic Multilingual Plane, and apostrophes or hyphens inside a word.
