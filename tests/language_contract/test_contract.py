"""Every language keeps the same contract (Geoffe-Ga/app-goblin#215).

A new project has one check script that CI runs too, versions that don't
move, checks that read the app's own folder, flaws that those checks must
catch, and jobs that end within 15 minutes.

Everything here works offline. ``scripts/first_run.py`` is the other half: it
runs the checks for real, and plants the flaws.
"""

from __future__ import annotations

from collections.abc import Iterator
import importlib
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any

import pytest
import yaml

from start_green_stay_green.generators.base import SUPPORTED_LANGUAGES
from tests.language_contract.contract import CONTRACT
from tests.language_contract.contract import MAX_MINUTES
from tests.language_contract.contract import Terms
from tests.language_contract.contract import WITHOUT_FLAWS

_ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(_ROOT / "scripts"))
first_run = importlib.import_module("first_run")
planted_flaws = importlib.import_module("planted_flaws")

# Each way that a manifest names a dependency's version, and the ways of
# writing one that can resolve to something newer later.
_VERSIONS = (
    r"<version>([^<]+)</version>",
    r'<PackageReference [^>]*Version="([^"]+)"',
    r'\) version "([^"]+)"',
    r'\("[\w.-]+:[\w.-]+:([^":]+)"\)',
    r"^[\w.-]+/([^\s/]+)$",
)
_MOVES = re.compile(r"[\[\](),*+^~<>]|latest|release$|snapshot", re.IGNORECASE)


@pytest.fixture(scope="module", params=SUPPORTED_LANGUAGES)
def language(request: pytest.FixtureRequest) -> str:
    """Name each supported language in turn."""
    return str(request.param)


