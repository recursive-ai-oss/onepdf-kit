"""Every case of the `tagging` suite."""

from __future__ import annotations

from . import tagging_cases, tagging_cases2, tagging_cases3, tagging_cases4, tagging_cases5, tagging_cases6


def cases() -> list:
    return (tagging_cases.cases() + tagging_cases2.cases() + tagging_cases3.cases() + tagging_cases4.cases() + tagging_cases5.cases() + tagging_cases6.cases())
