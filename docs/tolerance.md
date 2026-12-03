# Tolerances

Written once per suite, the same for every adapter. A case may state a tighter bound in its `expect`, never a looser one.

## Object model (`syntax`, `filters`)

- **Integers, booleans, names, strings, references, null**: exact. `1` is not `{"real": 1.0}`; `true` is not `1`.
- **Reals**: equal when they differ by at most 1e-9 of the larger of 1 and the magnitude (`canon.REAL_REL`). The
  generator writes every real with at most ten fractional digits, so a double reads back exactly.
- **Streams**: the stored bytes and the decoded bytes are compared by length and SHA-256, exactly. A decoded stream
  with `error` is compared by the error category.
- **Dictionaries**: compared as maps; key order is not judged. A key whose value is null is absent.
- **Revision `end_offset`**: ISO 32000-2 does not say whether a revision ends just past `%%EOF` or past the line end
  that follows it, so a case states the offset just past `%%EOF` and the judge accepts that offset or the offset plus
  the length of the end-of-line after it (`eol_after_eof`, default 1).
- **Cross-reference stream objects** are never judged, present or not; they are bookkeeping.
- **Positions** (`offset`, `container`): reported by `dump` for every object, judged only in cases that state them
  (`positions`): the byte offset of the `n g obj` header, or -1 for a compressed object, and the object stream's
  number or -1.

## Filters

Decoded bytes are exact. There is no tolerance for a filter's output.

## Display lists (`interpret`)

- **Numbers** in the display-list text carry four decimals already. Two numbers are equal when they differ by at most
  3e-4 plus 1e-6 of the larger magnitude, which absorbs a last-digit rounding difference between two correct
  implementations. Hashes (`fnv=`, `codes=`, `trtable=`, the hash inside `data=`) and every word are compared exactly.
- **The graphics state** is compared per record: the state of a record is the last `gs` line before it, and a bracket
  that holds its own content (pattern definition, soft mask, group, Type 3 glyph, annotation) restores the outer state when
  it closes. A writer may repeat a `gs` line or leave one out where nothing changed. The format text puts `tk=0` after
  `op=`; the C# library writes it before, and the judge accepts both orders.
- **Glyph ids** are judged where a font program is embedded, and masked (`mask: ["glyph_ids"]`) for substitute fonts and for
  Type 1 programs, whose glyph numbering the standard does not define.
- **Outlines** are in em units and compared as closed contours: the same cycle of points from any start, within 1e-4 em.
  A glyph that is the font's `.notdef` is not judged.
- **Items, replay and the base device** are invariants: item bounds contain the geometry's tight device-space box;
  a replay keeps, in order, every record that touches the clip rectangle and at least one is culled; a device on the base
  class sees `fills` = fill + fill-and-stroke records and `text_runs` = text records.

## Text extraction (`extract`)

- **Text, order, counts, flags and names**: exact. Page text, line text, word text, glyph text, block order, `direction`,
  `vertical`, `table`, `role`, `cells`, `visible`, `renderMode`, `mcid`, `font`.
- **Geometry** (`size`, `matrix`, `advance`, `bounds`, `origin`, `quad`, `applied`, `width`, `height`): within 0.0011, one unit
  of the last decimal the form writes plus rounding noise.
- **Plain text** is compared without trailing white space on any line and without trailing line feeds; leading white space
  (the Layout grid) counts.
- **Word glyph indices** are compared in order, except inside an `/ActualText` span, where they are compared as a set.
- `fontId` and `ActualTextSpan` are compared as relations, never as numbers (docs/extraction-json.md).

## Layout (`layout`)

- Positions and sizes of painted items and text: 0.02 pt (`TOL` in `ops/layout.py`); a case may state a tighter `tol`, never a looser one.
- Gradient axes and radii: 0.01 pt; gradient colours are compared as ramps at 41 sample positions, 2e-3 per component.
- Alpha: 1e-4. Painted area of curved shapes: 0.5 % relative. Ink regions: 0.05 pt^2 of symmetric difference.
- Output bytes of two layouts of one description: exact (document ID fixed by the adapter).
