# Suite `layout` (boxes, flow, dynamic content, images, SVG and barcodes; text and tables are in progress)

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

## Cases (673: `box/` 128, `flow/` 111, `dyn/` 143, `media/` 291)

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

## Not covered yet

- Rows `layoutdyn.*` (10) and `layoutmedia.*` (16): none. `layoutmedia.svg.limits.scan` (`SvgLimits.MaxRootTagScanBytes`) is api-shape-only:
  the window applies to a size-only read that `SvgImage.Parse` and `Slot.Svg` never make, so no public call observes it.

- `layouttext.*` (30 rows) and `layouttable.*` (11 rows): `tools/gen/layout_text.py` is written but not registered (about 40 of its 97 cases
  fail on expectation mistakes still being fixed); no table cases yet.
- `layoutflow.row`: `Row.Compact` has no fluent path and no documented behaviour. `layoutbox.showif`: "writes no structure" is not read back.
  `layoutbox.showonce`: table header/footer rows wait for the table cases.
- The default marker gap of lists, the default line height of `Text`, `TextFontRegistry.Shared`, `UseSystemFonts(provider)`.
