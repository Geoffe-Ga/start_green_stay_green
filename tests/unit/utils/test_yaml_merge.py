"""Tests for YAML merge utility for .pre-commit-config.yaml.

Tests the merge logic that combines existing and generated pre-commit
configs, preserving existing repos and appending new ones.
"""

from __future__ import annotations

import pytest
import yaml

from start_green_stay_green.utils.yaml_merge import merge_precommit_configs


class TestMergeBasicBehavior:
    """Test core merge semantics."""

    def test_empty_existing_returns_generated(self) -> None:
        """Test empty existing string returns generated config."""
        generated = (
            "repos:\n"
            "- repo: https://github.com/pre-commit/hooks\n"
            "  rev: v4.5.0\n"
            "  hooks:\n"
            "  - id: trailing-whitespace\n"
        )
        merged, added, kept = merge_precommit_configs("", generated)
        assert "trailing-whitespace" in merged
        assert added == 1
        assert kept == 0

    def test_same_repo_keeps_existing(self) -> None:
        """Test same repo URL keeps existing config entirely."""
        existing = (
            "repos:\n"
            "- repo: https://github.com/pre-commit/hooks\n"
            "  rev: v4.4.0\n"
            "  hooks:\n"
            "  - id: trailing-whitespace\n"
            "  - id: custom-hook\n"
        )
        generated = (
            "repos:\n"
            "- repo: https://github.com/pre-commit/hooks\n"
            "  rev: v4.5.0\n"
            "  hooks:\n"
            "  - id: trailing-whitespace\n"
            "  - id: end-of-file-fixer\n"
        )
        merged, added, kept = merge_precommit_configs(existing, generated)
        # Should keep existing rev and hooks
        assert "v4.4.0" in merged
        assert "custom-hook" in merged
        assert added == 0
        assert kept == 1

    def test_new_repo_appended(self) -> None:
        """Test new repo from generated is appended to existing."""
        existing = (
            "repos:\n"
            "- repo: https://github.com/pre-commit/hooks\n"
            "  rev: v4.5.0\n"
            "  hooks:\n"
            "  - id: trailing-whitespace\n"
        )
        generated = (
            "repos:\n"
            "- repo: https://github.com/astral-sh/ruff-pre-commit\n"
            "  rev: v0.2.0\n"
            "  hooks:\n"
            "  - id: ruff\n"
        )
        merged, added, kept = merge_precommit_configs(existing, generated)
        assert "ruff-pre-commit" in merged
        assert "pre-commit/hooks" in merged
        assert added == 1
        assert kept == 1

    def test_mixed_overlap_and_new(self) -> None:
        """Test mix of overlapping and new repos."""
        existing = (
            "repos:\n"
            "- repo: https://github.com/pre-commit/hooks\n"
            "  rev: v4.5.0\n"
            "  hooks:\n"
            "  - id: trailing-whitespace\n"
        )
        generated = (
            "repos:\n"
            "- repo: https://github.com/pre-commit/hooks\n"
            "  rev: v4.6.0\n"
            "  hooks:\n"
            "  - id: end-of-file-fixer\n"
            "- repo: https://github.com/psf/black\n"
            "  rev: '24.1.0'\n"
            "  hooks:\n"
            "  - id: black\n"
        )
        merged, added, kept = merge_precommit_configs(existing, generated)
        # Existing repo kept with original rev
        assert "v4.5.0" in merged
        # New repo appended
        assert "psf/black" in merged
        assert added == 1
        assert kept == 1


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_malformed_yaml_raises_value_error(self) -> None:
        """Test malformed YAML raises ValueError."""
        with pytest.raises(ValueError, match=r"[Ii]nvalid"):
            merge_precommit_configs("repos: [{bad yaml", "repos:\n- repo: x\n")

    def test_missing_repos_key_in_existing(self) -> None:
        """Test existing config without repos key gets generated repos."""
        existing = "default_language_version:\n  python: python3.11\n"
        generated = (
            "repos:\n"
            "- repo: https://github.com/psf/black\n"
            "  rev: '24.1.0'\n"
            "  hooks:\n"
            "  - id: black\n"
        )
        merged, added, kept = merge_precommit_configs(existing, generated)
        assert "psf/black" in merged
        assert "python3.11" in merged
        assert added == 1
        assert kept == 0

    def test_missing_repos_key_in_generated(self) -> None:
        """Test generated config without repos key returns existing."""
        existing = (
            "repos:\n"
            "- repo: https://github.com/pre-commit/hooks\n"
            "  rev: v4.5.0\n"
            "  hooks:\n"
            "  - id: trailing-whitespace\n"
        )
        merged, added, kept = merge_precommit_configs(existing, "ci:\n  skip: []\n")
        assert "pre-commit/hooks" in merged
        assert added == 0
        assert kept == 1

    def test_none_repos_in_existing(self) -> None:
        """Test existing config with repos: null."""
        existing = "repos:\n"
        generated = (
            "repos:\n"
            "- repo: https://github.com/psf/black\n"
            "  rev: '24.1.0'\n"
            "  hooks:\n"
            "  - id: black\n"
        )
        merged, added, _kept = merge_precommit_configs(existing, generated)
        assert "psf/black" in merged
        assert added == 1

    def test_both_empty_repos(self) -> None:
        """Test both configs have empty repos."""
        _merged, added, kept = merge_precommit_configs("repos:\n", "repos:\n")
        assert added == 0
        assert kept == 0


