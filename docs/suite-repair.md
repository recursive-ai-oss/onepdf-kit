# Suite `repair`

Damaged files whose intended objects are known by construction. Each case builds a sound document with the kit's writer,
damages the bytes in one stated way and expects the objects the damage leaves intact, the diagnostics the repair must raise,
and for page cases the page tree the repair rules read (onepdf-csharp `docs/repair.md`, the family's rules). Operation
`inspect` (`tools/onepdf_kit/ops/inspect.py`): objects (`probe`), trailer, `catalog`, `pages` and lost pages, `resolve`, and
`diagnostics` (severity, object number, offset, message). `open.strict: true` turns a warning into a format error; every
case that must raise a warning has a `-strict` sibling that expects the error, and information-only cases have one that opens.

| Group (`own:repair/...`) | Judges |
|---|---|
| `xref-offset/` | an entry that points elsewhere, into an object, before it, past the end; several at once; an object the file does not hold (null, error diagnostic) |
| `xref-rebuild/` | no or damaged `startxref`, damaged `xref`/`trailer` keywords, cut table, garbled trailer, no `/Root`, `/Prev` loop or garbage, oversize subsection, newest definition wins, stream data skipped, object streams recovered, damaged xref stream |
| `xref-subsection/` | a first subsection that starts at 1 with the free head |
| `catalog/` | missing, free, integer or dangling `/Root` falls back to the last `/Type /Catalog`; none at all fails to open |
| `header/` | junk before the header (information, strict still opens), missing, misspelled or beyond byte 1024 |
| `trailer/` | entries the newest trailer lacks come from older ones |
| `stream-length/`, `stream-keyword/`, `endobj/` | wrong, zero, negative, real, string, missing and indirect lengths; end-of-line variants; data ending at `endobj` or the end of the file; a trusted length followed by white space; `endstream` inside the data; keyword followed by spaces or CR; missing, misspelled or glued `endobj` |
| `containers/`, `numbers/`, `strings/` | unterminated arrays and dictionaries at each terminator, stray `]` and `>>`, keys that are not names, null values; `--5`, `---5`, `++5`, `1.2.3`, `5-3`, integers beyond 64 bits; unterminated strings (plain, with balanced or escaped parentheses, after an octal escape or a line continuation), bad `#` escapes; a character that is not a hexadecimal digit in a hexadecimal string, exponential and radix numbers (no defined reading: see below) |
| `object-stream/` | `/N` and `/First` missing, negative, too large, inside the header; a header that stops early; a missing container |
| `references/` | chains to a value, past the limit, to missing, free and null objects; loops; a length that names its own stream (only a clean outcome is judged) |
| `pagetree/`, `lost-pages/` | entries dropped, the page-by-rule, `/Count` not trusted, inherited boxes, US Letter, clipped crop box, bad `/Rotate`; every lost-page reason with its index, object and parent |
| `truncated/` | the file cut after each whole object of a three-page document |
| `filters/` | wrong, missing and shortened Adler-32; truncated and flipped Flate; bad ASCII85 characters; truncated RunLength: the bytes before the damage (`decoded_prefix`) |

Witnesses: qpdf 12.3.2 reads 44 of the files to the same objects; pypdfium2 5.9.0 counts the pages of 16. Where they differ
the case is unwitnessed and the standard or the family rule decides: qpdf has no catalog fallback (it needs `/Root`), keeps
the end-of-line before `endstream` in the data and scans inside stream data for objects, repairs page trees itself and gives
up on files cut before the trailer; pdfium trusts `/Count`, counts empty `/Pages` nodes, has no nesting bound and cannot open
truncated files.

## Forms the standard defines no reading for

ISO 32000-2 7.3.4.3 defines a hexadecimal string over digits and white space only, and 7.3.3 forbids exponential numbers in
writers, but neither says what a reader makes of a stray character or of `1e5`. Engines differ (qpdf 12.3.2 reads `1e5` as a string and `<41zz42>` as a stray token
for which it invents a key; onepdf-csharp reads `1e5` as 1 and `<41zz42>` as the bytes 41 42), so no single value is an expectation. These cases use `expect.partial`: the named entries of the damaged dictionary keep their exact
value (type strict), a damaged entry that is still there must hold a string where a string was written, an array keeps its
last items, and nothing above a warning is reported. A reader that loses the entries after the damage, fails to open or crashes
fails the case.

## Not covered

- `/N` smaller than the number of members (unspecified); an object stream entry whose index is wrong.
- The exact offset of a diagnostic (only that it is a position; object-level cases bound it to the object); diagnostic messages.
- CCITT rows damaged under `/DamagedRowsBeforeError`: the cases stand in `filters` (`ccitt-g3-1d/damaged-row-keeps-earlier-rows`).
- Writers' repair on save (`LostPages` in a saved tree) belongs to `write`.
