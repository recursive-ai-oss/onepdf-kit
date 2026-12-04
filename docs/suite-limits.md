# Limit cases (suite `safety`, `own:safety/limits/...`)

Every bound in `PdfLimits`/the family's Security design, set by the case (`open.limits`) so a small file trips it, at the limit and
past it; the file's contents are known by construction and no other engine documents comparable bounds. Operation `inspect`.

| Group | Judges |
|---|---|
| `defaults-*`, `unrestricted-*`, `one-replaced-*` | the documented default values, `Unrestricted`, a replaced limit keeping the other defaults |
| `objects/` | table, rebuild and declared counts over and under `MaxObjects` |
| `nesting/` | arrays, dictionaries and both alternating at 8 and 9 deep with the bound 8; 256 and 257 at the default; 150,000 deep refused without recursion |
| `decoded/`, `expansion/` | Flate, LZW and RunLength output at and one byte past the bound; stored data past it; ratio past and below the threshold; a 300 MiB bomb in 300 KB at the defaults |
| `operators/` | 100 operators pass, 102 stop; several content streams count together |
| `recursion/` | forms nested within and past the bound, a form drawing itself, two forms drawing each other, a self-painting pattern, a Type 3 glyph showing its own font, an appearance drawing itself; reference chains are in `repair/references` |
| `type4/` | a function inside and past `MaxType4Operations` |
| `pixels/` | an image at and past the bound; declared 100,000 by 100,000 |
| `metadata/` | XMP at the bound and one byte past (ignored with a warning) |
| `draw-calls/`, `glyphs/` | 50 fills or 40 glyphs under a bound of 100; 100 fills or 100 glyphs past a bound of 60 or 55: at most the bound is delivered, at least one item is kept, and an error diagnostic (or the limit error) says the page was cut |
| `filter-chain/` | RunLength chains of 4 and 5 stages with the bound 4, 32 and 33 at the default, 33 unrestricted; a refused chain gives `decoded: {error: limit}` |
| `defaults/`, `unrestricted/` | the default and unrestricted value of the three bounds above, one case each |
| `type4/shading-*` | an axial and a radial shading whose Type 4 function runs past the bound (a warning; every shading the device is given says its function was stopped, and one that is withheld is accepted) and within it (no warning, the shading is delivered unflagged) |
| `appearance/` | text and quadrilaterals at and past `MaxAppearanceText` and `MaxAppearanceItems` |

Past a bound the design allows two outcomes (the limit error, or a clean skip with a diagnostic); those cases accept either and
judge the bound (`fills_at_most`, `fills_at_least`, `glyphs_at_most`, `glyphs_at_least`, `diagnostic_if_ok`). The counting device of `inspect` evaluates a shading's function once, as a device painting it would, and reports `shadings` (type and `function_limit_exceeded`); `shadings_min` and `shadings_flagged` judge them.

## Not covered

- The exact boundary of `MaxObjects` (whether entry 0 counts) and of `MaxRecursionDepth` (whether the page counts) are not defined; cases stay well on each side.
- The glyph bound as text extraction applies it (the five-million-character survival case judges it end to end), the draw-call and glyph bounds inside nested forms (`safety/cycles`), a soft-mask `/TR` function and an inline image's filter chain past their bounds, and Type 4 overruns in function-based and mesh shadings (the flag is judged on axial and radial shadings).
- Wall-clock bounds, total allocation and survival: the hostile files of `docs/suite-safety.md`.
