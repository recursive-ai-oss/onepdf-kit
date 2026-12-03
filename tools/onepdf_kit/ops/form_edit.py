"""`form_edit`: steps that fill, check, reset, rename, style and flatten a form, then a save, judged by reading the saved
file back (docs/suite-forms.md). The judging is shared with `annot_edit` (editjudge.py)."""

from __future__ import annotations

from .editjudge import check, execute, judge, request  # noqa: F401
