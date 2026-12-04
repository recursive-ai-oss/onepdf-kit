# Suite `pages`

Page operations (reorder, move, delete, insert, duplicate, rotate, import, merge, split), page boxes, rotation and user
unit, box colours, print geometry and printer's marks, viewer and print preferences. The operation is `pageops`; request,
answer and judging are those of docs/suite-write.md.

Extra expectations used here: per page `has_own` (keys the page dictionary holds itself, for materialised inheritance),
`fonts` (names in the page's resources), `content_has`, `content_same_as_input`, `separation_all`, `marks_in_slug` (every
drawn mark lies inside the media box and outside the bleed box); per output `distinct_annots`, `annot_parent`,
`struct_pages`, `struct_count`, `all_refs_resolve`, `optional_content` (`{groups: {name: "on"|"off"}, pages: {index: [names]}}`: the
groups are registered in `/OCProperties` `/OCGs` with that effective default visibility, ISO 32000-2 8.11.4.3, and each listed page
uses exactly those groups, every one of them listed in `/OCGs` by object; a name registered twice fails). Steps may ask for `report_pages` and `report_viewer_prefs`, the
library's in-memory view, which the case judges against construction.

Behaviour judged beyond the standard follows the library's public page-operations and page-geometry guides: page labels
keep their pages on delete and import, a heading outline item stays without a target, imported field names get `_2`,
printer's marks need a slug of at least 18.125 pt, resources shared by pages are copied whole into every split part.

## Not covered

- mutool and pdfium readings (not installed); `pdftotext` and qpdf read the output.
- Page rotation checked by a rasteriser (the `pages.rotate` row names pdfium); the rotation is read from the saved file.
- Article threads and thumbnails on import (not carried; no case states the absence).
- Import limits (`MaxObjects`, nesting) and cancellation, which the `safety` suite owns.
- Links between pages imported by different calls (documented as not kept).
