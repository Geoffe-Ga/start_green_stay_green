"""Tests for laying out TypeScript calls the way Prettier does."""

from __future__ import annotations

from start_green_stay_green.utils.typescript import PRETTIER_PRINT_WIDTH
from start_green_stay_green.utils.typescript import prettier_call


def test_call_that_fits_exactly_stays_on_one_line() -> None:
    argument = "x" * (PRETTIER_PRINT_WIDTH - len("  log();"))

    line = prettier_call("  ", "log", argument)

    assert line == f"  log({argument});"
    assert len(line) == PRETTIER_PRINT_WIDTH


def test_call_one_character_too_long_is_split() -> None:
    argument = "x" * (PRETTIER_PRINT_WIDTH - len("  log();") + 1)

    assert prettier_call("  ", "log", argument) == (f"  log(\n    {argument},\n  );")
