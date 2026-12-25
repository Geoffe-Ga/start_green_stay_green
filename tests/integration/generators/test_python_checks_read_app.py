"""A generated Python app's checks must read the app's own code.

Bandit and Xenon exit 0 when the folder they are given doesn't exist, so
a check aimed at the wrong folder passes without reading a line
(Geoffe-Ga/app-goblin#68). These tests plant a problem in a freshly
generated app and run the scripts that its CI, and a person, run.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
from typer.testing import CliRunner

from start_green_stay_green.cli import app

PACKAGE = "sample_app"

PLANTED_EVAL = '''"""Planted module."""


def run(user_input: str) -> object:
    """Evaluate whatever the user typed."""
    return eval(user_input)
'''

PLANTED_BRANCHES = (
    '"""Planted module."""\n\n\ndef pick(value: int) -> int:\n'
    '    """Pick a number through far too many branches."""\n'
    + "".join(f"    if value == {n}:\n        return {n + 1}\n" for n in range(40))
    + "    return 0\n"
)

PLANTED_DEAD_CODE = '''"""Planted module."""


def answer() -> int:
    """Return early, then carry on."""
    return 42
    print("nobody gets here")
'''

PLANTED_UNKNOWN_NAME = '''"""Planted module."""

import os


def home() -> str:
    """Call something ``os`` doesn't have."""
    return str(os.no_such_function())
'''

PLANTED_TYPE_ERROR = '''"""Planted test module."""


def test_planted() -> None:
    """Assign a word to a number."""
    count: int = "three"
    assert count
'''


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


def _tool_env() -> dict[str, str]:
    """Put this interpreter's own tools first on PATH."""
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join([str(Path(sys.executable).parent), env["PATH"]])
    return env


def _run(command: list[str], project: Path) -> subprocess.CompletedProcess[str]:
    """Run ``command`` from the generated app's root."""
    env = _tool_env()
    executable = shutil.which(command[0], path=env["PATH"])
    assert executable is not None, f"{command[0]} not found on PATH"
    return subprocess.run(  # noqa: S603  # app-goblin#68: commands sgsg generated
        [executable, *command[1:]],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


class TestGeneratedScriptsReadTheApp:
    """The scripts look at the app's folder, and say so when it's gone."""

    @pytest.mark.parametrize("script", ["lint.sh", "typecheck.sh", "complexity.sh"])
    def test_fresh_app_passes(self, project: Path, script: str) -> None:
        """An untouched app is clean, so a failure below is the planted one."""
        result = _run(["bash", f"scripts/{script}"], project)

        assert result.returncode == 0, result.stdout + result.stderr

    @pytest.mark.parametrize(
        ("script", "planted", "reported"),
        [
            ("security.sh", PLANTED_EVAL, "B307"),
            ("complexity.sh", PLANTED_BRANCHES, "pick"),
            ("lint.sh", PLANTED_DEAD_CODE, "unreachable code after 'return'"),
            ("lint.sh", PLANTED_UNKNOWN_NAME, "no-member"),
        ],
    )
    def test_planted_problem_fails(
        self, project: Path, script: str, planted: str, reported: str
    ) -> None:
        """A planted problem fails the script and is named in its output."""
        (project / PACKAGE / "planted.py").write_text(planted, encoding="utf-8")

        result = _run(["bash", f"scripts/{script}"], project)

        assert result.returncode == 1
        assert reported in result.stdout + result.stderr

    def test_type_error_in_a_test_fails(self, project: Path) -> None:
        """The type check covers ``tests/`` as well as the package."""
        (project / "tests" / "test_planted.py").write_text(
            PLANTED_TYPE_ERROR, encoding="utf-8"
        )

        result = _run(["bash", "scripts/typecheck.sh"], project)

        assert result.returncode == 1
        assert "tests/test_planted.py" in result.stdout.replace("\\", "/")

    @pytest.mark.parametrize("script", ["security.sh", "complexity.sh"])
    def test_missing_folder_is_an_error(self, project: Path, script: str) -> None:
        """A renamed package fails the check instead of passing unread."""
        (project / PACKAGE).rename(project / "renamed_app")

        result = _run(["bash", f"scripts/{script}"], project)

        assert result.returncode == 2
        assert f"{PACKAGE}/ not found" in result.stderr
