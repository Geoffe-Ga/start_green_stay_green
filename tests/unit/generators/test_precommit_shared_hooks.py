"""The hooks every generated project shares, and how local gates are wired.

A fresh project must pass ``pre-commit run --all-files`` on ``main`` right
after its first commit, and pre-commit must agree with ``check-all.sh``.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
import yaml

from start_green_stay_green.generators.precommit import DETECT_SECRETS_VERSION
from start_green_stay_green.generators.precommit import GenerationConfig
from start_green_stay_green.generators.precommit import LANGUAGE_CONFIGS
from start_green_stay_green.generators.precommit import PreCommitGenerator
from start_green_stay_green.generators.precommit import generate_secrets_baseline

ALL_LANGUAGES = sorted(LANGUAGE_CONFIGS)

HYGIENE_HOOKS = {
    "trailing-whitespace",
    "end-of-file-fixer",
    "check-yaml",
    "check-json",
    "check-added-large-files",
    "check-case-conflict",
    "check-merge-conflict",
    "check-symlinks",
    "detect-private-key",
    "fix-byte-order-marker",
    "mixed-line-ending",
    "no-commit-to-branch",
}


def _config(language: str, **language_config: str) -> dict[str, Any]:
    """Generate and parse a language's pre-commit configuration."""
    config = GenerationConfig("my-app", language, language_config.copy())
    content = PreCommitGenerator().generate(config)["content"]
    parsed: dict[str, Any] = yaml.safe_load(content)
    return parsed


def _hooks(config: dict[str, Any], repo: str) -> dict[str, dict[str, Any]]:
    """Return the hooks of every repo whose name ends in ``repo``, by id."""
    return {
        hook["id"]: hook
        for entry in config["repos"]
        if entry["repo"].endswith(repo)
        for hook in entry["hooks"]
    }


@pytest.mark.parametrize("language", ALL_LANGUAGES)
class TestSharedHooks:
    """Test the hooks every language gets."""

    def test_hygiene_hooks_are_all_present(self, language: str) -> None:
        """Every language checks whitespace, syntax, size and conflicts."""
        hooks = _hooks(_config(language), "/pre-commit-hooks")

        assert set(hooks) >= HYGIENE_HOOKS
        assert hooks["check-added-large-files"]["args"] == ["--maxkb=500"]
        assert hooks["mixed-line-ending"]["args"] == ["--fix=lf"]

    def test_main_is_protected_without_failing_a_run_on_main(
        self, language: str
    ) -> None:
        """Block commits on main, but let ``run --all-files`` pass there."""
        config = _config(language)
        hook = _hooks(config, "/pre-commit-hooks")["no-commit-to-branch"]

        assert hook["args"] == ["--branch", "main"]
        assert hook["stages"] == ["commit-msg"]
        assert config["default_install_hook_types"] == ["pre-commit", "commit-msg"]

    def test_secret_scanner_matches_its_baseline(self, language: str) -> None:
        """A baseline from another version is rewritten, which fails."""
        config = _config(language)
        entry = next(r for r in config["repos"] if r["repo"].endswith("detect-secrets"))
        baseline = json.loads(generate_secrets_baseline("2026-01-01T00:00:00Z"))

        assert entry["rev"] == f"v{DETECT_SECRETS_VERSION}"
        assert baseline["version"] == DETECT_SECRETS_VERSION
        assert entry["hooks"][0]["args"] == ["--baseline", ".secrets.baseline"]

    def test_scripts_are_shellchecked(self, language: str) -> None:
        """The generated gate scripts are linted themselves."""
        assert "shellcheck" in _hooks(_config(language), "/shellcheck-py")


class TestScriptHooks:
    """Test that pre-commit runs the scripts check-all.sh and CI run."""

    @pytest.mark.parametrize(
        ("language", "entries"),
        [
            (
                "python",
                {
                    "format": "./scripts/format.sh --fix",
                    "lint": "./scripts/lint.sh --fix",
                    "typecheck": "./scripts/typecheck.sh",
                    "complexity": "./scripts/complexity.sh",
                },
            ),
            (
                "typescript",
                {
                    "format": "./scripts/format.sh --fix",
                    "lint": "./scripts/lint.sh --fix",
                    "typecheck": "./scripts/typecheck.sh",
                },
            ),
            ("ruby", {"rubocop": "./scripts/lint.sh"}),
        ],
    )
    def test_gates_run_through_the_project_scripts(
        self, language: str, entries: dict[str, str]
    ) -> None:
        """One script per gate means one tool version per gate."""
        hooks = _hooks(_config(language), "local")

        assert {key: hook["entry"] for key, hook in hooks.items()} == entries
        assert all(hook["language"] == "system" for hook in hooks.values())
        assert not any(hook["pass_filenames"] for hook in hooks.values())

    def test_nested_scripts_folder_is_followed(self) -> None:
        """Multi-language projects keep scripts in ``scripts/<language>``."""
        hooks = _hooks(_config("ruby", scripts_dir="scripts/ruby"), "local")

        assert hooks["rubocop"]["entry"] == "./scripts/ruby/lint.sh"

    def test_relocating_leaves_the_template_alone(self) -> None:
        """A nested project must not change the next one generated."""
        _config("ruby", scripts_dir="scripts/ruby")

        hooks = _hooks(_config("ruby"), "local")

        assert hooks["rubocop"]["entry"] == "./scripts/lint.sh"

    def test_python_checks_commit_messages(self) -> None:
        """The conventional-commit check runs when a commit is written."""
        hooks = _hooks(_config("python"), "/conventional-pre-commit")

        assert hooks["conventional-pre-commit"]["stages"] == ["commit-msg"]
