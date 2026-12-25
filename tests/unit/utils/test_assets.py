"""Tests for locating the reference files in a checkout and in a wheel."""

from __future__ import annotations

from typing import TYPE_CHECKING

from start_green_stay_green.utils import assets

if TYPE_CHECKING:
    from pathlib import Path


class TestResolveAssetRoot:
    """``resolve_asset_root`` picks the bundled copy only when it exists."""

    def test_checkout_uses_the_repository_root(self, tmp_path: Path) -> None:
        package_dir = tmp_path / "start_green_stay_green"
        package_dir.mkdir()

        assert assets.resolve_asset_root(package_dir) == tmp_path

    def test_installed_wheel_uses_the_bundled_directory(self, tmp_path: Path) -> None:
        package_dir = tmp_path / "start_green_stay_green"
        bundled = package_dir / "_assets"
        bundled.mkdir(parents=True)

        assert assets.resolve_asset_root(package_dir) == bundled

    def test_a_file_named_like_the_bundle_is_not_a_bundle(self, tmp_path: Path) -> None:
        package_dir = tmp_path / "start_green_stay_green"
        package_dir.mkdir()
        (package_dir / "_assets").write_text("", encoding="utf-8")

        assert assets.resolve_asset_root(package_dir) == tmp_path


def test_asset_root_holds_every_asset_a_generator_reads() -> None:
    """The module-level root works for the environment running the tests."""
    for relative in (
        "reference/ci/python.yml",
        "reference/claude/CLAUDE.md",
        "reference/skills",
        "reference/ralph",
        "templates/github/code_review.yml.j2",
        ".claude/agents/chief-architect.md",
        ".github/workflows/metrics.yml",
        "scripts/collect_metrics.py",
    ):
        assert (assets.ASSET_ROOT / relative).exists(), relative
