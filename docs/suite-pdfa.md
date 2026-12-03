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
| `save` | `options`, `pdfa: false` (a save without a profile), `pdfua: true`, `encryption` (`keep`, `remove`, `set`), `document_id` as hex, `incremental: true` | `Save` (or `SaveIncremental`) with `PdfSaveOptions.PdfA`; the answer names the `output` |

A violation is `{clause, message, object, page}` (`-1` when it concerns the file or no page). A refused save is a failure of kind
`pdfa` and its step carries `violations`; the document stays in memory with the repairs made. A case may expect the kind `*` for a refusal whose
exception type the library's documentation leaves open.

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
- `either: true` (a case with one `save` step): the library may refuse the save with reasons (each with a clause and a message, nothing written) or write a
  file that veraPDF accepts for `output.verapdf`; `input_verapdf` proves the input breaks the clause the case names. These are the cases for the
  clauses the library documents as not checked: the standard allows either outcome, the library writes the file, so each is a recorded deviation.

Expectations are the clauses of ISO 19005-2 and -3 (named in `refs`); the library's answer is never an expectation. The 30 seed cases
(`suites/pdfa/seed/verapdf`) are veraPDF corpus files for PDF/A-2a, 2b, 2u and 3b recorded by `tools/record/pdfa_seeds.py`: a file
veraPDF accepts must draw no violation from `CheckPdfA`, and a file it rejects must be reported for each failed clause the library's
documentation lists as checked.

## Rows

`pdfa.check`, `pdfa.options.part`, `pdfa.options.conformance`, `pdfa.options.libraryfonts`, `pdfa.options.substitutefonts`,
`pdfa.options.language`, `pdfa.prepare`, `pdfa.save`, `pdfa.level-a`, `pdfa.xmp`, `pdfa.nodrop`, `pdfa.metadata`.

## Not covered

- Object counts above 8,388,607 (6.1.13): veraPDF 1.28.2 accepts a file whose highest object number is 8,388,608 and the clause needs that many real
  objects (a file over 100 MB), which the kit does not ship or generate. Array and dictionary capacities are not judged: veraPDF 1.28.2 has no rule for them.
- 6.1.8 beyond font names: veraPDF 1.28.2 reports invalid UTF-8 only in font names, so that is the only place the case can prove the input broken.
- A level A file's structure beyond "a tree exists, a language exists" and PDF/UA-1 conformance of a level A save beyond one small document: the
  structure and PDF/UA suites own those.
- A full PDF/A save of documents made with `AddFont` subsets from the layout package: the layout and create suites make those documents; this suite saves
  fonts through `AddFont` (`font_text`) and through the standard fonts.
- `CancellationToken` parameters: the protocol has no way to cancel a call.
- PDF/A-1 and PDF/A-4: the library writes and checks parts 2 and 3 only.
