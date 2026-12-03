"""All cases of the `layout` suite."""

from __future__ import annotations


def cases() -> list:
    from gen import layout_box, layout_break, layout_flow, layout_inline, layout_shape, layout_table, layout_text
    out = layout_box.cases() + layout_flow.cases() + layout_text.cases() + layout_shape.cases() + layout_break.cases() + layout_table.cases() + layout_inline.cases()
    return out
