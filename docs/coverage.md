# Feature-to-suite map

Every public feature of the published `RecursiveAI.OnePdf`, `.Fonts`, `.Hyphenation`, `.Layout` and `.Layout.Core`
packages at version 1.25.2 has a row here, and every row says which suite covers it. The map is built from the
packages' published API listing ([api/](api/), written from the assemblies' metadata by `tools/features/apidump`),
their XML documentation and the library's public documentation. It is never built from the library's source or
from any expected output. `RecursiveAI.OneFont` and `RecursiveAI.OneImage.Pdf` have their own kits.

`tools/features/features.py` checks this file and prints the totals; `--write` rewrites the totals block below and
`--check-api` runs only the API check. The listings are regenerated with `tools/features/apidump.sh`, which restores the five
packages at their pinned version from nuget.org and reads them by reflection. The checks: every public type and member in `docs/api/` is named by some
row; every `` `Type.Member` `` token names a member that exists; every case id or pattern a row cites matches at
least one case; every `feature:<row id>` tag on a case names a row; a row marked `covered` or `partial` has
matching cases and a row marked `unmapped` has none.

## Reading a row

`| id | feature | API | suite | witness | status | cases |`

- **id** is stable and has the form `<area>.<feature>[.<option>]`. Cases tag themselves `feature:<id>`.
- **feature** says what the row's cases must judge. A row that names options judges every option it names.
- **API** lists the public types and members the row exercises, in backticks. `Type.Member` names a member (all
  its overloads); `Type.*` names every member of a type and is used for enums (each value is judged), for read-only
  result and data types, and for exceptions. A type counts as named when a token starts with its simple name. The
  `Layout` and `Layout.Core` packages have the same API except `PdfFontNotRegisteredException`, so one row names
  both; a Go library's idiom may differ in shape, and a row judges the capability, not the spelling.
- **suite** is the suite that owns the cases: `syntax`, `filters`, `repair`, `decrypt`, `safety`, `model`,
  `extract`, `interpret`, `write`, `pages`, `forms`, `create`, `fonts`, `annotate`, `sign`, `pdfa`, `convert`,
  `pdfua`, `tagging`, `structure`, `layout`, `barcode`, `hyphenation`. A dash means there is no suite
  (`api-shape-only`).
