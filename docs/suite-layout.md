# Suite `layout` (boxes, flow, dynamic content, images, SVG and barcodes; text and tables are in progress)

# Suite `layout` (boxes, flow, text and tables)

# Suite `layout` (boxes, flow, documents and tagging; text and tables are in progress)

A document is described as data and laid out by the library under test; the kit reads the PDF back with its own
reader (`tools/onepdf_kit/ops/layout_pdf.py`) and judges it. Expectations come from construction: the test fonts' metrics
(`tools/record/layout_fonts.py`: 1000 units per em, ascent 800, descent 200, no line gap, one advance per face) and the
box arithmetic the library's public documentation states; glyph advances and offsets of the Noto subsets come from HarfBuzz
(`tools/record/layout_shape.py`, pinned in `tools/fetch-tools.sh`), and Knuth-Plass breaks from a small reference implementation of the algorithm
(`tools/gen/layout_kp.py`). Always set `line_height` on text (the helpers do): the layout
`Text` element's default line height is not documented.

## Operations

- `layout`: `operation.inputs` names fonts and images (file references; sent as `inputs`), `args.document` is the document.
  Answer: `pdf` and `pdf_again` (two separate layouts of the same description, base64; the adapter fixes the document ID),
  `diagnostics` (messages). A refusal is `status: error`, category `other`.
- `layout_paragraph`: the paragraph engine alone (`args.fonts`, `spans` (each `text`, optional `style` and `repeat`), `paragraph`, `width`, optional `split`);
  answers `text`, `warnings`, `min_content`, `max_content`, `height`, `width`, `lines[]` (text range, top, height, baseline, width, x, hyphen, paragraph
  end and overflow flags). Expectations: `lines` (text, top, height, baseline, width, x, flags), `line_count`, `split_first`, `split_rest`, the scalars
  and `warnings`. A span with no `style` takes the paragraph's default style.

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
  Text spans may also be `inline`, `inline_canvas`, `inline_image`. A node may be `row_object` (a lower-layer `Row` with `compact`, `spacing` and text items,
  placed with `Slot.Element`). Document `fonts` may also carry `use_system_fonts` ({family: input}: a provider answering those families). Colours: "#rrggbb", a name, {"gray": g}. Gradients:
  {"gradient": linear|horizontal|vertical|circle, "angle", "stops": [[pos, colour]], "center_x", "center_y", "extent"}.
- k11b adds element kinds in new files: append a `KindFill` to `LayoutBuild.Kinds` (adapter) and a generator module registered in
  `tools/gen/layout_all.py`; no shared file changes shape.

## Checks (`expect.checks`) and invariants

