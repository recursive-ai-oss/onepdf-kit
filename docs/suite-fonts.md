# Suite `fonts`

Font programs, embedding into existing fonts, `/ToUnicode` and the Fonts package. Operation `fontwork` (the script machinery of
docs/suite-create.md); judge `tools/onepdf_kit/ops/create_judge.py`; generator `tools/gen/fonts_cases.py`.

Inputs are small documents the generator writes whose fonts are not embedded (indirect TrueType font dictionaries with known `/Widths`),
and the CC0 test fonts of `tools/gen/fonts_make.py` (Latin face with a composite `eacute`, an OpenType-CFF twin, a collection, bare CFF,
a symbolic face, a face without `cmap`, and variants whose `fsType` is 0x0002, 0x0004, 0x0008, 0x0100 and 0x0200). Steps: `font_file`
(open and look up), `embed_program` (options: `subset`, `codes`, `widths`, `missing`, `ignore_restrictions`, `replace`, `code_to_unicode`,
`glyph_for_code`, `cids_are_glyph_ids`, `override_to_unicode`, `write_to_unicode`), `set_to_unicode`, `add_missing_tounicode`,
`match_widths`, `embed_substitutes`, `find_notdef`, `remove_notdef`, `package`, `provider_setup`, `provider_find`, `provider_state`.
Only the first four steps have cases so far; the adapter performs all of them.

## Judging

As docs/suite-create.md: the saved file is read with qpdf and the embedded programs with fontTools. The checks that matter:
`/Widths` unchanged, the program's advances equal `/Widths` (ISO 14289-1 7.21.5), no `name` table in a subset, only the asked codes'
glyphs (`nonempty_count`), refusals by `embed:<Reason>` kind with the refused codes in `failure_codes`.

## Not covered

Rows `fonts.embed.replace`, `.glyphforcode`, `.cids`, `.writetounicode`, `.overridetounicode`, `.codetounicode`, `fonts.tounicode.fill`,
`fonts.widths.match`, all `fonts.substitute.*`, `fonts.notdef.*`, `fonts.provider*` and `fonts.package.*` have adapter support and no
cases yet (the work needs veraPDF-checked inputs for 7.21.4.1/7.21.5 and the Liberation substitutes' glyph coverage); `fonts.file.*` and
`fonts.embed.program`/`errors` are partial: one case each, TrueType only (no bare CFF `Kind`, no symbolic cmap lookup, no `TooLarge`,
`Type3Font` or `UnsupportedFont` refusals). `Type 0` targets of `EmbedFontProgram` are not exercised.
