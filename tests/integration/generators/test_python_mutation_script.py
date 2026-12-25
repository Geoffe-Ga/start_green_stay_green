"""The generated mutation.sh judges the score mutmut really got.

It used to look for totals that mutmut 2 doesn't print, find none, and
pass every time (Geoffe-Ga/app-goblin#71). A stand-in for mutmut leaves a
prepared cache behind here, so each result is exact and nothing slow runs.
"""

from __future__ import annotations

from contextlib import closing
from importlib import import_module
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

from click.testing import CliRunner
import pytest

from start_green_stay_green.generators.scripts import ScriptConfig
from start_green_stay_green.generators.scripts import ScriptsGenerator

MUTMUT = """\
#!/usr/bin/env bash
[ "$1" = run ] || exit 0
[ ! -f prepared-cache ] || cp prepared-cache .mutmut-cache
exit "$MUTMUT_RUN_EXIT"
"""


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Write the generated scripts, and a mutmut that does what it's told."""
    ScriptsGenerator(
        tmp_path / "scripts",
        ScriptConfig(language="python", package_name="sample_app"),
        project_root=tmp_path,
    ).generate()
    stub = tmp_path / "bin" / "mutmut"
    stub.parent.mkdir()
    stub.write_text(MUTMUT, encoding="utf-8", newline="\n")
    stub.chmod(0o755)
    return tmp_path


def _write_cache(
    project: Path, statuses: list[str], name: str = "prepared-cache"
) -> None:
    """Prepare the cache mutmut will leave, with one mutant for each status."""
    with closing(sqlite3.connect(project / name)) as cache, cache:
        cache.execute("CREATE TABLE Mutant (id INTEGER PRIMARY KEY, status TEXT)")
        cache.executemany(
            "INSERT INTO Mutant (status) VALUES (?)", [(s,) for s in statuses]
        )


def _run(
    project: Path, *arguments: str, mutmut_exit: int = 0
) -> subprocess.CompletedProcess[str]:
    """Run the generated script with the stand-in first on PATH."""
    bash = shutil.which("bash")
    assert bash is not None, "bash not found on PATH"
    interpreter = str(Path(sys.executable).parent)
    path = os.pathsep.join([str(project / "bin"), interpreter, os.environ["PATH"]])
    return subprocess.run(  # noqa: S603  # app-goblin#71: script sgsg generated
        [bash, "scripts/mutation.sh", *arguments],
        cwd=project,
        env=os.environ | {"PATH": path, "MUTMUT_RUN_EXIT": str(mutmut_exit)},
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


@pytest.mark.parametrize(
    ("killed", "survived", "score", "code"),
    [
        (0, 5, "0.0", 1),
        (79, 21, "79.0", 1),
        (80, 20, "80.0", 0),
        (3, 0, "100.0", 0),
    ],
)
def test_the_score_decides(
    project: Path, killed: int, survived: int, score: str, code: int
) -> None:
    """80% passes and anything less fails, down to tests that check nothing."""
    _write_cache(project, ["ok_killed"] * killed + ["bad_survived"] * survived)

    result = _run(project)

    assert f"Mutation Score: {score}%" in result.stdout, result.stderr
    assert result.returncode == code


def test_a_timeout_is_not_a_kill(project: Path) -> None:
    """Every mutant counts toward the total, however it ended."""
    _write_cache(project, ["ok_killed", "bad_timeout", "ok_suspicious", "bad_survived"])

    result = _run(project)

    assert "Mutation Score: 25.0%" in result.stdout, result.stderr
    assert result.returncode == 1


def test_the_minimum_can_be_changed(project: Path) -> None:
    """``--min-score`` moves the line the score is held to."""
    _write_cache(project, ["ok_killed", "bad_survived"])

    assert _run(project, "--min-score", "50").returncode == 0
    assert _run(project, "--min-score", "51").returncode == 1


def test_no_mutants_is_an_error(project: Path) -> None:
    """Nothing ran, so there is nothing to pass."""
    _write_cache(project, [])

    result = _run(project)

    assert result.returncode == 2
    assert "no mutants ran" in result.stderr


def test_no_cache_is_an_error(project: Path) -> None:
    """A missing cache isn't read as zero of everything."""
    result = _run(project)

    assert result.returncode == 2
    assert "could not read mutmut's cache" in result.stderr


def test_untested_mutants_are_an_error(project: Path) -> None:
    """A run that was cut short can't vouch for the mutants it missed."""
    _write_cache(project, ["ok_killed"] * 9 + ["untested"])

    result = _run(project)

    assert result.returncode == 2
    assert "1 mutants were never tested" in result.stderr


def test_kills_from_an_earlier_run_do_not_count(project: Path) -> None:
    """mutmut would keep a kill even when the test behind it is gone."""
    _write_cache(project, ["ok_killed"] * 10, name=".mutmut-cache")

    result = _run(project)

    assert result.returncode == 2
    assert "could not read mutmut's cache" in result.stderr


def test_a_failed_run_has_no_score(project: Path) -> None:
    """If mutmut stops early, what it had so far isn't a result."""
    _write_cache(project, ["ok_killed"] * 10)

    result = _run(project, mutmut_exit=1)

    assert result.returncode == 2
    assert "mutmut stopped" in result.stderr


@pytest.mark.parametrize(("error", "code"), [(None, 0), (OSError("disk full"), 1)])
def test_the_real_mutmut_fails_only_when_it_stops_early(
    error: Exception | None, code: int
) -> None:
    """With ``--CI``, mutants that survived don't look like a failed run.

    The script reads any failure of ``mutmut run`` as "there is no score",
    which is right only while mutmut keeps this promise.
    """
    mutmut = import_module("mutmut")
    progress = mutmut.Progress(total=4, output_legend={})
    progress.surviving_mutants = 1
    progress.surviving_mutants_timeout = 1
    progress.suspicious_mutants = 1

    assert mutmut.compute_exit_code(progress, error, ci=True) == code


def test_the_real_mutmut_has_the_options_the_script_uses() -> None:
    """An option mutmut doesn't know would fail every run."""
    command_line = import_module("mutmut.__main__").climain
    run_help = CliRunner().invoke(command_line, ["run", "--help"]).output

    assert "--CI" in run_help
    assert "--no-progress" in run_help
