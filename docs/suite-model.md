# Suite `model`

What a library reads from a document: the page tree and page geometry, Info and XMP, the catalog, page labels,
outlines, destinations, actions, links and annotations, embedded files, document JavaScript, optional content,
viewer preferences and AcroForm fields, plus the PDF date parser and the library's name. One operation, `model`,
with one **view** per kind of fact; the canonical JSON of each view is below. The generated inputs carry their model
by construction, qpdf and pdfium read the same bytes (`tools/gen/model_witness.py`, `tools/record/model_seeds.py`),
and a few facts the specification leaves open follow the behaviour onepdf-csharp documents; those cases cite the
documentation in `refs`.

## Request and judging

`operation.type` is `model`; `input` is the file (the views `rect`, `date` and `library` take none). `args.view` names
the view; `args.open` (`strict`, `password`) is as for `dump`; other args are listed per view. An expectation is
`{"status": "ok", "model": {...}}` or `{"status": "error", "category": ...}`.

The judge (`tools/onepdf_kit/ops/model.py`) compares the fields the expectation lists and ignores the rest: an object
needs every listed key equal, an array must have exactly the listed elements, numbers agree within 1e-6, and a field
the expectation sets to `null` must be absent from the answer. A field a case does not list is not judged by it.

## Conventions

- Numbers are JSON numbers; rectangles are `[left, bottom, right, top]`, normalised. Page numbers in the answers are
  zero-based indexes, `-1` meaning "no page". Object numbers (`object`, `parent`, `widgets`, `popup`) identify the
  file's own objects.
- Text is Unicode text after the PDF text-string rules (ISO 32000-2 7.9.2.2: PDFDocEncoding, UTF-16BE with BOM,
  UTF-8 with BOM). Dates are the UTC instant, `YYYY-MM-DDTHH:MM:SSZ`. A missing field is omitted, never an empty string,
  unless the library documents an empty value.
- Names (kinds, styles, boxes) are fixed strings, spelled below.

## Views

