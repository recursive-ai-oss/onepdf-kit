# Suite `pdfua`

PDF/UA-1 and PDF/UA-2 checks, the repairs that need no judgement, conformance saves and their refusals. Operation `ua_work`
(one script engine with `tag_work` and `struct_work`); judge `tools/onepdf_kit/ops/tagjudge.py`; generators
`tools/gen/pdfua_cases*.py`, documents from `tools/gen/tagging_pdf.py`.

## Request and answer

`input` is the document; `args`: `open` (`editing`, default true), `register_fonts_package` (registers the substitute-font
package for the process, so such cases are `isolate`d), `steps`, `save` (`mode` `full`, `incremental`, `none`; `options`:
`pdfua` {`part`, `language`, `embed_library_fonts`, `embed_substitute_fonts`, `remove_invisible_notdef`}, `pdfa` {`part`,
`conformance`, ...}, `document_id`). Steps used here: `check_ua` (`part`), `prepare_ua` (`options`), `xmp`, `tree`, `overlay_text`
(`artifact`, `font`). A step answers `violations` (`part`, `checkpoint`, `clause`, `message`, `object_number`, `page_index`) or an
`error` (type, and for the library's own errors the reason). A refused save answers `save_error`; a save answers `output`.

## Expectations

Inputs are built by `tagging_pdf.py`, so every byte is chosen and every flaw is one named clause. Where veraPDF at the pinned
version also reports the clause, the case says so (`input_vera`): the input must fail that clause, so a refusal cannot pass on a
file that was never broken. Where veraPDF has no rule (tables without header cells, lists with other children, tagged content
inside an artifact, invisible `.notdef` text) the witness is the clause text. Every saved output that claims conformance goes
through veraPDF (`vera`: `ua1`, `ua2`, `2a`, `3a`), `qpdf --check`, the tree and parent-tree consistency, and the display list
the kit's own recorder computes for the unchanged page (`visible`).

Clauses compare by prefix: a check that names 7.4.2 names 7.4. Steps judge `empty`, `clauses` (exact set), `clauses_include`.

## Not covered

- Encrypted documents without the accessibility-extraction permission (ISO 14289-1 7.16) and widgets without `/TU`.
- Fonts without a `/ToUnicode` or with a symbolic encoding, and fonts used only in invisible text.
- PDF/UA-2 structure destinations (8.8) and the `TOCI` `/Ref` repair; the associated-file MathML rule, which veraPDF does not check.
- The `PdfUAViolation.ObjectNumber` and `PageIndex` values, and the 2000-entry and twenty-per-kind limits on listed violations.
- Layout documents saved as PDF/UA (`layoutaccess.*`) and PDF/A conversion (`pdfa`, `convert`).
- A clean check is not proof of conformance: reading order, contrast and meaningful alternate text need a person.
