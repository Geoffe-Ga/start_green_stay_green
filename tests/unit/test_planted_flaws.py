"""Tests for ``scripts/planted_flaws.py``, with a small project of their own.

What the script finds in real projects is what ``scripts/first_run.py`` runs
it for. These tests cover when it may say that a check caught a flaw.
"""

from __future__ import annotations

import importlib
from pathlib import Path
import subprocess
import sys

import pytest

from tests.languages.flaw import Flaw

sys.path.append(str(Path(__file__).resolve().parents[2] / "scripts"))
first_run = importlib.import_module("first_run")
planted_flaws = importlib.import_module("planted_flaws")

CHECK_ALL = 'run_check "Lint" lint.sh --strict\nrun_check "Tests" "test.sh"\n'
# Fails when it's given its argument and app/ holds the word "bad".
LINT = """\
#!/bin/sh
[ "$1" = --strict ] || exit 0
if grep -rn bad app; then printf '\\033[33mbad\\033[39m word\\n'; exit 1; fi
"""

NEW_FILE = Flaw("a bad word", "lint.sh", r"^bad word$", {"app/new.txt": "bad\n"})
EDIT = Flaw("a bad edit", "lint.sh", "a.txt", edits={"app/a.txt": ("fine", "bad")})

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="runs shell scripts")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Commit a project with one check that works."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "app").mkdir()
    (tmp_path / "scripts" / "check-all.sh").write_text(CHECK_ALL)
    (tmp_path / "scripts" / "lint.sh").write_text(LINT)
    (tmp_path / "scripts" / "lint.sh").chmod(0o755)
    (tmp_path / "app" / "a.txt").write_text("fine\n")
    first_run.first_commit(tmp_path)
    return tmp_path


def _status(project: Path) -> str:
    command = ["git", "status", "--porcelain", "--untracked-files=all"]
    return subprocess.run(  # noqa: S603  # app-goblin#215: fixed arguments
        command, cwd=project, check=True, capture_output=True, text=True
    ).stdout


def _break_lint(project: Path, script: str) -> None:
    (project / "scripts" / "lint.sh").write_text(f"#!/bin/sh\n{script}\n")


@pytest.mark.parametrize("flaw", [NEW_FILE, EDIT])
def test_a_caught_flaw_is_reported_and_taken_out(
    project: Path, capsys: pytest.CaptureFixture[str], flaw: Flaw
) -> None:
    assert planted_flaws.check_flaws(project, (flaw,))
    assert f"{flaw.name}: lint.sh caught it" in capsys.readouterr().out
    assert _status(project) == ""


def test_a_check_that_passes_missed_the_flaw(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _break_lint(project, "exit 0")

    assert not planted_flaws.check_flaws(project, (NEW_FILE,))
    assert "MISSED: lint.sh passed with a bad word" in capsys.readouterr().out


def test_a_check_that_fails_for_another_reason_missed_it(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _break_lint(project, "echo no such tool; exit 1")

    assert not planted_flaws.check_flaws(project, (NEW_FILE,))
    printed = capsys.readouterr().out
    assert "doesn't name a bad word" in printed
    assert "no such tool" in printed


def test_one_miss_is_enough_to_fail(project: Path) -> None:
    missed = Flaw("nothing", "lint.sh", "never", {"app/new.txt": "bad\n"})

    assert not planted_flaws.check_flaws(project, (missed, NEW_FILE))


def test_a_flaw_is_taken_out_when_the_check_cannot_start(project: Path) -> None:
    (project / "scripts" / "lint.sh").chmod(0o644)

    with pytest.raises(PermissionError):
        planted_flaws.check_flaws(project, (NEW_FILE,))
    assert not (project / "app" / "new.txt").exists()


@pytest.mark.parametrize(
    ("flaw", "message"),
    [
        (Flaw("old", "lint.sh", "", {"app/a.txt": "bad"}), "app/a.txt is already"),
        (Flaw("gone", "lint.sh", "", edits={"app/a.txt": ("x", "y")}), "exactly once"),
        (Flaw("unchecked", "format.sh", "", {}), "doesn't run format.sh"),
    ],
)
def test_a_flaw_that_no_longer_fits_is_an_error(
    project: Path, flaw: Flaw, message: str
) -> None:
    with pytest.raises(planted_flaws.PlantError, match=message):
        planted_flaws.check_flaws(project, (flaw,))
    assert (project / "app" / "a.txt").read_text() == "fine\n"


@pytest.mark.parametrize(
    ("flaws", "code"), [((NEW_FILE,), 0), ((Flaw("x", "format.sh", ""),), 1)]
)
def test_exit_code_follows_the_verdict(
    project: Path, monkeypatch: pytest.MonkeyPatch, flaws: tuple[Flaw, ...], code: int
) -> None:
    monkeypatch.chdir(project)
    monkeypatch.setattr(planted_flaws, "read_flaws", lambda _: flaws)

    assert planted_flaws.main(["python"]) == code


def test_a_language_without_flaws_fails(capsys: pytest.CaptureFixture[str]) -> None:
    assert planted_flaws.main(["cobol"]) == 1
    assert "no flaws for cobol" in capsys.readouterr().out
