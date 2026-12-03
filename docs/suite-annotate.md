# Suite `annotate`

Text markup annotations and true redaction, judged by reading the saved file back. One operation, `annot_edit`
(request, answer and judging as in docs/suite-forms.md).

Steps: `add_markup` (`page`, `kind` `highlight|strikeout|underline|squiggly|caret`, `quads` (`{"rect"}` or eight
numbers), `color`, `opacity`, `contents`, `title`, `name`, `modified` (ISO 8601), `flags`, `rectangle`, `rect_diff`,
`popup` (`rect`, `open`), `caret_symbol`); `redact` (`regions`: `page`, `rect`, `fill_color`, `overlay_text`; `options`:
`vector_mode`, `fully_contained`, `annotations`, `overlay`, `metadata_terms`, `remove_embedded_files`,
`remove_javascript`, `remove_thumbnails`, `decoders`); `apply_redact` (`options`). `decoders: "kit_raw"` registers a
decoder for `DCTDecode` whose format is three bytes (width, height, components) and raw 8-bit samples; the adapter
declares it as capability `annot_edit:decoder`. A redact step answers `result` (every `PdfRedactionResult` count,
`signatures_invalidated`, `warnings`); the answer also carries `is_redacted`.

## Judging

Besides the sections of docs/suite-forms.md: `images` (an image by its place among those the page paints; its decoded
samples must be the original's with the listed cells blanked, and the stored filter), `pixels` (pdfium renders at 72 dpi),
`positions` (words that stay keep their place, read by pdfium in both files), `bytes_absent` and `bytes_present` (raw
file, decoded streams, object text; ASCII, UTF-16 and hex forms), `signatures` (`openssl cms -verify` over the saved byte
range), `info`. Redaction fixtures are Courier text, so glyph boxes and counts are exact by construction; a test checks that
every `bytes_absent` string occurs in the input, so no "absent" check is vacuous.

## Not covered

- Soft masks, tiling patterns, Type 3 glyph procedures and unused-resource pruning inside redaction.
- Text clipped or invisible (render mode 3) under an area, vertical text, and glyph boxes of non-Courier fonts.
- `FullyContainedOnly` applies to glyphs; paths and images under it are not specified by the library's documentation.
- Auto overlay text size is judged only as at most 12 pt.
- The signature after redaction is judged by the flags the library returns, not by verifying the rewritten file.

## Deviations on the C# adapter (library bugs)

The rewrite glues tokens (`TdT*`, `'0 Tw`, `rgq`); a page with an undecodable content stream is emptied instead of failing;
`IsRedacted` is true when nothing was applied; `FormRemoved` is false for a document without a form. See
`adapters/onepdf-csharp/deviations.json`.
