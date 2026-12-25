"""A project names the license its owner picked, or says it has none.

Everything here works offline. Geoffe-Ga/app-goblin#72.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tomllib
import zipfile

import pytest
from typer.testing import CliRunner
from typer.testing import Result

from start_green_stay_green.cli import app
from start_green_stay_green.generators.base import SUPPORTED_LANGUAGES


def _init(output: Path, *options: str, language: str = "python") -> Result:
    """Run ``green init`` for an app called sample-app."""
    base = ["init", "-n", "sample-app", "-l", language, "-o", str(output)]
    return CliRunner().invoke(app, [*base, "--offline", "--no-interactive", *options])


class TestLicense:
    """No file claims a license that isn't there."""

    @pytest.mark.parametrize("language", SUPPORTED_LANGUAGES)
    def test_without_a_choice_nothing_claims_one(
        self, tmp_path: Path, language: str
    ) -> None:
        """The README says there is none, and no manifest names one."""
        result = _init(tmp_path, language=language)
        assert result.exit_code == 0, result.output
        project = tmp_path / "sample-app"

        assert not (project / "LICENSE").exists()
        assert "has no license yet" in (project / "README.md").read_text("utf-8")
        for manifest in ("pyproject.toml", "package.json", "Cargo.toml"):
            path = project / manifest
            assert not path.exists() or "MIT" not in path.read_text("utf-8")

    @pytest.mark.parametrize("options", [(), ("--license", "apache-2.0")])
    def test_the_npm_lock_agrees_with_the_manifest(
        self, tmp_path: Path, options: tuple[str, ...]
    ) -> None:
        """package-lock.json repeats the project's own license."""
        _init(tmp_path, *options, language="typescript")
        files = [
            json.loads((tmp_path / "sample-app" / name).read_text(encoding="utf-8"))
            for name in ("package.json", "package-lock.json")
        ]

        expected = "Apache-2.0" if options else "UNLICENSED"
        assert files[0]["license"] == expected
        assert files[1]["packages"][""]["license"] == expected

    def test_a_crate_without_a_license_is_not_published(self, tmp_path: Path) -> None:
        """crates.io refuses one, and cargo-deny skips it only when marked."""
        _init(tmp_path, language="rust")
        manifest = tmp_path / "sample-app" / "Cargo.toml"
        package = tomllib.loads(manifest.read_text(encoding="utf-8"))["package"]

        assert package["publish"] is False
        assert "license" not in package

    def test_mit_reaches_every_place(self, tmp_path: Path) -> None:
        """File, README, manifest and wheel all agree."""
        result = _init(tmp_path, "--license", "MIT", "--copyright-holder", "Ada L")
        assert result.exit_code == 0, result.output
        project = tmp_path / "sample-app"

        assert " Ada L\n" in (project / "LICENSE").read_text(encoding="utf-8")
        assert "MIT. See [LICENSE](LICENSE)." in (project / "README.md").read_text(
            encoding="utf-8"
        )
        metadata = tomllib.loads(
            (project / "pyproject.toml").read_text(encoding="utf-8")
        )["project"]
        assert metadata["license"] == "MIT"
        assert metadata["license-files"] == ["LICENSE"]

        build = "from setuptools.build_meta import build_wheel; build_wheel('dist')"
        built = subprocess.run(  # noqa: S603  # app-goblin#72: fixed arguments
            [sys.executable, "-W", "error::DeprecationWarning", "-c", build],
            cwd=project,
            capture_output=True,
            text=True,
            check=False,
        )
        assert built.returncode == 0, built.stderr
        (wheel,) = (project / "dist").glob("*.whl")
        with zipfile.ZipFile(wheel) as archive:
            names = archive.namelist()
        assert "sample_app-0.1.0.dist-info/licenses/LICENSE" in names

    @pytest.mark.parametrize(
        ("language", "manifest", "claim"),
        [
            ("python", "pyproject.toml", 'license = "Apache-2.0"'),
            ("typescript", "package.json", '"license": "Apache-2.0"'),
            ("rust", "Cargo.toml", 'license = "Apache-2.0"'),
        ],
    )
    def test_the_manifest_names_the_license_picked(
        self, tmp_path: Path, language: str, manifest: str, claim: str
    ) -> None:
        """Every manifest that can name a license names the right one."""
        _init(tmp_path, "--license", "apache-2.0", language=language)
        project = tmp_path / "sample-app"

        assert claim in (project / manifest).read_text(encoding="utf-8")
        assert (project / "LICENSE").is_file()

    @pytest.mark.parametrize(
        ("choice", "message"),
        [("mit", "--copyright-holder"), ("gpl", "Unknown license: gpl")],
    )
    def test_a_choice_that_cannot_work_writes_nothing(
        self, tmp_path: Path, choice: str, message: str
    ) -> None:
        """The command stops before it creates the project."""
        result = _init(tmp_path, "--license", choice)

        assert result.exit_code == 1
        assert message in result.output
        assert not (tmp_path / "sample-app").exists()
