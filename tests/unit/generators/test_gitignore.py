"""Tests for the generated ``.gitignore``."""

from __future__ import annotations

from start_green_stay_green.generators.base import SUPPORTED_LANGUAGES
from start_green_stay_green.generators.gitignore import LANGUAGE_PATTERNS
from start_green_stay_green.generators.gitignore import render_gitignore


def test_every_supported_language_has_patterns() -> None:
    assert set(LANGUAGE_PATTERNS) == set(SUPPORTED_LANGUAGES)


def test_covers_what_the_python_gates_write() -> None:
    lines = render_gitignore(("python",)).splitlines()

    assert {".venv/", ".coverage", "htmlcov/", "build/", ".env"} <= set(lines)
    assert "node_modules/" not in lines


def test_several_languages_share_one_file_in_the_given_order() -> None:
    content = render_gitignore(("typescript", "python"))

    assert content.index("# typescript") < content.index("# python")
    assert content.count("# Local settings and secrets") == 1
    assert content.endswith("\n")
    assert not content.endswith("\n\n")


def test_example_env_file_can_be_committed() -> None:
    lines = render_gitignore(("go",)).splitlines()

    assert lines.index("!.env.example") > lines.index(".env.*")
