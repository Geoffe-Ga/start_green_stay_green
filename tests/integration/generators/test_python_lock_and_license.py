"""A new app gets exact versions, a .gitignore and an honest license.

Everything here works offline. Geoffe-Ga/app-goblin#72.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib
import zipfile

from packaging.requirements import Requirement
import pytest
from typer.testing import CliRunner
from typer.testing import Result
import yaml

from start_green_stay_green.cli import app
from start_green_stay_green.generators.base import SUPPORTED_LANGUAGES

#: Commit hook repository → the package that check-all.sh runs instead.
HOOK_PACKAGES = {
    "astral-sh/ruff-pre-commit": "ruff",
    "psf/black": "black",
    "PyCQA/isort": "isort",
    "pre-commit/mirrors-mypy": "mypy",
    "PyCQA/bandit": "bandit",
    "pypa/pip-audit": "pip-audit",
    "jendrikseipp/vulture": "vulture",
}


def _init(output: Path, *options: str, language: str = "python") -> Result:
    """Run ``green init`` for an app called sample-app."""
    base = ["init", "-n", "sample-app", "-l", language, "-o", str(output)]
    return CliRunner().invoke(app, [*base, "--offline", "--no-interactive", *options])


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Generate a fresh Python app."""
    result = _init(tmp_path)
    assert result.exit_code == 0, result.output
    return tmp_path / "sample-app"


def _pyproject(project: Path) -> dict[str, dict[str, object]]:
    """Parse the app's pyproject.toml."""
    return tomllib.loads((project / "pyproject.toml").read_text(encoding="utf-8"))


def _locked(project: Path) -> dict[str, str]:
    """Read the lock as package → version, for packages with one version."""
    lines = (project / "requirements.lock").read_text(encoding="utf-8").splitlines()
    pins = [Requirement(line) for line in lines if line and line[0] not in "# "]
    return {pin.name: str(pin.specifier).removeprefix("==") for pin in pins}


def _check_lock(project: Path) -> subprocess.CompletedProcess[str]:
    """Run ``lock.sh --check`` with this interpreter first on PATH."""
    bash = shutil.which("bash")
    assert bash is not None, "bash not found on PATH"
    path = os.pathsep.join([str(Path(sys.executable).parent), os.environ["PATH"]])
    return subprocess.run(  # noqa: S603  # app-goblin#72: script sgsg generated
        [bash, "scripts/lock.sh", "--check"],
        cwd=project,
        env=os.environ | {"PATH": path, "PYTHONUTF8": "1"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


class TestLock:
    """Two installs a week apart get the same versions."""

    def test_every_line_is_an_exact_version(self, project: Path) -> None:
        """No range is left for pip to resolve on the day."""
        text = (project / "requirements.lock").read_text(encoding="utf-8")
        pins = [line for line in text.splitlines() if line and line[0] not in "# "]

        assert len(pins) > 50
        for pin in pins:
            assert [s.operator for s in Requirement(pin).specifier] == ["=="], pin

    def test_the_lock_covers_what_the_app_asks_for(self, project: Path) -> None:
        """sgsg's stored lock keeps up with the requirements it writes."""
        result = _check_lock(project)

        assert result.returncode == 0, result.stderr

    @pytest.mark.parametrize(
        ("line", "problem"),
        [
            ("flask>=3.0", "asks for flask>=3.0; the lock has no version of it"),
            ("PyYAML<6", "asks for PyYAML<6; the lock has 6."),
        ],
    )
    def test_a_requirement_nobody_locked_is_named(
        self, project: Path, line: str, problem: str
    ) -> None:
        """Changing requirements.txt alone fails with the way to fix it."""
        with (project / "requirements.txt").open("a", encoding="utf-8") as file:
            file.write(f"{line}  # added by hand\n")

        result = _check_lock(project)

        assert result.returncode == 1
        assert problem in result.stderr
        assert "Run ./scripts/lock.sh" in result.stderr

    def test_commit_hooks_use_the_locked_versions(self, project: Path) -> None:
        """A hook and check-all.sh never disagree about the same file."""
        config = yaml.safe_load(
            (project / ".pre-commit-config.yaml").read_text(encoding="utf-8")
        )
        hooks = {
            repo["repo"].removeprefix("https://github.com/"): repo["rev"]
            for repo in config["repos"]
        }
        locked = _locked(project)

        versions = {
            package: hooks[repo].removeprefix("v")
            for repo, package in HOOK_PACKAGES.items()
        }

        assert versions == {package: locked[package] for package in versions}

    def test_ci_installs_the_lock(self, project: Path) -> None:
        """Both workflows install the same versions a person does."""
        workflows = project / ".github" / "workflows"
        for name in ("ci.yml", "mutation.yml"):
            text = (workflows / name).read_text(encoding="utf-8")
            assert "pip install -r requirements.lock\n" in text


class TestGitignore:
    """What the checks leave behind stays out of the repository."""

    @pytest.mark.parametrize(
        "entry", ["__pycache__/", ".venv/", ".mutmut-cache", "htmlcov/", ".env"]
    )
    def test_entry(self, project: Path, entry: str) -> None:
        """Caches, reports, environments and secrets are ignored."""
        lines = (project / ".gitignore").read_text(encoding="utf-8").splitlines()

        assert entry in lines

    def test_an_existing_gitignore_is_kept(self, tmp_path: Path) -> None:
        """Running init in a repository doesn't replace its own rules."""
        (tmp_path / "sample-app").mkdir()
        existing = tmp_path / "sample-app" / ".gitignore"
        existing.write_text("mine/\n", encoding="utf-8")

        _init(tmp_path)

        assert existing.read_text(encoding="utf-8") == "mine/\n"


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

    def test_mit_reaches_every_place(self, tmp_path: Path) -> None:
        """File, README, manifest and wheel all agree."""
        result = _init(tmp_path, "--license", "MIT", "--copyright-holder", "Ada L")
        assert result.exit_code == 0, result.output
        project = tmp_path / "sample-app"

        assert " Ada L\n" in (project / "LICENSE").read_text(encoding="utf-8")
        assert "MIT. See [LICENSE](LICENSE)." in (project / "README.md").read_text(
            encoding="utf-8"
        )
        metadata = _pyproject(project)["project"]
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
