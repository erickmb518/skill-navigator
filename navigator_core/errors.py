# -*- coding: utf-8 -*-
"""
navigator_core/errors.py - The single error type of the plugin core (what / why / fix, like ``SkillFailure``).

Every expected failure is raised as ``NavError`` with a code documented in ``docs/errors.md``; the executor turns it
into ``SkillFailure`` so nexStudio shows the three parts to the person.
"""
from typing import Dict


class NavError(Exception):
    """Expected failure with an actionable message (code, what failed, why, how to fix)."""

    def __init__(self, code: str, what: str, why: str, fix: str) -> None:
        super().__init__(f"{code}: {what}")
        self.code = code
        self.what = what
        self.why = why
        self.fix = fix

    def as_dict(self) -> Dict[str, str]:
        """The error as the four fields nexStudio and the panel routes use."""
        return {"code": self.code, "what": self.what, "why": self.why, "fix": self.fix}
