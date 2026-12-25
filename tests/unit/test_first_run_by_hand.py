"""A first run also covers the scripts that CI never calls.

``scripts/first_run.py`` runs a new Python project's CI. A script outside it,
such as ``mutation.sh``, could break and nobody would know until somebody
needed it (Geoffe-Ga/app-goblin#73).
"""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from tests.unit.test_first_run import first_run


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a Python project once, optional extras included."""
    generated: Path = first_run.generate("python", tmp_path_factory.mktemp("app"))
    return generated


def _commands(project: Path) -> str:
    """Join every command a Python first run gives to bash."""
    steps = first_run.read_jobs(project, "python")[0].steps
    return "\n".join(step.get("run", "") for step in steps)


def test_every_script_is_run(project: Path) -> None:
    """A script added to new projects can't be left out by accident.

    The dashboard's ``collect_metrics.py`` has its own workflow and tests.
    """
    scripts = {
        path.name
        for path in (project / "scripts").iterdir()
        if path.suffix in {".py", ".sh"}
    }
    check_all = (project / "scripts" / "check-all.sh").read_text(encoding="utf-8")
    ran = _commands(project) + check_all

    assert {name for name in scripts if name not in ran} == {"collect_metrics.py"}


def test_every_python_version_runs_them(project: Path) -> None:
    """Each matrix job ends with the same steps."""
    by_hand = first_run.HAND_RUN_STEPS["python"]
    jobs = first_run.read_jobs(project, "python")

    assert len(jobs) > 1
    assert all(job.steps[-len(by_hand) :] == by_hand for job in jobs)


@pytest.mark.skipif(sys.platform == "win32", reason="runs steps in a POSIX shell")
@pytest.mark.parametrize("broken", [False, True])
def test_a_broken_status_script_is_noticed(
    project: Path, tmp_path: Path, *, broken: bool
) -> None:
    """The stand-in for gh is enough for the script to reach a verdict."""
    copy = tmp_path / "app"
    shutil.copytree(project, copy)
    script = copy / "scripts" / "pr-status.sh"
    if broken:
        text = script.read_text(encoding="utf-8")
        start = "set -euo pipefail\n"
        script.write_text(text.replace(start, f"{start}false\n", 1), encoding="utf-8")
    step = first_run.HAND_RUN_STEPS["python"][-1]

    result = subprocess.run(  # noqa: S603  # app-goblin#73: this repo's own step
        ["bash", "-e", "-c", step["run"]],  # noqa: S607  # bash from PATH
        cwd=copy,
        capture_output=True,
        text=True,
        check=False,
    )

    assert (result.returncode == 0) is not broken, result.stderr
    assert ("Verdict: READY TO MERGE" in result.stdout) is not broken