| View | Extra args | Answer |
|---|---|---|
| `pages` | `display`, `boxcolor` (true), `lookup` (object numbers) | `count`, `collection_count`, `pages[]`: `index`, `object`, `index_of` (the index the collection gives the page's own object number), `media`, `crop`, `bleed`, `trim`, `art` (effective boxes), `get_<box>` (the same by name), `explicit` (`crop`, `media`, `bleed`, `trim`, `art`: stored, not defaulted), `rotate` (0, 90, 180, 270), `user_unit`, `resources` (the effective dictionary in the canonical object form), `contents[]` (`length`, `sha256` of each decoded stream), `label`; with `display`, `display["<box>/<rotate\|plain>/<unit\|plain>"]` = `width`, `height`, `width_in`, `height_in`, `width_mm`, `height_mm`; with `boxcolor`, `box_color{crop,bleed,trim,art}` = `color`, `line_width`, `style` (`solid`/`dashed`), `dash`; `lookup{<n>: index or -1}` |
| `catalog` | | `language`, `tagged`, `redacted`, `structure_tree_root`, `structure_tree_root_dict`, `catalog` (dictionary body), `page_count` |
| `info` | | `title`, `author`, `subject`, `keywords`, `creator`, `producer`, `trapped`, `creation_date`, `modification_date`, `entries{key: text}` (every string-valued entry) |
| `xmp` | | `present`, `well_formed`, `title`, `creators[]`, `subjects[]`, `description`, `keywords`, `producer`, `creator_tool`, `create_date`, `modify_date`, `metadata_date`, `pdfa_part`, `pdfa_conformance`, `pdfua_part`, `pdfua_revision`, `raw{length, sha256}` |
| `labels` | | `present`, `ranges[]` (`first_page`, `style` = `D` `R` `r` `A` `a` or `none`, `prefix`, `start`), `labels[]` (the label of each page from the label tree), `page_labels[]` (the same through each page) |
| `outline` | | `items[]`: `title`, `open`, `bold`, `italic`, `color`, `destination`, `action`, `children[]` |
| `named` | `resolve` (names) | `names[]` (sorted), `resolved{name: destination or null}` |
| `annotations` | | `pages[]`: `index`, `annotations[]`, `links[]`; an annotation has `object`, `subtype`, `rect`, `contents`, `title`, `name`, `color`, `flags`, `modified`, `quad_points`, `popup`, `page`, `has_appearance`, `appearance{normal, rollover, down}` (each `length`, `sha256` of the decoded stream), `uri`, `destination`, `action`, `attached_file` |
| `embedded` | | `files[]` (the name tree) and `all[]` (the name tree, then attachment annotations); a file has `name`, `description`, `mime_type`, `size`, `checksum` (hex), `created`, `modified`, `relationship`, `page` (-1 for the name tree), `has_content`, `content{length, sha256}` |
| `javascript` | | `scripts[]`: `name`, `script` |
| `ocg` | | `groups[]`: `object`, `name`, `visible` |
| `viewerprefs` | | `present`, window flags (`center_window`, `fit_window`, `hide_menubar`, `hide_toolbar`, `hide_window_ui`, `display_doc_title`), `print_scaling`, `duplex`, `num_copies`, `pick_tray_by_pdf_size`, `print_page_range[[first, last]]` (one-based, as stored), `print_area`, `print_clip`, `view_area`, `view_clip` (box names), `dictionary` (the raw entries, canonical object form) |
| `form` | `find` (full names) | `present`, `need_appearances`, `signature_flags`, `has_xfa`, `xfa{length, sha256}`, `fields[]` (the tree), `all[]`, `terminal[]` (full names), `find{name: full name or null}`; a field has `object`, `partial_name`, `full_name`, `kind` (`text` `checkbox` `radio` `pushbutton` `combo` `list` `signature` `unknown`), `value`, `values[]`, `raw_value` (canonical object), `default_value`, `options[]` (`export`, `display`), `max_length`, `flags`, `read_only`, `required`, `multiline`, `password`, `multi_select`, `signed`, `parent`, `widgets[]`, `children[]` |
| `rect` | `rects`, `pairs`, `inflate` | `rects[]`: `rect`, `width`, `height`, `empty`, `bounds`, `finite`, `inflated`; `unbounded_is_finite`; `pairs[]`: `intersection`, `intersects`, `union` |
| `date` | `values` (strings) | `results[]`: the UTC instant or null |
| `library` | | `name` |

A **destination** is `{fit, name, page, remote, structure, structure_element, left, bottom, right, top, zoom}`: `fit`
is the fit name (`XYZ`, `Fit`, `FitH`, `FitV`, `FitR`, `FitB`, `FitBH`, `FitBV`), only the parameters the fit uses
are present, `name` is the name it was looked up by, `remote` means `page` is a page number of another file.

An **action** is `{type, uri, file, named, javascript, destination, next[]}`; `type` is the action's `/S` name. `next`
is the chain flattened as the library documents it: every following action once, in order, each carrying its own
flattened chain, and a loop ends the list.

## Behaviour the cases fix

- Page boxes: the crop box defaults to the media box and the other three to the crop box; every box is clipped to the
  media box, and one that misses it or is malformed reads as its default (onepdf-csharp `docs/page-geometry.md`).
  Rotation normalises to 0, 90, 180 or 270. Display size swaps width and height at 90 and 270 and multiplies by the
  user unit only when asked.
- Outlines, action chains and field trees are walked once: a loop ends, a shared item is read under its first parent
  (onepdf-csharp `docs/repair.md`). Outline items without children report `open: false`.
- `has_appearance` is true whenever `/AP` exists, `quad_points` is `[]` when absent, pages before the first label range
  are labelled with their decimal number, a missing time zone in a date is UTC, and document JavaScript includes a
  JavaScript open action after the name tree's scripts (each from the library's XML documentation).

## Witnesses

Generated files are read by `qpdf --check` and by pdfium, which must agree on the page count (`build.py --witness`).
Per view: pdfium for page sizes (the effective crop box turned by `/Rotate`), rotation, labels and Info text; qpdf
`--json` for the outline tree and open state, attachment names, MIME types and checksums, and the fields it reports.
Unwitnessed by design: outlines with a loop or a shared item (qpdf follows them), a crop box that misses the media box
(pdfium shows an empty page), and a page tree without pages (both tools refuse it). The seed cases (27, from files
vendored for `syntax`) take their expectations only from the witnesses: raw objects through `qpdf --json` for page
geometry and annotations, qpdf for outlines, attachments and fields, pdfium for labels and Info text.

## Not covered

- `PdfDocument.IsRedacted` is judged false only; the true case needs the redaction operation (suite `annotate`), so
  `model.language` is `partial`.
- The structure tree as read (roles, `/RoleMap`, `/K` kinds, MCIDs, object references, attributes, `/ParentTree`) belongs
  to the `structure` and `tagging` areas; this suite judges only the catalog's tree root.
- A date without a time zone is judged as UTC only through the library's documented rule (`cos.date`, `Info`); the
  standard leaves the offset unknown.
- Indexing a page out of range, `PdfDocument.Catalog`/`Trailer` as raw dictionaries beyond the `catalog` view, and the
  `Dictionary` property of each wrapper are not judged beyond the fields above.
- An annotation or field listed twice in an array, destinations with zoom 0, and the `/Unchanged` base state of an
  optional-content configuration are left to the library; the standard does not say how a reader reports them.
- Page-label tree keys out of order, and files whose first label range does not start at page 0, beyond the documented
  decimal numbering of the leading pages.
