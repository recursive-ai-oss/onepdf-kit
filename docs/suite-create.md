# Suite `create`

Content drawn by the builder over and under pages and forms, stamps, images, gradients, embedded fonts, shaped glyph runs and the
streaming writer. The operation is `compose` (the same script machinery serves the `fonts` suite as `fontwork`);
judge `tools/onepdf_kit/ops/create_judge.py`; generators `tools/gen/create_cases*.py`; test fonts and images made by
`tools/gen/fonts_make.py` and `tools/gen/images_make.py` (CC0, reproducible).

## Request

As `save` (docs/suite-write.md): `input` is the primary document (none with `args.create`, which starts from a new document with
no page), `inputs` the font and image files by name. `args.writer` (writer options) switches to the streaming writer. `args.steps`
are the calls, each `{do, ...}`:

| Step | Meaning |
|---|---|
| `blank_page`, `new_doc` | a page (`rotate`, `user_unit`, `crop` optional); a second document, for cross-document refusals |
| `std_font`, `font`, `font_source` | standard-14 font (`measure`), embedded font (`subset`, `face_index`, `base_font_name`, `ignore_restrictions`) |
| `jpeg`, `png`, `raw_image`, `gradient` | created images and gradients, stored under `as` |
| `draw` | a builder on `target` (`page` with `placement`, `form` with `group`, `writer_page`, `writer_form`) and a list of `calls` (`op` and numbers in `a`); the report has one result per call (text boxes, wraps, measurements, queries) |
| `text_stamp`, `image_stamp` | stamps with `options` and `pages` |
| writer steps | `begin_page`, `begin_print_page`, `page_box`, `page_link`, `bookmark`, `named_dest`, `label_range`, `begin_struct`, `end_struct`, `reserve_form`, `finish`, `writer_state`, `left_open`, `set_info` |

A number JSON cannot spell is written as the string `"Infinity"` or `"NaN"`. The answer is as for `save`: a report per step, the
refused calls (`argument`, `state`, `format`, `rights`, `other`), and the saved files.

## Judging

Everything of docs/suite-write.md (qpdf `--check`, the library reading its own output against qpdf, `pages`, `at`, `xref`, `id`,
`repeat`) plus these `expect` keys:

- `drawn`: the saved page, through `qpdf --qdf`, is interpreted by the recorder (tools/record, from ISO 32000-2) and compared with the
  display list of a **reference document the generator writes**, which states the operators and geometry the script asked for
  (so the expectation is the request's meaning, never the library's output). The names a library gives resources are ignored;
  `mask` may add `glyph_ids`, `image_encoding` (storage of an image is judged by `images`) and `group_cs`.
- `images`: every image XObject read with qpdf: size, bits, colour space, `/Decode`, `/Mask`, decoded samples (compared with the pixels the
  generator wrote), the soft mask, and `raw_equals` (the stored stream is the file's IDAT chunks, or the JPEG file, byte for byte).
  The PNGs are also decoded by Pillow in the generator's check, as an independent witness of the truth.
- `fonts`: every font dictionary with the embedded program read by fontTools: subtype, tag, `/Widths`, `/W`, `/ToUnicode` map, glyph
  counts, tables present, and `advances_match_widths` (ISO 14289-1 7.21.5, computed by the kit from the program's `hmtx` and the font's
  encoding or `/CIDToGIDMap`).
- `records`: graphics-state fragments and text direction of the first record of a kind (stamp opacity, colour, blend, rotation).
- `ptext`, `words`: page text and word boxes by `pdftotext`. `program_is`, `form_xobjects`, `report`, `failure_codes`.

Text is judged with Courier (advance 600, Adobe Core 14 AFM) so glyph positions are known by construction; Helvetica and Times
metrics are checked by `measure` against AFM values.

## Not covered

- `create.content.images` (extracted `PdfImage` drawn again), `create.content.forms` (`BeginForm` over a writer, reserved forms),
  `create.font.standard` (the aliases, Symbol and ZapfDingbats encodings, the `?` fallback diagnostic).
- Text stamps are judged by their text, centring in x, colour, opacity, blend and rotation, not by an exact vertical origin.
- `create.output.deterministic`: only the writer with a fixed `/ID`; `PdfDocument.Save` byte equality across runs is not yet a case.
- `create.writer.info`, `.print` (printer marks, slug), `.outline` (the tree is not read back), `.structure`, `.fonts`, `.forms`, `.diagnostics`,
  `.limits`: no case or only a smoke case; `create.stamp.placement` covers image stamps only.
- Subset names for CFF and composite-glyph components (`fonts.items.nonempty_count` states the glyphs kept for the Latin face only).
- `PdfDocument.Save(path)` and `CancellationToken` parameters (api-shape-only).
