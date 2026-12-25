"""A new Python app builds, and passes its own tools, before anyone edits it.

Everything here works offline. Geoffe-Ga/app-goblin#70.
"""

from __future__ import annotations

import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import zipfile

import pytest
from typer.testing import CliRunner

from start_green_stay_green.cli import app


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Generate a fresh Python app, offline."""
    result = CliRunner().invoke(
        app,
        [
            "init",
            "--project-name",
            "sample-app",
            "-l",
            "python",
            "-o",
            str(tmp_path),
            "--offline",
            "--no-interactive",
        ],
    )
    assert result.exit_code == 0, result.output
    return tmp_path / "sample-app"


def _python(args: list[str], project: Path) -> subprocess.CompletedProcess[str]:
    """Run this interpreter from the generated app's root."""
    return subprocess.run(  # noqa: S603  # app-goblin#70: fixed arguments
        [sys.executable, *args],
        cwd=project,
        env=os.environ | {"PYTHONUTF8": "1"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _wheel_contents(project: Path) -> list[str]:
    """Build the app's wheel with the installed setuptools and list it."""
    build = "from setuptools.build_meta import build_wheel; build_wheel('dist')"
    result = _python(["-c", build], project)
    assert result.returncode == 0, result.stdout + result.stderr

    (wheel,) = (project / "dist").glob("*.whl")
    with zipfile.ZipFile(wheel) as archive:
        return archive.namelist()


def test_the_wheel_holds_the_package_and_nothing_else(project: Path) -> None:
    """``plans/`` and ``scripts/`` sit beside the package without confusing it."""
    names = _wheel_contents(project)

    assert sorted(n for n in names if ".dist-info/" not in n) == [
        "sample_app/__init__.py",
        "sample_app/main.py",
    ]


def test_a_nested_package_is_in_the_wheel(project: Path) -> None:
    """Code added later in a subpackage ships too."""
    nested = project / "sample_app" / "api"
    nested.mkdir()
    (nested / "__init__.py").write_text('"""API."""\n', encoding="utf-8")

    assert "sample_app/api/__init__.py" in _wheel_contents(project)


def test_bandit_passes_on_every_file_sgsg_writes(project: Path) -> None:
    """The commit hook reads ``scripts/`` as well as the package."""
    result = _python(["-m", "bandit", "-q", "-r", ".", "-c", "pyproject.toml"], project)

    assert result.returncode == 0, result.stdout


def test_ruff_formats_nothing_sgsg_wrote(project: Path) -> None:
    """Newer Ruff formats code in Markdown, so ``.claude/`` is left out."""
    result = _python(["-m", "ruff", "format", "--check", "."], project)

    assert result.returncode == 0, result.stdout


def test_every_file_ends_with_a_newline(project: Path) -> None:
    """The end-of-file commit hook has nothing to fix."""
    unfinished = [
        str(path.relative_to(project))
        for path in project.rglob("*")
        if path.is_file() and path.stat().st_size and path.read_bytes()[-1:] != b"\n"
    ]

    assert not unfinished


@pytest.mark.parametrize(
    ("arguments", "total", "survivors"),
    [([], 3, 1), (["main.py"], 2, 0), (["other.py"], 1, 1)],
)
def test_mutation_analysis_counts_the_files_asked_for(
    project: Path, arguments: list[str], total: int, survivors: int
) -> None:
    """With no file it counts them all; with one it counts that file."""
    with sqlite3.connect(project / ".mutmut-cache") as cache:
        cache.executescript("""
            CREATE TABLE SourceFile (id INTEGER, filename TEXT);
            CREATE TABLE Line (id INTEGER, sourcefile INTEGER, line_number INTEGER);
            CREATE TABLE Mutant (id INTEGER, line INTEGER, status TEXT);
            INSERT INTO SourceFile VALUES (1, 'sample_app/main.py');
            INSERT INTO SourceFile VALUES (2, 'sample_app/other.py');
            INSERT INTO Line VALUES (1, 1, 10), (2, 2, 20);
            INSERT INTO Mutant VALUES (1, 1, 'ok_killed'), (2, 1, 'ok_killed');
            INSERT INTO Mutant VALUES (3, 2, 'bad_survived');
        """)
    cache.close()

    result = _python(["scripts/analyze_mutations.py", *arguments], project)

    assert f"Total mutants: {total}\n" in result.stdout, result.stderr
    assert result.stdout.count("Mutant 3: sample_app/other.py:20") == survivors


def test_the_weekly_mutation_workflow_is_written(project: Path) -> None:
    """``green init`` itself writes it, and it runs the app's own script."""
    workflow = project / ".github" / "workflows" / "mutation.yml"

    assert "run: ./scripts/mutation.sh" in workflow.read_text(encoding="utf-8")
