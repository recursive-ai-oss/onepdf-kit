# Suite `extract`

Text extraction: glyphs, words, lines and blocks in reading order, the plain-text modes, the Unicode chain and the
JSON form (docs/extraction-json.md). Operation `extract`.

Every case is a PDF the generator wrote byte by byte (`tools/gen/extract_*.py`). A recorder (`extract_sim.py`) follows
each text operator through the text state of ISO 32000-2 9.3 and 9.4 and keeps the glyph it shows: Unicode text (the
author states what each code stands for), matrix, advance, box, colour, render mode, marked-content id. The words,
lines and blocks are the ones the author builds by naming which glyphs belong together; the plain text, the
reading order and the geometry follow. No expectation comes from any library's answer.

The Unicode chain is built from data, not memory: the encoding tables are ISO 32000-1 Annex D read from the published
PDF (`tools/gen/extract_tables.py`, checked in as `tools/gen/data/encodings.json`), glyph names go through the Adobe
Glyph List (`tools/gen/data/glyphlist.txt`), legacy CJK code pages through Python's codecs, the embedded-font cases
through a TrueType file the generator writes (`extract_ttf.py`, read back with fontTools and fontconfig).

Witnesses (`tools/gen/build.py --suite extract --witness`, run with `$KIT_CACHE/venv/bin/python`): 37 cases name
pdftotext 26.01.0 and pdfium (pypdfium2 5.9.0) as witnesses. Both must find exactly the expected words
(multiset); pdftotext's word order equals ours on 23 of them (the rest differ only in how it orders columns and
table cells, which the cases do not take from it). `modes/layout-grid` also compares pdftotext's `-layout` tokens per line.
Two disagreements are recorded: neither tool reads Unicode back out of an embedded TrueType cmap (`cmap/embedded-truetype`
has no witness; the truth is the font's own cmap), and pdfium does not read multi-component glyph names or `u1F600`
(`names/agl-forms` names pdftotext only).

| Group (`own:extract/...`) | Judges |
|---|---|
| `basic/` | one line with every glyph, two paragraphs, headings, scrambled content order, word breaks, two sizes on a line, a page without text |
| `api/` | page, selected pages, document (glyphs dropped, `ReadGlyphs` brings them back), extractor, `TryCreate`, `ExtractDocument`, input that is not a PDF |
| `option/` | `DecomposeLigatures`, `FoldCompatibilityForms`, `CollapseDuplicates`, `IncludeClippedAndOffPage`, `JoinHyphenatedWords` (hyphen, soft hyphen, U+2010), `RemoveBidiControls`, `RetainGlyphs` (null, true, false, page and document), headers and footers (default, off, excluded, single page, `FlagHeadersAndFooters`) |
| `tounicode/`, `names/`, `encodings/`, `cmap/`, `fallback/` | the Unicode chain, one step at a time (below) |
| `actualtext/`, `invisible/`, `glyph/` | `/ActualText` spans, render modes and opacity, the text state, matrices, colours, marked-content ids, fonts, the glyph members the JSON leaves out, `WithText` |
| `columns/`, `rotated/`, `rtl/`, `vertical/`, `tables/` | reading order: columns (two, three, paragraphs inside columns, title and note, narrow gutter, gutter crossed by marks, a column that goes on), page `/Rotate`, a crop box, skewed lines, right-to-left and mixed text, vertical writing, tables |
| `structure/` | tagged pages: the tree's order, nested sections and marked-content references, the fallback when the tree misses text, untagged heads and feet, inline elements |
| `type3/`, `annotations/` | Type 3 fonts (names, `/ToUnicode`), annotation appearances not being page text |
| `modes/` | ContentOrder, Layout (grid, blank lines), `PdfTextOptions.Mode` and the text of each mode |
| `json/` | the written form: member order, number spelling, indentation, glyph-less output, `Format` and `Version` |
| `analyze/` | glyphs a caller supplies give the same words, lines and blocks as extraction |

Feature rows: `extract.page`, `extract.document`, `extract.extractor`, `extract.analyze`, `extract.glyph`, `extract.word`,
`extract.line`, `extract.block`, `extract.mode.reading`, `extract.mode.content`, `extract.mode.layout`, `extract.option.collapse`,
`extract.option.ligatures`, `extract.option.folding`, `extract.option.headers`, `extract.option.clipped`,
`extract.option.hyphens`, `extract.option.bidi`, `extract.option.structure`, `extract.option.retain`, `extract.json`,
`extract.unicode.tounicode`, `.names`, `.encodings`, `.cmap`, `.fallback`, `extract.actualtext`, `extract.invisible`,
`extract.order.columns`, `.rtl`, `.vertical`, `.rotated`, `extract.tables`, `extract.type3`, `extract.annotations`.
`extract.option.parallel` is api-shape-only: a scheduling bound whose every value gives the same result.

## What a case states

Only what an expectation states is compared (docs/extraction-json.md). Where the case's subject is a heuristic the
docs describe only in outline, the case states the part the docs promise: the order of the blocks, the text of the
lines, not every bound.

- Column and block cases are built from the rules of docs/text-layout.md, with every distance well inside the rule
  (a gutter of at least 1.25 em, a fragment wider than 10 em where a table must not be found). A page of short columns
  is a table by that rule, and `tables/grid` says so.
- The narrow-gutter, gutter-crossed and column-continuation cases take their sizes from the thresholds the page states
  (0.5 em stripe through 10 lines, 30 lines, 3 text heights) and judge the order of the columns.
- Layout mode is judged against the documented grid: column = round((x - left margin) / (0.5 x size)), a blank after the
  previous word, a blank line where a gap exceeds 1.6 times the median distance between baselines (the page's own
  words: "line pitch" is that median).
- ActualText cases judge text, span membership and the first glyph's text; the geometry of a span's glyphs (the
  first glyph's box covers the span, the rest have zero advance at its origin) is judged once, in `actualtext/span-glyph-geometry`.

## Not covered

- `PdfTextOptions.MaxDegreeOfParallelism` (api-shape-only), and the thread safety of the extractor.
- `PdfPageText.GetText` for a mode other than the options' when the glyphs were dropped (an exception the docs name; no adapter-neutral error category).
- MacExpertEncoding and Symbol names whose Adobe Glyph List value is in the private use area (oldstyle figures, small capitals): the list gives a private code point, which no document promises to a user. They are left out of `encodings/macexpert` and `encodings/symbol`.
- Predefined CMaps beyond the families of `cmap/predefined-*` (the JIS, GB, CNS and KS legacy and UCS2 CMaps of each registry are one case each; the UTF-16, UTF-8 and UTF-32 variants, `-V` variants and the Hojo and Adobe-Japan2 collections are not).
- Arabic shaping and joining (`order.rtl` uses isolated letters; the kashida and zero-width-joiner word rules of docs/text-layout.md are not judged), the 85% right-to-left page rule, and bracket pairing in right-to-left runs.
- Table cell spans, justified-text hyphen detection, text on a non-axis angle other than a skewed page.
- Column bands joined by a full-width note (docs/text-layout.md, Column bands): the rule gives no reading order the kit could state independently of the heuristic.
- `UserUnit`, which no extraction member exposes, and encrypted files (`decrypt` carries them).
- Real-world seed files: the reading order of unrestricted pages is not judged against anything but two other extractors, and the kit's `realworld` seeds enter with the `interpret` suite.
