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
| `open/`, `try-open/`, `open-read/`, `source-changed/` | the same file from a path, bytes, a seekable and a non-seekable stream (`open_summary`); `TryOpen` on good, non-PDF, catalog-less and over-limit files; `OpenRead` bytes after edits; a file truncated, extended or shortened after open |
| `text-string/` | PDFDocEncoding (every code range), UTF-16BE with and without surrogates, language escapes, UTF-16LE, UTF-8 with BOM; encoding back by round trip |
| `reference/`, `dictionary/`, `stream/external-file-is-empty` | references to missing, free and null objects, chains and loops, duplicate and stray dictionary keys, `/F` streams |
| `linearized/`, `header/junk-*` | a hand-written linearized file; junk of 7, 300 and 1000 bytes before the header with absolute and header-relative offsets |
| `seed:syntax/*` | 43 well-formed files from the C# project's public test data (generated, repros, PDF 2.0 examples, veraPDF corpus), expectation from qpdf |
| `not-a-pdf/` | empty, text, header-only and noise inputs give a `format` error |

Feature rows: `open.path`, `open.getobject`, `open.error.format`, `cos.*` (null, boolean, integer, real, string, name, array,
dictionary, reference, stream), `xref.table`, `xref.stream`, `xref.hybrid`, `xref.objstm`, `xref.revisions`,
`xref.revisions.objects`, `xref.prev`, `xref.trailer`, `xref.header`, `xref.version`.

## Not covered

- Repair of any kind (wrong offsets, missing `endobj`, bad `/Length`, rebuilt tables, `/Prev` loops, junk beyond 1024 bytes): the `repair` suite.
- Open errors that need other suites: password and encryption errors (`decrypt`), a limit found while reading a stream (`safety`), `Strict`, diagnostics, `AllowEditing`.
- `TryOpen` with a wrong password; the error's object number and offset ("where known").
- `PdfString.GetText` of bytes PDFDocEncoding leaves undefined, and `FromText`'s choice between encodings (judged only by round trip).
- Typed getters with defaults, `GetRaw` against resolved access, `Entries`/`Keys` order.
- Revision counting of a linearized file: the standard does not say whether the first-page section is a revision.
- Reals in exponent form and repeated signs (repair rules), and names with bad `#` escapes.
- The 20 files of the seed list that qpdf reads with a warning, and the one it reads differently from the bytes.
- Real-world files (`realworld/`, `govdocs/`): sweeps, not cases.
