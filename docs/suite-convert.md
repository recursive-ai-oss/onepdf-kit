# Suite `convert`

Converting an existing file to PDF/A-2 or -3 (levels B and U): what is repaired, what is removed, what is refused, and what the
result says it did. One operation, `pdfa_convert`. veraPDF is the witness for every converted file.

## Request and answer

`input` is the file. `args`: `via` (`stream` default: `PdfAConverter.Convert(Stream, Stream)`; `document`:
`PdfDocument.ConvertToPdfA(Stream)` on an open editable document; `path` and `document_path`: the path forms, with an output file that
already exists), `document_provider` (`package`: the open document's `FontProvider`), `options`: `part` (2 or 3), `conformance`
(`B`, `U`, `A`), `substitute_fonts`, `unknown_fonts`, `remove_forbidden` (all default true), `document_id` (hex), `language`,
`password`, `provider` (`package`: `PdfAConversionOptions.FontProvider`).

The answer: `steps[0]` holds `changes` (`kind`, `count`, `description`), `warnings`, `profile` and `bytes_written`, or `refused: true` with
`violations` (`clause`, `message`, `object`, `page`); for the path forms `existing_output_kept` says whether the file that was at the output
path is still there unchanged. `failures` has the refusal (`pdfa`) or another error kind; `outputs` the converted file.

## Judging

As for `pdfa` (docs/suite-pdfa.md): read-back (`qpdf --check`), `outputs[0].verapdf`, `xmp`, `grep`, `count`, `input_verapdf`, and
`reports.0.violations` for a refusal, plus:

- `changes`: `has` (`kind` with a minimum `min` count), `lacks` (kinds that must not be listed), `empty`. Every listed change must carry a
  description. `warnings`: `empty` or `match` (regular expressions, one warning each). `profile`, `bytes_written` (0 for a refusal).
- `either: true` (the seed cases): the file may convert or be refused. A converted file must satisfy veraPDF for the flavour and `qpdf`; a refusal
  must list reasons that each have a clause and a message, and write nothing.

A refusal case also proves its input: veraPDF must fail the named clause on the input. Where the library is stricter than veraPDF (two
colour boxes with APPROX 1 in a JPEG 2000 file), the expectation follows the clause and the case records that veraPDF accepts the input.

The 30 seed cases (`suites/convert/seed/verapdf`) are the same veraPDF corpus files as the `pdfa` seeds, offered to the converter.

## Rows

`convert.document`, `convert.options.conformance`, `convert.options.substitute`, `convert.options.unknownfonts`,
`convert.options.fontprovider`, `convert.options.forbidden`, `convert.options.id`, `convert.options.language`, `convert.options.password`,
`convert.changes`, `convert.refuse`. `convert.path` is api-shape-only (the path forms are exercised by two cases and judged by the same
rows).

## Not covered

- Every repair the library documents is exercised once or twice; not covered: form-field entries dropped with their annotations, remote
  go-to actions turned into plain file names, `/Order` completion and duplicate optional-content names, `/TR2`, non-standard rendering
  intents in graphics states, `OPI`, the 12-unit width cap for CFF and Type 3 fonts and for `/W` arrays (only a simple TrueType font's
  `/Widths`), CIDSet, CharSet and CIDToGIDMap repairs, TrueType symbolic flag repairs.
- Refusals not exercised: Separation names with `DeviceN` and no `/Colorants`, a damaged ICC profile, malformed hexadecimal strings, numbers and
  names beyond ISO 19005-2 6.1.13 limits other than a 32-bit integer, Type 3 width mismatches, a symbolic TrueType program with several
  cmap subtables, CMaps with another `WMode` or ids over 65535, and the JPEG 2000 header inconsistency.
- Level U for Type 3 fonts and CID fonts with predefined CJK collections.
- Encrypted input with an owner-only password or AES-256 (the decrypt suite covers opening); the conversion cases use AES-128 with a user password.
- Conversion of files opened without editing (the library requires editing and the kit always opens with editing).
- The real-world sweep (govdocs, web-crawl samples) is a gate run, not a case; the veraPDF corpus seeds are the committed stand-in.
