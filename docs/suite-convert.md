# Suite `convert`

Converting an existing file to PDF/A-2 or -3 (levels B and U): what is repaired, what is removed, what is refused, and what the
result says it did. One operation, `pdfa_convert`. veraPDF is the witness for every converted file.

## Request and answer

`input` is the file. `args`: `via` (`stream` default: `PdfAConverter.Convert(Stream, Stream)`; `document`:
`PdfDocument.ConvertToPdfA(Stream)` on an open editable document; `path` and `document_path`: the path forms, with an output file that
already exists), `document_provider` (`package`: the open document's `FontProvider`), `editing` (`false`: the document is opened read-only for the `document` forms), `options`: `part` (2 or 3), `conformance`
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
- `either: true` (the seed cases and the inputs whose damage a conversion may repair or refuse): `input_verapdf` proves the input breaks the clause the case names. The file
  may convert or be refused. A converted file must satisfy veraPDF for the flavour and `qpdf`; a refusal must list reasons that each have a clause and a message, and write nothing.

A refusal case also proves its input: veraPDF must fail the named clause on the input. Where the library is stricter than veraPDF (two
colour boxes with APPROX 1 in a JPEG 2000 file), the expectation follows the clause and the case records that veraPDF accepts the input.

The 30 seed cases (`suites/convert/seed/verapdf`) are the same veraPDF corpus files as the `pdfa` seeds, offered to the converter.

## Rows

`convert.document`, `convert.options.conformance`, `convert.options.substitute`, `convert.options.unknownfonts`,
`convert.options.fontprovider`, `convert.options.forbidden`, `convert.options.id`, `convert.options.language`, `convert.options.password`,
`convert.changes`, `convert.refuse`. `convert.path` is api-shape-only (the path forms are exercised by two cases and judged by the same
rows).

## Not covered

- JPEG 2000 header inconsistencies other than a missing JP2 Header or Signature box and a Bits Per Component depth of 255 with no `bpcc` box: veraPDF 1.28.2
  accepts every other mismatch tried (colour box against component count, bit depth against the codestream, image size against the dictionary), so no
  independent witness separates a consistent header from an inconsistent one.
- The real-world sweep (govdocs, web-crawl samples) is a gate run, not a case; the veraPDF corpus seeds are the committed stand-in.