`fill`, `stroke`, `paint`, `image`, `shading` (geometry and stops), `ink` (the region painted in a colour equals a union of rectangles),
`area`, `covers`, `line_style`, `text` (run or line: text, x0, x1, baseline, size, colour, alpha, font), `lines`, `once`, `order`, `absent`,
`page_of`, `link`, `links`, `diagnostic`, `glyph_x`, `glyph_gaps`, `glyph_codes`, `run_angle`, `visual`, `lang`, `struct`, `sequence`,
`unembedded_fonts`, `subset_fonts`, `count`, `glyph_origins` (every glyph of a font as x and offset from the baseline), `pdftotext` (poppler's text of a page contains the tokens, so right-to-left text comes back in logical order), `th_scope`. Standing invariants (unless `invariants: false`): output byte-identical across two layouts;
text inside the page; no two glyph boxes overlap (`overlap_ok` to allow). Tolerance: `docs/tolerance.md`.

## Cases (673: `box/` 128, `flow/` 111, `dyn/` 143, `media/` 291)

- `layout_doc`: a whole document judged as a file (`tools/onepdf_kit/ops/layout_doc.py`, readers in `layout_doc_read.py`). `args.document` is
  the document, `args.output` the route (`bytes`, `stream`, `path`, `pdf_document`, `render_document`, `render_writer`, `save_options`,
  `pdf_document_save`), `args.save` the core save options, `args.writer` the writer options. Answer: both layouts, diagnostics, a model
  read-back, the refusal as data. The file is read by qpdf (`--check`, JSON, `--show-encryption` through the shared reader), the kit's own
  recorder, `pdftotext` and, where a case says so, veraPDF through `tools/onepdf_kit/verapdf.py`. Encrypted output differs between layouts
  in its random vectors and the second `/ID` string, so it is compared once decrypted with that string masked.

## Cases (all pass or are recorded deviations on the C# adapter)

`box/` 128 (padding, margin, borders, background, 21 gradient cases, rounded, opacity, sizes, aspect, expand, alignment, direction, rotate,
scale, translate, scale-to-fit, shrink, unconstrained, name, show-if/once), `flow/` 111 (column, row, layers, spacer, page break, keep rules,
ensure space, lists, multi-column, canvas, aside/footnote, pagination with seeded random trees), `dyn/` (page numbers and totals, page-number and
dynamic text, page values, accounts, markers, contents with levels and leaders, bookmarks, links and anchors) and `media/` (images by bytes,
path and created image, fit, shared objects, SVG and every `SvgLimits` bound, QR Code, Code 128, GS1-128, EAN, UPC-A, Code 39, barcode size
and style, errors, alternate text and artifacts).

The `layout_media` operation takes the `layout` operation's request and answer. It adds the element kinds `rich_text`, `page_number_text`,
`dynamic_text`, `toc`, `image` (`input` bytes, `path`, or `created`: a picture made by the document writer, kind `png`, `jpeg` or `raw`),
`svg` (`text` or `input`, optional `limits` parsed first), `qr` and `barcode` (`symbology`, `value`, `calls`); a created picture is
placed by rendering the document into the same writer.

Checks added for these rows (`tools/onepdf_kit/ops/layout_media.py`): `outline` (the outline read back: title, level, page), `link_to` (links by
rectangle, URI or destination page, and where a destination points), `images` (image objects in order of first use: size, filter, colour space,
decoded RGB samples, soft-mask samples, the stored bytes' SHA-256, the distinct count), `figures` (`/Alt` strings of `Figure` elements and images
painted as artifacts), `barcode` (a symbol read back from the page: the modules the standard dictates, and the text ZXing-C++ decodes from a
pdfium render), `toc` (each entry's title, leader and page label read from the page text), `struct_count` (structure elements by type) and
`dest_names` (named destinations), plus `error_category` with `status: error`.

## Cases (630: 629 pass on the C# adapter, 1 recorded deviation)

`box/` and `flow/` as before (239) plus the compact-row and structure cases. `text/` (basic, alignment, indent, decoration, script, spans, span and block style,
features, links, palette), `fonts/` (registry, width, weight, collections, aliases, fallback, default faces, system provider, shared registry),
`shaping/` (Arabic, Devanagari, Bengali, Tamil, Thai, Hebrew, Latin: glyph origins against HarfBuzz), `fallback/`, `bidi/`, `break/` (greedy, hyphenation,
justification, Knuth-Plass), `engine/` (normalisation, content widths, line boxes, split, limits, alignment, default style), `inline/`, `table/`.
Test fonts: `tools/record/layout_fonts.py` (Kit Locl adds a `locl` substitution under the German language system); Noto Bengali and Tamil subsets join the others.

## Not covered

- Rows `layoutdyn.*` (10) and `layoutmedia.*` (16): none. `layoutmedia.svg.limits.scan` (`SvgLimits.MaxRootTagScanBytes`) is api-shape-only:
  the window applies to a size-only read that `SvgImage.Parse` and `Slot.Svg` never make, so no public call observes it.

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

- Knuth-Plass: `PreTolerance` alone, `ExplicitHyphenPenalty` 0 and `EmergencyStretch` 0 found no paragraph that the reference solves in its first three passes and
  whose breaks they change, so they are judged together with the options beside them. The reference's last pass (a paragraph no earlier pass can set) is not
  specified closely enough to judge; the cases keep to paragraphs the first three passes solve.
- `KnuthPlassOptions.MaxItems` is a constant: the limit is judged at its default (500000 clusters), above and below.
- The default marker gap of lists, the default line height of `Text`, the default table cell padding (cases state their own).
