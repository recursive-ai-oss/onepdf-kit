# Suite `forms`

Filling, checking, resetting, renaming, styling and flattening interactive form fields, judged by reading the saved
file back. One operation, `form_edit`; the judging is shared with `annot_edit` (suite `annotate`).

## Request and answer

`input` is the document; `args`: `open` (`allow_editing`, default true; `password`), `steps`, `save` (`mode` `full`,
`incremental` or `none`; `document_id` as hex). A step is `{"do": ...}` with:

| `do` | Arguments | Call |
|---|---|---|
| `set_value`, `set_values`, `set_checked` | `field` (full name), `value`, `values`, `checked`, `via` (`form` or `field`), `options` (`generate_appearances`, `override_read_only`, `truncate`) | fill |
| `reset` | `field` (none: reset all), `options` | `Reset`, `ResetAll` (answer `count`) |
| `rename` | `field`, `name`, `via` | `RenameField`, `Rename` |
| `appearance` | `field`, `background`, `border_color`, `text_color` (`{"rgb"}`, `{"gray"}`, `{"cmyk"}`, `"transparent"`), `font_size`, `via` | `SetFieldAppearance` (answer `count`) |
| `generate_missing` | | `GenerateMissingAppearances` (answer `count`) |
| `flatten` | `options` (`visibility`, `fields`, `field_names`, `include_markup`, `generate_appearances`) | `Flatten` (answer `result`) |
| `properties` | `field` | the field's own report (`kind`, `value`, `max_length`, ...) |

The adapter answers `steps` (one object per step: its `do`, `count` or `result`, or `error` with `type`, and for
`PdfFormValueException` the `reason` and `field`), then `output` (the saved bytes, base64). A step that throws is an answer.

## Judging

`expect.steps` lists, per step, `null` (must succeed) or the keys the answer must carry. `expect.output` is read from the
saved bytes by qpdf (`--check`, `--json`), pdftotext and pdfium (text, pixels): `fields` (`/V` as text, a name as
`{"name"}`, `/AS` per widget, `/I`, raw string bytes), `field_names`, `acroform` (`/NeedAppearances`, `/Fields`),
`widgets` (appearance stream kind, shown text, box against `/Rect`, `/MK`, `/DA`, stored art unchanged), `pages`
(annotations, content, `cm` matrices, `q`/`Q` balance), `text` (pdftotext and pdfium must agree), `objects`, `prefix`,
`deterministic`. Keys a case does not list are not judged; a key the judge does not know fails when the case loads.

## Not covered

- Positions of text inside a field (quadding, comb cell placement): only the shown text and the box are judged.
- `NoToggleToOff` on a radio group is judged for selection only: deselecting by program is not defined by the standard.
- `NoRotate` on a rotated page during flatten, XFA, and fields on rotated pages (`/MK /R`).
- Rendering of generated appearances beyond the text and operators listed (no pixel comparison of field art).
- Counts the library returns (`ResetAll`, `SetFieldAppearance`, `GenerateMissingAppearances`) follow the library's documentation, which the
  standard does not define.