class TestLocalHooks:
    """``repo: local`` names no source, so its hooks are matched one by one."""

    def test_second_language_adds_its_own_hooks(self) -> None:
        """Both languages' gates survive the merge (#570)."""
        existing = _local(("lint", "./scripts/python/lint.sh"))
        generated = _local(
            ("lint", "./scripts/typescript/lint.sh"),
            ("typecheck", "./scripts/typescript/typecheck.sh"),
        )

        merged = yaml.safe_load(merge_precommit_configs(existing, generated)[0])

        entries = [h["entry"] for repo in merged["repos"] for h in repo["hooks"]]
        assert entries == [
            "./scripts/python/lint.sh",
            "./scripts/typescript/lint.sh",
            "./scripts/typescript/typecheck.sh",
        ]

    def test_running_init_again_adds_nothing(self) -> None:
        """A hook that is already configured isn't repeated."""
        config = _local(("lint", "./scripts/lint.sh"))

        merged = yaml.safe_load(merge_precommit_configs(config, config)[0])

        assert merged == yaml.safe_load(config)

    def test_only_the_missing_hook_is_added(self) -> None:
        """A block that is partly known contributes the rest."""
        existing = _local(("lint", "./scripts/lint.sh"))
        generated = _local(
            ("lint", "./scripts/lint.sh"), ("format", "./scripts/format.sh")
        )

        merged = yaml.safe_load(merge_precommit_configs(existing, generated)[0])

        assert [[h["id"] for h in repo["hooks"]] for repo in merged["repos"]] == [
            ["lint"],
            ["format"],
        ]


def _local(*hooks: tuple[str, str]) -> str:
    """Build a config with one local block of ``(id, entry)`` hooks."""
    return yaml.safe_dump(
        {
            "repos": [
                {
                    "repo": "local",
                    "hooks": [{"id": id_, "entry": entry} for id_, entry in hooks],
                }
            ]
        }
    )


class TestTopLevelKeys:
    """Test preservation of top-level keys."""

    def test_existing_top_level_keys_preserved(self) -> None:
        """Test top-level keys from existing config are preserved."""
        existing = (
            "default_language_version:\n"
            "  python: python3.11\n"
            "ci:\n"
            "  skip:\n"
            "  - mypy\n"
            "repos:\n"
            "- repo: https://github.com/pre-commit/hooks\n"
            "  rev: v4.5.0\n"
            "  hooks:\n"
            "  - id: trailing-whitespace\n"
        )
        generated = (
            "repos:\n"
            "- repo: https://github.com/pre-commit/hooks\n"
            "  rev: v4.5.0\n"
            "  hooks:\n"
            "  - id: trailing-whitespace\n"
        )
        merged, _, _ = merge_precommit_configs(existing, generated)
        assert "python3.11" in merged
        assert "mypy" in merged

    def test_new_top_level_keys_from_generated(self) -> None:
        """Test new top-level keys from generated are added."""
        existing = (
            "repos:\n"
            "- repo: https://github.com/pre-commit/hooks\n"
            "  rev: v4.5.0\n"
            "  hooks:\n"
            "  - id: trailing-whitespace\n"
        )
        generated = (
            "default_language_version:\n"
            "  python: python3.12\n"
            "repos:\n"
            "- repo: https://github.com/pre-commit/hooks\n"
            "  rev: v4.5.0\n"
            "  hooks:\n"
            "  - id: trailing-whitespace\n"
        )
        merged, _, _ = merge_precommit_configs(existing, generated)
        assert "python3.12" in merged


