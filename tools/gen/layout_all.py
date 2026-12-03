"""All cases of the `layout` suite."""

from __future__ import annotations


def cases() -> list:
    from gen import (layout_access, layout_box, layout_break, layout_doc, layout_doc_opts, layout_doc_page, layout_dyn, layout_flow,
                     layout_inline, layout_misc, layout_shape, layout_table, layout_text)
    out = (layout_box.cases() + layout_flow.cases() + layout_text.cases() + layout_shape.cases() + layout_break.cases()
           + layout_table.cases() + layout_inline.cases() + layout_misc.cases() + layout_dyn.cases()
           + layout_doc.cases() + layout_doc_opts.cases() + layout_doc_page.cases() + layout_access.cases())
    return out
