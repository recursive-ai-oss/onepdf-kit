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
| `appearance/` | text and quadrilaterals at and past `MaxAppearanceText` and `MaxAppearanceItems` |

Past a bound the design allows two outcomes (the limit error, or a clean skip with a diagnostic); those cases accept either and
judge the bound (`fills_at_most`, `diagnostic_if_ok`).

## Not covered

- The exact boundary of `MaxObjects` (whether entry 0 counts) and of `MaxRecursionDepth` (whether the page counts) are not defined; cases stay well on each side.
- Wall-clock bounds, total allocation and survival: the hostile files of `docs/suite-safety.md`.
