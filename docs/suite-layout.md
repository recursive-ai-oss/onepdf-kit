# Suite `layout` (boxes, flow, documents and tagging; text and tables are in progress)

A document is described as data and laid out by the library under test; the kit reads the PDF back with its own
reader (`tools/onepdf_kit/ops/layout_pdf.py`) and judges it. Expectations come from construction: the test fonts' metrics
(`tools/record/layout_fonts.py`: 1000 units per em, ascent 800, descent 200, no line gap, one advance per face) and the
box arithmetic the library's public documentation states. Always set `line_height` on text (the helpers do): the layout
`Text` element's default line height is not documented.

## Operations

- `layout`: `operation.inputs` names fonts and images (file references; sent as `inputs`), `args.document` is the document.
  Answer: `pdf` and `pdf_again` (two separate layouts of the same description, base64; the adapter fixes the document ID),
  `diagnostics` (messages). A refusal is `status: error`, category `other`.
- `layout_paragraph`: the paragraph engine alone (`args.fonts`, `spans`, `paragraph`, `width`, optional `split`); answers
  `text`, `warnings`, `min_content`, `max_content`, `height`, `width`, `lines[]`. Defined and implemented; its cases are not written yet.

## Element-tree schema (the contract every adapter follows)

- Document: `fonts` {`add`: [{`input`, `family`, `weight`, `italic`, `width`, `face_index`}], `aliases`, `default_family`,
  `fallback_families`}, `direction` ("rtl"), `default_text_style` [[call...]], `options` (LayoutOptions members), and any
  composer method by name (`title`, `language`, `tagged`, `widows_and_orphans` [w, o], `debug`, `max_pages`, ...); `pages`.
- Page: `size` [w, h], `margin` (1, 2 or 4 numbers), `direction`, slots `header`, `footer`, `first_page_header`, ..., `background`,
  `foreground`, `content` (each a node).
- Node: `decorate` [[name, args...], ...] applied outside in (names are the Slot methods in snake case: `margin`, `border`
  [width, colour, style], `background` (colour or gradient object), `rounded`, `opacity`, `width`, `min_width`, `rotate`, ...),
  then exactly one element: `text` {`content` or `spans`, `format` [[call...]]}, `column` {`spacing`, `item_alignment`, `items`},
  `row` {`spacing`, `align`, `items` with `width_item` {constant|relative} or none}, `layers` {`items`, one with `primary`},
  `list` {`bulleted`|`numbered`, ..., `items` with optional `marker`}, `multi_column` {..., `items`, `{"column_break": true}`},
  `table` {`columns`, `header`, `rows`, `footer`, settings}, `spacer`, `page_break`, `canvas` {`height`, `width`, `ops` [[builder call...]]}.
  Text spans may also be `inline`, `inline_canvas`, `inline_image`. Colours: "#rrggbb", a name, {"gray": g}. Gradients:
  {"gradient": linear|horizontal|vertical|circle, "angle", "stops": [[pos, colour]], "center_x", "center_y", "extent"}.
- k11b adds element kinds in new files: append a `KindFill` to `LayoutBuild.Kinds` (adapter) and a generator module registered in
  `tools/gen/layout_all.py`; no shared file changes shape.

## Checks (`expect.checks`) and invariants

`fill`, `stroke`, `paint`, `image`, `shading` (geometry and stops), `ink` (the region painted in a colour equals a union of rectangles),
`area`, `covers`, `line_style`, `text` (run or line: text, x0, x1, baseline, size, colour, alpha, font), `lines`, `once`, `order`, `absent`,
`page_of`, `link`, `links`, `diagnostic`, `glyph_x`, `glyph_gaps`, `glyph_codes`, `run_angle`, `visual`, `lang`, `struct`, `sequence`,
`unembedded_fonts`, `subset_fonts`, `count`. Standing invariants (unless `invariants: false`): output byte-identical across two layouts;
text inside the page; no two glyph boxes overlap (`overlap_ok` to allow). Tolerance: `docs/tolerance.md`.

- `layout_doc`: a whole document judged as a file (`tools/onepdf_kit/ops/layout_doc.py`, readers in `layout_doc_read.py`). `args.document` is
  the document, `args.output` the route (`bytes`, `stream`, `path`, `pdf_document`, `render_document`, `render_writer`, `save_options`,
  `pdf_document_save`), `args.save` the core save options, `args.writer` the writer options. Answer: both layouts, diagnostics, a model
  read-back, the refusal as data. The file is read by qpdf (`--check`, JSON, `--show-encryption` through the shared reader), the kit's own
  recorder, `pdftotext` and, where a case says so, veraPDF through `tools/onepdf_kit/verapdf.py`. Encrypted output differs between layouts
  in its random vectors and the second `/ID` string, so it is compared once decrypted with that string masked.

## Cases (all pass or are recorded deviations on the C# adapter)

`box/` 128 (padding, margin, borders, background, 21 gradient cases, rounded, opacity, sizes, aspect, expand, alignment, direction, rotate,
scale, translate, scale-to-fit, shrink, unconstrained, name, show-if/once), `flow/` 111 (column, row, layers, spacer, page break, keep rules,
ensure space, lists, multi-column, canvas, aside/footnote, pagination with seeded random trees).

`doc/` (426, 81 of them in `doc/access/`): page sizes, margins, headers and footers, sections and page labels, print geometry with printer's marks, units, colours, the
save routes and options (PDF/A, PDF/UA, encryption, object streams, writer options), determinism, streaming (bytes on the stream before the last
page is laid out), diagnostics and errors, options, default text style, fonts, debug, widows, table of contents, viewer preferences, and
`doc/access/`: the structure tree written from the element tree, headings, alternate text, artifacts and language, structure groups,
PDF/UA-1, PDF/UA-2 and PDF/A level A saves judged by veraPDF, and the round trip.

## Not covered yet

- `layouttext.*` (30 rows) and `layouttable.*` (11 rows): `tools/gen/layout_text.py` is written but not registered (about 40 of its 97 cases
  fail on expectation mistakes still being fixed); no table cases yet.
- `layoutflow.row`: `Row.Compact` has no fluent path and no documented behaviour. `layoutbox.showif`: "writes no structure" is not read back.
  `layoutbox.showonce`: table header/footer rows wait for the table cases.
- `layoutdoc.error.fontnotregistered`: only the full package is under test, where the typed error does not exist (a recorded deviation), so
  `RequestedFamilies` and `DefaultFamily` are not read. `layoutaccess.structure`: the table of contents and page numbers are in the dynamic-content cases.
- The default marker gap of lists, the default line height of `Text`, `TextFontRegistry.Shared`, `UseSystemFonts(provider)`.
