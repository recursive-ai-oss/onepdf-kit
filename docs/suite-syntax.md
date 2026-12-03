# Suite `syntax`

Lexing, objects and file structure (ISO 32000-2 7.2, 7.3, 7.5): every case is a small PDF the generator wrote byte by
byte, so the object each spelling must read as is known by construction, and `qpdf --json` (12.3.2) reads the same
bytes as an independent witness (`tools/gen/build.py --witness`: 0 differ). Operation `dump` (docs/canonical-json.md).

| Group (`own:syntax/...`) | Judges |
|---|---|
| `header/` | every version 1.0 to 2.0 in the header, no binary comment, CRLF lines |
| `xref-table/` | subsections and gaps, free entries and generations, entry line endings (CRLF, CR, space+LF), 20-byte entries, offsets past 99999, 300 objects |
| `trailer/` | `/ID`, `/Info`, `%%EOF` and `startxref` spellings, white space after the end |
| `xref-stream/` | `/W` of ten shapes including zero widths, no filter, Flate with and without PNG predictors, `/Index` present, omitted and in several subsections, free entries, generations, PDF 2.0 |
| `objstm/` | Flate and unfiltered object streams, member order, separators, two streams, `/Extends`, 200 members, every object type, a catalog inside, generation 0 |
| `hybrid/` | `/XRefStm` update sections hiding object-stream members behind free entries (7.5.8.4), with a table update after |
| `incremental/` | replace, add, delete, reuse a number with a higher generation, four revisions, a page added, table then stream, two streams, hybrid update; each revision's trailer, objects, page count |
| `string-literal/`, `string-hex/`, `name/`, `number/`, `object/`, `comment/`, `whitespace/`, `indirect/` | the lexical rules: escapes, octal, line continuation, nesting, `#xx`, signs and forms of numbers up to the 64-bit boundary, containers, comments, white space, indirect object framing |
| `stream/` | `stream` and `endstream` spellings, `/Length` direct and indirect (either order), data holding `endstream`, empty data, every byte value |
| `open/`, `try-open/`, `open-read/`, `source-changed/` | the same file from a path, bytes, a seekable and a non-seekable stream (`open_summary`); the page count of a nested tree, of no pages and of 150 flat pages, the object count past a gap, for a number only an object stream holds and for a hybrid file; `TryOpen` on good, non-PDF, catalog-less and over-limit files; `OpenRead` bytes after edits; a file truncated, extended or shortened after open |
| `text-string/` | PDFDocEncoding (every code range), UTF-16BE with and without surrogates, language escapes, UTF-16LE, UTF-8 with BOM; encoding back by round trip |
| `reference/`, `dictionary/`, `stream/external-file-is-empty` | references to missing, free and null objects, chains and loops, duplicate and stray dictionary keys, `/F` streams |
| `linearized/`, `header/junk-*` | a hand-written linearized file; junk of 7, 300 and 1000 bytes before the header with absolute and header-relative offsets |
| `seed:syntax/*` | 43 well-formed files from the C# project's public test data (generated, repros, PDF 2.0 examples, veraPDF corpus), expectation from qpdf |
| `access/` | operation `access` (tools/onepdf_kit/ops/access.py): every typed getter with its default on values of every type and behind references, `get`/indexer against `raw`, null against a missing key, keys and entries in file order, counts, an array's elements, where an object was read from (reference, object stream, source offset; direct objects have none), and objects, catalog and trailer as of each revision |
| `header/version-*` | the version from the header, raised by the catalog's `/Version` when later (in the file, in an object stream, in an update); a lower catalog version ignored |
| `name/bytes-that-are-not-utf-8-read-as-latin-1`, `xref-table/entry-19-bytes-*`, `objstm/entry-index-wrong-found-by-number`, `header/junk-1016-*` | names with bytes that are not UTF-8, table entries ending in one character, type 2 entries with a wrong index, a header ending at byte 1024 |
| `not-a-pdf/` | empty, text, header-only and noise inputs give a `format` error |

Feature rows: `open.path`, `open.getobject`, `open.error.format`, `cos.*` (null, boolean, integer, real, string, name, array,
dictionary, reference, stream), `xref.table`, `xref.stream`, `xref.hybrid`, `xref.objstm`, `xref.revisions`,
`xref.revisions.objects`, `xref.prev`, `xref.trailer`, `xref.header`, `xref.version`.

## Not covered

- Repair of any kind (wrong offsets, missing `endobj`, bad `/Length`, rebuilt tables, `/Prev` loops and missing `/Prev` targets, junk beyond 1024 bytes, entries a newest trailer lacks): the `repair` suite. So are the damaged lexical forms: bad hexadecimal digits, bad `#` escapes in names, exponent and repeated-sign numbers, integers beyond 64 bits (`repair.numbers`, `repair.strings`).
- Open errors and options that other suites judge: password and encryption errors and `TryOpen` with a wrong or missing password (`decrypt`: `open.error.password`, `open.tryopen`, cases `own:decrypt/try-open/*`), a limit found while reading a stream (`safety`: `open.error.limit`, `open.limits`), `Strict` (`repair`: `open.strict`), diagnostics (`repair`: `open.diagnostics`), `AllowEditing` (`write`: `open.allowediting`, `own:write/open-editing/*`). The error's object number and offset are judged only where the library cannot know them (-1); a known location comes with damage.
- Trailer keys that only an older revision holds (`Info`, `ID`) filled into `Trailer`: `repair/trailer/newest-lacks-info-and-id`. Whether `ObjectCount` counts a cross-reference stream missing from its own table (a hybrid file's update stream) is not stated by the documentation; the hybrid case numbers that stream below the highest object.
- `PdfString.GetText` of bytes PDFDocEncoding leaves undefined, and `FromText`'s choice between encodings (judged only by round trip).
- An array index out of range, and the accessors on an object of the wrong type (the documentation does not say what they do).
- Revision counting of a linearized file: the standard does not say whether the first-page section is a revision.
- The 20 files of the seed list that qpdf reads with a warning, and the one it reads differently from the bytes.
- Real-world files (`realworld/`, `govdocs/`): sweeps, not cases.
