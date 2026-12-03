"""`annot_edit`: steps that write markup annotations and redact, then a save, judged by reading the saved file back
(docs/suite-annotate.md). The judging is shared with `form_edit` (editjudge.py)."""

from __future__ import annotations

from .editjudge import check, execute, judge, request  # noqa: F401
