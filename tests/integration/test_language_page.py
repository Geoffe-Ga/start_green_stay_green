"""``docs/LANGUAGES.md`` says what freshly generated projects really check."""

from __future__ import annotations

import importlib
from pathlib import Path
import sys

import pytest

sys.path.append(str(Path(__file__).resolve().parents[2] / "scripts"))
language_table = importlib.import_module("language_table")


def test_the_page_matches_the_templates(capsys: pytest.CaptureFixture[str]) -> None:
    """Fix a failure with ``python scripts/language_table.py``."""
    result = language_table.main(["--check"])

    assert (result, capsys.readouterr().err) == (0, "")
