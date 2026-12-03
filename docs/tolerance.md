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

## Layout (`layout`)

- Positions and sizes of painted items and text: 0.02 pt (`TOL` in `ops/layout.py`); a case may state a tighter `tol`, never a looser one.
- Gradient axes and radii: 0.01 pt; gradient colours are compared as ramps at 41 sample positions, 2e-3 per component.
- Alpha: 1e-4. Painted area of curved shapes: 0.5 % relative. Ink regions: 0.05 pt^2 of symmetric difference.
- Output bytes of two layouts of one description: exact (document ID fixed by the adapter).
