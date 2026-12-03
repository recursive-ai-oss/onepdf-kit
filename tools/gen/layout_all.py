"""All cases of the `layout` suite."""

from __future__ import annotations


def cases() -> list:
    from gen import layout_box, layout_dyn, layout_flow
    # layout_text (paragraph and font cases) is written but not yet registered: its cases are still being checked.
    out = layout_box.cases() + layout_flow.cases() + layout_dyn.cases()
    return out
