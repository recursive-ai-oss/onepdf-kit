# Suite `pdfa`

PDF/A checks, conformance saves, the repairs a save makes on its own, the refusals that list every violation, and the rule that a
conformance save never drops content. One operation, `pdfa_work`. veraPDF is the witness for every file that claims conformance.

## Request and answer

`input` is the document (none with `args.create`: the document is made by the steps). `inputs` names extra files (a font program).
`args`: `open` (`editing` default true, `password`), `provider` (`package`: the Fonts package's faces become the document's font
provider), `steps`:

| `do` | Arguments | Call |
|---|---|---|
| `set_info`, `blank_page`, `std_text`, `font_text` | `key`/`value`; `width`/`height`; `font`, `size`, `text`, `x`, `y`; `file` (a name of `inputs`) and the same | build a document: `SetInfo`, `InsertBlankPage`, `AddStandardFont`, `AddFont` with drawn text |
| `check` | `options` (`part` 2 or 3, `conformance` B/U/A, `library_fonts`, `substitute_fonts`, `language`) | `CheckPdfA`; the answer lists `violations` |
| `prepare` | `options` | `PreparePdfA`; the answer lists what is still wrong |
| `name` | `options` | `PdfAOptions.Name` |
| `xmp` | | the document's `Xmp`: `present`, `well_formed`, `part`, `conformance`, `title` |
| `save` | `options`, `pdfa: false` (a save without a profile), `pdfua: true`, `encryption` (`keep`, `remove`, `set`), `document_id` as hex | `Save` with `PdfSaveOptions.PdfA`; the answer names the `output` |

A violation is `{clause, message, object, page}` (`-1` when it concerns the file or no page). A refused save is a failure of kind
`pdfa` and its step carries `violations`; the document stays in memory with the repairs made.

## Judging

Each saved file is read back as for the `write` suite (docs/suite-write.md: `qpdf --check`, the library reading its own output, the
refused calls) and then judged by `tools/onepdf_kit/ops/pdfa_judge.py`:

- `outputs[i].verapdf`: veraPDF (pinned release, `tools/fetch-tools.sh`) must call the file compliant for each flavour named
  (`2b`, `2u`, `2a`, `3b`, `3u`, `ua1`, ...). `verapdf_fails` the opposite, for an output that must not conform.
- `outputs[i].xmp`: the identification and properties read from the stored metadata stream (`part`, `conformance`, `title`,
  `creator`, `description`, `keywords`, `creator_tool`, `producer`; `absent` texts that must be gone). `grep` and `count`: regular
  expressions over the file as `qpdf --qdf` writes it (streams decoded), for what must be present or gone.
- `input_verapdf`: veraPDF on the case's input (compliant or not, and the clauses it fails), so a refusal case proves that the input
  really breaks the clause it names, and a "keeps what conforms" case that it really conforms.
- `reports`: per step, the library's list of violations: `empty`, or `clauses` that must each appear (a sub-clause counts for its
  parent), with `named_object`, `objects`, `object_any`, `page`; `reports_equal` (two steps list the same); the other keys compared
  to the step report (`name`, `present`, `part`, ...). Every violation must carry a message.
- Every refusal expects `outputs: []`: nothing is written.

Expectations are the clauses of ISO 19005-2 and -3 (named in `refs`); the library's answer is never an expectation. The 30 seed cases
(`suites/pdfa/seed/verapdf`) are veraPDF corpus files for PDF/A-2a, 2b, 2u and 3b recorded by `tools/record/pdfa_seeds.py`: a file
veraPDF accepts must draw no violation from `CheckPdfA`, and a file it rejects must be reported for each failed clause the library's
documentation lists as checked.

## Rows

`pdfa.check`, `pdfa.options.part`, `pdfa.options.conformance`, `pdfa.options.libraryfonts`, `pdfa.options.substitutefonts`,
`pdfa.options.language`, `pdfa.prepare`, `pdfa.save`, `pdfa.level-a`, `pdfa.xmp`, `pdfa.nodrop`, `pdfa.metadata`.

## Not covered

- Clauses the library's documentation lists as not checked (6.1.6, 6.1.8, 6.1.12 signature references, 6.2.4.4, 6.2.8.3, 6.2.11.4.1-2
  glyph presence in foreign font programs, 6.2.11.5, 6.2.11.6, 6.4.3, 6.6.2.3 extension schemas, 6.9 `/Order`), except where the
  generated inputs hit them by accident. The seed cases leave those clauses out of the library's expectation.
- 6.1.13 limits other than graphics-state depth and 32-bit integers; page-box sizes; names and strings over their limits.
- A level A file's structure beyond "a tree exists, a language exists" (the tagging and structure suites own that), and PDF/UA-1
  conformance of a level A save beyond what veraPDF `ua1` reports on one small document.
- A full PDF/A save of documents made with `AddFont` subsets from the layout package, blend modes with transparency groups, filled forms and
  attachments of part 3 (the convert suite covers part 3 attachments; the create and forms suites own those documents).
- `CancellationToken` parameters; `SaveIncremental` with a profile (the library refuses it; the kit does not state that).
- A refusal for an undecryptable stream (the nodrop cases use corrupt Flate, a cut-off font program and missing objects, not damaged
  AES padding).
- veraPDF's verdict is the witness for its own flavours only; PDF/A-1, -4 and level A of part 3 beyond one case are not exercised.
