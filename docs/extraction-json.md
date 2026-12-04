# Extraction JSON and the `extract` operation

The comparison form of text extraction is the versioned JSON of onepdf-csharp's `docs/extraction-json.md`
(`onepdf.extraction`, version 1): glyphs, words, lines and blocks per page in upright page space (points, y up, page
`/Rotate` and box applied), numbers rounded to three decimals with ties to even, written without exponent or trailing
zeros, negative zero as `0`, UTF-8 with no byte-order mark, strings escaped only as JSON requires, members in a fixed
order. An adapter writes it from its public API; the kit reads it as it reads any answer.

## Request

`input`: the PDF (empty for `via: analyze`). `args`:

| Arg | Meaning |
|---|---|
| `via` | `page` (default: each page, `pages` selects), `document`, `extractor`, `try-create`, `extractor-document`, `analyze` (glyphs in `args.page`) |
| `options` | extraction options by name: `mode` (`reading`, `content`, `layout`), `collapseDuplicates`, `decomposeLigatures`, `detectHeadersAndFooters`, `excludeHeadersAndFooters`, `foldCompatibilityForms`, `includeClippedAndOffPage`, `joinHyphenatedWords`, `removeBidiControls`, `useStructureTree`, `maxDegreeOfParallelism`, `retainGlyphs` (null, true, false) |
| `json` | `includeGlyphs`, `indented` |
| `texts` | modes (`reading`, `content`, `layout`) whose plain text to report for each page |
| `readGlyphs` | also report the glyphs a page re-reads from its document |
| `flag` | after extracting pages one by one, flag headers and footers across them |
| `raw` | also report the JSON text as written by `ToJson` and by `Write` |
| `withText` | also report a glyph copy with replaced text |
| `open.password` | the password |
| `page` | for `analyze`: `{index, width, height, glyphs: [{text, matrix, advance, vertical, renderMode, visible, clipped, fillColor, mcid, fontId, font, actualTextSpan, actualText}]}` in content order |

## Answer

```json
{"status": "ok",
 "extraction": { "format": "onepdf.extraction", "version": 1, "pageCount": 1, "pages": [ ... ] },
 "pages": [{"glyphCount": 22, "text": "...", "wordCount": 4, "glyphs": [{"actualText": null, "span": 0, "ascent": 0.9, "descent": -0.2, "size": 12,
            "applied": [x, y], "clipped": false, "fillColor": 0, "origin": [x, y], "quad": [8 numbers]}]}],
 "texts": [{"reading": "...", "content": "...", "layout": "..."}],
 "readGlyphs": [{"count": 22, "text": "..."}],
 "extractorPageCount": 3,
 "jsonText": "...", "jsonWritten": "...", "jsonFormat": "onepdf.extraction", "jsonVersion": 1}
```

- `extraction` is the parsed JSON of the library's own writer.
- `pages[i]` carries what the form leaves out: the glyphs kept (`glyphCount`; 0 when glyphs were dropped), the page's
  `Text` in the mode of the options, the number of words `Words` enumerates, and for each kept glyph `ActualText`
  (first glyph of a span only), `ActualTextSpan` (`span`), ascent, descent, size, the glyph matrix applied to the point
  (0.25, 0.5), `IsClipped`, the 0xRRGGBB fill colour (-1 unknown), the origin and the quad (bottom-left, bottom-right,
  top-right, top-left of the glyph box, in page space).
- `applied` and the glyph copy (`copyText`, `copySameMatrix`) exercise `PdfTextMatrix.Apply` and `PdfTextGlyph.WithText`.

## Expectation

`expect` states, per page, any of: `width`, `height`, `index`, `used_structure_tree`, `diagnostics` (`none` or `some`),
`text`, `squeezed` (the text without white space), `contains`, `absent`, `in_order`, `blocks` (each with `role`, `table`,
`bounds`, `lines`; each line with `text`, `direction`, `vertical`, `cells`, `bounds`, `words`; each word with `text`,
`bounds`, `visible`, `glyphs` or `glyph_set`), `glyphs` (any of the form's members, the extras above, `fontGroup` and
`span` as relations), `glyph_texts`, `glyph_count`, `json_glyph_count`, `page_text`; and for the whole answer `page_count`,
`extractor_page_count`, `texts`, `read_glyphs`, `json_form` (`indented`). An expected error is
`{"status": "error", "category": "format"}`.

A list stated in `blocks`, `lines`, `words` or `glyphs` is compared in full: the same length and, element by element, every
member stated. Numbers follow docs/tolerance.md. `fontGroup` numbers fonts by first use: two glyphs of one group must have
one `fontId` of at least 0, and two groups never share one. `span` is 0 for a glyph outside a span; inside spans the
numbers are only required to be non-zero, equal within a span and different between spans.

Geometry of a replaced `/ActualText` span (docs/text-layout.md of the C# project, clean-up 3): the first glyph carries the string and a box
that covers the whole span; the later glyphs carry empty text and zero advance and keep the first glyph's origin (matrix translation), so a
mark or a neighbouring part never opens a word gap and Arabic and Devanagari words stay whole. `actualtext/span-glyph-geometry` judges it.