@pytest.fixture(scope="module")
def project(language: str, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a project in that language, once."""
    generated: Path = first_run.generate(language, tmp_path_factory.mktemp(language))
    return generated


@pytest.fixture
def terms(language: str) -> Terms:
    """Look up that language's terms."""
    return CONTRACT[language]


def _tracked(project: Path) -> set[str]:
    return set(first_run.git(project, "ls-files").splitlines())


def _is_ignored(project: Path, name: str) -> bool:
    """Ask git whether it would leave a file out of a commit."""
    result = subprocess.run(  # noqa: S603  # app-goblin#215: fixed arguments
        ["git", "check-ignore", "--quiet", "--no-index", name],  # noqa: S607  # PATH
        cwd=project,
        check=False,
    )
    return result.returncode == 0


def test_every_language_has_terms() -> None:
    """A language that's added later can't skip the contract."""
    assert set(CONTRACT) == set(SUPPORTED_LANGUAGES)


class TestOneCheckScript:
    """``scripts/check-all.sh`` is what people run, and what CI runs."""

    def test_ci_runs_it_and_nothing_else(self, language: str, project: Path) -> None:
        """Reading the jobs refuses a workflow with checks of its own."""
        jobs = first_run.read_jobs(project, language)

        assert any(first_run.runs_every_check(job) for job in jobs)

    @pytest.mark.skipif(sys.platform == "win32", reason="runs a POSIX shell script")
    def test_one_failing_check_fails_it(self, project: Path, tmp_path: Path) -> None:
        """It runs them all, then fails and names the ones that failed."""
        scripts = tmp_path / "scripts"
        shutil.copytree(project / "scripts", scripts)
        checks = list(planted_flaws.read_checks(project))
        for name in checks:
            (scripts / name).write_text(f"#!/bin/sh\necho ran {name}\n")

        assert len(checks) >= 4
        assert self._run(scripts).returncode == 0
        for broken in checks:
            text = (scripts / broken).read_text()
            (scripts / broken).write_text(f"{text}exit 1\n")
            result = self._run(scripts)
            (scripts / broken).write_text(text)

            assert result.returncode == 1, broken
            assert re.findall(r"^ran (\S+)$", result.stdout, re.MULTILINE) == checks
            assert re.search(r"Failed.*: \w+", result.stdout + result.stderr)

    @staticmethod
    def _run(scripts: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603  # app-goblin#215: script sgsg generated
            [str(scripts / "check-all.sh")],
            capture_output=True,
            text=True,
            check=False,
        )


class TestVersionsStayPut:
    """A project gets the same versions next month as today."""

    def test_a_lockfile_is_committed(self, project: Path, terms: Terms) -> None:
        """Or it will be, with the first dependency."""
        if terms.lockfile is None:
            assert list(_versions(project, terms))
            return
        assert not _is_ignored(project, terms.lockfile)
        assert (terms.lockfile in _tracked(project)) is not terms.locks_nothing_yet

    def test_without_one_the_manifest_names_exact_versions(
        self, project: Path, terms: Terms
    ) -> None:
        """A range, or "latest", would resolve to something else one day."""
        if terms.lockfile is None:
            moving = [v for v in _versions(project, terms) if _MOVES.search(v)]

            assert not moving

    @pytest.mark.parametrize(
        "version", ["[1.0,2.0)", "1.+", "1.*", "LATEST", "2.0-SNAPSHOT", ">1", "^1.2"]
    )
    def test_a_version_that_moves_is_recognized(self, version: str) -> None:
        """The pattern above is worth something."""
        assert _MOVES.search(version)


def _versions(project: Path, terms: Terms) -> Iterator[str]:
    """Find every version that a language's manifests name."""
    for name in terms.manifests:
        text = (project / name).read_text(encoding="utf-8")
        for pattern in _VERSIONS:
            yield from re.findall(pattern, text, re.MULTILINE)


def test_the_app_has_its_own_folder(project: Path, terms: Terms) -> None:
    """The starter code is there, and git has it."""
    folder = f"{terms.app}/"

    assert [name for name in _tracked(project) if name.startswith(folder)]


def _flaws(language: str) -> tuple[Any, ...]:
    """Read a language's flaws, which :data:`WITHOUT_FLAWS` may excuse."""
    assert planted_flaws.has_flaws(language) is (language not in WITHOUT_FLAWS)
    return () if language in WITHOUT_FLAWS else planted_flaws.read_flaws(language)


class TestPlantedFlaws:
    """Each language's flaws fit its projects, and leave out no check."""

    def test_every_check_has_one_to_catch(self, language: str, project: Path) -> None:
        """A check that no flaw can fail might not be checking anything."""
        flaws = _flaws(language)

        if flaws:
            checks = planted_flaws.read_checks(project)
            assert {flaw.check for flaw in flaws} == set(checks)

    def test_each_fits_a_new_project(self, language: str, project: Path) -> None:
        """Planting one changes files that git sees, and taking it out undoes it."""
        for flaw in _flaws(language):
            planted_flaws.plant(project, flaw)
            changed = first_run.dirty_files(project)
            planted_flaws.take_out(project, flaw)

            assert len(changed) == len(flaw.files) + len(flaw.edits), flaw.name
            assert first_run.dirty_files(project) == []

    def test_the_first_ones_are_in_the_apps_folder(
        self, language: str, terms: Terms
    ) -> None:
        """The checks of the code's form and content have to look there."""
        for flaw in _flaws(language):
            if flaw.check in {"format.sh", "lint.sh"}:
                names = [*flaw.files, *flaw.edits]
                assert all(name.startswith(f"{terms.app}/") for name in names)


def test_every_job_ends_within_15_minutes(project: Path) -> None:
    """GitHub stops a job that goes on for longer."""
    workflow = yaml.safe_load((project / first_run.WORKFLOW).read_text("utf-8"))
    limits = {
        job_id: job.get("timeout-minutes")
        for job_id, job in workflow["jobs"].items()
        if first_run.runs_on_push(job_id, job)
    }

    assert limits
    assert all(limit and limit <= MAX_MINUTES for limit in limits.values()), limits
