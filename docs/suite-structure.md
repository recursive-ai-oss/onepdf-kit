# Suite `structure`

The structure tree as read (roles, `/RoleMap`, `/K` kinds, MCIDs, object references, attributes, `/ParentTree`), live edits,
damaged trees, missing content, `IsTagged` and `RemoveTags`. Operation `struct_work`; judge `tools/onepdf_kit/ops/tagjudge.py`;
generators `tools/gen/structure_cases*.py`.

## Request and answer

As `ua_work` (docs/suite-pdfua.md). Steps: `tree` (`text`), `refresh`, `node` (`path`: child indexes from the root), `find_missing`,
`set_type` (`type` or `role`), `set_prop` (`prop`: `alt`, `actual_text`, `expansion`, `lang`, `title`, `scope`, `col_span`,
`row_span`, `list_numbering`; `value`, null clears), `set_attribute`, `get_attribute`, `map_role`, `move` (`path`, `to`, `index`),
`remove` (`mode` `Unwrap`/`ToArtifacts`), `insert_child`, `wrap` (empty `path` is the root), `remove_tags` (`options`), `is_tagged`.
A tree answer is `element_count`, `role_map`, `diagnostics`, `elements` and the children, each an element (type, standard type, id,
title, language, alt, actual text, expansion, scope, spans, list numbering, headers, attributes, page, text) or a marked-content or
object reference.

## Expectations

Every `tree` step is compared with qpdf's reading of the same bytes (the input before any edit, the saved file after the last), item
by item: type, every property, children and content, with marked content compared by what it shows. Edit cases expect the tree the
edit must produce, read from the saved file; the parent tree must agree with it (ISO 32000-2 14.7.5), flattened to one leaf after an
edit that needs it and untouched when the tree was only read. Damaged trees are built by damaging a sound one in one named way;
the answer must carry diagnostics and the element count the documentation states (each element read once). Removal cases check the
catalog, pages, `/StructParents`, the sequences left in the streams, and the counts the library reports.

## Also judged

Removal from tiling patterns, Type 3 glyph procedures, soft-mask groups and annotation appearances (the saved file holds no `/MCID` at all),
signed documents (openssl verifies the first signature: invalid after a full save, valid after an incremental one; the input is made by
`tools/gen/structure_signed.py`), and a tree cut at the nesting limit with a diagnostic.

## Not covered

- Reading marked content in patterns, Type 3 glyph procedures, soft masks and annotation appearances: a reference in the tree names a page or a form
  stream (`structure.md`), so only removal reaches them.
- `PdfStructureNode.GetText` spacing, which is inferred from glyph positions with no stated rule: only single-line and exact-text elements are asserted.
- The object limit while reading: it is checked when the file is opened, before any tree is read, so a tree cannot reach it alone.
- Cancellation tokens: the documentation names no behaviour for them on the structure calls. `PdfStructureAttributes` helpers are used by the writer
  and are exercised through the `create` and `write` suites.
