"""All cases of the `layout` suite."""

from __future__ import annotations


def cases() -> list:
    from gen import layout_access, layout_box, layout_doc, layout_doc_opts, layout_doc_page, layout_flow
    # layout_text (paragraph and font cases) is written but not yet registered: its cases are still being checked.
    out = layout_box.cases() + layout_flow.cases() + layout_doc.cases() + layout_doc_opts.cases() + layout_doc_page.cases() + layout_access.cases()
    return out
