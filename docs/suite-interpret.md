# Suite `interpret`

Content streams we write, interpreted into the display list of the page. Operation `interpret`; judge
`tools/onepdf_kit/ops/interpret.py`; generator `tools/gen/interpret_*.py`; recorder `tools/record/record_interpret.py`.

## Operation

Request: the PDF as `input`; `args`:

- `page` (index, default 0).
- `options`: `box` (`MediaBox`, `CropBox`, `BleedBox`, `TrimBox`, `ArtBox`), `apply_rotation`, `apply_user_unit`, `scale`, `dpi`
  (when positive it replaces `scale`), `annotations` (`none`, `view`, `print`), `generate_appearances`, `glyph_outlines`,
  `oc_override` (`show` and `hide` lists of optional content group names; the group's `/Name` identifies it).
- `decoders`: fixed test decoders, registered in the library's default image decoder registry before the page is read
  (cases that use them are `isolate`d). Each is `{filter, width, height, components, bits, samples (hex), adobe_transform,
  has_alpha}`: it ignores the bytes it is given and returns those samples, `components` counting colour channels only and
  `has_alpha` adding one opacity channel after them.
- Optional answers, each asked for by one argument: `items` (kind and device-space bounds of every display-list item),
  `replay` (`{clip: [left, top, right, bottom]}` or `{}`: the list replayed into a second recording device), `outlines` (every
  glyph shown, with its outline in em space), `base_device` (counts seen by a device that overrides only the fill and glyph-run
  calls), `bounds_ops` (rectangle arithmetic: `union`, `intersects`, `inflate`, `finite`, `size`).

Answer: `text` (display-list format 6, `docs/display-list-format.md` of the C# library), `diagnostics` (`{severity, message}`),
and the optional answers above. Judging and tolerances: `docs/tolerance.md`.

## Expectations

The recorder reads each case's own `input.pdf` and interprets its content stream from ISO 32000-2: graphics state and the
CTM (8.3, 8.4), paths and clipping (8.5), colour spaces and functions (8.6, 7.10), shadings, tiling patterns (8.7), images
(8.9), forms (8.10), text (9), transparency (11), optional content (8.11), marked content (14.6) and annotation appearances
(12.5.5). It has its own PDF reader, its own function evaluator and its own TrueType/OpenType cmap reader; it shares nothing
with a library. `record_interpret.py --check` recomputes every `expected.txt`. Fonts are small CC0 programs made from
`tools/gen/interpret_font_data.py` (`SOURCE.md`), so glyph ids, widths, Unicode and outlines are known by construction.

## Conventions the format leaves open

Where the format text and the standard do not say, a case avoids the question or the convention is stated here and judged
the same for every adapter:

- A path is written as constructed: `f` does not add a `Z`. `b` and `b*` close it first.
- A transparency group that cannot change the result (not isolated, not knockout, opaque, normal blend, no soft mask at the
  `Do`) is not reported; inside a reported group the alpha, blend mode and soft mask are the initial ones (11.6.6).
- A soft mask's content starts from the state in force at the `gs` that set it, with alpha, blend and mask reset. Cases set
  the colour and line state back to the defaults before such a `gs`.
- An annotation with no appearance and nothing generated produces no `begin-annot` bracket. For appearances the library
  generates itself, the case states `generated=1` in the expected bracket and only the subtype and flags are compared.
- `name=` of `begin-glyph` is written as a PDF name (`/sq`); `rect=` of a bracket for a generated appearance is the grown rectangle.
- A mesh cut at the 2^20-triangle cap says `truncated` and keeps 1048576 triangles; how many vertices stay is not judged.
- A `.notdef` outline is not judged.

## Judged by invariants

- Generated annotation art (`expect.art`): the standard and the library's documentation state what a generated appearance holds, not
  its exact path, so a case lists per annotation bracket the colours, widths, device-space boxes, vertices, text, text size and
  alignment the dictionary implies (`tools/onepdf_kit/ops/interpret_extra.py`, `judge_art`).
- The operation budget of a Type 4 function (100,000), its operand stack (100) and the operator count of a page (2^24) are limits
  the standard leaves open; a case at the limit is judged exactly and a case over it by what must not appear (the value of the
  full computation, a painted path after the cut) and, for the page limit, either a `limit` error or a lenient skip.
- A pattern or Type 3 glyph that uses itself: the page must finish with a balanced, bounded list.
- Mesh tessellation: the divisions per patch side are one of 8, 4 or 2, never more as the patch count grows, and the tessellation stays
  within the 2^20-triangle cap (truncated past it). Where the counts change is left to each library: no case asserts a boundary, and the
  vertex and triangle counts of patch meshes are masked.

## Not covered

- Rows whose options each have one page only, not yet one item per option: every ExtGState key by itself (`TK`, `OPM`, `AIS`, `Font`,
  `SMask` None), the colour-space edge forms (ICC `/N` with `/Alternate` fallback, DeviceN `/Process` and `/Colorants`, Separation
  `/All` and `/None`), image depths 1 to 16 with `/Decode` arrays beyond the existing page, shading `/Extend` combinations and
  `/Background`, uncoloured tiling patterns in several tints, nested group isolation and knockout combinations, soft masks with `/BC`
  and `/TR` by type, optional-content membership dictionaries with visibility expressions, text render modes 4 to 7 with clip, and
  seeds from real files judged by structural invariants.
- Symbolic and non-symbolic TrueType cmap selection beyond the three existing pages ((3,0) and (3,1) and (1,0) with the documented
  fallbacks), and the two points raised about missing glyph outlines and the (1,0) fallback (see the report).
- Glyph outlines of non-embedded fonts: they come from the library's substitute fonts.
