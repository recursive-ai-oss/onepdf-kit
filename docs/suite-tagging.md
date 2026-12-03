# Suite `tagging`

Adding a structure tree to an untagged document: the happy path (`Tag`), the plan API, every content-reference kind, artifacts,
every option, the content rewrite, links, refusals, and artifacts for untagged graphics. Operation `tag_work`; judge
`tools/onepdf_kit/ops/tagjudge.py`; generators `tools/gen/tagging_cases*.py`.

## Request and answer

As `ua_work` (docs/suite-pdfua.md), with these steps: `extract` (`source`, `as`, `retain_glyphs`, `detect_headers_and_footers`;
answers every block, line and cell start), `plan_new` (`title`, `language`), `plan_add` (`role`, `parent`, `as`, `content`, `alt`,
`actual_text`, `lang`, `scope`, `row_span`, `col_span`), `plan_content`, `plan_artifact` (`content`, `kind`),
`plan_artifact_headers_footers`, `plan_from_roles`, `plan_info`, `apply`, `tag` (`roles`, `options`), `artifact_graphics`,
`overlay_text`. Content is `{kind: block|block_object|lines|words|cell|graphics|annotation, page, ...}`. `roles` is a default and
a table `"<page>:<block>"` to `P`, `H1`..`H6`, `LI`, `TABLE`, `TABLE+`, `FIGURE:<alt>`, `ARTIFACT`, `NULL`, `DEFAULT`. `options` are
the happy-path options by snake-case name; `is_list_label` is a list of label words, `customize` a list of `{role, block, set}`.
Answers carry the result counts, `asked` (the blocks the role function was asked about, in order) and `warnings`.

## Expectations

The expected tree is what the roles and references say, read in the output with qpdf. An MCID is the writer's choice, so a
marked-content child is written as `<page>|<text it shows>` (or `<gfx>` when it shows none), read from the page or form stream.
Also judged on every output: `qpdf --check`; the parent tree agrees with the tree; `visible` (the kit's recorder computes the
display list of the input and the output, drops marked-content items and splits text to one entry per glyph with its state, and the
two must be equal); `text_same_as_input` (pdftotext); `sequences` (marked-content tags in stream order, `Artifact[Pagination]/Header`
for typed artifacts) with every sequence opening and closing in the same `q` level and text object (ISO 32000-2 14.6).
Refusal cases leave the document as it was (`no_structure`). veraPDF judges the PDF/UA saves.

## Also judged

Every count of a result (`elements_written` against the elements qpdf reads in the saved file, `pages_changed`, `warnings` for an empty element,
a link over an artifact and a signed document), the limits (`PdfLimitException` from the nesting depth, the element count and the operator
count, through `open.limits`), cancellation (`apply` with `cancel`), a plan made by another document (`plan_new` with `on`), the text an
annotation appearance shows becoming `/Contents`, pages that share one content stream, and forms with several text objects and one owner.

## Not covered

- The `Page header or footer` text of a `HeaderFooter` annotation: the documentation does not say what makes an annotation one.
- Content wrapped inside Type 3 glyph procedures, patterns and soft masks: `tagging.md` defines no behaviour for them (only forms, inline images,
  optional content and shared streams); the removal side is judged in suite `structure`.
