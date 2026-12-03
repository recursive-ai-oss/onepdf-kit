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
| `not-a-pdf/` | empty, text, header-only and noise inputs give a `format` error |

Feature rows: `open.path`, `open.getobject`, `open.error.format`, `cos.*` (null, boolean, integer, real, string, name, array,
dictionary, reference, stream), `xref.table`, `xref.stream`, `xref.hybrid`, `xref.objstm`, `xref.revisions`,
`xref.revisions.objects`, `xref.prev`, `xref.trailer`, `xref.header`, `xref.version`.

## Not covered

- Repair of any kind (wrong offsets, missing `endobj`, bad `/Length`, rebuilt tables, `/Prev` loops, junk before the
  header): the `repair` suite.
- Opening from a stream, `TryOpen`, `OpenRead`, source-changed errors, strict mode, limits: no case yet (.NET-shaped
  entry points whose results the `dump` operation does not separate; limits belong to `safety`).
- `PdfString.GetText` and `FromText` (text-string decoding), typed getters with defaults, `GetRaw` versus resolved
  access, key order of `Entries` and `Keys`.
- Linearized files and files from `testdata` seeds (`seed/` cases): not lifted yet.
- Dictionaries with duplicate keys, non-name keys, reference chains and loops (repair rules, `repair` suite).
- Text-string and encryption-dependent forms (`decrypt`).