- **witness** is how the expectation is judged, never the C# library's own answer: `spec` (a clause of the
  standard, by hand), `construction` (a generated input whose ground truth the generator knows), `recorder` (the
  kit's recorder evaluates the spec's semantics, as for display lists of content streams we author),
  `readback` (the output read through the kit's canonical dump), `invariant` (a stated property), and the tools
  `qpdf`, `mutool`, `pdfium` (pypdfium2), `pdftotext`, `openssl` (`cms -verify`), `verapdf`. Several are joined
  with `+`.
- **status**: `covered` (cases judge every behaviour the row names), `partial` (some), `unmapped` (a suite is
  planned and has no cases yet), `api-shape-only` (a .NET shape that changes no result; the reason is in the
  last column and the row names only members whose behaviour other rows judge).
- **cases**: case ids, with `*` as a wildcard, separated by commas. For `api-shape-only` the cell is the reason.

<!-- totals:begin -->
| Area | Rows | covered | partial | unmapped | api-shape-only |
|---|---:|---:|---:|---:|---:|
| open | 20 | 7 | 3 | 7 | 3 |
| cos | 16 | 16 | 0 | 0 | 0 |
| xref | 11 | 11 | 0 | 0 | 0 |
| filters | 16 | 13 | 0 | 3 | 0 |
| repair | 18 | 0 | 0 | 18 | 0 |
| decrypt | 15 | 0 | 0 | 15 | 0 |
| limits | 11 | 0 | 0 | 11 | 0 |
| model | 35 | 33 | 1 | 0 | 1 |
| extract | 36 | 0 | 0 | 35 | 1 |
| interpret | 70 | 70 | 0 | 0 | 0 |
| write | 33 | 0 | 0 | 32 | 1 |
| pages | 23 | 0 | 0 | 23 | 0 |
| forms | 20 | 0 | 0 | 20 | 0 |
| create | 55 | 0 | 0 | 54 | 1 |
| fonts | 34 | 0 | 0 | 34 | 0 |
| annotate | 29 | 0 | 0 | 29 | 0 |
| sign | 50 | 0 | 0 | 48 | 2 |
| pdfa | 12 | 0 | 0 | 12 | 0 |
| convert | 12 | 0 | 0 | 11 | 1 |
| pdfua | 9 | 0 | 0 | 9 | 0 |
| tagging | 24 | 0 | 0 | 24 | 0 |
| structure | 13 | 0 | 0 | 13 | 0 |
| layoutdoc | 30 | 0 | 0 | 27 | 3 |
| layoutbox | 32 | 0 | 0 | 32 | 0 |
| layoutflow | 13 | 0 | 0 | 13 | 0 |
| layouttext | 30 | 0 | 0 | 30 | 0 |
| layouttable | 11 | 0 | 0 | 11 | 0 |
| layoutdyn | 10 | 0 | 0 | 10 | 0 |
| layoutmedia | 16 | 0 | 0 | 16 | 0 |
| layoutaccess | 6 | 0 | 0 | 6 | 0 |
| hyphenation | 6 | 0 | 0 | 6 | 0 |
| **total** | 716 | 150 | 4 | 549 | 13 |

| Suite | Rows | covered | partial | unmapped | api-shape-only |
|---|---:|---:|---:|---:|---:|
| syntax | 32 | 30 | 2 | 0 | 0 |
| decrypt | 19 | 0 | 0 | 19 | 0 |
| repair | 21 | 0 | 0 | 21 | 0 |
| safety | 21 | 0 | 1 | 20 | 0 |
| write | 33 | 0 | 0 | 33 | 0 |
| model | 36 | 35 | 1 | 0 | 0 |
| - | 13 | 0 | 0 | 0 | 13 |
| filters | 15 | 15 | 0 | 0 | 0 |
| extract | 35 | 0 | 0 | 35 | 0 |
| interpret | 70 | 70 | 0 | 0 | 0 |
| pages | 23 | 0 | 0 | 23 | 0 |
| forms | 20 | 0 | 0 | 20 | 0 |
| create | 53 | 0 | 0 | 53 | 0 |
| fonts | 34 | 0 | 0 | 34 | 0 |
| annotate | 29 | 0 | 0 | 29 | 0 |
| sign | 48 | 0 | 0 | 48 | 0 |
| pdfa | 12 | 0 | 0 | 12 | 0 |
| convert | 11 | 0 | 0 | 11 | 0 |
| pdfua | 9 | 0 | 0 | 9 | 0 |
| tagging | 24 | 0 | 0 | 24 | 0 |
| structure | 13 | 0 | 0 | 13 | 0 |
| layout | 132 | 0 | 0 | 132 | 0 |
| barcode | 7 | 0 | 0 | 7 | 0 |
| hyphenation | 6 | 0 | 0 | 6 | 0 |
| **total** | 716 | 150 | 4 | 549 | 13 |
<!-- totals:end -->

## open: opening documents, options, errors and diagnostics

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| open.path | Open a file by path; page count, version, object count, trailer and catalog match the file | `PdfDocument.Open`, `PdfDocument.PageCount`, `PdfDocument.Version`, `PdfDocument.ObjectCount`, `PdfDocument.Trailer`, `PdfDocument.Catalog` | syntax | qpdf+construction | partial | own:syntax/open/*, seed:syntax/verapdf/*, seed:syntax/generated/*, seed:syntax/pdf20examples/*, own:syntax/header/version-1.0, own:syntax/header/version-1.1, own:syntax/header/version-1.2, own:syntax/header/version-1.3, own:syntax/header/version-1.4, own:syntax/header/version-1.5, own:syntax/header/version-1.6, own:syntax/header/version-1.7, own:syntax/header/version-2.0, own:syntax/linearized/summary-bytes, own:syntax/linearized/summary-path, own:syntax/xref-table/basic |
| open.bytes | Open from an in-memory buffer; same results as the file | `PdfDocument.Open` | syntax | qpdf+construction | covered | own:syntax/open/* |
| open.stream | Open from a seekable or non-seekable stream; same results as the file | `PdfDocument.Open` | syntax | construction | covered | own:syntax/open/* |
| open.tryopen | `TryOpen` returns false with the error for a file that cannot be opened (no catalog, bad password, limit) and true only for a file with a catalog | `PdfDocument.TryOpen`, `PdfException.*` | syntax | construction | partial | own:syntax/try-open/* |
| open.getobject | Read an object by number through `GetObject`, resolve references through `Resolve`; missing, free and null objects read as null | `PdfDocument.GetObject`, `PdfDocument.Resolve` | syntax | qpdf | covered | own:syntax/indirect/*, own:syntax/reference/resolve-missing-free-null, own:syntax/xref-table/basic, own:syntax/xref-table/free-entries, own:syntax/xref-table/reference-to-free-object, own:syntax/xref-table/subsections-with-gaps, own:syntax/xref-table/three-hundred-objects |
| open.openread | `OpenRead` yields the original source bytes unchanged, whatever edits were made | `PdfDocument.OpenRead` | syntax | construction | covered | own:syntax/open-read/* |
| open.password | `Password` opens an encrypted file with the user or owner password | `PdfOpenOptions.Password` | decrypt | qpdf | unmapped | |
| open.strict | `Strict` turns every repair warning into a `PdfFormatException`; informational notes never throw | `PdfOpenOptions.Strict` | repair | construction | unmapped | |
| open.limits | `Limits` replaces the defaults for the document and `PdfDocument.Limits` reports them | `PdfOpenOptions.Limits`, `PdfDocument.Limits` | safety | construction | unmapped | |
| open.allowediting | `AllowEditing` opens the mutable view; `IsEditable` reports it and edits throw without it | `PdfOpenOptions.AllowEditing`, `PdfDocument.IsEditable` | write | construction | unmapped | |
| open.diagnostics | Repairs are recorded as diagnostics with severity, object number, offset and message, in file order | `PdfDocument.Diagnostics`, `PdfDiagnostic.*`, `PdfSeverity.*` | repair | construction | unmapped | |
| open.error.format | A file that is not a PDF or has no catalog raises the format error; its object number and offset are -1 where not known (a known location comes with damage inside an object: `repair.*` and `open.strict`) | `PdfFormatException.*`, `PdfException.*` | syntax | construction | covered | own:syntax/not-a-pdf/*, own:syntax/try-open/empty, own:syntax/try-open/header-only, own:syntax/try-open/no-catalog, own:syntax/try-open/not-a-pdf |
| open.error.password | A missing or wrong password raises the password error, never a partial document | `PdfPasswordException.*` | decrypt | construction | unmapped | |
| open.error.encryption | An unsupported or damaged security handler raises the encryption error | `PdfEncryptionException.*` | decrypt | construction | unmapped | |
| open.error.limit | A file over a limit raises the limit error, never an allocation | `PdfLimitException.*` | safety | construction | partial | own:syntax/try-open/limit-max-objects, own:syntax/try-open/limit-not-reached |
| open.error.sourcechanged | A path-opened file changed or truncated after open raises the source-changed error instead of returning other bytes | `PdfSourceChangedException.*` | syntax | construction | covered | own:syntax/source-changed/* |
| open.library | The library reports its name | `Library.Name` | model | spec | covered | own:model/library/* |
| open.async | `OpenAsync` copies a non-seekable stream and then opens it; the result is the same as `Open` | `PdfDocument.OpenAsync` | - | - | api-shape-only | Async spelling of Open over a stream: same document, same results, no behaviour of its own. |
| open.leaveopen | `LeaveOpen` decides whether disposing the document closes the caller's stream | `PdfOpenOptions.LeaveOpen`, `PdfDocument.Dispose` | - | - | api-shape-only | Resource ownership of the caller's stream; changes no result of any operation. |
| open.cachebudget | `ObjectCacheBytes` sizes the parsed-object cache | `PdfOpenOptions.ObjectCacheBytes` | - | - | api-shape-only | A memory budget for a cache; results are identical for every value. |

## cos: the object model (names, numbers, strings, arrays, dictionaries, streams, references)

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| cos.null | Null, and the equivalence of a null value and a missing key | `PdfNull.*`, `PdfObject.*` | syntax | qpdf | covered | own:syntax/indirect/*, own:syntax/object/booleans-and-null, own:syntax/access/array, own:syntax/access/dictionary-get-and-raw, own:syntax/access/dictionary-keys-entries-order |
| cos.boolean | Booleans | `PdfBoolean.*` | syntax | qpdf | covered | own:syntax/object/booleans-and-null, own:syntax/access/dictionary-bool |
| cos.integer | Integers, including signs, leading zeros and the 64-bit boundary (integers beyond 64 bits become reals: `repair.numbers`) | `PdfInteger.*` | syntax | qpdf | covered | own:syntax/number/in-containers, own:syntax/number/integers, own:syntax/access/dictionary-int |
| cos.real | Reals: forms without a leading digit or without digits after the point, signs (exponent forms, repeated points and repeated minus signs are damage: `repair.numbers`) | `PdfReal.*` | syntax | qpdf | covered | own:syntax/number/in-containers, own:syntax/number/reals, own:syntax/access/dictionary-real |
| cos.string.literal | Literal strings: escapes, octal, line continuation, balanced parentheses, end-of-line normalisation | `PdfString.Bytes` | syntax | qpdf | covered | own:syntax/string-literal/* |
| cos.string.hex | Hexadecimal strings: whitespace, odd digit count (a digit that is not hexadecimal is damage: `repair.strings`) | `PdfString.Bytes`, `PdfString.*` | syntax | qpdf | covered | own:syntax/string-hex/*, own:syntax/access/dictionary-name-and-string |
| cos.string.text | Text strings decode as PDFDocEncoding, UTF-16BE with BOM, or UTF-8 with BOM, and encode back with `FromText` | `PdfString.GetText`, `PdfString.FromText` | syntax | spec | covered | own:syntax/text-string/* |
| cos.name | Names: `#xx` escapes, non-UTF-8 bytes read as Latin-1, empty name (a bad `#` escape kept literal is damage: `repair.strings`) | `PdfName.*` | syntax | qpdf | covered | own:syntax/name/*, own:syntax/access/dictionary-name-and-string |
| cos.array.read | Arrays: indexing, count, enumeration, typed getters with defaults, raw access that does not resolve references | `PdfArray.Item`, `PdfArray.Items`, `PdfArray.Count`, `PdfArray.GetRaw`, `PdfArray.GetDouble`, `PdfArray.GetInt`, `PdfArray.GetName` | syntax | qpdf | covered | own:syntax/number/in-containers, own:syntax/object/arrays, own:syntax/object/nesting-100-deep, own:syntax/access/array, own:syntax/access/dictionary-array-dictionary-stream |
| cos.dict.read | Dictionaries: indexing, keys and entries in file order, typed getters with defaults, `GetRaw`, `ContainsKey`, resolution of references | `PdfDictionary.Item`, `PdfDictionary.Entries`, `PdfDictionary.Keys`, `PdfDictionary.Count`, `PdfDictionary.ContainsKey`, `PdfDictionary.Get`, `PdfDictionary.GetRaw`, `PdfDictionary.GetArray`, `PdfDictionary.GetDictionary`, `PdfDictionary.GetStream`, `PdfDictionary.GetString`, `PdfDictionary.GetBool`, `PdfDictionary.GetDouble`, `PdfDictionary.GetInt`, `PdfDictionary.GetName` | syntax | qpdf | covered | own:syntax/comment/*, own:syntax/whitespace/*, own:syntax/object/dictionaries, own:syntax/object/nesting-100-deep, own:syntax/access/dictionary-* |
| cos.dict.duplicate | A key that appears twice, a key that is not a name and a key without a value read as the repair rules state | `PdfDictionary.Get`, `PdfDictionary.Keys` | syntax | construction | covered | own:syntax/dictionary/* |
| cos.reference | References carry number and generation; `PdfObject.Reference`, the container object number and the source offset say where an object came from | `PdfReference.*`, `PdfObject.Reference`, `PdfObject.ContainerObjectNumber`, `PdfObject.SourceOffset` | syntax | qpdf | covered | own:syntax/indirect/*, own:syntax/object/arrays, own:syntax/objstm/compressed-objects-have-generation-zero, own:syntax/xref-stream/generation-numbers, own:syntax/xref-table/generation-numbers, own:syntax/xref-table/reference-to-free-object, own:syntax/access/identity, own:syntax/access/identity-object-stream-and-generation, own:syntax/access/dictionary-get-and-raw |
| cos.reference.chain | A reference to a reference, a loop of references and a reference to a free object read as null with a warning | `PdfDocument.Resolve`, `PdfDictionary.Get` | syntax | construction | covered | own:syntax/reference/* |
| cos.stream.read | A stream's dictionary, raw stored bytes, decoded bytes, filter names and the name of an unsupported filter | `PdfStream.Dictionary`, `PdfStream.GetRawBytes`, `PdfStream.GetDecodedBytes`, `PdfStream.FilterNames`, `PdfStream.UndecodedFilter` | filters | qpdf | covered | seed:syntax/verapdf/*, seed:syntax/generated/*, seed:syntax/pdf20examples/*, own:filters/flate/dataset-all-bytes, own:filters/flate/dataset-binary, own:filters/flate/dataset-empty, own:filters/flate/dataset-mixed-60k, own:filters/flate/dataset-one-byte, own:filters/flate/dataset-text, own:filters/flate/dataset-zeros, own:filters/parms/no-filter-key, own:syntax/stream/all-byte-values, own:syntax/stream/crlf-after-keyword, own:syntax/stream/crlf-before-endstream, own:syntax/stream/data-contains-endstream, own:syntax/stream/data-starts-with-crlf, own:syntax/stream/data-starts-with-line-feed, own:syntax/stream/dictionary-entries, own:syntax/stream/empty, own:syntax/stream/indirect-length, own:syntax/stream/indirect-length-object-first, own:syntax/stream/large-flate-free, own:syntax/stream/lf-after-keyword, own:syntax/stream/no-end-of-line-before-endstream, own:syntax/access/dictionary-array-dictionary-stream |
| cos.stream.external | A stream with an external file specification is treated as empty with a diagnostic and never read | `PdfStream.IsExternal` | filters | construction | covered | own:syntax/stream/external-file-is-empty, own:filters/parms/external-ffilter, own:filters/parms/external-ffilter-array, own:filters/parms/external-ffilter-with-parms |
| cos.date | PDF dates `D:YYYYMMDDHHmmSSOHH'mm'`: every truncation, `Z`, offsets with and without apostrophes, and bad input | `PdfDate.TryParse` | model | spec | covered | own:model/date/* |

## xref: cross-reference data, object streams and revisions

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| xref.table | Classic tables: subsections, free and in-use entries, generation numbers, 19-byte and CR-only lines | `PdfDocument.GetObject`, `PdfDocument.ObjectCount` | syntax | qpdf | covered | own:syntax/xref-table/*, seed:syntax/pdf20examples/*, own:syntax/header/crlf-lines, own:syntax/incremental/delete-object, own:syntax/incremental/number-reused-with-higher-generation, own:syntax/trailer/eof-without-end-of-line, own:syntax/trailer/startxref-crlf, own:syntax/trailer/white-space-after-eof, seed:syntax/generated/lo-report, seed:syntax/generated/raw-acroform, seed:syntax/generated/raw-annotations, seed:syntax/generated/raw-appearance-markup, seed:syntax/generated/raw-appearance-markup-needap, seed:syntax/generated/raw-base, seed:syntax/generated/raw-base-linearized, seed:syntax/generated/raw-base-rotated-90, seed:syntax/generated/raw-embedded-files, seed:syntax/generated/raw-incremental-update, seed:syntax/generated/raw-knockout-paint, seed:syntax/generated/raw-knockout-tk, seed:syntax/generated/raw-metadata, seed:syntax/generated/raw-outlines-labels, seed:syntax/generated/raw-pattern-tiling, seed:syntax/generated/raw-rotated-pages, seed:syntax/generated/raw-shading-axial-radial, seed:syntax/generated/raw-shading-mesh, seed:syntax/generated/raw-std14-encodings, seed:syntax/generated/raw-type3, seed:syntax/verapdf/7.2-t24-pass-a, seed:syntax/verapdf/isartor-6-9-t01-fail-a, seed:syntax/verapdf/verapdf-test-suite-6-1-3-t04-fail-b, seed:syntax/verapdf/verapdf-test-suite-6-2-9-t06-fail-d, seed:syntax/verapdf/verapdf-test-suite-6-5-1-t01-fail-g, seed:syntax/verapdf/verapdf-test-suite-6-8-3-3-t01-fail-b |
| xref.stream | Cross-reference streams: `/W` widths including zero-width fields, `/Index`, `/Size`, types 0, 1 and 2, predictors | `PdfDocument.GetObject`, `PdfRevision.IsXrefStream` | syntax | qpdf | covered | own:syntax/xref-stream/*, own:syntax/incremental/table-then-xref-stream, own:syntax/incremental/two-xref-streams, own:syntax/incremental/xref-stream-free-and-reuse, own:syntax/objstm/basic-flate, seed:syntax/generated/chrome-links-outline-objstm, seed:syntax/generated/raw-annotations-objstm, seed:syntax/generated/raw-base-objstm, seed:syntax/verapdf/7.18.1-t01-pass-a, seed:syntax/verapdf/7.3-t01-fail-a, seed:syntax/verapdf/7.3-t01-pass-a, seed:syntax/verapdf/7.3-t01-pass-b, seed:syntax/verapdf/7.9-t01-fail-a, seed:syntax/verapdf/7.9-t01-fail-b, seed:syntax/verapdf/7.9-t01-pass-a |
| xref.hybrid | Hybrid-reference files: `/XRefStm` supplies the objects the table lists as free | `PdfDocument.GetObject` | syntax | qpdf+mutool | covered | own:syntax/hybrid/*, own:syntax/incremental/hybrid-update |
| xref.objstm | Object streams: compressed objects, `/Extends`, wrong index found by number, generation always 0 | `PdfDocument.GetObject`, `PdfObject.ContainerObjectNumber` | syntax | qpdf | covered | own:syntax/objstm/*, own:syntax/hybrid/basic, own:syntax/incremental/compressed-object-replaced, seed:syntax/generated/chrome-links-outline-objstm, seed:syntax/generated/raw-annotations-objstm, seed:syntax/generated/raw-base-objstm, seed:syntax/verapdf/7.3-t01-fail-a, seed:syntax/verapdf/7.3-t01-pass-a, seed:syntax/verapdf/7.3-t01-pass-b, own:syntax/access/identity-object-stream-and-generation |
| xref.revisions | Incremental updates: each section is a revision, oldest first, with its own trailer, catalog, page count and end offset | `PdfDocument.Revisions`, `PdfRevision.Index`, `PdfRevision.PageCount`, `PdfRevision.EndOffset`, `PdfRevision.XrefOffset`, `PdfRevision.Trailer`, `PdfRevision.Catalog` | syntax | qpdf | covered | own:syntax/incremental/*, own:syntax/hybrid/basic, own:syntax/hybrid/table-update-after-hybrid, seed:syntax/generated/raw-base-linearized, seed:syntax/generated/raw-incremental-update, seed:syntax/pdf20examples/pdf-2.0-via-incremental-save, seed:syntax/verapdf/7.18.1-t01-pass-a, seed:syntax/verapdf/7.2-t24-pass-a, seed:syntax/verapdf/7.3-t01-fail-a, seed:syntax/verapdf/7.3-t01-pass-a, seed:syntax/verapdf/7.3-t01-pass-b, seed:syntax/verapdf/7.9-t01-fail-a, seed:syntax/verapdf/7.9-t01-fail-b, seed:syntax/verapdf/7.9-t01-pass-a, own:syntax/access/revisions-* |
| xref.revisions.objects | Objects as they were in an earlier revision, resolved within that revision | `PdfRevision.GetObject`, `PdfRevision.Resolve` | syntax | qpdf | covered | own:syntax/hybrid/table-update-after-hybrid, own:syntax/incremental/add-object, own:syntax/incremental/compressed-object-replaced, own:syntax/incremental/delete-object, own:syntax/incremental/four-revisions, own:syntax/incremental/number-reused-with-higher-generation, own:syntax/incremental/page-added, own:syntax/incremental/replace-object, own:syntax/access/revisions-objects-and-catalog |
| xref.prev | `/Prev` chains of several sections, in tables and in streams (a loop and a missing target are damage: `repair.xref.rebuild`) | `PdfDocument.Revisions`, `PdfDocument.Trailer` | syntax | construction | covered | own:syntax/incremental/four-revisions, own:syntax/incremental/replace-object, own:syntax/incremental/table-then-xref-stream, own:syntax/incremental/two-xref-streams, own:syntax/access/revisions-trailers |
| xref.trailer | Trailer entries `Root`, `Info` and `ID` of the newest trailer, and each revision's own trailer (entries the newest lacks: `repair.trailer`; `Encrypt`: `decrypt`) | `PdfDocument.Trailer` | syntax | qpdf | covered | own:syntax/incremental/catalog-replaced, own:syntax/incremental/trailer-id-replaced, own:syntax/trailer/id-and-info, own:syntax/trailer/id-odd-lengths, own:syntax/xref-table/basic, own:syntax/access/revisions-trailers |
| xref.header | `%PDF-` found within the first 1024 bytes (a header beyond them: `repair.header`); junk before it; offsets absolute or relative to the header | `PdfDocument.Version`, `PdfDocument.Open` | syntax | construction | covered | own:syntax/header/crlf-lines, own:syntax/header/junk-1000-bytes-absolute-offsets, own:syntax/header/junk-1000-bytes-offsets-from-header, own:syntax/header/junk-300-bytes-absolute-offsets, own:syntax/header/junk-300-bytes-offsets-from-header, own:syntax/header/junk-7-bytes-absolute-offsets, own:syntax/header/junk-7-bytes-offsets-from-header, own:syntax/header/no-binary-comment, own:syntax/header/junk-1016-* |
| xref.linearized | Linearized files read as ordinary files; the revision count is not judged (ISO 32000-2 is silent on whether the first-page section is a revision; the C# documentation counts it as its own) | `PdfDocument.Revisions`, `PdfDocument.PageCount` | syntax | qpdf | covered | own:syntax/linearized/* |
| xref.version | The version comes from the header, raised by the catalog's `/Version` when higher | `PdfDocument.Version` | syntax | spec | covered | own:syntax/header/version-1.0, own:syntax/header/version-1.1, own:syntax/header/version-1.2, own:syntax/header/version-1.3, own:syntax/header/version-1.4, own:syntax/header/version-1.5, own:syntax/header/version-1.6, own:syntax/header/version-1.7, own:syntax/header/version-2.0, own:syntax/xref-stream/pdf-2-0, own:syntax/header/version-* |

## filters: stream decoding

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| filters.flate | FlateDecode: stored, fixed and dynamic blocks (a missing or wrong Adler-32 and truncated data keeping what decoded are damage: `repair.filters`) | `PdfStream.GetDecodedBytes`, `PdfStream.FilterNames` | filters | qpdf+construction | covered | own:filters/flate/*, own:filters/chain/ascii85-then-flate |
| filters.lzw | LZWDecode: code widths 9 to 12, clear and EOD codes, `/EarlyChange` 0 and 1 | `PdfStream.GetDecodedBytes` | filters | qpdf+construction | covered | own:filters/lzw/*, own:filters/predictor-png/lzw-carrier-predictor-15, own:filters/predictor-tiff/lzw-carrier |
| filters.asciihex | ASCIIHexDecode: whitespace, odd digit count, `>` end marker | `PdfStream.GetDecodedBytes` | filters | qpdf | covered | own:filters/asciihex/* |
| filters.ascii85 | ASCII85Decode: `z`, partial groups, `~>` end marker, whitespace (bad characters: `repair.filters`) | `PdfStream.GetDecodedBytes` | filters | qpdf | covered | own:filters/ascii85/*, own:filters/chain/ascii85-then-flate |
| filters.runlength | RunLengthDecode: literal runs, repeat runs, the 128 end marker (truncation: `repair.filters`) | `PdfStream.GetDecodedBytes` | filters | qpdf | covered | own:filters/runlength/* |
| filters.predictor.png | PNG predictors 10 to 15 with every row filter type (None, Sub, Up, Average, Paeth) at 1, 2, 4, 8 and 16 bits and 1 to 4 colours | `PdfStream.GetDecodedBytes` | filters | construction | covered | own:filters/predictor/*, own:filters/predictor-png/* |
| filters.predictor.tiff | TIFF predictor 2 at 1, 2, 4, 8 and 16 bits | `PdfStream.GetDecodedBytes` | filters | construction | covered | own:filters/predictor-tiff/* |
| filters.parms | `/DecodeParms` and `/DP` as a dictionary or an array aligned with the filters; abbreviated filter names; `/DP`, which is no entry of a stream dictionary and is ignored there; the external file's `/FFilter` and `/FDecodeParms` | `PdfStream.GetDecodedBytes`, `PdfStream.FilterNames` | filters | qpdf | covered | own:filters/chain/one-filter-in-an-array, own:filters/parms/array-aligned-with-filters, own:filters/parms/array-of-one-dictionary, own:filters/parms/array-with-empty-dictionary, own:filters/parms/dictionary-for-one-filter-array, own:filters/parms/dictionary-for-single-filter, own:filters/parms/indirect-dictionary, own:filters/parms/null-parms, own:filters/parms/abbreviated-a85, own:filters/parms/abbreviated-a85-in-an-array, own:filters/parms/abbreviated-ahx, own:filters/parms/abbreviated-ahx-in-an-array, own:filters/parms/abbreviated-ahx-then-dct, own:filters/parms/abbreviated-and-full-names-mixed, own:filters/parms/abbreviated-ccf-with-parms, own:filters/parms/abbreviated-chain, own:filters/parms/abbreviated-dct-is-undecoded, own:filters/parms/abbreviated-fl, own:filters/parms/abbreviated-fl-in-an-array, own:filters/parms/abbreviated-lzw, own:filters/parms/abbreviated-lzw-in-an-array, own:filters/parms/abbreviated-rl, own:filters/parms/abbreviated-rl-in-an-array, own:filters/parms/decodeparms-wins-over-dp, own:filters/parms/dp-array-in-a-stream-dictionary-is-not-applied, own:filters/parms/dp-in-a-stream-dictionary-is-not-applied, own:filters/parms/dp-in-a-stream-dictionary-is-not-applied-abbreviated, own:filters/parms/external-ffilter, own:filters/parms/external-ffilter-array, own:filters/parms/external-ffilter-with-parms |
| filters.chain | Several filters applied in order, including image filters last | `PdfStream.GetDecodedBytes`, `PdfStream.UndecodedFilter` | filters | qpdf | covered | own:filters/chain/*, own:filters/crypt/*, own:filters/ccitt-options/ascii85-then-ccitt, own:filters/ccitt-options/flate-then-ccitt, own:filters/image/asciihex-then-dct, own:filters/image/flate-then-dct, own:filters/image/lzw-then-jpx, own:filters/parms/array-aligned-with-filters, own:filters/parms/abbreviated-ahx-then-dct, own:filters/parms/abbreviated-and-full-names-mixed, own:filters/parms/abbreviated-chain, own:filters/parms/dp-array-in-a-stream-dictionary-is-not-applied |
| filters.ccitt.group4 | CCITTFax with `/K` below 0 (Group 4): all two-dimensional modes, uncompressed extension rejected | `PdfStream.GetDecodedBytes` | filters | construction+pdfium | covered | own:filters/ccitt-g4/* |
| filters.ccitt.group3 | CCITTFax with `/K` 0 (Group 3 1-D) and above 0 (mixed 1-D and 2-D), with and without end-of-line codes | `PdfStream.GetDecodedBytes` | filters | construction+pdfium | covered | own:filters/ccitt-g3-1d/*, own:filters/ccitt-g3-mixed/* |
| filters.ccitt.options | CCITTFax `/Columns`, `/Rows`, `/BlackIs1`, `/EncodedByteAlign`, `/EndOfLine`, `/EndOfBlock` and `/DamagedRowsBeforeError` on clean data (its effect on damaged rows: `repair.filters`) | `PdfStream.GetDecodedBytes` | filters | construction+pdfium | covered | own:filters/ccitt-options/*, own:filters/ccitt-g3-1d/black-is-1, own:filters/ccitt-g3-1d/byte-aligned-rows, own:filters/ccitt-g3-1d/byte-aligned-rows-without-rtc, own:filters/ccitt-g3-1d/byte-aligned-with-eol, own:filters/ccitt-g3-1d/byte-aligned-with-eol-without-rtc, own:filters/ccitt-g3-1d/damaged-row-keeps-earlier-rows, own:filters/ccitt-g3-1d/damaged-rows-before-error-clean-data, own:filters/ccitt-g3-1d/end-of-block-false-with-rows, own:filters/ccitt-g3-1d/eol-present-but-not-announced, own:filters/ccitt-g3-1d/no-return-to-control, own:filters/ccitt-g3-1d/rows-smaller-than-data, own:filters/ccitt-g3-1d/with-eol-codes, own:filters/ccitt-g3-mixed/black-is-1, own:filters/ccitt-g3-mixed/byte-aligned, own:filters/ccitt-g3-mixed/damaged-rows-before-error-clean-data, own:filters/ccitt-g3-mixed/end-of-block-false-with-rows, own:filters/ccitt-g3-mixed/end-of-line-announced, own:filters/ccitt-g3-mixed/rows-smaller-than-data, own:filters/ccitt-g4/black-is-1, own:filters/ccitt-g4/byte-aligned-black-is-1, own:filters/ccitt-g4/byte-aligned-rows, own:filters/ccitt-g4/damaged-rows-before-error-clean-data, own:filters/ccitt-g4/end-of-block-false-with-rows, own:filters/ccitt-g4/no-end-of-block-marker, own:filters/ccitt-g4/rows-given-matches-data, own:filters/ccitt-g4/rows-smaller-than-data |
| filters.crypt | The Crypt filter with `Identity` and with a named handler; metadata streams left clear | `PdfStream.GetDecodedBytes`, `PdfStream.FilterNames` | decrypt | qpdf | unmapped | |
| filters.image | DCT, JPX and JBIG2 data is not decoded by `GetDecodedBytes`; the filter is reported through `UndecodedFilter` | `PdfStream.UndecodedFilter`, `PdfStream.GetRawBytes` | filters | construction | covered | own:filters/image/*, own:filters/parms/abbreviated-ahx-then-dct, own:filters/parms/abbreviated-dct-is-undecoded |
| filters.bomb | Decoded size and expansion ratio are checked while decoding and raise the limit error | `PdfStream.GetDecodedBytes`, `PdfLimits.MaxDecodedStreamBytes`, `PdfLimits.MaxExpansionRatio`, `PdfLimits.ExpansionCheckThreshold` | safety | construction | unmapped | |
| filters.length | A stream's `/Length` direct, indirect, wrong, or missing; data ending at the next `endstream` | `PdfStream.GetRawBytes` | repair | construction | unmapped | |

## repair: damaged files

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| repair.xref.offset | An entry whose offset does not lead to `n g obj` is found by one scan; an object not found reads as null with an error diagnostic | `PdfDocument.Diagnostics`, `PdfDocument.GetObject` | repair | qpdf+construction | unmapped | |
| repair.xref.rebuild | Unusable cross-reference data (no startxref, bad section, truncated table or trailer, `/Prev` loop, oversize subsection) is rebuilt by scanning for objects | `PdfDocument.Open`, `PdfDocument.Diagnostics` | repair | qpdf+construction | unmapped | |
| repair.xref.subsection | A first subsection that starts at 1 with the free head entry is renumbered from 0 | `PdfDocument.Diagnostics`, `PdfDocument.GetObject` | repair | qpdf | unmapped | |
| repair.catalog | A missing, free or non-dictionary `/Root` falls back to the last `/Type /Catalog` object; none at all fails to open | `PdfDocument.Catalog`, `PdfDocument.Diagnostics` | repair | construction | unmapped | |
| repair.header | A missing `%PDF-` header is a warning; leading junk is ignored | `PdfDocument.Diagnostics`, `PdfDocument.Version` | repair | construction | unmapped | |
| repair.trailer | Trailer entries missing from the newest trailer come from older ones | `PdfDocument.Trailer` | repair | qpdf | unmapped | |
| repair.stream.length | A wrong `/Length` ends the data at `endstream`, else `endobj`, else end of file, less one end-of-line | `PdfStream.GetRawBytes`, `PdfDocument.Diagnostics` | repair | qpdf+construction | unmapped | |
| repair.stream.keyword | The `stream` keyword followed by spaces, and CR alone, is accepted | `PdfStream.GetRawBytes` | repair | construction | unmapped | |
| repair.endobj | A missing `endobj` is a warning and reading continues | `PdfDocument.Diagnostics` | repair | construction | unmapped | |
| repair.containers | Unterminated arrays and dictionaries are closed at `endobj`, `stream`, `obj`, `xref`, `trailer`, `startxref` or end of data; stray `]` and `>>` ignored | `PdfArray.Items`, `PdfDictionary.Entries`, `PdfDocument.Diagnostics` | repair | construction | unmapped | |
| repair.numbers | `--5`, `1.2.3`, `5-3` and integers beyond 64 bits are read as the rules state | `PdfInteger.*`, `PdfReal.*` | repair | construction | unmapped | |
| repair.strings | Unterminated strings run to the end of data; bad name escapes stay literal | `PdfString.Bytes`, `PdfName.*` | repair | construction | unmapped | |
| repair.objstm | Object stream with a wrong, negative or missing `/N` or `/First`, a header that stops early, or that is missing: the header is salvaged and objects read as null | `PdfDocument.GetObject`, `PdfDocument.Diagnostics` | repair | construction | unmapped | |
| repair.references | A reference to a missing, free or null object, a chain longer than the limit, or a self-needing load | `PdfDocument.Resolve`, `PdfLimits.MaxRecursionDepth` | repair | construction | unmapped | |
| repair.pagetree | Page tree: entries that are not pages dropped; a node without `/Kids` is a page by the stated rule; missing MediaBox is US Letter; CropBox clipped; bad `/Rotate` is 0 | `PdfDocument.Pages`, `PdfDocument.PageCount`, `PdfPage.MediaBox`, `PdfPage.CropBox`, `PdfPage.Rotate` | repair | qpdf+mutool | unmapped | |
| repair.lostpages | Tree entries that do not lead to a page are reported with their reason and index | `PdfDocument.LostPages`, `PdfLostPage.*`, `PdfLostPageReason.*` | repair | construction | unmapped | |
| repair.truncated | A truncated file keeps every object that is whole and still lists its pages | `PdfDocument.Open`, `PdfDocument.PageCount`, `PdfDocument.Diagnostics` | repair | qpdf+mutool | unmapped | |
| repair.filters | Damaged filter data keeps what decoded and is not an error: a missing or wrong Flate Adler-32, truncated Flate data, bad ASCII85 characters, truncated RunLength data, CCITT rows damaged under `/DamagedRowsBeforeError` | `PdfStream.GetDecodedBytes` | repair | qpdf+construction | unmapped | |

## decrypt: the standard security handler

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| decrypt.rc4-40 | V1 R2, 40-bit RC4: user and owner password, empty user password | `PdfDocument.Open`, `PdfEncryptionInfo.*`, `PdfCipher.*` | decrypt | qpdf | unmapped | |
| decrypt.rc4-128 | V2 R3, 40 to 128-bit RC4, and V4 with an RC4 crypt filter | `PdfDocument.Open`, `PdfEncryptionInfo.*` | decrypt | qpdf | unmapped | |
| decrypt.aes-128 | V4 R4 AES-128 (`AESV2`), strings and streams | `PdfDocument.Open`, `PdfEncryptionInfo.*` | decrypt | qpdf | unmapped | |
| decrypt.aes-256.r5 | V5 R5 AES-256 (Adobe extension level 3) | `PdfDocument.Open`, `PdfEncryptionInfo.*` | decrypt | qpdf | unmapped | |
| decrypt.aes-256.r6 | V5 R6 AES-256 with the hardened hash, user and owner password | `PdfDocument.Open`, `PdfEncryptionInfo.*` | decrypt | qpdf | unmapped | |
| decrypt.password.user | The user password opens the file with user access level | `PdfDocument.AccessLevel`, `PdfAccessLevel.*`, `PdfOpenOptions.Password` | decrypt | qpdf | unmapped | |
| decrypt.password.owner | The owner password opens the file with owner access level; the owner password is never needed when the user password opens it | `PdfDocument.AccessLevel`, `PdfOpenOptions.Password` | decrypt | qpdf | unmapped | |
| decrypt.password.encoding | Password bytes: Latin-1 and PDFDocEncoding for R2 to R4, UTF-8 cut at 127 bytes for R5 and R6, non-ASCII passwords | `PdfOpenOptions.Password` | decrypt | qpdf | unmapped | |
| decrypt.password.wrong | A wrong or missing password raises the password error | `PdfPasswordException.*` | decrypt | qpdf | unmapped | |
| decrypt.metadata | `/EncryptMetadata false`: the metadata stream stays clear | `PdfEncryptionInfo.EncryptMetadata`, `PdfDocument.Xmp` | decrypt | qpdf | unmapped | |
| decrypt.cryptfilters | `/StmF`, `/StrF`, `/EFF` and `Identity` crypt filters; per-stream Crypt filter overrides | `PdfEncryptionInfo.Cipher`, `PdfStream.GetDecodedBytes` | decrypt | qpdf | unmapped | |
| decrypt.info | Version, revision, key length, cipher, raw permission bits and `/Perms` validity as data | `PdfDocument.Encryption`, `PdfDocument.IsEncrypted`, `PdfEncryptionInfo.*` | decrypt | qpdf | unmapped | |
| decrypt.permissions | Permission flags reported, not enforced | `PdfDocument.Permissions`, `PdfPermissions.*` | decrypt | qpdf | unmapped | |
| decrypt.objstm | Object streams, cross-reference streams and the Encrypt dictionary's own strings are not decrypted twice or at all as the spec says | `PdfDocument.GetObject`, `PdfDocument.Encryption` | decrypt | qpdf | unmapped | |
| decrypt.damaged | A damaged `/O`, `/U`, `/OE`, `/UE` or `/Perms`, or an unknown filter or revision, is an encryption error, never a crash | `PdfEncryptionException.*` | decrypt | construction | unmapped | |

## limits: caller-tunable bounds

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| limits.defaults | The default and unrestricted limit sets; every limit is checked before allocation | `PdfLimits.Default`, `PdfLimits.Unrestricted` | safety | invariant | unmapped | |
| limits.objects | `MaxObjects`: a cross-reference table or rebuild that claims more objects | `PdfLimits.MaxObjects` | safety | construction | unmapped | |
| limits.nesting | `MaxNestingDepth`: arrays and dictionaries nested past the bound, page trees too deep | `PdfLimits.MaxNestingDepth` | safety | construction | unmapped | |
| limits.recursion | `MaxRecursionDepth`: form XObjects, patterns, Type 3 glyphs, annotation appearances and reference chains | `PdfLimits.MaxRecursionDepth` | safety | construction | unmapped | |
| limits.decoded | `MaxDecodedStreamBytes` | `PdfLimits.MaxDecodedStreamBytes` | safety | construction | unmapped | |
| limits.expansion | `MaxExpansionRatio` and `ExpansionCheckThreshold` for Flate and LZW bombs | `PdfLimits.MaxExpansionRatio`, `PdfLimits.ExpansionCheckThreshold` | safety | construction | unmapped | |
| limits.operators | `MaxOperatorsPerPage` stops a content stream with too many operators | `PdfLimits.MaxOperatorsPerPage` | safety | construction | unmapped | |
| limits.type4 | `MaxType4Operations` stops a PostScript calculator function | `PdfLimits.MaxType4Operations` | safety | construction | unmapped | |
| limits.pixels | `MaxImagePixels` | `PdfLimits.MaxImagePixels` | safety | construction | unmapped | |
| limits.metadata | `MaxMetadataBytes` | `PdfLimits.MaxMetadataBytes` | safety | construction | unmapped | |
| limits.appearance | `MaxAppearanceItems` and `MaxAppearanceText` bound generated appearances | `PdfLimits.MaxAppearanceItems`, `PdfLimits.MaxAppearanceText` | safety | construction | unmapped | |

## model: pages, geometry, metadata, navigation, annotations and form values

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| model.pages.collection | The page collection: count, indexing, enumeration, lookup of a page by its object number | `PdfDocument.Pages`, `PdfPageCollection.Item`, `PdfPageCollection.Count`, `PdfPageCollection.IndexOfObject`, `PdfPage.Index`, `PdfPage.Document`, `PdfPage.Dictionary` | model | qpdf+pdfium | covered | own:model/pages/collection/*, seed:model/generated/chrome-links-outline-objstm/pages, seed:model/generated/lo-report/pages, seed:model/generated/raw-acroform/pages, seed:model/generated/raw-annotations/pages, seed:model/generated/raw-base-rotated-90/*, seed:model/generated/raw-embedded-files/pages, seed:model/generated/raw-metadata/pages, seed:model/generated/raw-outlines-labels/pages, seed:model/generated/raw-rotated-pages/*, seed:model/pdf20examples/pdf-2.0-utf-8-string-and-annotation/pages, seed:model/pdf20examples/pdf20-utf8-test/pages, seed:model/pdf20examples/simple-pdf-2.0-file/pages |
| model.pages.enumerate | Pages enumerate in page-tree order | `PdfPageCollection.GetEnumerator` | - | - | api-shape-only | Enumeration spelling of `Item` and `Count` (a Go iterator yields the same pages in the same order); every page is judged by model.pages.collection. |
| model.pages.inherit | `Resources`, `MediaBox`, `CropBox` and `Rotate` come from the nearest ancestor that has them | `PdfPage.Resources`, `PdfPage.MediaBox`, `PdfPage.CropBox`, `PdfPage.Rotate` | model | qpdf+pdfium | covered | own:model/pages/inherit/*, seed:model/generated/chrome-links-outline-objstm/pages, seed:model/generated/lo-report/pages, seed:model/generated/raw-acroform/pages, seed:model/generated/raw-annotations/pages, seed:model/generated/raw-base-rotated-90/*, seed:model/generated/raw-embedded-files/pages, seed:model/generated/raw-metadata/pages, seed:model/generated/raw-outlines-labels/pages, seed:model/generated/raw-rotated-pages/*, seed:model/pdf20examples/pdf-2.0-utf-8-string-and-annotation/pages, seed:model/pdf20examples/pdf20-utf8-test/pages, seed:model/pdf20examples/simple-pdf-2.0-file/pages |
| model.pages.contents | A page's content streams, as one list, in order; a missing `/Contents` is empty | `PdfPage.ContentStreams` | model | qpdf | covered | own:model/pages/contents/* |
| model.geometry.boxes | MediaBox, CropBox, BleedBox, TrimBox and ArtBox with the defaulting chain; `GetBox` by name; explicit-or-inherited | `PdfPage.MediaBox`, `PdfPage.CropBox`, `PdfPage.BleedBox`, `PdfPage.TrimBox`, `PdfPage.ArtBox`, `PdfPage.GetBox`, `PdfPage.HasExplicitBox`, `PdfPageBox.*` | model | qpdf+pdfium | covered | own:model/geometry/boxes/all-five-explicit, own:model/geometry/boxes/art-misses-media-reads-as-default, own:model/geometry/boxes/bleed-with-non-numbers-reads-as-default, own:model/geometry/boxes/crop-defaults-the-rest, own:model/geometry/boxes/crop-equal-to-media-is-explicit, own:model/geometry/boxes/crop-larger-than-media-is-clipped, own:model/geometry/boxes/crop-misses-media-reads-as-default, own:model/geometry/boxes/crop-partly-outside-is-clipped, own:model/geometry/boxes/crop-wrong-length-reads-as-default, own:model/geometry/boxes/get-box-equals-property, own:model/geometry/boxes/indirect-box-and-numbers, own:model/geometry/boxes/media-only, own:model/geometry/boxes/negative-origin, own:model/geometry/boxes/non-zero-origin, own:model/geometry/boxes/only-art-explicit, own:model/geometry/boxes/only-bleed-explicit, own:model/geometry/boxes/only-trim-explicit, own:model/geometry/boxes/real-numbers, own:model/geometry/boxes/trim-larger-than-media-is-clipped, own:model/geometry/boxes/trim-not-an-array-reads-as-default, seed:model/generated/chrome-links-outline-objstm/pages, seed:model/generated/lo-report/pages, seed:model/generated/raw-acroform/pages, seed:model/generated/raw-annotations/pages, seed:model/generated/raw-base-rotated-90/*, seed:model/generated/raw-embedded-files/pages, seed:model/generated/raw-metadata/pages, seed:model/generated/raw-outlines-labels/pages, seed:model/generated/raw-rotated-pages/*, seed:model/pdf20examples/pdf-2.0-utf-8-string-and-annotation/pages, seed:model/pdf20examples/pdf20-utf8-test/pages, seed:model/pdf20examples/simple-pdf-2.0-file/pages |
| model.geometry.rectangle | Rectangles normalise reversed corners; width, height, emptiness and intersection | `PdfRectangle.*`, `PdfBounds.*` | model | spec | covered | own:model/geometry/boxes/crop-reversed-corners, own:model/geometry/boxes/media-reversed-corners, own:model/geometry/boxes/media-reversed-x-only, own:model/geometry/boxes/trim-reversed-corners, own:model/geometry/rectangle/* |
| model.geometry.rotate | `Rotate` as a multiple of 90, negative and large values normalised | `PdfPage.Rotate` | model | pdfium | covered | own:model/geometry/rotate/*, seed:model/generated/chrome-links-outline-objstm/pages, seed:model/generated/lo-report/pages, seed:model/generated/raw-acroform/pages, seed:model/generated/raw-annotations/pages, seed:model/generated/raw-base-rotated-90/*, seed:model/generated/raw-embedded-files/pages, seed:model/generated/raw-metadata/pages, seed:model/generated/raw-outlines-labels/pages, seed:model/generated/raw-rotated-pages/*, seed:model/pdf20examples/pdf-2.0-utf-8-string-and-annotation/pages, seed:model/pdf20examples/pdf20-utf8-test/pages, seed:model/pdf20examples/simple-pdf-2.0-file/pages |
| model.geometry.userunit | `UserUnit` and the display size in points, inches and millimetres, with rotation and user unit applied or not | `PdfPage.UserUnit`, `PdfPage.GetDisplaySize`, `PdfPageSize.*` | model | pdfium+spec | covered | own:model/geometry/userunit/* |
| model.geometry.boxcolor | Box colour information: colour, line width and dash style per box | `PdfPage.GetBoxColorInfo`, `PdfBoxColorInfo.*`, `PdfBoxLineStyle.*` | model | spec | covered | own:model/geometry/boxcolor/* |
| model.info | The Info dictionary: title, author, subject, keywords, creator, producer, trapped, dates, the entry map, text decoding | `PdfDocument.Info`, `DocumentInfo.*` | model | qpdf+construction | covered | own:model/info/*, seed:model/generated/lo-report/info, seed:model/generated/raw-metadata/info, seed:model/pdf20examples/pdf-2.0-utf-8-string-and-annotation/info, seed:model/pdf20examples/pdf20-utf8-test/info, seed:model/pdf20examples/simple-pdf-2.0-file/info |
| model.xmp | XMP: well-formedness, title, creators, subjects, description, keywords, producer, creator tool, dates, PDF/A and PDF/UA identification, raw bytes | `PdfDocument.Xmp`, `XmpMetadata.*` | model | construction | covered | own:model/xmp/* |
| model.language | The catalog `/Lang`, `IsTagged` from `/MarkInfo`, `IsRedacted`, `StructureTreeRoot`, `Catalog` | `PdfDocument.Language`, `PdfDocument.IsTagged`, `PdfDocument.IsRedacted`, `PdfDocument.StructureTreeRoot` | model | qpdf | partial | own:model/catalog/* |
| model.labels | Page labels: every style, prefix, start, ranges, a document with none | `PdfDocument.PageLabels`, `PdfPageLabels.*`, `PdfPageLabelRange.*`, `PdfPageLabelStyle.*`, `PdfPage.Label` | model | pdfium+spec | covered | own:model/labels/*, seed:model/generated/raw-outlines-labels/labels |
| model.outline | Outlines: nesting, titles, open state, bold and italic, colour, actions, destinations, loops and shared items | `PdfDocument.Outline`, `PdfOutlineItem.*` | model | qpdf+pdfium | covered | own:model/actions/*, own:model/destinations/dictionary-with-d-entry, own:model/destinations/fit, own:model/destinations/fit-b, own:model/destinations/fit-bh, own:model/destinations/fit-bv, own:model/destinations/fit-h, own:model/destinations/fit-h-null-top, own:model/destinations/fit-r, own:model/destinations/fit-v, own:model/destinations/indirect-array, own:model/destinations/named/outline-items-resolve-names, own:model/destinations/page-index-follows-tree-order, own:model/destinations/page-reference-to-nothing, own:model/destinations/remote-named, own:model/destinations/remote-page-index, own:model/destinations/structure-destination, own:model/destinations/xyz-all-null, own:model/destinations/xyz-all-parameters, own:model/destinations/xyz-negative-and-real, own:model/destinations/xyz-null-left-top, own:model/destinations/xyz-null-zoom, own:model/outline/*, seed:model/generated/chrome-links-outline-objstm/outline, seed:model/generated/lo-report/outline, seed:model/generated/raw-outlines-labels/outline |
| model.destinations | Destinations of every fit type (`XYZ`, `Fit`, `FitH`, `FitV`, `FitR`, `FitB`, `FitBH`, `FitBV`), remote and structure destinations, page index resolution | `PdfDestination.*` | model | spec | covered | own:model/destinations/dictionary-with-d-entry, own:model/destinations/fit, own:model/destinations/fit-b, own:model/destinations/fit-bh, own:model/destinations/fit-bv, own:model/destinations/fit-h, own:model/destinations/fit-h-null-top, own:model/destinations/fit-r, own:model/destinations/fit-v, own:model/destinations/indirect-array, own:model/destinations/page-index-follows-tree-order, own:model/destinations/page-reference-to-nothing, own:model/destinations/remote-named, own:model/destinations/remote-page-index, own:model/destinations/structure-destination, own:model/destinations/xyz-all-null, own:model/destinations/xyz-all-parameters, own:model/destinations/xyz-negative-and-real, own:model/destinations/xyz-null-left-top, own:model/destinations/xyz-null-zoom, own:model/outline/destination-per-page |
| model.destinations.named | Named destinations from the catalog `/Dests` dictionary and the `/Names` tree | `PdfDocument.NamedDestinationNames`, `PdfDocument.GetNamedDestination` | model | qpdf | covered | own:model/destinations/named/* |
| model.actions | Actions: GoTo, GoToR, URI, Launch, Named, JavaScript, chained `/Next`; data only, never run | `PdfAction.*` | model | qpdf | covered | own:model/actions/*, own:model/destinations/remote-named, own:model/destinations/remote-page-index, own:model/destinations/structure-destination |
| model.links | A page's link annotations, with their destination, URI or action | `PdfPage.Links` | model | qpdf+pdfium | covered | own:model/links/* |
| model.annotations | A page's annotations: subtype, rectangle, contents, title, name, colour, flags, modified date, quad points, popup, owning page | `PdfPage.Annotations`, `PdfAnnotation.Dictionary`, `PdfAnnotation.Page`, `PdfAnnotation.Subtype`, `PdfAnnotation.Rect`, `PdfAnnotation.Contents`, `PdfAnnotation.Title`, `PdfAnnotation.Name`, `PdfAnnotation.Color`, `PdfAnnotation.Flags`, `PdfAnnotation.ModifiedDate`, `PdfAnnotation.QuadPoints`, `PdfAnnotation.Popup` | model | qpdf+pdfium | covered | own:model/annotations/keys/*, own:model/annotations/subtypes/*, seed:model/generated/chrome-links-outline-objstm/annotations, seed:model/generated/raw-annotations-objstm/*, seed:model/generated/raw-annotations/annotations, seed:model/pdf20examples/pdf-2.0-utf-8-string-and-annotation/annotations |
| model.annotations.flags | Every annotation flag bit | `PdfAnnotationOptions.*` | model | spec | covered | own:model/annotations/flags/* |
| model.annotations.links | An annotation's own destination, action and URI | `PdfAnnotation.Action`, `PdfAnnotation.Destination`, `PdfAnnotation.Uri` | model | qpdf | covered | own:model/annotations/links/*, own:model/links/link-javascript-action, own:model/links/link-with-named-destination, own:model/links/mixed-link-kinds, own:model/links/widget-with-action-is-not-a-link |
| model.annotations.appearance | Whether an annotation has an appearance, and its normal, rollover or down stream | `PdfAnnotation.HasAppearance`, `PdfAnnotation.GetAppearanceStream`, `PdfAppearanceKind.*` | model | qpdf | covered | own:model/annotations/appearance/* |
| model.annotations.attached | A file-attachment annotation's embedded file | `PdfAnnotation.AttachedFile` | model | qpdf | covered | own:model/annotations/attached/*, own:model/embedded/attachment-annotation-on-page, own:model/embedded/attachments-only-in-annotations |
| model.embedded | Embedded files from the name tree and from file-attachment annotations: name, description, MIME type, size, checksum, dates, relationship, page, content | `PdfDocument.EmbeddedFiles`, `PdfDocument.GetAllEmbeddedFiles`, `PdfEmbeddedFile.*` | model | qpdf | covered | own:model/embedded/*, seed:model/generated/raw-embedded-files/embedded |
| model.javascript | Document-level JavaScript as data, never run | `PdfDocument.JavaScript`, `PdfJavaScript.*` | model | qpdf | covered | own:model/javascript/* |
| model.optionalcontent | Optional content groups: name, default visibility from the default configuration (`/ON`, `/OFF`, `/BaseState`) | `PdfDocument.OptionalContentGroups`, `PdfOptionalContentGroup.*` | model | qpdf+pdfium | covered | own:model/optionalcontent/* |
| model.viewerprefs | The viewer-preferences dictionary | `PdfDocument.ViewerPreferences`, `PdfViewerPreferences.Dictionary` | model | spec+qpdf | covered | own:model/viewerprefs/absent, own:model/viewerprefs/dictionary-keeps-unknown-entries, own:model/viewerprefs/empty-dictionary, own:model/viewerprefs/indirect-dictionary |
| model.viewerprefs.window | Window flags: centre, fit, hide menubar, toolbar and window UI, display of the title | `PdfViewerPreferences.CenterWindow`, `PdfViewerPreferences.FitWindow`, `PdfViewerPreferences.HideMenubar`, `PdfViewerPreferences.HideToolbar`, `PdfViewerPreferences.HideWindowUI`, `PdfViewerPreferences.DisplayDocTitle` | model | spec+qpdf | covered | own:model/viewerprefs/window-absent-flags-are-null, own:model/viewerprefs/window-all-true, own:model/viewerprefs/window-center-window-false, own:model/viewerprefs/window-center-window-true, own:model/viewerprefs/window-display-doc-title-false, own:model/viewerprefs/window-display-doc-title-true, own:model/viewerprefs/window-fit-window-false, own:model/viewerprefs/window-fit-window-true, own:model/viewerprefs/window-hide-menubar-false, own:model/viewerprefs/window-hide-menubar-true, own:model/viewerprefs/window-hide-toolbar-false, own:model/viewerprefs/window-hide-toolbar-true, own:model/viewerprefs/window-hide-window-ui-false, own:model/viewerprefs/window-hide-window-ui-true, own:model/viewerprefs/window-wrong-type-is-null |
| model.viewerprefs.print | Print scaling, duplex, copies, paper-tray choice and page ranges | `PdfViewerPreferences.PrintScaling`, `PdfViewerPreferences.Duplex`, `PdfViewerPreferences.NumCopies`, `PdfViewerPreferences.PickTrayByPdfSize`, `PdfViewerPreferences.PrintPageRange`, `PdfPrintScaling.*`, `PdfDuplex.*`, `PdfPrintPageRange.*` | model | spec+qpdf | covered | own:model/viewerprefs/all-print-entries, own:model/viewerprefs/duplex-duplexfliplongedge, own:model/viewerprefs/duplex-duplexflipshortedge, own:model/viewerprefs/duplex-simplex, own:model/viewerprefs/duplex-unknown-name-is-null, own:model/viewerprefs/num-copies, own:model/viewerprefs/num-copies-one, own:model/viewerprefs/page-range-absent, own:model/viewerprefs/page-range-odd-length-is-null, own:model/viewerprefs/page-range-pairs, own:model/viewerprefs/page-range-single, own:model/viewerprefs/page-range-wide-and-single, own:model/viewerprefs/pick-tray-false, own:model/viewerprefs/pick-tray-true, own:model/viewerprefs/print-scaling-appdefault, own:model/viewerprefs/print-scaling-none, own:model/viewerprefs/print-scaling-unknown-name-is-null |
| model.viewerprefs.areas | View and print areas and clips with the box names | `PdfViewerPreferences.PrintArea`, `PdfViewerPreferences.PrintClip`, `PdfViewerPreferences.ViewArea`, `PdfViewerPreferences.ViewClip`, `PdfViewerBox.*` | model | spec+qpdf | covered | own:model/viewerprefs/all-four-areas, own:model/viewerprefs/area-unknown-box-is-null, own:model/viewerprefs/print-area-artbox, own:model/viewerprefs/print-area-bleedbox, own:model/viewerprefs/print-area-cropbox, own:model/viewerprefs/print-area-mediabox, own:model/viewerprefs/print-area-trimbox, own:model/viewerprefs/print-clip-artbox, own:model/viewerprefs/print-clip-bleedbox, own:model/viewerprefs/print-clip-cropbox, own:model/viewerprefs/print-clip-mediabox, own:model/viewerprefs/print-clip-trimbox, own:model/viewerprefs/view-area-artbox, own:model/viewerprefs/view-area-bleedbox, own:model/viewerprefs/view-area-cropbox, own:model/viewerprefs/view-area-mediabox, own:model/viewerprefs/view-area-trimbox, own:model/viewerprefs/view-clip-artbox, own:model/viewerprefs/view-clip-bleedbox, own:model/viewerprefs/view-clip-cropbox, own:model/viewerprefs/view-clip-mediabox, own:model/viewerprefs/view-clip-trimbox |
| model.form.fields | The field tree: partial and full names, parents and children, terminal fields and widgets, inherited attributes | `PdfDocument.Form`, `PdfAcroForm.Dictionary`, `PdfAcroForm.Fields`, `PdfAcroForm.AllFields`, `PdfAcroForm.TerminalFields`, `PdfAcroForm.FindField`, `PdfFormField.Dictionary`, `PdfFormField.Parent`, `PdfFormField.Children`, `PdfFormField.Widgets`, `PdfFormField.FullName`, `PdfFormField.PartialName` | model | qpdf+pdfium | covered | own:model/form/absent, own:model/form/empty-fields-array, own:model/form/field-with-two-widgets, own:model/form/find-by-full-name, own:model/form/inherited-attributes, own:model/form/inherited-through-three-levels, own:model/form/kids-cycle-terminates, own:model/form/radio-group-widgets, own:model/form/tree-names-and-order, own:model/form/unnamed-kids-are-widgets-not-fields, seed:model/generated/raw-acroform/form |
| model.form.kinds | Field kinds: text, check box, radio button, push button, combo box, list box, signature, unknown | `PdfFormField.Kind`, `PdfFieldKind.*` | model | qpdf | covered | own:model/form/inherited-attributes, own:model/form/inherited-through-three-levels, own:model/form/kinds, own:model/form/radio-group-widgets, own:model/form/signature-signed |
| model.form.values | Values and defaults as text, as a list, and as the raw object; options with export and display text; max length; flags | `PdfFormField.Value`, `PdfFormField.Values`, `PdfFormField.RawValue`, `PdfFormField.DefaultValue`, `PdfFormField.Options`, `PdfFieldOption.*`, `PdfFormField.MaxLength`, `PdfFormField.Flags` | model | qpdf+pdfium | covered | own:model/form/button-values, own:model/form/choice-values-and-options, own:model/form/ff-reported-as-written, own:model/form/field-with-two-widgets, own:model/form/inherited-attributes, own:model/form/max-length-zero-and-large, own:model/form/options-absent-is-empty, own:model/form/signature-signed, own:model/form/text-value-in-a-stream, own:model/form/text-values, seed:model/generated/raw-acroform/form |
| model.form.flags | Read-only, required, multiline, password, multi-select and signed flags | `PdfFormField.IsReadOnly`, `PdfFormField.IsRequired`, `PdfFormField.IsMultiline`, `PdfFormField.IsPassword`, `PdfFormField.IsMultiSelect`, `PdfFormField.IsSigned` | model | qpdf | covered | own:model/form/ff-reported-as-written, own:model/form/flag-multi-select, own:model/form/flag-multiline, own:model/form/flag-password, own:model/form/flag-read-only, own:model/form/flag-required, own:model/form/flags-all-clear, own:model/form/flags-combined, own:model/form/inherited-attributes, own:model/form/signature-signed |
| model.form.document | The form's appearance and signature flags and the XFA presence and XML (raw, never rendered) | `PdfAcroForm.NeedAppearances`, `PdfAcroForm.SignatureFlags`, `PdfAcroForm.HasXfa`, `PdfAcroForm.GetXfaXml` | model | qpdf | covered | own:model/form/need-appearances-absent, own:model/form/need-appearances-false, own:model/form/need-appearances-true, own:model/form/signature-flags-0, own:model/form/signature-flags-1, own:model/form/signature-flags-2, own:model/form/signature-flags-3, own:model/form/xfa-absent, own:model/form/xfa-array-concatenated, own:model/form/xfa-flate-stream, own:model/form/xfa-stream |

## extract: text extraction

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| extract.page | Extract one page: text, width, height, glyphs, words, lines, blocks, diagnostics | `PdfPage.ExtractText`, `PdfPageText.Text`, `PdfPageText.Width`, `PdfPageText.Height`, `PdfPageText.PageIndex`, `PdfPageText.Glyphs`, `PdfPageText.Words`, `PdfPageText.Blocks`, `PdfPageText.Diagnostics`, `PdfPageText.UsedStructureTree` | extract | construction+pdftotext | unmapped | |
| extract.document | Extract every page; whole-document extraction drops each page's glyph list by default and still gives words, lines, blocks and plain text | `PdfDocument.ExtractText`, `PdfPageText.ReadGlyphs` | extract | construction | unmapped | |
| extract.extractor | An extractor bound to a document: one page, the document, `TryCreate` for a document that cannot be extracted | `PdfTextExtractor.Create`, `PdfTextExtractor.TryCreate`, `PdfTextExtractor.ExtractPage`, `PdfTextExtractor.ExtractDocument`, `PdfTextExtractor.PageCount` | extract | construction | unmapped | |
| extract.analyze | Layout analysis of caller-supplied glyphs gives the same words, lines and blocks as extraction | `PdfTextExtractor.Analyze`, `PdfPageGlyphs.*` | extract | construction | unmapped | |
| extract.glyph | A glyph's Unicode text, actual text and span, font name and id, size, matrix, origin, advance, ascent, descent, bounds, quad, fill colour, render mode, marked-content id, visible, clipped, vertical | `PdfTextGlyph.*`, `PdfQuad.*`, `PdfTextMatrix.*` | extract | construction | unmapped | |
| extract.word | Words: text, bounds, glyph indices, visibility | `PdfTextWord.*` | extract | construction | unmapped | |
| extract.line | Lines: text, words, bounds, direction, vertical writing, table cell starts | `PdfTextLine.*`, `PdfTextDirection.*` | extract | construction | unmapped | |
| extract.block | Blocks: lines, bounds, role (body, header, footer), table detection | `PdfTextBlock.*`, `PdfTextRole.*` | extract | construction | unmapped | |
| extract.mode.reading | Plain text in reading order (the default) | `PdfTextOptions.Mode`, `PdfPageText.GetText`, `PdfTextMode.*` | extract | construction+pdftotext | unmapped | |
| extract.mode.content | Plain text in content-stream order | `PdfTextOptions.Mode`, `PdfPageText.GetText` | extract | construction | unmapped | |
| extract.mode.layout | Plain text with spatial layout on a monospace grid | `PdfTextOptions.Mode`, `PdfPageText.GetText` | extract | construction+pdftotext | unmapped | |
| extract.option.collapse | `CollapseDuplicates`: fake-bold text drawn twice collapses to one | `PdfTextOptions.CollapseDuplicates` | extract | construction | unmapped | |
| extract.option.ligatures | `DecomposeLigatures` | `PdfTextOptions.DecomposeLigatures` | extract | construction | unmapped | |
| extract.option.folding | `FoldCompatibilityForms`: Kangxi radicals, CJK compatibility ideographs, Hebrew and Arabic presentation forms | `PdfTextOptions.FoldCompatibilityForms` | extract | construction | unmapped | |
| extract.option.headers | `DetectHeadersAndFooters` flags repeated page furniture and `ExcludeHeadersAndFooters` leaves it out; the helper flags a set of pages | `PdfTextOptions.DetectHeadersAndFooters`, `PdfTextOptions.ExcludeHeadersAndFooters`, `PdfTextExtractor.FlagHeadersAndFooters` | extract | construction | unmapped | |
| extract.option.clipped | `IncludeClippedAndOffPage` | `PdfTextOptions.IncludeClippedAndOffPage` | extract | construction | unmapped | |
| extract.option.hyphens | `JoinHyphenatedWords` joins line-end hyphenation; off by default | `PdfTextOptions.JoinHyphenatedWords` | extract | construction | unmapped | |
| extract.option.bidi | `RemoveBidiControls` removes explicit directional controls and never ZWJ or ZWNJ | `PdfTextOptions.RemoveBidiControls` | extract | construction | unmapped | |
| extract.option.structure | `UseStructureTree`: tagged files read in structure order, with the fallback when the tree misses visible glyphs | `PdfTextOptions.UseStructureTree`, `PdfPageText.UsedStructureTree` | extract | construction | unmapped | |
| extract.option.retain | `RetainGlyphs` null, true and false, for a page and for a document | `PdfTextOptions.RetainGlyphs` | extract | construction | unmapped | |
| extract.option.parallel | `MaxDegreeOfParallelism` never changes the result | `PdfTextOptions.MaxDegreeOfParallelism` | - | - | api-shape-only | A scheduling bound; results are identical for every value, so no case can distinguish it from the default. |
| extract.json | The extraction JSON form, versioned, at its fixed precision, with and without glyphs and indented | `PdfExtractionJson.Version`, `PdfExtractionJson.Format`, `PdfExtractionJson.ToJson`, `PdfExtractionJson.Write`, `PdfExtractionJsonOptions.*` | extract | construction | unmapped | |
| extract.unicode.tounicode | The Unicode chain starts at `/ToUnicode` CMaps: bfchar, bfrange with arrays, multi-code strings, surrogates | `PdfTextGlyph.Text` | extract | construction | unmapped | |
| extract.unicode.names | Glyph names through the Adobe Glyph List, `uniXXXX`, `uXXXX`, suffixes and ligature names | `PdfTextGlyph.Text` | extract | construction | unmapped | |
| extract.unicode.encodings | Simple-font encodings: Standard, WinAnsi, MacRoman, MacExpert, symbolic fonts, `/Differences` | `PdfTextGlyph.Text` | extract | construction+pdftotext | unmapped | |
| extract.unicode.cmap | Embedded font cmaps and predefined CMaps (Identity, Adobe Japan1, GB1, CNS1, Korea1 families) | `PdfTextGlyph.Text` | extract | construction+pdftotext | unmapped | |
| extract.unicode.fallback | A code with no mapping becomes U+FFFD with the glyph id kept | `PdfTextGlyph.Text`, `PdfTextGlyph.FontId` | extract | construction | unmapped | |
| extract.actualtext | `/ActualText` replaces its marked-content span, with the span index on the glyphs | `PdfTextGlyph.ActualText`, `PdfTextGlyph.ActualTextSpan`, `PdfTextGlyph.WithText` | extract | construction | unmapped | |
| extract.invisible | Invisible text (render mode 3, OCR layers) is included and flagged | `PdfTextGlyph.IsVisible`, `PdfTextWord.IsVisible`, `PdfTextGlyph.RenderMode` | extract | construction | unmapped | |
| extract.order.columns | Reading order on multi-column pages, narrow gutters, gutters crossed by a few glyphs, column continuation | `PdfPageText.Blocks`, `PdfPageText.Text` | extract | construction+pdftotext | unmapped | |
| extract.order.rtl | Right-to-left and mixed-direction text: logical order output, base direction | `PdfTextLine.Direction`, `PdfPageText.Text` | extract | construction | unmapped | |
| extract.order.vertical | Vertical CJK from the writing mode | `PdfTextLine.IsVertical`, `PdfTextGlyph.IsVertical` | extract | construction | unmapped | |
| extract.order.rotated | Rotated pages and skewed text laid out in the rotated frame | `PdfTextGlyph.Matrix`, `PdfPageText.Text` | extract | construction | unmapped | |
| extract.tables | Table-like blocks flagged with cell starts on their lines | `PdfTextBlock.IsTable`, `PdfTextLine.CellStarts` | extract | construction | unmapped | |
| extract.type3 | Text drawn by Type 3 fonts, with names or `/ToUnicode` | `PdfTextGlyph.Text` | extract | construction | unmapped | |
| extract.annotations | Extraction interprets pages without annotation appearances | `PdfPage.ExtractText` | extract | construction | unmapped | |

## interpret: content streams into a device

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| interpret.page | Interpret a page into a device: begin and end page with its box, rotation, user unit, scale and base matrix | `PdfPageInterpretExtensions.Interpret`, `IPdfDevice.BeginPage`, `IPdfDevice.EndPage`, `PdfDevice.BeginPage`, `PdfDevice.EndPage`, `PdfPageInfo.*` | interpret | recorder | covered | own:interpret/page/inherited-rotate, own:interpret/page/rotate-0, own:interpret/page/rotate-180, own:interpret/page/rotate-270, own:interpret/page/rotate-90, own:interpret/page/rotate-minus-90 |
| interpret.option.box | `Box`: the page box interpreted into | `PdfInterpretOptions.Box` | interpret | recorder | covered | own:interpret/option/box-artbox, own:interpret/option/box-bleedbox, own:interpret/option/box-cropbox, own:interpret/option/box-default-crop, own:interpret/option/box-mediabox, own:interpret/option/box-missing, own:interpret/option/box-outside-media, own:interpret/option/box-trimbox |
| interpret.option.rotation | `ApplyRotation` | `PdfInterpretOptions.ApplyRotation` | interpret | recorder | covered | own:interpret/option/rotation-off, own:interpret/option/rotation-on |
| interpret.option.userunit | `ApplyUserUnit` | `PdfInterpretOptions.ApplyUserUnit` | interpret | recorder | covered | own:interpret/option/userunit-off, own:interpret/option/userunit-on |
| interpret.option.scale | `Scale` | `PdfInterpretOptions.Scale` | interpret | recorder | covered | own:interpret/option/scale-2, own:interpret/option/scale-fraction |
| interpret.option.dpi | `Dpi` | `PdfInterpretOptions.Dpi` | interpret | recorder | covered | own:interpret/option/dpi-144, own:interpret/option/dpi-scale-unit |
| interpret.option.annotations | `Annotations` mode: none, view, print; hidden and no-view flags respected | `PdfInterpretOptions.Annotations`, `PdfAnnotationMode.*`, `IPdfDevice.BeginAnnotation`, `IPdfDevice.EndAnnotation`, `PdfAnnotationInfo.*` | interpret | recorder | covered | own:interpret/annotation/mode-none, own:interpret/annotation/mode-print, own:interpret/annotation/mode-view, own:interpret/annotation/mode-view-show-layer |
| interpret.option.appearances | `GenerateAppearances` builds missing normal appearances in memory | `PdfInterpretOptions.GenerateAppearances` | interpret | recorder | covered | own:interpret/annotation/generated-markup, own:interpret/annotation/generated-off |
| interpret.option.outlines | `GlyphOutlines` on and off | `PdfInterpretOptions.GlyphOutlines` | interpret | recorder | covered | own:interpret/option/glyph-outlines-off, own:interpret/option/glyph-outlines-on |
| interpret.option.optionalcontent | `OptionalContentOverride` decides group visibility; hidden content is never emitted | `PdfInterpretOptions.OptionalContentOverride` | interpret | recorder | covered | own:interpret/oc/override-both, own:interpret/oc/override-hide-a, own:interpret/oc/override-show-b |
| interpret.optionalcontent | Optional content: OCGs and OCMDs with `/P` policies, `/VE` expressions, default configuration, `/AS` usage | `IPdfDevice.BeginMarkedContent`, `IPdfDevice.EndMarkedContent` | interpret | recorder+mutool | covered | own:interpret/oc/base-off-on-list, own:interpret/oc/default-config, own:interpret/oc/override-both, own:interpret/oc/override-hide-a, own:interpret/oc/override-show-b, own:interpret/oc/usage-as |
| interpret.path.fill | Fill with nonzero and even-odd rules for `f`, `F`, `f*` | `IPdfDevice.FillPath`, `PdfDevice.FillPath`, `PdfPath.*`, `PdfPathVerb.*` | interpret | recorder | covered | own:interpret/path/fill-rules |
| interpret.path.stroke | Stroke with width, caps, joins, miter limit, dash and phase | `IPdfDevice.StrokePath`, `PdfDevice.StrokePath`, `PdfLineCap.*`, `PdfLineJoin.*` | interpret | recorder | covered | own:interpret/path/dash, own:interpret/path/stroke-widths |
| interpret.path.fillstroke | `B`, `B*`, `b`, `b*` reach the device as one fill-and-stroke call | `IPdfDevice.FillStrokePath`, `PdfDevice.FillStrokePath` | interpret | recorder | covered | own:interpret/path/fillstroke |
| interpret.path.construction | `m`, `l`, `c`, `v`, `y`, `h`, `re` with the stated geometry and rounding | `PdfPath.*`, `PdfBounds.*` | interpret | recorder | covered | own:interpret/path/construction |
| interpret.clip | Clip paths with `W` and `W*`, nested with `q` and `Q`; text clipping modes | `IPdfDevice.PushClip`, `IPdfDevice.PopClip`, `IPdfDevice.PushTextClip`, `PdfDevice.PushClip`, `PdfDevice.PopClip`, `PdfDevice.PushTextClip` | interpret | recorder | covered | own:interpret/clip/nested |
| interpret.state.matrix | The CTM through `cm`, `q`, `Q`, and matrix algebra (order, determinant, finiteness, bounds transform) | `PdfMatrix.*`, `PdfGraphicsState.Ctm` | interpret | recorder | covered | own:interpret/state/matrix |
| interpret.state.line | Line width, cap, join, miter limit, dash, dash phase and flatness | `PdfGraphicsState.LineWidth`, `PdfGraphicsState.LineCap`, `PdfGraphicsState.LineJoin`, `PdfGraphicsState.MiterLimit`, `PdfGraphicsState.Dash`, `PdfGraphicsState.DashPhase`, `PdfGraphicsState.Flatness` | interpret | recorder | covered | own:interpret/state/line |
| interpret.state.extgstate | `gs` parameters: `LW`, `LC`, `LJ`, `ML`, `D`, `RI`, `CA`, `ca`, `AIS`, `BM`, `SMask`, `OP`, `op`, `OPM`, `TK`, `Font` | `PdfGraphicsState.RenderingIntent`, `PdfGraphicsState.FillAlpha`, `PdfGraphicsState.StrokeAlpha`, `PdfGraphicsState.AlphaIsShape`, `PdfGraphicsState.BlendMode`, `PdfGraphicsState.SoftMaskId`, `PdfGraphicsState.FillOverprint`, `PdfGraphicsState.StrokeOverprint`, `PdfGraphicsState.OverprintMode`, `PdfGraphicsState.TextKnockout` | interpret | recorder | covered | own:interpret/state/extgstate |
| interpret.color.device | DeviceGray, DeviceRGB and DeviceCMYK through `g`, `rg`, `k`, `G`, `RG`, `K` | `PdfColor.*`, `PdfGraphicsState.FillColor`, `PdfGraphicsState.StrokeColor`, `PdfColorSpace.Gray`, `PdfColorSpace.Rgb`, `PdfColorSpace.Cmyk` | interpret | recorder | covered | own:interpret/color/device |
| interpret.color.cal | CalGray and CalRGB: gamma, matrix, white and black point | `PdfColorSpace.Kind`, `PdfColorSpace.Gamma`, `PdfColorSpace.Matrix`, `PdfColorSpace.WhitePoint`, `PdfColorSpace.BlackPoint`, `PdfColorSpaceKind.*` | interpret | recorder | covered | own:interpret/color/cal |
| interpret.color.lab | Lab with range | `PdfColorSpace.Range`, `PdfColorSpace.GetComponentRange` | interpret | recorder | covered | own:interpret/color/lab |
| interpret.color.icc | ICCBased: profile bytes, component count, alternate, range, the final space | `PdfColorSpace.IccProfile`, `PdfColorSpace.Alternate`, `PdfColorSpace.ComponentCount`, `PdfColorSpace.FinalSpace`, `PdfColorSpace.FinalComponentCount`, `PdfColorSpace.IsFinal` | interpret | recorder+mutool | covered | own:interpret/color/icc |
| interpret.color.indexed | Indexed: base space, hival, lookup table from a string or a stream | `PdfColorSpace.BaseSpace`, `PdfColorSpace.HiVal`, `PdfColorSpace.Lookup` | interpret | recorder | covered | own:interpret/color/indexed |
| interpret.color.separation | Separation and DeviceN with tint transforms of function types 0, 2, 3 and 4; `/None` and `/All` | `PdfColorSpace.Colorants`, `PdfColorSpace.Name`, `PdfColorSpace.ToFinal`, `PdfColorSpace.GetInitialColor` | interpret | recorder+mutool | covered | own:interpret/color/devicen, own:interpret/color/separation-calculator, own:interpret/color/separation-exponential, own:interpret/color/separation-sampled, own:interpret/color/separation-stitching |
| interpret.color.pattern | The Pattern space with an underlying space for uncoloured patterns | `PdfColorSpace.PatternBase`, `PdfColor.Pattern`, `PdfColor.Space` | interpret | recorder | covered | own:interpret/pattern/tiling-and-shading |
| interpret.color.resolve | A colour space resolved from a name or object in a resource dictionary; default decode arrays per bit depth | `PdfColorSpace.Resolve`, `PdfColorSpace.GetDefaultDecode` | interpret | spec | covered | own:interpret/color/resolve |
| interpret.function.sampled | Function type 0: sample sizes, bits per sample, encode, decode, order 1 interpolation, multi-dimensional input | `PdfColorSpace.ToFinal` | interpret | spec | covered | own:interpret/color/separation-sampled, own:interpret/function/sampled-2d |
| interpret.function.exponential | Function type 2 | `PdfColorSpace.ToFinal` | interpret | spec | covered | own:interpret/color/separation-exponential, own:interpret/function/exponential-exponents |
| interpret.function.stitching | Function type 3: bounds, encode, boundary handling | `PdfColorSpace.ToFinal` | interpret | spec | covered | own:interpret/color/separation-stitching, own:interpret/function/stitching-bounds |
| interpret.function.calculator | Function type 4: every operator, the operation budget, stack limits | `PdfColorSpace.ToFinal`, `PdfLimits.MaxType4Operations` | interpret | spec | covered | own:interpret/color/separation-calculator, own:interpret/function/calculator-operators, own:interpret/function/calculator-over-budget, own:interpret/function/calculator-stack-100, own:interpret/function/calculator-stack-over-100, own:interpret/function/calculator-within-budget |
| interpret.shading.functionbased | Shading type 1: domain, matrix, function | `PdfShading.ShadingType`, `PdfShading.Domain`, `PdfShading.Matrix`, `PdfShading.EvaluateAt`, `PdfShading.Create` | interpret | spec+mutool | covered | own:interpret/shading/types-1-3 |
| interpret.shading.axial | Shading type 2: coords, domain, extend, evaluator | `PdfShading.Coords`, `PdfShading.ExtendStart`, `PdfShading.ExtendEnd`, `PdfShading.Evaluate`, `PdfShading.TryGetParameter`, `PdfShading.ParameterCount` | interpret | spec+mutool | covered | own:interpret/shading/types-1-3 |
| interpret.shading.radial | Shading type 3: circles, extend, the parameter at a point | `PdfShading.Coords`, `PdfShading.TryGetParameter`, `PdfShading.EvaluateAt` | interpret | spec+mutool | covered | own:interpret/shading/types-1-3 |
| interpret.shading.mesh | Shading types 4 to 7: free-form and lattice triangles, Coons and tensor patches kept as vertices, patches and triangles with the tessellation caps and truncation | `PdfShading.Mesh`, `PdfShadingMesh.*` | interpret | construction | covered | own:interpret/shading/mesh-cap, own:interpret/shading/mesh-divisions, own:interpret/shading/mesh4-decoded, own:interpret/shading/mesh5-decoded, own:interpret/shading/mesh6-decoded, own:interpret/shading/mesh7-decoded, own:interpret/shading/meshes |
| interpret.shading.options | Background, BBox, antialias, colour components, colour spaces | `PdfShading.ColorSpace`, `PdfShading.FinalSpace`, `PdfShading.ColorComponentCount`, `PdfShading.HasBackground`, `PdfShading.TryGetBackground`, `PdfShading.BBox`, `PdfShading.AntiAlias`, `PdfShading.HasFunction`, `PdfShading.Dictionary` | interpret | spec | covered | own:interpret/shading/types-1-3 |
| interpret.shading.paint | `sh` reaches the device with the shading and state; shading patterns carry their shading and matrix | `IPdfDevice.PaintShading`, `PdfDevice.PaintShading`, `PdfShadingPattern.*` | interpret | recorder | covered | own:interpret/pattern/tiling-and-shading, own:interpret/shading/types-1-3 |
| interpret.pattern.tiling | Tiling patterns as a cell display list with matrix, step, bounding box, paint type and tiling type; uncoloured cells hold placeholders | `PdfTilingPattern.*`, `PdfPattern.*` | interpret | recorder | covered | own:interpret/pattern/in-form, own:interpret/pattern/tiling-and-shading |
| interpret.text.state | `Tc`, `Tw`, `Tz`, `TL`, `Tf`, `Tr`, `Ts`, `Td`, `TD`, `Tm`, `T*`, `'`, `"`, `TJ` kerning in the glyph run | `IPdfDevice.ShowGlyphRun`, `PdfDevice.ShowGlyphRun`, `PdfGlyphRun.*`, `PdfGlyph.*`, `PdfTextRenderMode.*` | interpret | recorder | covered | own:interpret/text/modes, own:interpret/text/state |
| interpret.text.vertical | Vertical writing: position vector, vertical advance, `WMode` | `PdfGlyphRun.IsVertical`, `PdfGlyph.VectorX`, `PdfGlyph.VectorY`, `PdfGlyph.VerticalAdvance` | interpret | recorder | covered | own:interpret/font/cid-vertical |
| interpret.font.type1 | Type 1 fonts: PFA, PFB, eexec, charstrings, seac, flex, hint replacement; standard-14 metrics | `PdfGlyph.Outline`, `PdfGlyph.Width`, `PdfGlyph.GlyphId` | interpret | recorder+mutool | covered | own:interpret/font/type1-builtin-encoding-hex-eexec, own:interpret/font/type1-embedded, own:interpret/font/type1-pfb-seac-flex-hints |
| interpret.font.cff | CFF and CID-keyed CFF, Type 2 charstrings, subroutines, seac-like endchar | `PdfGlyph.Outline`, `PdfGlyph.GlyphId` | interpret | recorder+mutool | covered | own:interpret/font/cff-cid-fdselect0-charset0, own:interpret/font/cff-cid-fdselect3-charset1, own:interpret/font/cff-cid-fdselect3-charset2, own:interpret/font/cff-simple, own:interpret/font/cff-simple-charset0-encoding0-supplement, own:interpret/font/cff-simple-charset1-encoding1, own:interpret/font/cff-simple-charset2-encoding0 |
| interpret.font.truetype | TrueType simple fonts: symbolic and non-symbolic cmap selection, subsets without a usable cmap, composite glyphs | `PdfGlyph.Outline`, `PdfGlyph.GlyphId`, `PdfGlyph.Unicode` | interpret | recorder+mutool | covered | own:interpret/font/cid-truetype, own:interpret/font/truetype-differences, own:interpret/font/truetype-nonsymbolic-macroman, own:interpret/font/truetype-nonsymbolic-winansi, own:interpret/font/truetype-symbolic-30, own:interpret/font/truetype-symbolic-mac |
| interpret.font.opentype | OpenType-CFF in simple and CID fonts | `PdfGlyph.Outline` | interpret | recorder+mutool | covered | own:interpret/font/opentype-cid |
| interpret.font.cid | Type 0 fonts with CIDFontType0 and CIDFontType2, `/W`, `/DW`, `/W2`, `/DW2`, `/CIDToGIDMap`, embedded and predefined CMaps with `usecmap` | `PdfGlyph.Code`, `PdfGlyph.ByteLength`, `PdfGlyph.OffsetX`, `PdfGlyph.OffsetY` | interpret | recorder+mutool | covered | own:interpret/font/cid-truetype, own:interpret/font/cid-vertical |
| interpret.font.type3 | Type 3 glyphs interpreted between begin and end calls with their own pattern base; `d0` and `d1` | `IPdfDevice.BeginType3Glyph`, `IPdfDevice.EndType3Glyph`, `PdfDevice.BeginType3Glyph`, `PdfDevice.EndType3Glyph`, `PdfType3GlyphInfo.*` | interpret | recorder | covered | own:interpret/font/type3 |
| interpret.font.standard14 | Non-embedded standard-14 fonts get the Adobe metrics and the substitute provider's outlines; other non-embedded fonts are scaled to `/Widths` | `PdfGlyphRun.FontName`, `PdfGlyphRun.Font` | interpret | recorder | covered | own:interpret/font/nonstandard-widths, own:interpret/font/standard14, own:interpret/font/standard14-afm-courier, own:interpret/font/standard14-afm-courier-bold, own:interpret/font/standard14-afm-courier-boldoblique, own:interpret/font/standard14-afm-courier-oblique, own:interpret/font/standard14-afm-helvetica, own:interpret/font/standard14-afm-helvetica-bold, own:interpret/font/standard14-afm-helvetica-boldoblique, own:interpret/font/standard14-afm-helvetica-oblique, own:interpret/font/standard14-afm-symbol, own:interpret/font/standard14-afm-times-bold, own:interpret/font/standard14-afm-times-bolditalic, own:interpret/font/standard14-afm-times-italic, own:interpret/font/standard14-afm-times-roman, own:interpret/font/standard14-afm-zapfdingbats |
| interpret.font.tricky | Fonts whose composite placement is done by their own bytecode render grid-free; a failing program falls back to the plain outline | `PdfGlyph.Outline` | interpret | construction | covered | own:interpret/tricky/failing-program, own:interpret/tricky/family-name, own:interpret/tricky/full-name, own:interpret/tricky/no-font-programs, own:interpret/tricky/not-recognised, own:interpret/tricky/postscript-name, own:interpret/tricky/typographic-family |
| interpret.image.xobject | Image XObjects reach the device with name, dictionary, stream, target size and finished data | `IPdfDevice.DrawImage`, `PdfDevice.DrawImage`, `PdfImage.Dictionary`, `PdfImage.Stream`, `PdfImage.Name`, `PdfImage.TargetWidth`, `PdfImage.TargetHeight`, `PdfImage.IsInline` | interpret | recorder | covered | own:interpret/image/depths-and-spaces, own:interpret/image/in-form |
| interpret.image.inline | Inline images `BI`, `ID`, `EI` with abbreviated keys and filter names, and the end detection | `PdfImage.InlineData`, `PdfImageData.FromInline` | interpret | recorder | covered | own:interpret/image/inline |
| interpret.image.data | Finished samples: width, height, colour space, bits, decoded or encoded, interpolate, rendering intent | `PdfImage.GetData`, `PdfImageData.FromXObject`, `PdfImageData.Width`, `PdfImageData.Height`, `PdfImageData.ColorSpace`, `PdfImageData.Samples`, `PdfImageData.IsDecoded`, `PdfImageData.Interpolate`, `PdfImageData.RenderingIntent` | interpret | recorder+pdfium | covered | own:interpret/image/depths-and-spaces, own:interpret/image/masks |
| interpret.image.decode | `/Decode` arrays, 1, 2, 4, 8 and 16 bits per component, Indexed, Lab, CMYK | `PdfImageSemantics.Decode`, `PdfImageSemantics.BitsPerComponent`, `PdfImageSemantics.ColorSpace`, `PdfImageSemantics.ColorTransform`, `PdfImageData.Semantics` | interpret | recorder+pdfium | covered | own:interpret/image/decode-arrays, own:interpret/image/depths-and-spaces, own:interpret/image/fixed-decoder-cmyk, own:interpret/image/fixed-decoder-dct |
| interpret.image.stencil | `/ImageMask` stencils with `/Decode` and the fill colour | `PdfImageData.IsStencil` | interpret | recorder+pdfium | covered | own:interpret/image/stencil |
| interpret.image.colorkey | Colour-key masks `/Mask` as an array | `PdfImageSemantics.ColorKeyMask` | interpret | recorder+pdfium | covered | own:interpret/image/masks |
| interpret.image.smask | `/SMask` soft masks, `/Mask` stencil masks, `/Matte` | `PdfImageData.Alpha`, `PdfImageAlpha.*`, `PdfImageSemantics.Matte` | interpret | recorder+pdfium | covered | own:interpret/image/masks |
| interpret.image.smaskindata | `SMaskInData` for JPX | `PdfImageSemantics.SMaskInData` | interpret | construction | covered | own:interpret/image/smask-in-data |
| interpret.image.decoders | DCT, JPX and JBIG2 through the decoder registry: register, replace, unregister, clone; `/JBIG2Globals`; Adobe transform and CMYK inversion by the stated rule; no decoder registered gives encoded data and a diagnostic | `PdfImageDecoderRegistry.*`, `IPdfImageDecoder.*`, `PdfImageDecodeRequest.*`, `PdfDecodedImage.*`, `PdfImageOptions.Decoders`, `PdfImageOptions.Default`, `PdfImageData.EncodedGlobals` | interpret | construction | covered | own:interpret/image/decoder-requests, own:interpret/image/fixed-decoder-cmyk, own:interpret/image/fixed-decoder-dct, own:interpret/image/jbig2-globals, own:interpret/image/no-decoder-dct, own:interpret/image/no-decoder-jbig2, own:interpret/image/no-decoder-jpx, own:interpret/image/prefer-encoded, own:interpret/image/registry-lifecycle |
| interpret.image.encoded | `PreferEncoded` and the encoded bytes with filter name; original JPEG bytes are available | `PdfImageOptions.PreferEncoded`, `PdfImage.GetEncodedData`, `PdfImageData.EncodedData`, `PdfImageData.EncodedFilter` | interpret | construction | covered | own:interpret/image/jbig2-globals, own:interpret/image/no-decoder-dct, own:interpret/image/no-decoder-jbig2, own:interpret/image/no-decoder-jpx, own:interpret/image/prefer-encoded |
| interpret.transparency.group | Transparency groups: isolated, knockout, bounds, group colour space; brackets balanced | `IPdfDevice.BeginGroup`, `IPdfDevice.EndGroup`, `PdfDevice.BeginGroup`, `PdfDevice.EndGroup`, `PdfGroupInfo.*` | interpret | recorder | covered | own:interpret/transparency/groups |
| interpret.transparency.softmask | Soft masks: alpha and luminosity, backdrop, transfer function table, mask ids | `IPdfDevice.BeginSoftMask`, `IPdfDevice.EndSoftMask`, `PdfDevice.BeginSoftMask`, `PdfDevice.EndSoftMask`, `PdfSoftMaskInfo.*`, `PdfSoftMaskKind.*` | interpret | recorder | covered | own:interpret/transparency/softmasks |
| interpret.transparency.blend | Blend modes and constant alpha | `PdfBlendMode.*` | interpret | recorder | covered | own:interpret/transparency/blend-modes |
| interpret.markedcontent | Marked content `BMC`, `BDC`, `EMC` with property lists by name and inline, balanced | `IPdfDevice.BeginMarkedContent`, `IPdfDevice.EndMarkedContent` | interpret | recorder | covered | own:interpret/mc/pass-through |
| interpret.appearance.generated | Missing normal appearances generated in memory for widgets and simple markup, as data | `PdfAnnotation.GenerateAppearance`, `PdfGeneratedAppearance.*` | interpret | recorder+invariant | covered | own:interpret/annotation/generated-freetext, own:interpret/annotation/generated-line-endings, own:interpret/annotation/generated-line-leaders, own:interpret/annotation/generated-markup, own:interpret/annotation/generated-shapes, own:interpret/annotation/generated-square-circle, own:interpret/annotation/generated-text-markup, own:interpret/annotation/generated-text-notes, own:interpret/annotation/generated-widget-buttons, own:interpret/annotation/generated-widget-choice-comb, own:interpret/annotation/generated-widget-rotated, own:interpret/annotation/generated-widget-text |
| interpret.appearance.needappearances | Under `/NeedAppearances` text and choice fields are regenerated and buttons keep their stored art | `PdfAcroForm.NeedAppearances`, `PdfInterpretOptions.GenerateAppearances` | interpret | recorder | covered | own:interpret/annotation/need-appearances |
| interpret.displaylist.record | The recording device keeps every call compactly with a device-space bounding box per item | `PdfDisplayList.ItemCount`, `PdfDisplayList.GetItemBounds`, `PdfDisplayList.GetItemKind`, `PdfDisplayList.BeginPage`, `PdfDisplayList.EndPage`, `PdfDisplayList.FillPath`, `PdfDisplayList.StrokePath`, `PdfDisplayList.FillStrokePath`, `PdfDisplayList.PushClip`, `PdfDisplayList.PopClip`, `PdfDisplayList.PushTextClip`, `PdfDisplayList.ShowGlyphRun`, `PdfDisplayList.DrawImage`, `PdfDisplayList.PaintShading`, `PdfDisplayList.BeginGroup`, `PdfDisplayList.EndGroup`, `PdfDisplayList.BeginSoftMask`, `PdfDisplayList.EndSoftMask`, `PdfDisplayList.BeginType3Glyph`, `PdfDisplayList.EndType3Glyph`, `PdfDisplayList.BeginMarkedContent`, `PdfDisplayList.EndMarkedContent`, `PdfDisplayList.BeginAnnotation`, `PdfDisplayList.EndAnnotation` | interpret | recorder | covered | own:interpret/displaylist/items |
| interpret.displaylist.text | The versioned text form of a display list at its fixed precision | `PdfDisplayList.ToText` | interpret | recorder | covered | own:interpret/displaylist/number-format |
| interpret.displaylist.replay | Replay into any device, with an optional clip rectangle that culls | `PdfDisplayList.Replay` | interpret | recorder | covered | own:interpret/displaylist/replay-all, own:interpret/displaylist/replay-clip |
| interpret.geometry.bounds | Bounds and quads: union, intersection, inflate, finiteness, unbounded | `PdfBounds.*`, `PdfPath.*` | interpret | spec | covered | own:interpret/geometry/bounds-arithmetic |
| interpret.limits | Operator count, recursion depth of forms, patterns and Type 3 glyphs, with cycle detection; bad operators skipped with a diagnostic | `PdfLimits.MaxOperatorsPerPage`, `PdfLimits.MaxRecursionDepth` | interpret | construction | covered | own:interpret/limits/bad-operators, own:interpret/limits/form-cycle, own:interpret/limits/form-depth, own:interpret/limits/operator-count-at-limit, own:interpret/limits/operator-count-over, own:interpret/limits/pattern-cycle, own:interpret/limits/type3-cycle |
| interpret.device.base | The no-op device base for devices that override only some calls | `PdfDevice.*`, `IPdfDevice.*` | interpret | invariant | covered | own:interpret/device/base |

## write: saving, incremental updates, encryption on write and the mutable view

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| write.save | Full save of an opened document: every object kept, page tree and content identical on read-back, accepted by `qpdf --check` | `PdfDocument.Save`, `PdfSaveOptions.*` | write | readback+qpdf+mutool | unmapped | |
| write.save.path | Save to a path writes the same bytes as save to a stream | `PdfDocument.Save` | - | - | api-shape-only | File-path overload of the stream form; the bytes are identical, so write.save judges both. |
| write.save.compress | `CompressStreams` on and off; already-compressed streams are not recompressed | `PdfSaveOptions.CompressStreams` | write | readback+qpdf | unmapped | |
| write.save.objstm | `UseObjectStreams` packs eligible objects and never the catalog, streams or encryption dictionary | `PdfSaveOptions.UseObjectStreams` | write | qpdf | unmapped | |
| write.save.xref | `XrefFormat` Auto, Table and Stream: the form written and the version it requires | `PdfSaveOptions.XrefFormat`, `PdfXrefFormat.*` | write | qpdf | unmapped | |
| write.save.version | `MinimumVersion` raises the header version and never lowers it | `PdfSaveOptions.MinimumVersion` | write | qpdf | unmapped | |
| write.save.id | `DocumentId` sets `/ID`; without it the id is derived from the output; output is byte-identical for identical input | `PdfSaveOptions.DocumentId` | write | readback+invariant | unmapped | |
| write.save.deterministic | The same document and options write the same bytes, twice and across runs | `PdfDocument.Save` | write | invariant | unmapped | |
| write.save.signed | Saving a signed document in full rewrites it and drops the validity of earlier signatures; incremental save keeps them | `PdfDocument.Save`, `PdfDocument.SaveIncremental` | write | readback | unmapped | |
| write.incremental | Incremental save appends a revision: original bytes untouched, changed objects only, new xref section, `/Prev` | `PdfDocument.SaveIncremental`, `PdfDocument.Revisions` | write | readback+qpdf | unmapped | |
| write.incremental.revisions | Each revision reads back as it was; the original revision still opens | `PdfRevision.GetObject`, `PdfRevision.Catalog` | write | qpdf | unmapped | |
| write.encrypt.keep | `Encryption` Keep writes the file encrypted as it was, with the same passwords | `PdfSaveOptions.Encryption`, `PdfEncryptionAction.*` | write | qpdf | unmapped | |
| write.encrypt.remove | `Encryption` Remove writes a clear file | `PdfSaveOptions.Encryption` | write | qpdf | unmapped | |
| write.encrypt.set.cipher | `Encryption` Set with `NewEncryption`: cipher Rc4, Aes128 and Aes256; the file opens in qpdf with the password | `PdfSaveOptions.NewEncryption`, `PdfEncryptionOptions.Cipher`, `PdfCipher.*` | write | qpdf+mutool | unmapped |  |
| write.encrypt.set.userpassword | `UserPassword` opens the file with user access; empty means no password to open | `PdfEncryptionOptions.UserPassword` | write | qpdf | unmapped |  |
| write.encrypt.set.ownerpassword | `OwnerPassword` opens the file with owner access; absent means a generated one | `PdfEncryptionOptions.OwnerPassword` | write | qpdf | unmapped |  |
| write.encrypt.set.permissions | `Permissions` bits written as the `/P` entry, every flag | `PdfEncryptionOptions.Permissions`, `PdfPermissions.*` | write | qpdf | unmapped |  |
| write.encrypt.set.metadata | `EncryptMetadata` false leaves the metadata stream clear | `PdfEncryptionOptions.EncryptMetadata` | write | qpdf | unmapped |  |
| write.encrypt.aes256 | AES-256 output states PDF 2.0 or the extension level the writer documents, and passes qpdf | `PdfEncryptionOptions.Cipher`, `PdfSaveOptions.MinimumVersion` | write | qpdf | unmapped | |
| write.edit.objects | Add, replace and remove indirect objects in the editable view and save them | `PdfDocument.AddObject`, `PdfDocument.SetObject`, `PdfDocument.RemoveObject` | write | readback+qpdf | unmapped | |
| write.edit.cos | Edit arrays, dictionaries and streams in place: append, insert, remove, set, clear, entries | `PdfArray.Append`, `PdfArray.Insert`, `PdfArray.RemoveAt`, `PdfArray.SetItem`, `PdfArray.Clear`, `PdfDictionary.SetEntry`, `PdfDictionary.RemoveEntry` | write | readback+qpdf | unmapped | |
| write.edit.stream | New streams from bytes, compressed or not; replacing a stream's data; setting stored bytes with their filters | `PdfDocument.CreateStream`, `PdfStream.SetData`, `PdfStream.SetStoredBytes` | write | readback+qpdf | unmapped | |
| write.edit.constructors | New COS values built by the caller: names, strings, numbers, booleans, arrays, dictionaries, references | `PdfName.*`, `PdfString.*`, `PdfInteger.*`, `PdfReal.*`, `PdfBoolean.*`, `PdfArray.*`, `PdfDictionary.*`, `PdfReference.*` | write | readback | unmapped | |
| write.edit.info | `SetInfo` sets and removes Info entries; `SetXmp` writes the metadata stream | `PdfDocument.SetInfo`, `PdfDocument.SetXmp` | write | readback+qpdf | unmapped | |
| write.edit.notediting | Edits on a document not opened with `AllowEditing` fail with a clear error | `PdfDocument.IsEditable` | write | construction | unmapped | |
| write.create | A new empty document with options; blank pages by size | `PdfDocument.CreateEmpty`, `PdfDocument.InsertBlankPage` | write | readback+qpdf | unmapped | |
| write.attach | `AttachFile` writes an embedded file with its size and checksum | `PdfDocument.AttachFile` | write | readback+qpdf | unmapped |  |
| write.attach.description | `Description` | `PdfAttachmentOptions.Description` | write | readback+qpdf | unmapped |  |
| write.attach.mimetype | `MimeType` | `PdfAttachmentOptions.MimeType` | write | readback+qpdf | unmapped |  |
| write.attach.dates | `CreationDate` and `ModificationDate` | `PdfAttachmentOptions.CreationDate`, `PdfAttachmentOptions.ModificationDate` | write | readback+qpdf | unmapped |  |
| write.attach.relationship | `Relationship` associated-file relationship | `PdfAttachmentOptions.Relationship`, `PdfAttachmentRelationship.*` | write | readback+qpdf | unmapped |  |
| write.catalog | Catalog entries survive: names, outlines, labels, viewer preferences, AcroForm, structure tree, metadata | `PdfDocument.Save` | write | readback+qpdf | unmapped | |
| write.unused | Objects no longer reachable are dropped in a full save and kept in an incremental one | `PdfDocument.Save`, `PdfDocument.SaveIncremental` | write | qpdf | unmapped | |

## pages: page operations, geometry editing and print setup

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| pages.reorder | Reorder pages by a new order; move a page | `PdfDocument.ReorderPages`, `PdfDocument.MovePage` | pages | readback+qpdf+mutool | unmapped | |
| pages.delete | Delete one or several pages; outlines, links, names, labels and form fields that pointed at them are repaired | `PdfDocument.RemovePage`, `PdfDocument.RemovePages` | pages | readback+qpdf | unmapped | |
| pages.insert | Insert a blank page at an index with a size | `PdfDocument.InsertBlankPage` | pages | readback | unmapped | |
| pages.duplicate | Duplicate a page as an independent copy | `PdfDocument.DuplicatePage` | pages | readback+qpdf | unmapped | |
| pages.rotate | Rotate a page by a delta or set its rotation; non-multiples of 90 refused | `PdfDocument.RotatePage`, `PdfDocument.SetPageRotation` | pages | readback+pdfium | unmapped | |
| pages.import | Import pages from another document at an index, copying the dependency graph, inherited attributes materialised | `PdfDocument.ImportPages` | pages | readback+qpdf+mutool | unmapped | |
| pages.import.fields | `ImportFormFields`: fields are copied and name clashes get `_2`, `_3` | `PdfImportOptions.ImportFormFields` | pages | readback | unmapped |  |
| pages.import.outlines | `ImportOutlines`: outline entries for the imported pages | `PdfImportOptions.ImportOutlines` | pages | readback+qpdf | unmapped |  |
| pages.import.structure | `ImportStructure`: the structure tree pruned to the imported pages | `PdfImportOptions.ImportStructure` | pages | readback+qpdf | unmapped |  |
| pages.import.appearances | A source with `/NeedAppearances` has its generated appearances baked into the copied widgets | `PdfDocument.ImportPages` | pages | readback+mutool | unmapped | |
| pages.merge | Merge documents in order into a new one | `PdfDocument.Merge` | pages | readback+qpdf+mutool | unmapped | |
| pages.split | Split by ranges and by pages per part; shared resources copied whole | `PdfDocument.Split`, `PdfPageRange.*` | pages | readback+qpdf | unmapped | |
| pages.refs | Imports and splits through the same document drop references past the starting object mark | `PdfDocument.ImportPages` | pages | invariant | unmapped | |
| pages.box.set | Set and clear the media, crop, bleed, trim and art boxes | `PdfPage.SetMediaBox`, `PdfPage.SetCropBox`, `PdfPage.SetBleedBox`, `PdfPage.SetTrimBox`, `PdfPage.SetArtBox`, `PdfPage.ClearCropBox`, `PdfPage.ClearBleedBox`, `PdfPage.ClearTrimBox`, `PdfPage.ClearArtBox` | pages | readback+qpdf | unmapped | |
| pages.box.rotate | `SetRotate`, `ClearRotate`, `SetUserUnit`, `ClearUserUnit` | `PdfPage.SetRotate`, `PdfPage.ClearRotate`, `PdfPage.SetUserUnit`, `PdfPage.ClearUserUnit` | pages | readback | unmapped | |
| pages.box.color | Box colour information written per box | `PdfPage.SetBoxColorInfo` | pages | readback | unmapped | |
| pages.print.page | Page print geometry: trim, bleed and slug margins, printer marks | `PdfPage.SetPrintGeometry`, `PdfPrintMargins.*`, `PdfPrinterMarks.*` | pages | readback+invariant | unmapped | |
| pages.print.document | Document print geometry for every page | `PdfDocument.SetPrintGeometry` | pages | readback | unmapped | |
| pages.viewerprefs | Set viewer preferences; print preferences with scaling, duplex, copies, page ranges | `PdfDocument.SetViewerPreferences`, `PdfDocument.SetPrintPreferences`, `PdfViewerPreferences.ForPrint` | pages | readback+qpdf | unmapped | |
| pages.viewerprefs.window | Write window flags | `PdfViewerPreferences.CenterWindow`, `PdfViewerPreferences.FitWindow`, `PdfViewerPreferences.HideMenubar`, `PdfViewerPreferences.HideToolbar`, `PdfViewerPreferences.HideWindowUI`, `PdfViewerPreferences.DisplayDocTitle` | pages | readback | unmapped |  |
| pages.viewerprefs.print | Write print scaling, duplex, copies, tray choice and page ranges | `PdfViewerPreferences.PrintScaling`, `PdfViewerPreferences.Duplex`, `PdfViewerPreferences.NumCopies`, `PdfViewerPreferences.PickTrayByPdfSize`, `PdfViewerPreferences.PrintPageRange`, `PdfViewerPreferences.Dictionary` | pages | readback | unmapped |  |
| pages.viewerprefs.areas | Write view and print areas and clips | `PdfViewerPreferences.PrintArea`, `PdfViewerPreferences.PrintClip`, `PdfViewerPreferences.ViewArea`, `PdfViewerPreferences.ViewClip` | pages | readback | unmapped |  |
| pages.errors | Out-of-range indexes, empty ranges and duplicate indexes fail with an argument error and leave the document unchanged | `PdfDocument.RemovePages`, `PdfDocument.ReorderPages` | pages | construction | unmapped | |

## forms: filling, resetting, renaming and flattening

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| forms.fill.text | Set a text field's value, with the stored `/AP` rebuilt; multiline, password, comb, rich, max length | `PdfAcroForm.SetValue`, `PdfFormField.SetValue` | forms | readback+mutool+pdfium | unmapped | |
| forms.fill.checkbox | Check and uncheck a check box using its on-state name | `PdfAcroForm.SetChecked`, `PdfFormField.SetChecked` | forms | readback+mutool | unmapped | |
| forms.fill.radio | Select a radio button by export value in a group; `/Opt` and `NoToggleToOff` | `PdfAcroForm.SetValue`, `PdfFormField.SetValue` | forms | readback+mutool | unmapped | |
| forms.fill.choice | Combo and list boxes: value in the options, editable combos, export versus display | `PdfAcroForm.SetValue`, `PdfFormField.SetValue` | forms | readback+mutool | unmapped | |
| forms.fill.multi | Multi-select list boxes take several values | `PdfAcroForm.SetValues`, `PdfFormField.SetValues` | forms | readback | unmapped | |
| forms.fill.maxlength | `/MaxLen` counts code points; `TruncateToMaxLength` truncates instead of refusing | `PdfFillOptions.TruncateToMaxLength`, `PdfFormField.MaxLength` | forms | readback | unmapped | |
| forms.fill.readonly | A read-only field is refused unless `OverrideReadOnly` | `PdfFillOptions.OverrideReadOnly` | forms | readback | unmapped | |
| forms.fill.appearances | `GenerateAppearances` on and off; `/NeedAppearances` cleared only once every widget has an appearance | `PdfFillOptions.GenerateAppearances`, `PdfAcroForm.NeedAppearances` | forms | readback+mutool | unmapped | |
| forms.fill.errors | A refused value raises one exception with its reason and the field name | `PdfFormValueException.*`, `PdfFormValueError.*` | forms | construction | unmapped | |
| forms.reset | Reset one field, or all, to its default value | `PdfAcroForm.ResetAll`, `PdfFormField.Reset` | forms | readback | unmapped | |
| forms.rename | Rename a field or a subtree; a clash and a name with a period are refused | `PdfAcroForm.RenameField`, `PdfFormField.Rename` | forms | readback+qpdf | unmapped | |
| forms.appearance.generate | Generate every missing widget appearance | `PdfAcroForm.GenerateMissingAppearances` | forms | readback+mutool+pdfium | unmapped | |
| forms.appearance.style | Style a field's appearance: background, border colour, text colour, font size; RGB, gray, CMYK and transparent colours | `PdfAcroForm.SetFieldAppearance`, `PdfFormField.SetAppearance`, `PdfFieldAppearance.*`, `PdfFieldColor.*` | forms | readback+invariant | unmapped | |
| forms.flatten | Flatten widgets into page content, signed signature fields kept, hidden annotations dropped; the original content wrapped in `q` and `Q` | `PdfDocument.Flatten`, `PdfFlattenResult.*` | forms | readback+mutool+pdfium | unmapped | |
| forms.flatten.fields | `Fields` decides whether form fields are flattened | `PdfFlattenOptions.Fields` | forms | readback+mutool | unmapped |  |
| forms.flatten.names | `FieldNames` flattens only the named fields | `PdfFlattenOptions.FieldNames` | forms | readback+mutool | unmapped |  |
| forms.flatten.markup | `IncludeMarkup` flattens markup annotations too | `PdfFlattenOptions.IncludeMarkup` | forms | readback+mutool | unmapped |  |
| forms.flatten.visibility | `Visibility` view, print or none chooses which annotations are drawn | `PdfFlattenOptions.Visibility`, `PdfAnnotationMode.*` | forms | readback+mutool | unmapped |  |
| forms.flatten.appearances | `GenerateAppearances` builds missing appearances before flattening | `PdfFlattenOptions.GenerateAppearances` | forms | readback+mutool | unmapped |  |
| forms.scripts | Field scripts and actions are never run | `PdfAcroForm.SetValue` | forms | invariant | unmapped | |

## create: content, fonts, images, gradients, stamps and the streaming writer

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| create.content.begin | Draw over or under a page's content in a builder, committed once, with the page's coordinates | `PdfPage.BeginContent`, `PdfPageContentBuilder.*`, `PdfContentPlacement.*`, `PdfContentBuilder.Document`, `PdfContentBuilder.IsClosed`, `PdfContentBuilder.Dispose` | create | readback+recorder | unmapped | |
| create.content.path | Paths: move, line, curve, close, rectangle, ellipse, end path | `PdfContentBuilder.MoveTo`, `PdfContentBuilder.LineTo`, `PdfContentBuilder.CurveTo`, `PdfContentBuilder.ClosePath`, `PdfContentBuilder.Rectangle`, `PdfContentBuilder.Ellipse`, `PdfContentBuilder.EndPath` | create | recorder+pdfium | unmapped | |
| create.content.paint | Fill, stroke, fill-and-stroke with both fill rules; clipping | `PdfContentBuilder.Fill`, `PdfContentBuilder.Stroke`, `PdfContentBuilder.FillAndStroke`, `PdfContentBuilder.Clip` | create | recorder+pdfium | unmapped | |
| create.content.color | Fill and stroke colours in gray, RGB and CMYK, and registration colour | `PdfContentBuilder.SetFillGray`, `PdfContentBuilder.SetFillRgb`, `PdfContentBuilder.SetFillCmyk`, `PdfContentBuilder.SetStrokeGray`, `PdfContentBuilder.SetStrokeRgb`, `PdfContentBuilder.SetStrokeCmyk`, `PdfContentBuilder.SetFillRegistration`, `PdfContentBuilder.SetStrokeRegistration` | create | recorder | unmapped | |
| create.content.line | Line width, cap, join, miter limit, dash | `PdfContentBuilder.SetLineWidth`, `PdfContentBuilder.SetLineCap`, `PdfContentBuilder.SetLineJoin`, `PdfContentBuilder.SetMiterLimit`, `PdfContentBuilder.SetDash` | create | recorder | unmapped | |
| create.content.transform | Save and restore, transform, translate, rotate, scale; balanced on close | `PdfContentBuilder.Save`, `PdfContentBuilder.Restore`, `PdfContentBuilder.Transform`, `PdfContentBuilder.Translate`, `PdfContentBuilder.Rotate`, `PdfContentBuilder.Scale` | create | recorder | unmapped | |
| create.content.transparency | Opacity (both, fill, stroke), blend mode, soft masks (alpha and luminosity) and clearing them | `PdfContentBuilder.SetOpacity`, `PdfContentBuilder.SetFillOpacity`, `PdfContentBuilder.SetStrokeOpacity`, `PdfContentBuilder.SetBlendMode`, `PdfContentBuilder.SetSoftMask`, `PdfContentBuilder.ClearSoftMask` | create | recorder+pdfium | unmapped | |
| create.content.text | Text with a font and size: draw at a point or with a full matrix, aligned in a width, boxed with wrapping and line spacing, measured | `PdfContentBuilder.SetFont`, `PdfContentBuilder.Font`, `PdfContentBuilder.FontSize`, `PdfContentBuilder.DrawText`, `PdfContentBuilder.DrawTextAligned`, `PdfContentBuilder.DrawTextBox`, `PdfContentBuilder.WrapText`, `PdfContentBuilder.MeasureText`, `PdfTextAlignment.*` | create | recorder+pdftotext | unmapped | |
| create.content.textstate | Character and word spacing, render mode | `PdfContentBuilder.SetCharacterSpacing`, `PdfContentBuilder.SetWordSpacing`, `PdfContentBuilder.SetTextRenderMode`, `PdfTextRenderMode.*` | create | recorder | unmapped | |
| create.content.glyphs | Shaped glyph runs drawn by glyph id with clusters mapped to `/ToUnicode` and `/ActualText` | `PdfContentBuilder.DrawGlyphRun`, `PdfShapedGlyph.*` | create | readback+pdftotext | unmapped | |
| create.content.markers | Marked content with a tag and an MCID, artifacts by type and subtype with a bounding box, spans with actual text, alternate text, language and expansion; depth tracked | `PdfContentBuilder.BeginMarkedContent`, `PdfContentBuilder.EndMarkedContent`, `PdfContentBuilder.BeginArtifact`, `PdfContentBuilder.BeginSpan`, `PdfContentBuilder.MarkedContentDepth`, `PdfArtifactType.*`, `PdfArtifactSubtype.*` | create | readback+qpdf | unmapped | |
| create.content.forms | Form XObjects drawn by object or stream; building one in a builder with a bounding box, a transparency group and committing it | `PdfContentBuilder.DrawForm`, `PdfDocument.BeginForm`, `PdfFormContentBuilder.*`, `PdfFormXObject.*` | create | readback+recorder | unmapped | |
| create.content.images | Draw created and extracted images into a rectangle | `PdfContentBuilder.DrawImage` | create | recorder+pdfium | unmapped | |
| create.content.gradient | Draw a gradient into a rectangle or over the clip | `PdfContentBuilder.FillRectangle`, `PdfContentBuilder.PaintGradient` | create | recorder+pdfium | unmapped | |
| create.content.errors | Using a closed builder, a builder of another document, or an unbalanced save fails clearly | `PdfContentBuilder.IsClosed` | create | construction | unmapped | |
| create.font.standard | Standard-14 fonts by name (WinAnsi); measuring text; ascent and descent | `PdfDocument.AddStandardFont`, `PdfCreatedFont.*` | create | readback+invariant | unmapped | |
| create.font.embed | Embed a TrueType or OpenType-CFF font at save time, with `/W`, `/ToUnicode`, Type 0 and Identity-H; `fsType` honoured | `PdfDocument.AddFont`, `PdfFontSource.Load` | create | readback+qpdf+pdftotext | unmapped |  |
| create.font.embed.subset | `Subset` embeds only the glyphs used, with a subset tag in the name | `PdfEmbedFontOptions.Subset` | create | readback+qpdf | unmapped |  |
| create.font.embed.name | `BaseFontName` of the embedded font | `PdfEmbedFontOptions.BaseFontName` | create | readback | unmapped |  |
| create.font.embed.face | `FaceIndex` in a collection | `PdfEmbedFontOptions.FaceIndex` | create | readback | unmapped |  |
| create.font.embed.rights | `IgnoreEmbeddingRestrictions` overrides `fsType`; without it a restricted font is refused | `PdfEmbedFontOptions.IgnoreEmbeddingRestrictions` | create | construction | unmapped |  |
| create.image.jpeg | A JPEG passed through unchanged | `PdfDocument.AddJpegImage`, `PdfCreatedImage.*` | create | readback | unmapped | |
| create.image.png | A PNG: non-interlaced without alpha passed through with predictors; interlaced and alpha decoded, alpha as soft mask | `PdfDocument.AddPngImage` | create | readback+pdfium | unmapped | |
| create.image.raw | Raw gray, RGB and CMYK samples with an alpha plane | `PdfDocument.AddRawImage`, `PdfImageColor.*` | create | readback+pdfium | unmapped | |
| create.gradient.axial | Axial gradients with stops, extend flags and colour space | `PdfGradient.Axial`, `PdfGradient.X0`, `PdfGradient.Y0`, `PdfGradient.X1`, `PdfGradient.Y1`, `PdfGradient.ExtendStart`, `PdfGradient.ExtendEnd`, `PdfGradient.Stops`, `PdfGradient.ColorSpace`, `PdfGradient.IsRadial` | create | recorder+pdfium | unmapped | |
| create.gradient.radial | Radial gradients with two circles | `PdfGradient.Radial`, `PdfGradient.R0`, `PdfGradient.R1` | create | recorder+pdfium | unmapped | |
| create.gradient.stops | Stops and colours in gray, RGB and CMYK; stop positions | `PdfGradientStop.*`, `PdfGradientColor.*`, `PdfGradientColorSpace.*` | create | recorder | unmapped | |
| create.stamp.text | A text stamp on chosen pages, sharing one form | `PdfDocument.AddTextStamp` | create | readback+pdftotext+pdfium | unmapped |  |
| create.stamp.opacity | `Opacity` | `PdfStampOptions.Opacity` | create | readback+pdfium | unmapped |  |
| create.stamp.rotation | `RotationDegrees` | `PdfStampOptions.RotationDegrees` | create | readback+pdfium | unmapped |  |
| create.stamp.center | `CenterX` and `CenterY`, default the page centre | `PdfStampOptions.CenterX`, `PdfStampOptions.CenterY` | create | readback+pdfium | unmapped |  |
| create.stamp.color | `Color` | `PdfStampOptions.Color` | create | readback+pdfium | unmapped |  |
| create.stamp.blend | `BlendMode` | `PdfStampOptions.BlendMode`, `PdfBlendMode.*` | create | readback+pdfium | unmapped |  |
| create.stamp.placement | `Placement` over or under the page content | `PdfStampOptions.Placement` | create | readback+pdfium | unmapped |  |
| create.stamp.image | An image stamp on chosen pages, compensating for page rotation | `PdfDocument.AddImageStamp` | create | readback+pdfium | unmapped | |
| create.output.deterministic | Content creation is byte-identical for identical input and a fixed document id | `PdfDocument.Save` | create | invariant | unmapped | |
| create.writer.stream | The streaming writer writes each page as it is made and finishes with xref and trailer; bytes written, page count, finish once | `PdfDocumentWriter.BeginPage`, `PdfDocumentWriter.Finish`, `PdfDocumentWriter.BytesWritten`, `PdfDocumentWriter.PageCount`, `PdfDocumentWriter.Dispose`, `PdfStreamPageBuilder.Commit`, `PdfStreamPageBuilder.Width`, `PdfStreamPageBuilder.Height`, `PdfStreamPageBuilder.PageIndex`, `PdfStreamPageBuilder.Reference`, `PdfStreamPageBuilder.IsCommitted` | create | readback+qpdf+mutool | unmapped | |
| create.writer.xref | `XrefFormat` table, stream or automatic | `PdfDocumentWriterOptions.XrefFormat` | create | readback+qpdf | unmapped |  |
| create.writer.compress | `CompressStreams` | `PdfDocumentWriterOptions.CompressStreams` | create | readback+qpdf | unmapped |  |
| create.writer.id | `DocumentId` fixes `/ID` and the output bytes | `PdfDocumentWriterOptions.DocumentId` | create | readback+invariant | unmapped |  |
| create.writer.version | `Version` header version | `PdfDocumentWriterOptions.Version` | create | qpdf | unmapped |  |
| create.writer.language | `Language` written to the catalog | `PdfDocumentWriterOptions.Language` | create | readback | unmapped |  |
| create.writer.title | `DisplayDocumentTitle` sets the viewer preference | `PdfDocumentWriterOptions.DisplayDocumentTitle` | create | readback | unmapped |  |
| create.writer.viewerprefs | `ViewerPreferences` written to the catalog | `PdfDocumentWriterOptions.ViewerPreferences` | create | readback | unmapped |  |
| create.writer.limits | `Limits` bound the writer | `PdfDocumentWriterOptions.Limits` | safety | construction | unmapped |  |
| create.writer.leaveopen | `LeaveOpen` keeps the output stream open after finish | `PdfDocumentWriterOptions.LeaveOpen` | - | - | api-shape-only | Ownership of the caller's output stream; the bytes written are the same either way. |
| create.writer.info | Info entries set on the writer | `PdfDocumentWriter.SetInfo` | create | readback+qpdf | unmapped | |
| create.writer.fonts | Fonts and images added to the writer | `PdfDocumentWriter.AddStandardFont`, `PdfDocumentWriter.AddFont`, `PdfDocumentWriter.AddJpegImage`, `PdfDocumentWriter.AddPngImage`, `PdfDocumentWriter.AddRawImage` | create | readback+qpdf | unmapped | |
| create.writer.forms | Reserved and built forms, including a form filled after the pages that use it (page total) | `PdfDocumentWriter.ReserveForm`, `PdfDocumentWriter.BeginForm` | create | readback | unmapped | |
| create.writer.print | Print pages with trim size, bleed, slug and printer marks | `PdfDocumentWriter.BeginPrintPage` | create | readback+invariant | unmapped | |
| create.writer.boxes | Per-page crop, trim, bleed and art boxes, box colours and user unit while writing | `PdfStreamPageBuilder.SetCropBox`, `PdfStreamPageBuilder.SetTrimBox`, `PdfStreamPageBuilder.SetBleedBox`, `PdfStreamPageBuilder.SetArtBox`, `PdfStreamPageBuilder.SetBoxColorInfo`, `PdfStreamPageBuilder.SetUserUnit` | create | readback | unmapped | |
| create.writer.links | Link annotations to a URI or to a named destination, with a structure element and a description | `PdfStreamPageBuilder.AddLink`, `PdfStreamPageBuilder.AddLinkToDestination` | create | readback+qpdf+mutool | unmapped | |
| create.writer.outline | Bookmarks by level, page and top; named destinations; page-label ranges | `PdfDocumentWriter.AddBookmark`, `PdfDocumentWriter.BookmarkCount`, `PdfDocumentWriter.AddNamedDestination`, `PdfDocumentWriter.AddPageLabelRange` | create | readback+qpdf+mutool | unmapped | |
| create.writer.structure | A structure tree while writing: elements and nesting, options, role map, tagged content on a page, the current element, bookmark and destination elements | `PdfDocumentWriter.BeginStructureElement`, `PdfDocumentWriter.EndStructureElement`, `PdfDocumentWriter.CurrentStructureElement`, `PdfDocumentWriter.MapRole`, `PdfDocumentWriter.SetBookmarkElement`, `PdfDocumentWriter.SetDestinationElement`, `PdfStreamPageBuilder.BeginTaggedContent`, `PdfStructureElement.*`, `PdfStructureElementOptions.*`, `PdfStructureAttributes.*` | create | readback+qpdf+verapdf | unmapped | |
| create.writer.diagnostics | Diagnostics gathered while writing | `PdfDocumentWriter.Diagnostics` | create | readback | unmapped | |

## fonts: font programs, embedding, ToUnicode, substitution and the Fonts package

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| fonts.file.open | Open TrueType, OpenType-CFF and bare CFF programs; face index; kind | `PdfFontFile.Open`, `PdfFontFile.Kind`, `PdfFontFile.Data`, `PdfFontFile.PostScriptName`, `PdfFontFile.GlyphCount`, `PdfFontFile.UnitsPerEm`, `PdfFontFileKind.*` | fonts | construction | unmapped | |
| fonts.file.lookup | Glyph lookup by Unicode, name and symbolic code; glyph names; advance widths | `PdfFontFile.GetGlyphForUnicode`, `PdfFontFile.GetGlyphForName`, `PdfFontFile.GetGlyphForSymbolicCode`, `PdfFontFile.GetGlyphName`, `PdfFontFile.GetAdvanceWidth`, `PdfFontFile.TryGetAdvanceWidth`, `PdfFontFile.HasGlyphNames`, `PdfFontFile.HasSymbolicCmap`, `PdfFontFile.HasUnicodeCmap` | fonts | construction | unmapped | |
| fonts.file.rights | Embedding rights from `fsType`: installable, editable, preview and print, restricted, bitmap only; subsetting allowed | `PdfFontFile.FsType`, `PdfFontFile.EmbeddingRights`, `PdfFontFile.AllowsEmbedding`, `PdfFontFile.AllowsSubsetting`, `PdfFontEmbeddingRights.*` | fonts | spec | unmapped | |
| fonts.embed.program | Embed a font program into an existing non-embedded font: subset, widths, `/ToUnicode`, symbolic fonts | `PdfDocument.EmbedFontProgram`, `PdfFontEmbedResult.*` | fonts | readback+verapdf | unmapped | |
| fonts.embed.widths | Width policy: adjust the program to the PDF's widths, keep the program's, or refuse; changes reported; tolerance | `PdfFontEmbedOptions.Widths`, `PdfFontEmbedOptions.MaxWidthDifference`, `PdfFontWidthPolicy.*`, `PdfFontWidthChange.*` | fonts | readback+verapdf | unmapped | |
| fonts.embed.missing | Missing glyphs: refuse, or use `.notdef` | `PdfFontEmbedOptions.MissingGlyphs`, `PdfMissingGlyphPolicy.*` | fonts | readback | unmapped | |
| fonts.embed.codes | `Codes` limits the embedded subset to those codes | `PdfFontEmbedOptions.Codes` | fonts | readback | unmapped |  |
| fonts.embed.subset | `Subset` subset or whole program | `PdfFontEmbedOptions.Subset` | fonts | readback | unmapped |  |
| fonts.embed.replace | `Replace` swaps an embedded program for another | `PdfFontEmbedOptions.Replace` | fonts | readback | unmapped |  |
| fonts.embed.glyphforcode | `GlyphForCode` chooses the glyph of a code | `PdfFontEmbedOptions.GlyphForCode` | fonts | readback | unmapped |  |
| fonts.embed.cids | `CidsAreGlyphIds` for Type 0 fonts | `PdfFontEmbedOptions.CidsAreGlyphIds` | fonts | readback | unmapped |  |
| fonts.embed.rights | `IgnoreEmbeddingRestrictions` overrides the program's rights | `PdfFontEmbedOptions.IgnoreEmbeddingRestrictions` | fonts | construction | unmapped |  |
| fonts.embed.writetounicode | `WriteToUnicode` writes a `/ToUnicode` from the program | `PdfFontEmbedOptions.WriteToUnicode` | fonts | readback+pdftotext | unmapped |  |
| fonts.embed.overridetounicode | `OverrideToUnicode` replaces an existing map; off keeps it | `PdfFontEmbedOptions.OverrideToUnicode` | fonts | readback+pdftotext | unmapped |  |
| fonts.embed.codetounicode | `CodeToUnicode` gives caller text for codes | `PdfFontEmbedOptions.CodeToUnicode` | fonts | readback+pdftotext | unmapped |  |
| fonts.embed.errors | Failures with a reason and the codes: no glyph, rights forbid, already embedded, Type 3, unsupported font or program, width mismatch, too large | `PdfFontEmbedException.*`, `PdfFontEmbedFailure.*`, `PdfFontEmbeddingException.*` | fonts | construction | unmapped | |
| fonts.tounicode.set | Set a font's `/ToUnicode` from a map, with code length and override | `PdfDocument.SetToUnicode` | fonts | readback+pdftotext | unmapped | |
| fonts.tounicode.fill | Add missing `/ToUnicode` maps across the document, with a caller chooser for codes no source can read; the report lists fonts and codes | `PdfDocument.AddMissingToUnicode`, `PdfToUnicodeOptions.*`, `PdfToUnicodeReport.*`, `PdfToUnicodeEntry.*`, `PdfUnmappedCode.*` | fonts | readback+pdftotext | unmapped | |
| fonts.widths.match | Make embedded programs' advance widths match the PDF's `/Widths` within a tolerance | `PdfDocument.MatchEmbeddedFontWidths`, `PdfWidthMatchOptions.*`, `PdfWidthMatchReport.*`, `PdfWidthMatchEntry.*`, `PdfWidthMatchOutcome.*` | fonts | readback+verapdf | unmapped | |
| fonts.substitute.embed | Embed substitute subsets for non-embedded fonts; the report says what happened per font | `PdfDocument.EmbedSubstituteFonts`, `PdfSubstituteEmbedReport.*`, `PdfSubstituteEntry.*`, `PdfSubstituteOutcome.*` | fonts | readback+verapdf | unmapped |  |
| fonts.substitute.provider | `Provider` supplies the faces; none registered is reported | `PdfSubstituteEmbedOptions.Provider` | fonts | readback | unmapped |  |
| fonts.substitute.widths | `Widths` policy for the subset's advances | `PdfSubstituteEmbedOptions.Widths` | fonts | readback+verapdf | unmapped |  |
| fonts.substitute.subset | `Subset` | `PdfSubstituteEmbedOptions.Subset` | fonts | readback | unmapped |  |
| fonts.substitute.face | A caller's face for fonts with no substitute | `PdfSubstituteEmbedOptions.FaceForFont`, `PdfSubstituteRequest.*` | fonts | readback | unmapped | |
| fonts.notdef.find | Find text that shows `.notdef`, by source (page, form, annotation appearance), visibility and optional content | `PdfDocument.FindNotdefText`, `PdfNotdefRun.*`, `PdfNotdefSource.*` | fonts | construction | unmapped | |
| fonts.notdef.remove | Remove `.notdef` text and report what was removed and what was kept and why | `PdfDocument.RemoveNotdefText`, `PdfNotdefRemoval.*`, `PdfNotdefKept.*`, `PdfNotdefKeepReason.*` | fonts | readback+pdftotext | unmapped |  |
| fonts.notdef.scope | `Scope` invisible only or all | `PdfNotdefRemoveOptions.Scope`, `PdfNotdefScope.*` | fonts | readback | unmapped |  |
| fonts.notdef.dryrun | `DryRun` reports without changing | `PdfNotdefRemoveOptions.DryRun` | fonts | readback | unmapped |  |
| fonts.notdef.include | `Include` filters runs | `PdfNotdefRemoveOptions.Include` | fonts | readback | unmapped |  |
| fonts.provider | The font provider contract: a request describes name, family, flags and ordering; the answer is a face with fallbacks and a code-point map | `IPdfFontProvider.*`, `PdfFontRequest.*`, `PdfSubstituteFont.*` | fonts | construction | unmapped | |
| fonts.provider.registry | Registering a provider, the default provider, and the system-font switch (off by default) | `PdfFontProviders.Register`, `PdfFontProviders.Default`, `PdfFontProviders.UseSystemFonts`, `PdfDocument.FontProvider` | fonts | invariant | unmapped | |
| fonts.package.register | The Fonts package registers itself as the default provider and names itself | `FontsPackage.*` | fonts | construction | unmapped | |
| fonts.package.faces | Liberation Sans, Serif and Mono for the twelve Helvetica, Times and Courier faces; symbol and dingbat substitutes; family, bold, italic, bytes and stream | `SubstituteFace.*`, `SubstituteFonts.AllFaces`, `SubstituteFonts.StandardNames` | fonts | construction | unmapped | |
| fonts.package.lookup | Look up a face and its fallback chain by base font name; remap Symbol code points | `SubstituteFonts.TryFind`, `SubstituteFonts.GetChain`, `SubstituteFonts.RemapSymbolCodePoint` | fonts | construction | unmapped | |

## annotate: markup annotations and redaction

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| annotate.markup.kinds | Write highlight, strike-out, underline, squiggly and caret annotations with a generated normal appearance | `PdfPage.AddMarkupAnnotation`, `PdfMarkupAnnotationOptions.Kind`, `PdfMarkupKind.*` | annotate | readback+mutool+pdfium | unmapped | |
| annotate.markup.quads | Quad points from rectangles or explicit corners | `PdfMarkupAnnotationOptions.Quads`, `PdfMarkupQuad.*` | annotate | readback | unmapped | |
| annotate.markup.color | `Color` of the annotation | `PdfMarkupAnnotationOptions.Color` | annotate | readback | unmapped |  |
| annotate.markup.opacity | `Opacity` written as `/CA` | `PdfMarkupAnnotationOptions.Opacity` | annotate | readback+pdfium | unmapped |  |
| annotate.markup.contents | `Contents` text | `PdfMarkupAnnotationOptions.Contents` | annotate | readback | unmapped |  |
| annotate.markup.title | `Title` (the author) | `PdfMarkupAnnotationOptions.Title` | annotate | readback | unmapped |  |
| annotate.markup.name | `Name`, the annotation's unique name | `PdfMarkupAnnotationOptions.Name` | annotate | readback | unmapped |  |
| annotate.markup.modified | `ModifiedDate` from the caller, never the clock | `PdfMarkupAnnotationOptions.ModifiedDate` | annotate | readback | unmapped |  |
| annotate.markup.flags | `Flags` annotation flag bits | `PdfMarkupAnnotationOptions.Flags` | annotate | readback | unmapped |  |
| annotate.markup.rectangle | `Rectangle` explicit, else derived from the quads | `PdfMarkupAnnotationOptions.Rectangle` | annotate | readback | unmapped |  |
| annotate.markup.rectdiff | `RectangleDifferences` for carets | `PdfMarkupAnnotationOptions.RectangleDifferences` | annotate | readback | unmapped |  |
| annotate.markup.popup | An optional Popup with rectangle and open state, parented to the markup | `PdfMarkupAnnotationOptions.Popup`, `PdfMarkupPopup.*` | annotate | readback+qpdf | unmapped | |
| annotate.markup.caret | Caret symbol: none or paragraph | `PdfMarkupAnnotationOptions.CaretSymbol`, `PdfCaretSymbol.*` | annotate | readback | unmapped | |
| annotate.markup.deterministic | Object numbers follow call order; identical input gives identical bytes; incremental save keeps earlier signatures valid | `PdfPage.AddMarkupAnnotation`, `PdfDocument.SaveIncremental` | annotate | invariant+openssl | unmapped | |
| annotate.redact.regions | Redact regions: glyphs, vector paths, images blanked or removed under the rectangles; extraction afterwards finds nothing | `PdfDocument.Redact`, `PdfRedactionRegion.*`, `PdfRedactionResult.GlyphsRemoved`, `PdfRedactionResult.PathsRemoved`, `PdfRedactionResult.ImagesBlanked`, `PdfRedactionResult.ImagesRemoved`, `PdfRedactionResult.PagesProcessed` | annotate | readback+pdftotext+mutool | unmapped | |
| annotate.redact.annotations | Apply `/Redact` annotations: the regions come from their quads; the annotations are removed or kept | `PdfDocument.ApplyRedactAnnotations`, `PdfRedactionOptions.Annotations`, `PdfRedactionAnnotationMode.*`, `PdfRedactionResult.RedactAnnotationsApplied`, `PdfRedactionResult.AnnotationsRemoved` | annotate | readback+pdftotext | unmapped | |
| annotate.redact.overlay.color | Overlay fill colour, per region and as the default | `PdfRedactionOptions.Overlay`, `PdfRedactionOverlay.Color`, `PdfRedactionRegion.*` | annotate | readback+pdfium | unmapped |  |
| annotate.redact.overlay.text | Overlay text per region | `PdfRedactionOverlay.TextColor` | annotate | readback+pdfium | unmapped |  |
| annotate.redact.overlay.size | Overlay text size | `PdfRedactionOverlay.TextSize` | annotate | readback+pdfium | unmapped |  |
| annotate.redact.vectors | Vector handling: remove whole paths or clip them out | `PdfRedactionOptions.VectorMode`, `PdfRedactionVectorMode.*` | annotate | readback+pdfium | unmapped | |
| annotate.redact.contained | `FullyContainedOnly` redacts only objects wholly inside a region | `PdfRedactionOptions.FullyContainedOnly` | annotate | readback | unmapped | |
| annotate.redact.decoders | Image blanking through the decoder registry and re-encoding as Flate | `PdfRedactionOptions.Decoders` | annotate | readback+pdfium | unmapped | |
| annotate.redact.annots | Annotations, form fields and alternate texts under a region removed or cleared | `PdfRedactionResult.FieldsCleared`, `PdfRedactionResult.AlternateTextsRemoved` | annotate | readback+pdftotext | unmapped |  |
| annotate.redact.metadata | `MetadataTerms` cleared from Info and XMP | `PdfRedactionOptions.MetadataTerms`, `PdfRedactionResult.MetadataCleared` | annotate | readback+pdftotext+qpdf | unmapped |  |
| annotate.redact.embedded | `RemoveEmbeddedFiles` | `PdfRedactionOptions.RemoveEmbeddedFiles` | annotate | readback+qpdf | unmapped |  |
| annotate.redact.javascript | `RemoveJavaScript` | `PdfRedactionOptions.RemoveJavaScript` | annotate | readback+qpdf | unmapped |  |
| annotate.redact.thumbnails | `RemoveThumbnails` | `PdfRedactionOptions.RemoveThumbnails` | annotate | readback+qpdf | unmapped |  |
| annotate.redact.signatures | Redaction invalidates signatures and says so | `PdfRedactionResult.SignaturesInvalidated`, `PdfRedactionResult.Warnings`, `PdfDocument.IsRedacted` | annotate | readback | unmapped | |
| annotate.redact.failclosed | A page that cannot be rewritten fails the whole redaction with the page index; nothing is half-redacted | `PdfRedactionException.*` | annotate | construction | unmapped | |

## sign: verifying and creating signatures

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| sign.list | List a document's signatures without verifying: name, reason, location, contact, time, sub-filter, filter, byte range, contents, certification level, field lock, covered revision, kind, field, later revisions | `PdfDocument.GetSignatures`, `PdfSignature.*`, `PdfFormField.GetSignature`, `PdfSignatureKind.*` | sign | openssl+qpdf | unmapped | |
| sign.signeddata | The signed byte ranges as a stream, and the whole file as a stream | `PdfSignature.OpenSignedData`, `PdfDocument.OpenRead` | sign | construction | unmapped | |
| sign.verify.report | The report: every signature, all valid, any, a summary text | `PdfDocument.VerifySignatures`, `PdfSignatureReport.*`, `PdfSignature.Verify` | sign | openssl | unmapped | |
| sign.verify.byterange | Byte-range checks: missing, malformed, not from zero, overlap or gap, outside the file, contents mismatch, not covering the revision | `PdfSignatureVerification.ByteRange`, `PdfByteRangeStatus.*` | sign | construction | unmapped | |
| sign.verify.integrity | The digest of the signed bytes equals the committed one; tampering is detected | `PdfSignatureVerification.Integrity`, `PdfSignatureVerification.SignatureCheck`, `PdfCheckStatus.*` | sign | openssl | unmapped | |
| sign.verify.algorithms | RSA PKCS#1, RSASSA-PSS, ECDSA; SHA-1 (weak), SHA-256, 384, 512; unsupported algorithms are reported, not fatal; the digest and signature algorithm names | `PdfSignatureVerification.DigestAlgorithm`, `PdfSignatureVerification.SignatureAlgorithm`, `PdfSignatureVerification.UsesWeakAlgorithm`, `PdfSignatureVerification.Warnings` | sign | openssl | unmapped | |
| sign.verify.subfilters | `adbe.pkcs7.detached`, `ETSI.CAdES.detached`, `ETSI.RFC3161`, `adbe.pkcs7.sha1`; CAdES signing-certificate attribute | `PdfSignature.SubFilter`, `PdfSignature.Filter` | sign | openssl | unmapped | |
| sign.verify.chain | Chain building from the caller's anchors: trusted, untrusted root, expired, not yet valid, incomplete, revoked, invalid | `PdfSignatureVerifyOptions.TrustAnchors`, `PdfSignatureVerification.Chain`, `PdfSignatureVerification.ChainElements`, `PdfSignatureVerification.SignerCertificate`, `PdfChainStatus.*`, `PdfChainElement.*` | sign | openssl | unmapped |  |
| sign.verify.extracerts | `ExtraCertificates` complete a chain the file lacks | `PdfSignatureVerifyOptions.ExtraCertificates` | sign | openssl | unmapped |  |
| sign.verify.systemstore | The system trust store only by explicit option | `PdfSignatureVerifyOptions.UseSystemTrustStore` | sign | invariant | unmapped | |
| sign.verify.time | Validation time: explicit, now, or automatic from the time-stamp, the claimed time and now; where it came from | `PdfSignatureVerifyOptions.ValidationTime`, `PdfSignatureVerifyOptions.TimePolicy`, `PdfSignatureVerification.ValidationTime`, `PdfSignatureVerification.ValidationTimeSource`, `PdfSignatureVerification.ClaimedSigningTime`, `PdfValidationTimePolicy.*`, `PdfValidationTimeSource.*` | sign | openssl+construction | unmapped | |
| sign.verify.keyusage | `RequireSigningKeyUsage`: digitalSignature or non-repudiation, and the extended key usages allowed | `PdfSignatureVerifyOptions.RequireSigningKeyUsage`, `PdfSignatureVerification.KeyUsage` | sign | openssl | unmapped | |
| sign.verify.revocation | Revocation only from a caller's callback; otherwise not checked | `PdfSignatureVerifyOptions.RevocationCheck`, `PdfSignatureVerification.Revocation`, `PdfRevocationStatus.*` | sign | construction | unmapped | |
| sign.verify.timestamp | An embedded RFC 3161 token: imprint, authority signature, its chain, the time | `PdfSignatureVerification.Timestamp`, `PdfTimestampResult.*` | sign | openssl | unmapped | |
| sign.verify.changes | Changes after signing, as advisory analysis: coverage, categories, allowed or not, later revisions; DocMDP levels 1 to 3 | `PdfSignatureVerifyOptions.AnalyzeModifications`, `PdfSignatureVerification.Coverage`, `PdfSignatureVerification.Changes`, `PdfSignatureVerification.HasLaterRevisions`, `PdfSignatureVerification.DocMdpPermission`, `PdfSignatureVerification.CoveredRevision`, `PdfSignatureCoverage.*`, `PdfSignatureChange.*`, `PdfChangeCategory.*` | sign | construction | unmapped | |
| sign.verify.attacks | The published attack classes (universal forgery, incremental saving, signature wrapping, shadow, evil annotation and signature-in-signature): data after the last `%%EOF`, a new `/Root`, indirect `/ByteRange` | `PdfSignatureVerification.IsValid` | sign | construction | unmapped | |
| sign.verify.valid | `IsValid` requires every check; weak algorithms and unchecked revocation are warnings | `PdfSignatureVerification.IsValid`, `PdfSignatureVerification.Signature` | sign | openssl | unmapped | |
| sign.sign.pades | PAdES baseline B-B signing as an incremental update; verifies with `openssl cms -verify` and the byte-range rules | `PdfDocument.Sign`, `PdfSigningOptions.Format`, `PdfSignatureFormat.*`, `PdfSigningResult.*` | sign | openssl | unmapped | |
| sign.sign.subfilter | `adbe.pkcs7.detached` signing, chosen by `SubFilter` | `PdfSigningOptions.SubFilter` | sign | openssl | unmapped |  |
| sign.sign.hash | `Hash` SHA-256, 384 and 512 for the digest and the signature | `PdfSigningOptions.Hash` | sign | openssl | unmapped |  |
| sign.sign.keys | Signing with an RSA or ECDSA certificate and chain; RSA PKCS#1 or PSS padding | `PdfSigningCredential.FromCertificate`, `PdfSigningCredential.Certificate`, `PdfSigningCredential.Chain`, `PdfSigningOptions.RsaPadding`, `PdfRsaPadding.*` | sign | openssl | unmapped | |
| sign.sign.external | An external signer receives the hash, the algorithm, the key type and the padding and returns the signature | `PdfSigningCredential.FromExternalSigner`, `PdfExternalSigner.*`, `PdfSignRequest.*`, `PdfSigningKeyType.*` | sign | openssl | unmapped | |
| sign.sign.timestamp | A time-stamp from the caller's callback is embedded; the request carries imprint, nonce and DER; a rejected time-stamp fails | `PdfSigningOptions.Timestamp`, `PdfTimestampCallback.*`, `PdfTimestampRequest.*`, `PdfSigningResult.HasTimestamp` | sign | openssl | unmapped | |
| sign.sign.dts | A document time-stamp as an incremental update, allowed at every certification level | `PdfDocument.AddDocumentTimestamp` | sign | openssl | unmapped |  |
| sign.sign.dts.field | `FieldName` of the time-stamp field | `PdfTimestampOptions.FieldName` | sign | readback | unmapped |  |
| sign.sign.dts.hash | `Hash` of the time-stamp imprint | `PdfTimestampOptions.Hash` | sign | openssl | unmapped |  |
| sign.sign.dts.reserve | `ContentsReserve` for the token | `PdfTimestampOptions.ContentsReserve` | sign | construction | unmapped |  |
| sign.sign.dts.page | `PageIndex` that carries the invisible widget | `PdfTimestampOptions.PageIndex` | sign | readback | unmapped |  |
| sign.sign.signername | `SignerName` written as `/Name` | `PdfSigningOptions.SignerName` | sign | readback+openssl | unmapped |  |
| sign.sign.reason | `Reason` | `PdfSigningOptions.Reason` | sign | readback | unmapped |  |
| sign.sign.location | `Location` | `PdfSigningOptions.Location` | sign | readback | unmapped |  |
| sign.sign.contact | `ContactInfo` | `PdfSigningOptions.ContactInfo` | sign | readback | unmapped |  |
| sign.sign.time | `SigningTime` written as `/M` and as the signed attribute, never the clock | `PdfSigningOptions.SigningTime` | sign | readback+openssl | unmapped |  |
| sign.sign.fieldname | `FieldName` of a new field or of an existing empty signature field | `PdfSigningOptions.FieldName` | sign | readback | unmapped |  |
| sign.sign.certify | Certification (DocMDP) levels 1 to 3, first signature only; breaking a P=1 certification refused unless allowed | `PdfSigningOptions.Certify`, `PdfSigningOptions.AllowBreakingCertification`, `PdfCertificationLevel.*` | sign | readback+openssl | unmapped | |
| sign.sign.locks | Field locks: all, include, exclude, with the permission | `PdfSigningOptions.FieldLock`, `PdfSignatureLock.*`, `PdfLockAction.*` | sign | readback | unmapped | |
| sign.sign.visible.page | `PageIndex` of a visible signature | `PdfSigningOptions.PageIndex` | sign | readback | unmapped |  |
| sign.sign.visible.rect | `Rectangle` of the widget; absent means an invisible signature | `PdfSigningOptions.Rectangle` | sign | readback+pdfium | unmapped |  |
| sign.sign.visible.lines | `Appearance.Lines` text lines in the box | `PdfSigningOptions.Appearance`, `PdfSignatureAppearance.Lines` | sign | readback+pdfium | unmapped |  |
| sign.sign.visible.fontsize | `Appearance.FontSize` | `PdfSignatureAppearance.FontSize` | sign | readback+pdfium | unmapped |  |
| sign.sign.visible.border | `Appearance.Border` | `PdfSignatureAppearance.Border` | sign | readback+pdfium | unmapped |  |
| sign.sign.visible.image | `Appearance.Image` a created image in the box | `PdfSignatureAppearance.Image` | sign | readback+pdfium | unmapped |  |
| sign.sign.reserve | Space for `/Contents`: the reserve, the used size, and a too-small reserve reported with the size needed | `PdfSigningOptions.ContentsReserve`, `PdfSigningException.*`, `PdfSigningError.*` | sign | construction | unmapped | |
| sign.sign.errors | No private key, unsupported algorithm, failing signer, rejected time-stamp, bad field, certification not first, document already used, bad hole, no page | `PdfSigningError.*`, `PdfSigningException.*` | sign | construction | unmapped | |
| sign.sign.path | Signing to a path equals signing to a stream | `PdfDocument.Sign` | - | - | api-shape-only | File-path overload of the stream form; identical bytes, judged by the stream rows. |
| sign.twophase.placeholder | Write the update with a zero-filled `/Contents` hole and report the offsets, digest and reserve | `PdfDocument.AddSignaturePlaceholder`, `PdfSignaturePlaceholder.FieldName`, `PdfSignaturePlaceholder.HoleStart`, `PdfSignaturePlaceholder.HoleEnd`, `PdfSignaturePlaceholder.ContentsReserve`, `PdfSignaturePlaceholder.SignedLength`, `PdfSignaturePlaceholder.HashAlgorithm`, `PdfSignaturePlaceholder.Digest` | sign | construction+openssl | unmapped | |
| sign.twophase.fill | Fill a hole with a CMS the caller built; a non-zero hole is refused; digest of a hole needs only the offsets | `PdfSignaturePlaceholder.Fill`, `PdfSignatureHole.Fill`, `PdfSignatureHole.ComputeDigest` | sign | openssl | unmapped | |
| sign.twophase.path | Placeholder and fill by path equal their stream forms | `PdfDocument.AddSignaturePlaceholder`, `PdfSignaturePlaceholder.Fill`, `PdfSignatureHole.Fill` | - | - | api-shape-only | File-path overloads of the stream forms; identical bytes, judged by the stream rows. |
| sign.encrypted | `/Contents` of a signature dictionary is never encrypted on write | `PdfDocument.Sign` | sign | qpdf+openssl | unmapped | |
| sign.once | A document instance signs once; a zero-page document cannot get a visible signature field | `PdfDocument.Sign` | sign | construction | unmapped | |

## pdfa: PDF/A check, save and conversion

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| pdfa.check | Check a document against the profile and list each violation with object, page, clause and message | `PdfDocument.CheckPdfA`, `PdfAViolation.*` | pdfa | verapdf | unmapped | |
| pdfa.options.part | `Part` 2 or 3 | `PdfAOptions.Part`, `PdfAPart.*` | pdfa | verapdf | unmapped |  |
| pdfa.options.conformance | `Conformance` B, U or A | `PdfAOptions.Conformance`, `PdfAConformance.*` | pdfa | verapdf | unmapped |  |
| pdfa.options.libraryfonts | `EmbedLibraryFonts` embeds Liberation for the standard fonts the writer added | `PdfAOptions.EmbedLibraryFonts` | pdfa | verapdf | unmapped |  |
| pdfa.options.substitutefonts | `EmbedSubstituteFonts` embeds stand-ins for non-embedded fonts | `PdfAOptions.EmbedSubstituteFonts` | pdfa | verapdf | unmapped |  |
| pdfa.options.language | `Language` for files that have none | `PdfAOptions.Language` | pdfa | verapdf | unmapped |  |
| pdfa.prepare | Repair what needs no judgement (sRGB intent profile, XMP from Info, print flag, appearances, Liberation for standard fonts) and report what remains | `PdfDocument.PreparePdfA` | pdfa | verapdf | unmapped | |
| pdfa.save | A full save with a PDF/A profile writes a conforming file or refuses with every violation | `PdfSaveOptions.PdfA`, `PdfAException.*` | pdfa | verapdf | unmapped | |
| pdfa.level-a | Level A saves need tags, language and Unicode for every font; combined with PDF/UA-1 in one file | `PdfAOptions.Conformance`, `PdfAConformance.A` | pdfa | verapdf | unmapped | |
| pdfa.xmp | The identification written to XMP: part and conformance | `XmpMetadata.PdfAPart`, `XmpMetadata.PdfAConformance` | pdfa | verapdf+readback | unmapped | |
| pdfa.nodrop | A conformance save never drops content: an unreadable stream or missing object is a violation naming it | `PdfDocument.CheckPdfA`, `PdfAViolation.ObjectNumber` | pdfa | verapdf | unmapped | |
| pdfa.metadata | The profile name | `PdfAOptions.Name` | pdfa | spec | unmapped | |

## convert: converting existing files to PDF/A

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| convert.document | Convert an arbitrary file to PDF/A-2 or 3, B or U, with fonts embedded, intent, XMP, forbidden features removed or flattened and device colour brought under the intent; output passes veraPDF | `PdfDocument.ConvertToPdfA`, `PdfAConverter.Convert`, `PdfAConversionResult.*` | convert | verapdf | unmapped | |
| convert.options.conformance | `Conformance` B or U (A refused) and `Part` 2 or 3 | `PdfAConversionOptions.Conformance`, `PdfAConversionOptions.Part`, `PdfAConformance.*`, `PdfAPart.*` | convert | verapdf | unmapped |  |
| convert.options.substitute | `EmbedSubstituteFonts` embeds stand-ins for non-embedded fonts | `PdfAConversionOptions.EmbedSubstituteFonts` | convert | verapdf | unmapped |  |
| convert.options.unknownfonts | `SubstituteUnknownFonts` gives unknown fonts a sans, serif or mono stand-in | `PdfAConversionOptions.SubstituteUnknownFonts` | convert | verapdf | unmapped |  |
| convert.options.fontprovider | `FontProvider` supplies the faces | `PdfAConversionOptions.FontProvider` | convert | verapdf | unmapped |  |
| convert.options.forbidden | `RemoveForbiddenFeatures` removes or flattens what PDF/A forbids; off refuses instead | `PdfAConversionOptions.RemoveForbiddenFeatures` | convert | verapdf | unmapped |  |
| convert.options.id | `DocumentId` makes the output reproducible | `PdfAConversionOptions.DocumentId` | convert | invariant | unmapped |  |
| convert.options.language | `Language` for files that have none | `PdfAConversionOptions.Language` | convert | verapdf | unmapped |  |
| convert.options.password | `Password` for an encrypted input | `PdfAConversionOptions.Password` | convert | verapdf | unmapped |  |
| convert.changes | The change list says what was done, with kind and count | `PdfAChange.*`, `PdfAChangeKind.*`, `PdfAConversionResult.Changes`, `PdfAConversionResult.Warnings`, `PdfAConversionResult.Profile` | convert | readback | unmapped | |
| convert.refuse | Files that cannot be converted are refused with every reason and nothing is written | `PdfAException.Violations` | convert | verapdf+construction | unmapped | |
| convert.path | Conversion between paths equals conversion between streams | `PdfAConverter.Convert`, `PdfDocument.ConvertToPdfA` | - | - | api-shape-only | Path overloads of the stream forms; the same bytes, judged by the stream rows. |

## pdfua: PDF/UA check and save

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| pdfua.check | Check ISO 14289-1 and list each violation with object, page, part, checkpoint, clause and message | `PdfDocument.CheckPdfUA`, `PdfUAViolation.*`, `PdfUAPart.Part1` | pdfua | verapdf | unmapped | |
| pdfua.check.part2 | Check ISO 14289-2 (PDF 2.0, structure namespaces, structure destinations) | `PdfUAPart.*` | pdfua | verapdf | unmapped | |
| pdfua.prepare | Repair what needs no judgement: language, display of the title, XMP identification | `PdfDocument.PreparePdfUA`, `PdfUAOptions.Language`, `PdfUAOptions.Part` | pdfua | verapdf | unmapped | |
| pdfua.save | A save with PDF/UA writes a conforming file or refuses with the violations: title, alt text, untagged content, tables without header cells, skipped heading levels | `PdfSaveOptions.PdfUA`, `PdfUAException.*` | pdfua | verapdf | unmapped | |
| pdfua.fonts.library | `EmbedLibraryFonts` under PDF/UA | `PdfUAOptions.EmbedLibraryFonts` | pdfua | verapdf | unmapped |  |
| pdfua.fonts.substitute | `EmbedSubstituteFonts` under PDF/UA, widths kept | `PdfUAOptions.EmbedSubstituteFonts` | pdfua | verapdf | unmapped |  |
| pdfua.notdef | Invisible `.notdef` text removed on request; visible `.notdef` text is a violation | `PdfUAOptions.RemoveInvisibleNotdefText` | pdfua | verapdf | unmapped | |
| pdfua.headers | Header cells and scope in tables (checkpoint 7.5) | `PdfDocument.CheckPdfUA` | pdfua | verapdf | unmapped | |
| pdfua.xmp | XMP `pdfuaid` part and revision | `XmpMetadata.PdfUAPart`, `XmpMetadata.PdfUARevision` | pdfua | verapdf+readback | unmapped | |

## tagging: adding structure to an untagged file

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| tagging.happy | Tag a document from extraction text with a role per block: headings, paragraphs, list items, tables, figures with alt text, artifacts | `PdfDocument.Tag`, `PdfTaggingResult.*`, `PdfBlockRole.*`, `PdfBlockKind.*`, `PdfTagBlock.*` | tagging | readback+verapdf+qpdf | unmapped | |
| tagging.plan | Build a plan from the happy-path rules and apply it later; or start from an empty plan | `PdfDocument.PlanTagging`, `PdfDocument.CreateTaggingPlan`, `PdfDocument.ApplyTagging`, `PdfTaggingPlan.Warnings` | tagging | readback+verapdf | unmapped | |
| tagging.plan.elements | A tree of elements in reading order: role, children, actual text, alt, language, scope, spans, parent | `PdfTaggingPlan.Add`, `PdfTagElement.*`, `PdfTagRole.*`, `PdfTagScope.*` | tagging | readback+qpdf | unmapped | |
| tagging.plan.document | The plan's document title and language | `PdfTaggingPlan.Title`, `PdfTaggingPlan.Language` | tagging | readback | unmapped | |
| tagging.content | Content references: a block, a range of lines, words, a table cell, graphics in a rectangle, an annotation | `PdfTagContent.*` | tagging | readback+qpdf | unmapped | |
| tagging.artifacts | Anything not referenced becomes an artifact; headers and footers as pagination artifacts; explicit artifacts with a kind | `PdfTaggingPlan.Artifact`, `PdfTaggingPlan.ArtifactHeadersAndFooters`, `PdfArtifactKind.*` | tagging | readback+verapdf | unmapped | |
| tagging.options.splitblocks | `SplitListBlocks` splits a list block at each item | `PdfTagOptions.SplitListBlocks` | tagging | readback+qpdf | unmapped |  |
| tagging.options.splitlabels | `SplitListLabels` makes the leading bullet or number a label | `PdfTagOptions.SplitListLabels` | tagging | readback+qpdf | unmapped |  |
| tagging.options.islistlabel | `IsListLabel` recognises labels | `PdfTagOptions.IsListLabel` | tagging | readback | unmapped |  |
| tagging.options.headerrows | `TableHeaderRows` | `PdfTagOptions.TableHeaderRows` | tagging | readback+verapdf | unmapped |  |
| tagging.options.headercolumns | `TableHeaderColumns` | `PdfTagOptions.TableHeaderColumns` | tagging | readback+verapdf | unmapped |  |
| tagging.options.rowscope | `HeaderRowScope` | `PdfTagOptions.HeaderRowScope` | tagging | readback | unmapped |  |
| tagging.options.columnscope | `HeaderColumnScope` | `PdfTagOptions.HeaderColumnScope` | tagging | readback | unmapped |  |
| tagging.options.furniture | Keep headers and footers instead of making them artifacts | `PdfTagOptions.KeepHeadersAndFooters` | tagging | readback | unmapped | |
| tagging.options.taglinks | `TagLinks` makes `Link` elements with an object reference | `PdfTagOptions.TagLinks` | tagging | readback+verapdf | unmapped |  |
| tagging.options.tagannotations | `TagAnnotations` for annotations other than links | `PdfTagOptions.TagAnnotations` | tagging | readback+verapdf | unmapped |  |
| tagging.options.figures | Figures by page, rectangle and alt text | `PdfTagOptions.Figures`, `PdfTagFigure.*` | tagging | readback | unmapped | |
| tagging.options.title | `Title` of the result | `PdfTagOptions.Title` | tagging | readback | unmapped |  |
| tagging.options.language | `Language` of the result | `PdfTagOptions.Language` | tagging | readback | unmapped |  |
| tagging.options.customize | `Customize` edits each element | `PdfTagOptions.Customize` | tagging | readback | unmapped |  |
| tagging.rewrite | Visible output is unchanged: only marked-content operators are inserted, text operators split at glyph boundaries without moving glyphs; sequences close at `q`, `Q`, `BT`, `ET` and existing marked content; forms wrapped or copied | `PdfDocument.ApplyTagging` | tagging | readback+recorder+mutool | unmapped | |
| tagging.links | A link annotation without `/Contents` gets one from the element's alt or its words | `PdfTagElement.Alt` | tagging | readback+verapdf | unmapped | |
| tagging.refuse | Refusals with a reason: already tagged, foreign content, duplicate content, impossible nesting, changed or unreadable content | `PdfTaggingException.*`, `PdfTaggingFailure.*` | tagging | construction | unmapped | |
| tagging.artifacts.graphics | Mark untagged graphics as artifacts and report what was wrapped | `PdfDocument.ArtifactUntaggedGraphics`, `PdfArtifactResult.*`, `PdfArtifactPageResult.*` | tagging | readback+verapdf | unmapped | |

## structure: reading and editing the structure tree

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| structure.read | The typed tree: children, element count, elements in order, role map, diagnostics, staleness | `PdfDocument.StructureTree`, `PdfStructureTree.Document`, `PdfStructureTree.Children`, `PdfStructureTree.ElementCount`, `PdfStructureTree.Elements`, `PdfStructureTree.RoleMap`, `PdfStructureTree.Diagnostics`, `PdfStructureTree.IsStale` | structure | qpdf+mutool | unmapped | |
| structure.node | A node: type, standard type through the role map, id, title, language, alt, actual text, expansion, scope, spans, list numbering, headers, attributes, page, dictionary | `PdfStructureNode.Dictionary`, `PdfStructureNode.Type`, `PdfStructureNode.StandardType`, `PdfStructureNode.Id`, `PdfStructureNode.Title`, `PdfStructureNode.Language`, `PdfStructureNode.Alt`, `PdfStructureNode.ActualText`, `PdfStructureNode.Expansion`, `PdfStructureNode.Scope`, `PdfStructureNode.ColSpan`, `PdfStructureNode.RowSpan`, `PdfStructureNode.ListNumbering`, `PdfStructureNode.Headers`, `PdfStructureNode.Attributes`, `PdfStructureNode.PageIndex`, `PdfStructureNode.Children`, `PdfStructureNode.GetAttribute`, `PdfStructureNode.GetText` | structure | qpdf+mutool | unmapped | |
| structure.items | Items of the tree: parent, tree, index, page, removed; marked-content and object references | `PdfStructureItem.Parent`, `PdfStructureItem.Tree`, `PdfStructureItem.Index`, `PdfStructureItem.PageIndex`, `PdfStructureItem.IsRemoved`, `PdfMarkedContentReference.*`, `PdfObjectReference.*` | structure | qpdf | unmapped | |
| structure.edit.type | Set an element's type by role or by name; add role-map entries | `PdfStructureNode.SetType`, `PdfStructureTree.MapRole` | structure | readback+qpdf | unmapped | |
| structure.edit.properties | Set alt, language, title, actual text, expansion, scope, spans, list numbering and any attribute | `PdfStructureNode.SetAttribute` | structure | readback+qpdf | unmapped | |
| structure.edit.move | Move an item to another parent and index; remove it by unwrapping its children or turning its content into artifacts | `PdfStructureItem.MoveTo`, `PdfStructureItem.Remove`, `PdfStructureRemoval.*` | structure | readback+qpdf | unmapped | |
| structure.edit.wrap | Insert a child; wrap a run of children in a new element | `PdfStructureNode.InsertChild`, `PdfStructureNode.WrapChildren`, `PdfStructureTree.WrapChildren` | structure | readback+qpdf | unmapped | |
| structure.edit.parenttree | The ParentTree is flattened to one leaf on the first edit and left alone when the tree is only read | `PdfDocument.RefreshStructureTree` | structure | qpdf | unmapped | |
| structure.damaged | Cycles, a wrong `/P`, missing or duplicate MCIDs read with diagnostics | `PdfStructureTree.Diagnostics` | structure | construction | unmapped | |
| structure.missing | Marked content in the pages that no element refers to | `PdfStructureTree.FindMissingContent` | structure | construction | unmapped | |
| structure.remove | Remove all tags: marked-content sequences dropped or turned into plain `BMC`; sequences with actual text keep it; artifacts kept or removed; dry run; shared forms edited once | `PdfDocument.RemoveTags`, `PdfRemoveTagsOptions.*`, `PdfMarkedContentRemoval.*` | structure | readback+qpdf+mutool | unmapped | |
| structure.remove.result | What the removal did: streams changed, sequences, artifact sequences, actual text kept, struct parents, mark info and tree removed, warnings | `PdfRemoveTagsResult.*` | structure | readback | unmapped | |
| structure.istagged | Whether a file is tagged in any way: mark info, structure tree, marked content | `PdfDocument.IsTagged` | structure | qpdf | unmapped | |

## layoutdoc: composing documents, pages, options and output (Layout and Layout.Core)

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| layoutdoc.compose | Compose a document from a description: pages with header, content and footer; the output reads back with its pages, sizes and text | `LayoutDocument.Compose`, `LayoutDocument.Pages`, `DocumentComposer.Page`, `PageComposer.Content`, `PageComposer.Header`, `PageComposer.Footer`, `LayoutPage.Content`, `LayoutPage.Header`, `LayoutPage.Footer` | layout | readback+pdftotext+mutool | unmapped | |
| layoutdoc.compose.extension | Compose is also offered as a static on the PDF document type | `PdfDocumentLayoutExtensions.Compose` | - | - | api-shape-only | Extension spelling of `LayoutDocument.Compose`; the same result, judged by layoutdoc.compose. |
| layoutdoc.output.bytes | Render to bytes, to a stream and to a path; to a new PDF document in memory; into an existing document or writer, returning the page count | `LayoutDocument.ToBytes`, `LayoutDocument.ToPdfDocument`, `LayoutDocument.Save`, `LayoutDocument.Render` | layout | readback+qpdf+mutool | unmapped | |
| layoutdoc.output.save | Save with the core save options (PDF/A, PDF/UA, encryption, object streams) and writer options (compression, document id, xref format, version) | `LayoutDocument.Save`, `LayoutDocument.ToBytes` | layout | readback+qpdf+verapdf | unmapped | |
| layoutdoc.output.deterministic | Identical input and a fixed document id give identical bytes; no system fonts and no clock | `LayoutDocument.ToBytes` | layout | invariant | unmapped | |
| layoutdoc.output.streaming | Pages are written as they are laid out; memory is independent of the page count beyond bookkeeping | `LayoutDocument.Render` | safety | invariant | unmapped | |
| layoutdoc.metadata | Title, author, subject and keywords (a list or one string) on the composer and on the document, written to Info and XMP | `DocumentComposer.Title`, `DocumentComposer.Author`, `DocumentComposer.Subject`, `DocumentComposer.Keywords`, `LayoutDocument.Title`, `LayoutDocument.Author`, `LayoutDocument.Subject`, `LayoutDocument.Keywords`, `LayoutDocument.SetKeywords` | layout | readback+qpdf | unmapped | |
| layoutdoc.language | Document language and its inheritance to pages and elements | `DocumentComposer.Language`, `LayoutDocument.Language` | layout | readback | unmapped | |
| layoutdoc.direction | Document and page direction: left to right and right to left mirror rows, columns, table columns, start and end alignment and padding | `DocumentComposer.Direction`, `DocumentComposer.RightToLeft`, `PageComposer.Direction`, `PageComposer.RightToLeft`, `LayoutDocument.Direction`, `LayoutPage.Direction`, `LayoutDirection.*` | layout | readback+pdftotext | unmapped | |
| layoutdoc.viewerprefs | Viewer preferences on the document | `DocumentComposer.ViewerPreferences`, `LayoutDocument.ViewerPreferences` | layout | readback+qpdf | unmapped | |
| layoutdoc.debug | Debug mode draws element boxes and names | `DocumentComposer.Debug`, `LayoutOptions.Debug` | layout | recorder | unmapped | |
| layoutdoc.options | Layout options as a whole: tagging, max pages, widows and orphans, line breaking, Knuth–Plass, fonts, palette, table of contents | `LayoutDocument.Options`, `LayoutOptions.Tagged`, `LayoutOptions.MaxPages`, `LayoutOptions.Widows`, `LayoutOptions.Orphans`, `LayoutOptions.LineBreakMode`, `LayoutOptions.KnuthPlass`, `LayoutOptions.Fonts`, `LayoutOptions.ColorPalette`, `LayoutOptions.TableOfContents` | layout | readback | unmapped | |
| layoutdoc.tagged | `Tagged` false writes no structure; on by default | `DocumentComposer.Tagged` | layout | readback+qpdf | unmapped | |
| layoutdoc.maxpages | The page limit raises a layout error naming the limit | `DocumentComposer.MaxPages` | layout | construction | unmapped | |
| layoutdoc.widows | Widows and orphans default 2 and 2; other values move whole paragraphs | `DocumentComposer.WidowsAndOrphans` | layout | recorder+pdftotext | unmapped | |
| layoutdoc.linebreaking | Greedy line breaking or Knuth–Plass for the document | `DocumentComposer.LineBreaking`, `LineBreakMode.*` | layout | recorder | unmapped | |
| layoutdoc.defaulttextstyle | The document's default text style: families, italic, strike, underline, kerning, ligatures, letter spacing, line height, font features | `DocumentComposer.DefaultTextStyle`, `PageComposer.DefaultTextStyle`, `DefaultTextStyleDescriptor.*` | layout | recorder+pdftotext | unmapped | |
| layoutdoc.fonts | Fonts the document uses | `DocumentComposer.Fonts` | layout | readback | unmapped | |
| layoutdoc.diagnostics | Notes the layout made (keep-together overflow, unsettled table of contents), with the element path | `LayoutDocument.Diagnostics`, `LayoutDiagnostic.*` | layout | construction | unmapped | |
| layoutdoc.error.layout | An element that cannot fit raises a layout error with its path, the space available and the space requested | `PdfLayoutException.*` | layout | construction | unmapped | |
| layoutdoc.error.fontnotregistered | Layout.Core without a registered font raises a specific error naming the requested families and the default | `PdfFontNotRegisteredException.*` | layout | construction | unmapped | |
| layoutdoc.page.size | Page sizes A0 to A6, B4, B5, Letter, Legal, Tabloid, Executive and custom sizes; orientation | `PageComposer.Size`, `PageComposer.Portrait`, `PageComposer.Landscape`, `PageSize.*`, `LayoutPage.Size`, `LayoutPage.Orientation`, `PageOrientation.*` | layout | readback+mutool | unmapped | |
| layoutdoc.page.margin | Page margins as one, two or four values | `PageComposer.Margin`, `LayoutPage.Margin`, `Insets.*` | layout | readback+recorder | unmapped | |
| layoutdoc.page.headers | Header and footer for every page, the first page and even pages; background and foreground layers | `PageComposer.FirstPageHeader`, `PageComposer.FirstPageFooter`, `PageComposer.EvenPageHeader`, `PageComposer.EvenPageFooter`, `PageComposer.Background`, `PageComposer.Foreground`, `LayoutPage.FirstHeader`, `LayoutPage.FirstFooter`, `LayoutPage.EvenHeader`, `LayoutPage.EvenFooter`, `LayoutPage.Background`, `LayoutPage.Foreground` | layout | readback+recorder | unmapped | |
| layoutdoc.page.sections | Sections: page size, orientation, headers and numbering per section; page labels written only where numbering does not continue | `PageComposer.StartNumber`, `PageComposer.NumberStyle`, `PageComposer.LabelPrefix`, `LayoutPage.StartNumber`, `LayoutPage.NumberStyle`, `LayoutPage.LabelPrefix`, `NumberingStyle.*` | layout | readback+qpdf | unmapped | |
| layoutdoc.page.print | Print setup: bleed, slug, per-side margins, marks, box colours, art and crop boxes, bleed background | `DocumentComposer.Print`, `PageComposer.Print`, `LayoutDocument.Print`, `LayoutPage.Print`, `PrintSetup.*` | layout | readback+invariant | unmapped | |
| layoutdoc.units | Points with millimetre, centimetre and inch helpers | `Units.Cm`, `Units.Inch`, `Units.Mm` | layout | spec | unmapped | |
| layoutdoc.units.extension | The same helpers as extensions on numbers | `UnitExtensions.Cm`, `UnitExtensions.Inch`, `UnitExtensions.Mm` | - | - | api-shape-only | Extension spelling of the `Units` helpers; same values, judged by layoutdoc.units. |
| layoutdoc.colors | Colours from RGB, bytes, hex and grey levels; named colours; palettes | `LayoutColor.*`, `Colors.*`, `ColorPalette.*` | layout | spec+recorder | unmapped | |
| layoutdoc.components | Reusable components built from slots, composed into pages | `IComponent.Compose`, `Component.Compose`, `Slot.Component`, `Slot.Element`, `Slot.Content` | - | - | api-shape-only | A user code hook for building a tree; the tree it builds is judged by the element rows, so no case distinguishes the hook. |

## layoutbox: the box model, sizing and transforms

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| layoutbox.padding | Padding on all sides, and horizontal and vertical | `Slot.Padding`, `Box.Padding` | layout | recorder | unmapped |  |
| layoutbox.padding.sides | Padding top, bottom, left and right | `Slot.PaddingTop`, `Slot.PaddingBottom`, `Slot.PaddingLeft`, `Slot.PaddingRight` | layout | recorder | unmapped |  |
| layoutbox.padding.logical | Padding at the start and end, flipping with direction | `Slot.PaddingStart`, `Slot.PaddingEnd`, `Box.PaddingStart`, `Box.PaddingEnd` | layout | recorder | unmapped |  |
| layoutbox.margin | Margin on all sides, and horizontal and vertical | `Slot.Margin`, `Box.Margin` | layout | recorder | unmapped |  |
| layoutbox.margin.sides | Margin top, bottom, left and right | `Slot.MarginTop`, `Slot.MarginBottom`, `Slot.MarginLeft`, `Slot.MarginRight` | layout | recorder | unmapped |  |
| layoutbox.margin.logical | Margin at the start and end, flipping with direction | `Slot.MarginStart`, `Slot.MarginEnd`, `Box.MarginStart`, `Box.MarginEnd` | layout | recorder | unmapped |  |
| layoutbox.border | A border on all sides: width, colour | `Slot.Border`, `Border.*`, `Box.SetBorders` | layout | recorder+pdfium | unmapped |  |
| layoutbox.border.sides | Borders top, bottom, left and right | `Slot.BorderTop`, `Slot.BorderBottom`, `Slot.BorderLeft`, `Slot.BorderRight`, `Box.BorderTop`, `Box.BorderBottom`, `Box.BorderLeft`, `Box.BorderRight` | layout | recorder+pdfium | unmapped |  |
| layoutbox.border.logical | Borders at the start and end, flipping with direction | `Slot.BorderStart`, `Slot.BorderEnd`, `Box.BorderStart`, `Box.BorderEnd` | layout | recorder+pdfium | unmapped |  |
| layoutbox.border.style | Solid, dashed and dotted | `BorderStyle.*` | layout | recorder+pdfium | unmapped |  |
| layoutbox.background | Background colour and gradient; the gradient replaces the colour and is clipped to rounded corners | `Slot.Background`, `Box.Background`, `Box.BackgroundGradient` | layout | recorder+pdfium | unmapped | |
| layoutbox.gradient | Linear, horizontal, vertical and circular gradients: angle, stops, centre, extent | `LayoutGradient.*`, `LayoutGradientStop.*`, `RadialExtent.*` | layout | recorder+pdfium | unmapped | |
| layoutbox.rounded | Rounded corners | `Slot.Rounded`, `Box.CornerRadius` | layout | recorder+pdfium | unmapped | |
| layoutbox.opacity | Opacity fades the box and its background, not the content | `Slot.Opacity`, `Box.Opacity` | layout | recorder+pdfium | unmapped | |
| layoutbox.size.width | Fixed width | `Slot.Width`, `Box.Width` | layout | recorder | unmapped |  |
| layoutbox.size.height | Fixed height | `Slot.Height`, `Box.Height` | layout | recorder | unmapped |  |
| layoutbox.size.min | Minimum width and height | `Slot.MinWidth`, `Slot.MinHeight`, `Box.MinWidth`, `Box.MinHeight` | layout | recorder | unmapped |  |
| layoutbox.size.max | Maximum width and height | `Slot.MaxWidth`, `Slot.MaxHeight`, `Box.MaxWidth`, `Box.MaxHeight` | layout | recorder | unmapped |  |
| layoutbox.aspect | Aspect ratio | `Slot.AspectRatio`, `Box.AspectRatio` | layout | recorder | unmapped | |
| layoutbox.expand | Expand to the height offered | `Slot.ExpandHeight`, `Box.ExpandHeight` | layout | recorder | unmapped | |
| layoutbox.align.horizontal | Left, centre, right, start and end | `Slot.AlignLeft`, `Slot.AlignCenter`, `Slot.AlignRight`, `Slot.AlignStart`, `Slot.AlignEnd`, `Box.HorizontalAlignment`, `HorizontalAlignment.*` | layout | recorder | unmapped |  |
| layoutbox.align.vertical | Top, middle and bottom | `Slot.AlignTop`, `Slot.AlignMiddle`, `Slot.AlignBottom`, `Box.VerticalAlignment`, `VerticalAlignment.*` | layout | recorder | unmapped |  |
| layoutbox.direction | A slot's direction override: left to right and right to left | `Slot.Direction`, `Slot.LeftToRight`, `Slot.RightToLeft`, `Element.Direction` | layout | recorder+pdftotext | unmapped | |
| layoutbox.rotate | Rotate by an angle about the box; the child is offered the page height as width at 90 degrees | `Slot.Rotate`, `Rotate.*` | layout | recorder | unmapped | |
| layoutbox.scale | Scale by one factor or two; translate | `Slot.Scale`, `Slot.Translate`, `Scale.*`, `Translate.*` | layout | recorder | unmapped | |
| layoutbox.scaletofit | Scale an element down to fit the space, with a minimum scale | `Slot.ScaleToFit`, `ScaleToFit.*` | layout | recorder | unmapped | |
| layoutbox.shrink | A wrapper no larger than its content | `Slot.Shrink`, `Shrink.*` | layout | recorder | unmapped | |
| layoutbox.unconstrained | Lay out as if space were unlimited, reserving nothing or the offered space | `Slot.Unconstrained`, `Unconstrained.*`, `UnconstrainedSpace.*` | layout | recorder | unmapped | |
| layoutbox.single | Wrappers around one child share its measure and placement | `SingleChildElement.*`, `Element.Name`, `Slot.Name` | layout | recorder | unmapped | |
| layoutbox.insets | Insets from one value, symmetric values and four sides | `Insets.*` | layout | spec | unmapped | |
| layoutbox.showif | `ShowIf` with a value or a per-page predicate; omitted content takes no space and writes no structure | `Slot.ShowIf`, `ShowIf.*`, `PagePosition.*` | layout | recorder+readback | unmapped | |
| layoutbox.showonce | `ShowOnce` and `SkipOnce` on repeated headers, footers and table rows | `Slot.ShowOnce`, `Slot.SkipOnce`, `ShowOnce.*`, `SkipOnce.*` | layout | recorder+readback | unmapped | |

## layoutflow: columns, rows, layers, lists and page breaks

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| layoutflow.column | Vertical stacks with spacing and item alignment; items split across pages | `Slot.Column`, `ColumnDescriptor.*`, `Column.*` | layout | recorder+pdftotext | unmapped | |
| layoutflow.row | Horizontal rows of constant, relative and automatic items with spacing and vertical alignment; compact rows | `Slot.Row`, `RowDescriptor.*`, `Row.*`, `RowItem.*`, `RowItemWidth.*` | layout | recorder | unmapped | |
| layoutflow.layers | Layers on top of each other, one primary that sizes the group; overflow of the others is cut with a note | `Slot.Layers`, `LayersDescriptor.*`, `Layers.*` | layout | recorder | unmapped | |
| layoutflow.spacer | Empty space with a height and an optional width | `Slot.Spacer`, `Spacer.*` | layout | recorder | unmapped | |
| layoutflow.pagebreak | An explicit page break; inside header rows it is dropped | `Slot.PageBreak`, `PageBreak.*` | layout | recorder+mutool | unmapped | |
| layoutflow.keeptogether | Keep an element on one page; an element taller than a page splits with a note | `Slot.KeepTogether`, `KeepTogether.*` | layout | recorder+mutool | unmapped | |
| layoutflow.keepwithnext | Keep an element with the next; headings never end a page | `Slot.KeepWithNext`, `Element.KeepWithNext` | layout | recorder+mutool | unmapped | |
| layoutflow.ensurespace | Ensure a minimum height remains or start a new page | `Slot.EnsureSpace`, `EnsureSpace.*` | layout | recorder | unmapped | |
| layoutflow.list | Bulleted and numbered lists: bullet text, number style, start, suffix, marker format, font, size, colour, width and gap, spacing, nesting, custom markers | `Slot.List`, `ListDescriptor.*`, `ItemList.*`, `ListItem.*`, `ListKind.*` | layout | recorder+pdftotext | unmapped | |
| layoutflow.multicolumn | Multi-column flow: count, gap, rules, spacing, balanced or sequential fill, column breaks, the column limit | `Slot.MultiColumn`, `MultiColumnDescriptor.*`, `MultiColumn.*`, `ColumnFill.*`, `ColumnBreak.*` | layout | recorder+pdftotext | unmapped | |
| layoutflow.canvas | A canvas element drawn with the content builder in a box of a given height and width | `Slot.Canvas`, `Canvas.*`, `CanvasSurface.Builder`, `CanvasSurface.Width`, `CanvasSurface.Height` | layout | recorder+pdfium | unmapped | |
| layoutflow.aside | Aside and footnote wrappers | `Slot.Aside`, `Slot.Footnote` | layout | readback | unmapped | |
| layoutflow.paginate | Pagination core: break opportunities, rule precedence, repeated content; every element placed exactly once, nothing outside its box | `Element.Name` | layout | invariant+recorder | unmapped | |

## layouttext: paragraphs, spans, fonts, shaping and line breaking

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| layouttext.text | Text from a string or a composed block: content, size, weight, italic, colour, palette, line spacing, alignment | `Slot.Text`, `Text.Content`, `Text.Size`, `Text.Weight`, `Text.Italic`, `Text.Color`, `Text.Palette`, `Text.LineSpacing`, `Text.Alignment`, `Text.FontName`, `TextFormatDescriptor.Bold`, `TextFormatDescriptor.FontColor`, `TextFormatDescriptor.FontSize`, `TextFormatDescriptor.Palette`, `TextFormatDescriptor.Weight`, `TextAlignment.*` | layout | recorder+pdftotext | unmapped | |
| layouttext.align | Left, centre, right, start, end and justify | `TextDescriptor.AlignLeft`, `TextDescriptor.AlignCenter`, `TextDescriptor.AlignRight`, `TextDescriptor.AlignStart`, `TextDescriptor.AlignEnd`, `TextDescriptor.Justify`, `Text.Justify` | layout | recorder+pdftotext | unmapped | |
| layouttext.indent | First-line indent | `TextDescriptor.FirstLineIndent`, `Text.FirstLineIndent` | layout | recorder | unmapped | |
| layouttext.lineheight | Line height in em | `TextDescriptor.LineHeight` | layout | recorder | unmapped | |
| layouttext.decoration | Underline and strike from the font's tables | `TextDescriptor.Underline`, `TextDescriptor.Strike`, `TextSpanDescriptor.Underline`, `TextSpanDescriptor.Strike` | layout | recorder+pdfium | unmapped | |
| layouttext.script | Superscript and subscript through `sups` and `subs`, synthesised when missing | `TextSpanDescriptor.Superscript`, `TextSpanDescriptor.Subscript`, `ScriptPosition.*` | layout | recorder | unmapped | |
| layouttext.spans | Spans and forced lines inside a block, each with its own style | `TextDescriptor.Span`, `TextDescriptor.Line`, `Text.Spans`, `TextSpan.*`, `TextStyle.*` | layout | recorder+pdftotext | unmapped | |
| layouttext.spanstyle | Span style: italic, letter spacing, line height, kerning, ligatures, features, families, language | `TextSpanDescriptor.Italic`, `TextSpanDescriptor.LetterSpacing`, `TextSpanDescriptor.LineHeight`, `TextSpanDescriptor.Kerning`, `TextSpanDescriptor.Ligatures`, `TextSpanDescriptor.Feature`, `TextSpanDescriptor.FontFamily`, `TextSpanDescriptor.Language` | layout | recorder | unmapped | |
| layouttext.spanlinks | Hyperlinks and links to anchors on a span | `TextSpanDescriptor.Hyperlink`, `TextSpanDescriptor.LinkToAnchor` | layout | readback+mutool | unmapped | |
| layouttext.blockstyle | The same style controls on the whole block | `TextDescriptor.Italic`, `TextDescriptor.LetterSpacing`, `TextDescriptor.Kerning`, `TextDescriptor.Ligatures`, `TextDescriptor.Feature`, `TextDescriptor.FontFamily`, `TextDescriptor.Language` | layout | recorder | unmapped | |
| layouttext.features | OpenType features by tag, on, off or with a value | `TextFeature.*` | layout | recorder | unmapped | |
| layouttext.fonts.register | Register fonts by family, weight, width, style and face index; aliases; default and fallback families; the shared registry; a default registry | `TextFontRegistry.Add`, `TextFontRegistry.AddAlias`, `TextFontRegistry.DefaultFamily`, `TextFontRegistry.FallbackFamilies`, `TextFontRegistry.Shared`, `TextFontRegistry.CreateDefault` | layout | readback+qpdf | unmapped | |
| layouttext.fonts.system | System fonts only by explicit opt-in through a provider; never by default | `TextFontRegistry.UseSystemFonts` | layout | invariant | unmapped | |
| layouttext.fonts.default | The default is Liberation Sans, Serif and Mono, shaped and embedded as a subset; standard-14 faces selectable by name | `TextDescriptor.FontFamily` | layout | readback+verapdf | unmapped | |
| layouttext.shaping | Shaping: Latin, Greek, Cyrillic, Arabic, Devanagari and other Indic scripts, Thai, bidi paragraphs; extraction returns logical order | `TextParagraph.Shape`, `ShapedParagraph.Text`, `ShapedParagraph.Warnings` | layout | pdftotext+construction | unmapped | |
| layouttext.fallback | Per-span fallback chains across families | `TextStyle.Families` | layout | pdftotext | unmapped | |
| layouttext.bidi | Mixed-direction paragraphs and the paragraph direction (auto, left to right, right to left) | `TextParagraph.Direction`, `ParagraphDirection.*` | layout | recorder+pdftotext | unmapped | |
| layouttext.linebreak.greedy | Greedy first-fit over UAX #14 opportunities; ideographs break between characters | `TextDescriptor.GreedyLineBreaks`, `TextParagraph.LineBreakMode` | layout | recorder | unmapped | |
| layouttext.linebreak.optimal | Knuth–Plass line breaking for a paragraph, with the default options | `TextDescriptor.OptimalLineBreaks`, `Text.KnuthPlass`, `Text.LineBreakMode`, `TextParagraph.KnuthPlass`, `KnuthPlassOptions.Default` | layout | recorder | unmapped |  |
| layouttext.linebreak.penalties | Hyphen, explicit-hyphen and line penalties | `KnuthPlassOptions.HyphenPenalty`, `KnuthPlassOptions.ExplicitHyphenPenalty`, `KnuthPlassOptions.LinePenalty` | layout | recorder | unmapped |  |
| layouttext.linebreak.demerits | Adjacent-fitness, consecutive-hyphen and final-hyphen demerits | `KnuthPlassOptions.AdjacentFitnessDemerits`, `KnuthPlassOptions.ConsecutiveHyphenDemerits`, `KnuthPlassOptions.FinalHyphenDemerits` | layout | recorder | unmapped |  |
| layouttext.linebreak.tolerance | Tolerance and pre-tolerance | `KnuthPlassOptions.Tolerance`, `KnuthPlassOptions.PreTolerance` | layout | recorder | unmapped |  |
| layouttext.linebreak.looseness | Looseness | `KnuthPlassOptions.Looseness` | layout | recorder | unmapped |  |
| layouttext.linebreak.emergency | Emergency stretch | `KnuthPlassOptions.EmergencyStretch` | layout | recorder | unmapped |  |
| layouttext.linebreak.maxitems | The item bound for one paragraph | `KnuthPlassOptions.MaxItems` | safety | construction | unmapped |  |
| layouttext.hyphenation | Soft hyphens and the hyphenator hook | `TextDescriptor.Hyphenator`, `Text.Hyphenator`, `TextParagraph.Hyphenator`, `IHyphenator.GetBreaks` | layout | recorder+pdftotext | unmapped | |
| layouttext.justify.letterspacing | Justification with letter spacing | `TextParagraph.JustifyWithLetterSpacing`, `TextParagraph.Alignment`, `TextParagraph.FirstLineIndent` | layout | recorder | unmapped | |
| layouttext.inline | Inline elements, canvases and images in a line: baseline, top, middle, bottom, text top and text bottom alignment; width, height, maximum width, inner baseline, fixed line height, links, alt text, artifact | `TextDescriptor.Inline`, `TextDescriptor.InlineCanvas`, `TextDescriptor.InlineImage`, `InlineDescriptor.*`, `InlineElement.*`, `InlineBox.*`, `InlineObject.*`, `InlineAlignment.*`, `TextSpan.ForInline` | layout | recorder+readback | unmapped | |
| layouttext.engine | The paragraph engine on its own: shape a paragraph, lay it out at a width, split by lines, line metrics and hyphen flags, min and max content width | `TextParagraph.Spans`, `TextParagraph.DefaultStyle`, `TextParagraph.MaxLength`, `ShapedParagraph.Layout`, `ShapedParagraph.MinContentWidth`, `ShapedParagraph.MaxContentWidth`, `ParagraphLayout.*`, `ParagraphLine.*` | layout | recorder+invariant | unmapped | |
| layouttext.renderer | Draw laid-out lines into a content builder and return the link areas | `TextRenderer.Draw`, `TextLinkArea.*` | layout | recorder+readback | unmapped | |

## layouttable: tables

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| layouttable.columns | Column widths: fixed, relative and automatic (minimum and maximum content) | `TableColumnsDescriptor.*`, `TableColumn.*`, `Table.Columns`, `TableDescriptor.Columns` | layout | recorder | unmapped | |
| layouttable.rows | Header, body and footer rows; header and footer rows repeat on every page and never split | `Slot.Table`, `TableDescriptor.HeaderRow`, `TableDescriptor.Row`, `TableDescriptor.FooterRow`, `Table.HeaderRows`, `Table.Rows`, `Table.FooterRows`, `TableRow.Cells`, `TableRowDescriptor.Cell` | layout | recorder+pdftotext+mutool | unmapped | |
| layouttable.spans | Column and row spans; rows joined by row spans move whole; a unit taller than a page is an error | `TableCellSlot.Span`, `TableCell.ColumnSpan`, `TableCell.RowSpan` | layout | recorder | unmapped | |
| layouttable.cell | A cell's padding, background colour or gradient, borders and vertical alignment | `TableCellSlot.CellPadding`, `TableCellSlot.CellBackground`, `TableCellSlot.CellBorder`, `TableCellSlot.CellBorderTop`, `TableCellSlot.CellBorderBottom`, `TableCellSlot.CellBorderStart`, `TableCellSlot.CellBorderEnd`, `TableCellSlot.CellAlign`, `TableCell.Content`, `TableCell.Padding`, `TableCell.Background`, `TableCell.BackgroundGradient`, `TableCell.BorderTop`, `TableCell.BorderBottom`, `TableCell.BorderStart`, `TableCell.BorderEnd`, `TableCell.VerticalAlignment` | layout | recorder+pdfium | unmapped | |
| layouttable.defaults | Table-wide cell padding and border | `TableDescriptor.CellPadding`, `TableDescriptor.CellBorder`, `Table.CellPadding`, `Table.CellBorder` | layout | recorder | unmapped | |
| layouttable.borders.collapse | Collapsed borders resolve as wider wins, then solid over dashed over dotted, then the earlier cell | `Table.CellBorder` | layout | recorder | unmapped | |
| layouttable.striping | Row background by a function of the body row index; a row's own colour or gradient | `TableDescriptor.RowBackground`, `Table.RowBackground`, `TableRowDescriptor.Background`, `TableRow.Background`, `TableRow.BackgroundGradient` | layout | recorder+pdfium | unmapped | |
| layouttable.keeprow | A row kept together moves whole instead of splitting between lines | `TableRowDescriptor.KeepTogether`, `TableRow.KeepTogether` | layout | recorder+mutool | unmapped | |
| layouttable.measured | Measure only a number of rows to size automatic columns | `TableDescriptor.MeasuredRows`, `Table.MeasuredRows` | layout | recorder | unmapped | |
| layouttable.rowheader | A row-header cell, tagged `TH` with row scope | `TableCellSlot.RowHeader`, `TableCell.IsHeader` | layout | readback+verapdf | unmapped | |
| layouttable.rtl | Right-to-left tables mirror their columns | `Table.Columns` | layout | recorder+pdftotext | unmapped | |

## layoutdyn: page numbers, dynamic text, totals, contents and links

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| layoutdyn.pagenumber | Current page number, document total and section total, as text elements with a reserved width | `TextDescriptor.CurrentPageNumber`, `TextDescriptor.TotalPages`, `TextDescriptor.SectionPages`, `PageNumberDescriptor.*`, `PageNumber.*`, `PageNumberKind.*` | layout | recorder+pdftotext | unmapped | |
| layoutdyn.pagenumbertext | Page number text from a format with placeholders, with its style, palette and reserved digits | `Slot.PageNumberText`, `PageNumberTextDescriptor.*`, `PageNumberText.*` | layout | recorder+pdftotext | unmapped | |
| layoutdyn.dynamictext | Text computed per page from page values and a width sample | `Slot.DynamicText`, `DynamicTextDescriptor.*`, `DynamicText.*` | layout | recorder+pdftotext | unmapped | |
| layoutdyn.pagevalues | Page index, section index, number and label available to dynamic text | `PageValues.PageIndex`, `PageValues.SectionIndex`, `PageValues.PageNumber`, `PageValues.PageLabel` | layout | recorder | unmapped | |
| layoutdyn.accounts | Accounts: sum, total and brought-forward amounts per page, from content that carries an amount | `Slot.Accumulate`, `Accumulate.*`, `PageValues.Sum`, `PageValues.Total`, `PageValues.BroughtForward` | layout | recorder+pdftotext | unmapped | |
| layoutdyn.markers | Markers record a text on the page where content starts; the first, last, current and entering values | `Slot.Marker`, `Marker.*`, `PageValues.First`, `PageValues.Last`, `PageValues.Current`, `PageValues.Entering` | layout | recorder+pdftotext | unmapped | |
| layoutdyn.toc | A generated table of contents from headings and entries, with page labels, levels, leader, indent, gap, spacing and per-level style; laid out until the page numbers settle | `Slot.TableOfContents`, `TocDescriptor.*`, `TableOfContents.*`, `TocLevelStyle.*` | layout | recorder+pdftotext+qpdf | unmapped | |
| layoutdyn.toc.entries | Entries from headings and from wrapped content; a heading left out or listed under another text | `Slot.TocEntry`, `TocEntry.*`, `Slot.Heading`, `Heading.*` | layout | recorder+qpdf | unmapped | |
| layoutdyn.bookmarks | Bookmarks by level | `Slot.Bookmark`, `Bookmark.*` | layout | readback+mutool+qpdf | unmapped | |
| layoutdyn.links | Hyperlinks to a URI, links to anchors, anchors | `Slot.Hyperlink`, `Slot.LinkToAnchor`, `Slot.Anchor`, `Anchor.*`, `Link.*` | layout | readback+mutool+qpdf | unmapped | |

## layoutmedia: images, SVG and barcodes

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| layoutmedia.image | Images from JPEG and PNG bytes, a path or a created image, with DPI-aware size and alignment | `Slot.Image`, `Image.Jpeg`, `Image.Png`, `Image.Created`, `Image.Dpi`, `Image.HorizontalAlignment`, `Image.VerticalAlignment`, `ImageDescriptor.Align`, `ImageDescriptor.Dpi` | layout | recorder+pdfium | unmapped | |
| layoutmedia.image.fit | Fit: contain, cover (clipped), stretch, fit width, fit height | `Image.Fit`, `ImageDescriptor.Contain`, `ImageDescriptor.Cover`, `ImageDescriptor.Stretch`, `ImageDescriptor.FitWidth`, `ImageDescriptor.FitHeight`, `ImageFit.*` | layout | recorder+pdfium | unmapped | |
| layoutmedia.image.shared | Repeated images share one object | `Slot.Image` | layout | readback+qpdf | unmapped | |
| layoutmedia.svg | SVG drawn as vector content in a box: from text, bytes or a parsed image; fit, alignment, DPI; title and description | `Slot.Svg`, `SvgPicture.*`, `SvgImage.Parse`, `SvgImage.Draw`, `SvgImage.Width`, `SvgImage.Height`, `SvgImage.Title`, `SvgImage.Description`, `SvgDescriptor.Align`, `SvgDescriptor.Dpi`, `SvgDescriptor.Contain`, `SvgDescriptor.Cover`, `SvgDescriptor.Stretch`, `SvgDescriptor.FitWidth`, `SvgDescriptor.FitHeight`, `SvgDrawOptions.*`, `CanvasSurface.DrawSvg` | layout | recorder+pdfium | unmapped | |
| layoutmedia.svg.limits.document | Document, root-tag scan, element, depth, attribute, name and namespace limits | `SvgLimits.MaxDocumentBytes`, `SvgLimits.MaxRootTagScanBytes`, `SvgLimits.MaxElements`, `SvgLimits.MaxDepth`, `SvgLimits.MaxAttributesPerElement`, `SvgLimits.MaxNameLength`, `SvgLimits.MaxNamespaceBindings`, `SvgLimits.Default` | safety | construction | unmapped |  |
| layoutmedia.svg.limits.css | CSS bytes, rules and match steps | `SvgLimits.MaxCssBytes`, `SvgLimits.MaxCssRules`, `SvgLimits.MaxCssMatchSteps` | safety | construction | unmapped |  |
| layoutmedia.svg.limits.graphics | Path segments, instances, reference depth and layer depth | `SvgLimits.MaxPathSegments`, `SvgLimits.MaxInstances`, `SvgLimits.MaxReferenceDepth`, `SvgLimits.MaxLayerDepth` | safety | construction | unmapped |  |
| layoutmedia.svg.limits.content | Text characters, image bytes and total image bytes | `SvgLimits.MaxTextCharacters`, `SvgLimits.MaxImageBytes`, `SvgLimits.MaxTotalImageBytes` | safety | construction | unmapped |  |
| layoutmedia.access | Alt text and artifact on images, SVG, barcodes and inline objects | `ImageDescriptor.AltText`, `ImageDescriptor.Artifact`, `SvgDescriptor.AltText`, `SvgDescriptor.Artifact`, `BarcodeDescriptor.AltText`, `BarcodeDescriptor.Artifact`, `InlineDescriptor.AltText`, `InlineDescriptor.Artifact` | layout | readback+verapdf | unmapped | |
| layoutmedia.qr | QR Code: byte, numeric and alphanumeric segments, versions 1 to 40, error-correction levels, all eight masks scored, character set (UTF-8, UTF-8 with ECI, Latin-1), minimum and maximum version | `Slot.QrCode`, `Slot.Barcode`, `BarcodeDescriptor.ErrorCorrection`, `BarcodeDescriptor.CharacterSet`, `BarcodeDescriptor.MinVersion`, `BarcodeDescriptor.MaxVersion`, `BarcodeDescriptor.Version`, `QrErrorCorrection.*`, `QrCharacterSet.*`, `Barcode.ErrorCorrection`, `Barcode.CharacterSet`, `Barcode.MinVersion`, `Barcode.MaxVersion` | barcode | recorder+construction | unmapped | |
| layoutmedia.code128 | Code 128 and GS1-128 with code set switching, FNC1 and application identifiers | `BarcodeSymbology.*`, `Barcode.Symbology`, `Barcode.Value` | barcode | recorder+construction | unmapped | |
| layoutmedia.ean | EAN-13, EAN-8 and UPC-A: check digit added or verified, guard bars, digit groups | `Barcode.HumanReadableText` | barcode | recorder+construction | unmapped | |
| layoutmedia.code39 | Code 39 with the optional modulo-43 check | `BarcodeDescriptor.Code39CheckDigit`, `Barcode.Code39CheckDigit` | barcode | recorder+construction | unmapped | |
| layoutmedia.barcode.size | Module size, contain, bar height, quiet zone, weight | `BarcodeDescriptor.ModuleSize`, `BarcodeDescriptor.Contain`, `BarcodeDescriptor.BarHeight`, `BarcodeDescriptor.QuietZone`, `Barcode.ModuleSize`, `Barcode.Contain`, `Barcode.BarHeight`, `Barcode.QuietZone`, `Barcode.Weight` | barcode | recorder+construction | unmapped | |
| layoutmedia.barcode.style | Foreground and background colours; human-readable text with font and size | `BarcodeDescriptor.Colors`, `BarcodeDescriptor.HumanReadableText`, `BarcodeDescriptor.TextFont`, `Barcode.Foreground`, `Barcode.Background`, `Barcode.TextSize`, `Barcode.FontName` | barcode | recorder | unmapped | |
| layoutmedia.barcode.errors | An unencodable character, wrong length or check digit, a QR version too small, too much data | `PdfBarcodeException.*` | barcode | construction | unmapped | |

## layoutaccess: tagging of laid-out documents

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| layoutaccess.structure | Tagging by default: paragraphs `P`, tables `Table`/`TR`/`TH`/`TD`, lists `L`/`LI`/`Lbl`/`LBody`, images `Figure`, links `Link` with an object reference, headers, footers, borders and backgrounds as artifacts | `Element.Artifact`, `Element.AltText` | layout | readback+qpdf+verapdf | unmapped | |
| layoutaccess.headings | Heading levels 1 to 6, keep with next, not in the contents | `Slot.Heading`, `Slot.Title` | layout | readback+verapdf | unmapped | |
| layoutaccess.alt | Alt text, artifact and language set on any element | `Slot.AltText`, `Slot.Artifact`, `Slot.Language`, `Element.Language`, `Element.AltText` | layout | readback+verapdf | unmapped | |
| layoutaccess.group | A structure group of a given type around a slot | `Slot.Group`, `StructureGroup.*` | layout | readback+qpdf | unmapped | |
| layoutaccess.pdfua | A saved laid-out document passes PDF/UA-1 and PDF/A-2a and 3a | `LayoutDocument.Save` | layout | verapdf | unmapped | |
| layoutaccess.roundtrip | Extraction returns the text in logical order; the structure tree matches the element tree; links and outlines resolve | `LayoutDocument.ToBytes` | layout | readback+pdftotext | unmapped | |

## hyphenation: pattern hyphenation

| id | feature | API | suite | witness | status | cases |
|---|---|---|---|---|---|---|
| hyphenation.languages | The supported languages, whether a tag is supported, resolving a tag to a language | `Hyphenators.Languages`, `Hyphenators.IsSupported`, `Hyphenators.Resolve` | hyphenation | spec | unmapped | |
| hyphenation.pattern | Break positions of a word by Liang patterns for each supported language | `Hyphenators.For`, `PatternHyphenator.GetBreaks`, `PatternHyphenator.Language` | hyphenation | construction | unmapped | |
| hyphenation.auto | An automatic hyphenator that picks the language per call, with a default | `Hyphenators.Auto` | hyphenation | construction | unmapped | |
| hyphenation.options | Minimum word length, left minimum, right minimum | `HyphenationOptions.*`, `PatternHyphenator.LeftMin`, `PatternHyphenator.RightMin`, `PatternHyphenator.MinWordLength` | hyphenation | construction | unmapped | |
| hyphenation.custom | A hyphenator built from caller patterns and exceptions | `PatternHyphenator.FromPatterns` | hyphenation | construction | unmapped | |
| hyphenation.layout | A hyphenator used by a layout paragraph breaks words at the points it gives | `IHyphenator.GetBreaks` | hyphenation | recorder | unmapped | |
