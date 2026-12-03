# Suite `write`

Saving, encryption on write, the editable view, attachments, new documents, catalog entries and unreachable objects.
The operation is `save` (the same script machinery serves `pageops`, docs/suite-pages.md).

## Request

`input` is the primary document (empty with `args.create`), `inputs` the other documents by name. `args`:

| Arg | Meaning |
|---|---|
| `open` | `editing` (default true), `password` for the primary document |
| `create` | start from a new empty document |
| `sources` | per name in `inputs`: `editing` (default false), `password` |
| `steps` | calls on the document, in order; each has `do` and its arguments (see the adapter) |
| `save` | `mode` (`full`, `incremental`, `none`), `options` (`compress`, `object_streams`, `xref`, `minimum_version`, `document_id` as hex, `encryption`, `new_encryption`), `times` (save the same document several times) |

Values inside steps use the canonical forms of docs/canonical-json.md, with `{"text": ...}` for a text string and
`{"var": name}` for an object an earlier step stored.

## Answer

`steps`: one object per step (reports of the library's own in-memory view); `failures`: `{step, kind, message}` for each
call the library refused (`argument`, `state`, `limit`, `format`, `password`, `encryption`, `other`; a failed save has the
step number `len(steps)`); `outputs`: the saved files, base64. A call that fails with anything else is a `crash`.

## Judging (tools/onepdf_kit/readback.py)

The kit reads every saved file back: through the adapter's own `dump`, through `qpdf` (`--check`, `--json`, `--show-xref`),
through `pdftotext` where installed, and through `openssl cms` for signatures. Always: `qpdf --check` clean (unless the case
says `clean: false`), the library reads its own output and agrees with qpdf object by object, the catalog, stream objects and
encryption dictionary are never inside an object stream, and cross-reference or object streams only appear with header 1.5.
Per output the case may state: `header_version`, `min_version`, `xref`, `objstm`, `same_graph_as_input` (the reachable
graph equals the input's under renumbering), `pages` (text, effective boxes, rotation, user unit, annotations), `at` (a
path from the trailer, checked as a value, a stream's decoded bytes or stored filters), `outlines`, `labels`,
`named_dests`, `fields`, `struct`, `attachments`, `id`, `encrypt` (revision, `/P`, method, capabilities, which passwords
open it, owner or user access, metadata clear or encrypted), `prefix_of_input`, `changed_objects`, `revisions`,
`revision_checks`, `signatures`, `object_count`. Across outputs: `outputs_equal`, `repeat` (`process` or `fresh`: run the
script again and compare bytes).

## Not covered

- A mutool or pdfium reading of the output (neither is installed); qpdf and pdftotext are the independent readers.
- `Save(path)` (api-shape-only), the `CancellationToken` parameters, and `PdfLimits` bounds on output (`MaxObjects`, the
  10-digit offset limit of a classic table).
- Linearized output and public-key encryption (the library does not offer them).
- Encrypted output is not byte-reproducible, so determinism is judged on unencrypted saves only.
- A file the library had to repair on open (`repair` suite).
- qpdf cannot check a document with no pages, so the empty-document cases run with `clean: false`.
- The library's `raw` stream bytes in the dump of an encrypted file are the stored (encrypted) bytes; the read-back compares
  decoded bytes only for encrypted files.
