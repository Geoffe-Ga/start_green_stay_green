"""What it takes to plant a flaw and recognize that a check caught it."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import field


@dataclass(frozen=True)
class Flaw:
    """One mistake that a new project's checks must catch.

    Attributes:
        name: What's wrong, in a few words.
        check: The script in ``scripts/`` that must fail.
        evidence: Pattern that its output must hold, so that a check that
            fails for another reason doesn't count. "^" and "$" match at
            each line.
        files: New files to write, by path.
        edits: Text to swap in files the project has: what's there now, and
            what to put in its place.
    """

    name: str
    check: str
    evidence: str
    files: Mapping[str, str] = field(default_factory=dict)
    edits: Mapping[str, tuple[str, str]] = field(default_factory=dict)