class TestOutputFormat:
    """Test that output is valid YAML."""

    def test_output_is_valid_yaml(self) -> None:
        """Test merged output can be parsed back as YAML."""
        existing = (
            "repos:\n"
            "- repo: https://github.com/pre-commit/hooks\n"
            "  rev: v4.5.0\n"
            "  hooks:\n"
            "  - id: trailing-whitespace\n"
        )
        generated = (
            "repos:\n"
            "- repo: https://github.com/psf/black\n"
            "  rev: '24.1.0'\n"
            "  hooks:\n"
            "  - id: black\n"
        )
        merged, _, _ = merge_precommit_configs(existing, generated)
        parsed = yaml.safe_load(merged)
        assert "repos" in parsed
        assert len(parsed["repos"]) == 2


class TestOutputFidelity:
    """Pin the exact dump formatting and error wording the merge relies on."""

    _TWO_REPOS = (
        "repos:\n"
        "- repo: https://github.com/pre-commit/hooks\n"
        "  rev: v4.5.0\n"
        "  hooks:\n"
        "  - id: trailing-whitespace\n"
    )
    _GENERATED = (
        "repos:\n"
        "- repo: https://github.com/psf/black\n"
        "  rev: '24.1.0'\n"
        "  hooks:\n"
        "  - id: black\n"
    )

    def test_output_uses_block_style_not_flow(self) -> None:
        """``default_flow_style`` must stay False (block YAML, never inline)."""
        merged, _, _ = merge_precommit_configs(self._TWO_REPOS, self._GENERATED)
        # Block style puts "repos:" on its own line and uses no flow braces;
        # default_flow_style=True would emit "repos: [{...}]" on one line.
        assert "repos:\n" in merged
        assert "{" not in merged
        assert merged.count("\n") >= 5

    def test_output_preserves_insertion_order_not_sorted(self) -> None:
        """``sort_keys`` must stay False: a key sorting after 'repos' stays first."""
        existing = "zzz_marker: keep-me\n" + self._TWO_REPOS
        merged, _, _ = merge_precommit_configs(existing, self._GENERATED)
        # With sort_keys=True, 'repos' would sort before 'zzz_marker'.
        assert merged.index("zzz_marker") < merged.index("repos:")

    def test_repos_key_appended_after_other_top_level_keys(self) -> None:
        """The repos-skip in _merge_top_level_keys defers 'repos' to the end."""
        existing = self._TWO_REPOS + "aaa_marker: keep-me\n"
        merged, _, _ = merge_precommit_configs(existing, self._GENERATED)
        # Without the skip, 'repos' keeps its original first position instead
        # of being re-appended last (it sorts before 'aaa_marker' here anyway).
        assert merged.index("aaa_marker") < merged.index("repos:")

    def test_malformed_yaml_message_starts_with_invalid_yaml(self) -> None:
        """The ValueError message begins exactly with 'Invalid YAML'."""
        with pytest.raises(ValueError, match="Invalid YAML") as exc:
            merge_precommit_configs("repos: [{bad yaml", "repos:\n- repo: x\n")
        # startswith (not `in`) is what kills the XX-wrap mutation.
        assert str(exc.value).startswith("Invalid YAML")

    def test_non_mapping_existing_raises_descriptive_type_error(self) -> None:
        """A non-mapping existing config raises a TypeError naming the bad type."""
        with pytest.raises(TypeError, match="Invalid pre-commit config") as exc:
            merge_precommit_configs("- item-a\n- item-b\n", "repos:\n- repo: x\n")
        message = str(exc.value)
        # startswith (not `in`) is what kills the XX-wrap mutation.
        assert message.startswith("Invalid pre-commit config")
        assert "list" in message
