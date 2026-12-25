#!/usr/bin/env python3
"""Prove that a new project's checks catch the flaws they are there for.

A check that reads the wrong folder passes without reading a line, and a
green run looks the same either way. So this plants one flaw at a time in a
freshly generated project, runs the check that has to catch it, and takes the
flaw out again. The check must fail, and its output must name the flaw.

``tests/languages/<language>/flaws.py`` lists the flaws. ``first_run.py`` runs
this after a new project's own checks have passed, where the language's tools
are already installed.

Usage:
    scripts/planted_flaws.py go    # in a committed project with its tools
"""

from __future__ import annotations

import argparse
import importlib
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import Final
from typing import TYPE_CHECKING

ROOT: Final = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if TYPE_CHECKING:
    from tests.languages.flaw import Flaw

FLAWS_FOLDER: Final = ROOT / "tests" / "languages"

# A line of check-all.sh that runs a check: its script and its arguments.
RUN_CHECK: Final = re.compile(r'^run_check "[^"]+" "?([\w-]+\.sh)"?(.*)$', re.MULTILINE)

# Colors, which some tools print even into a pipe.
ANSI_COLOR: Final = re.compile(r"\x1b\[[0-9;]*m")

# How much of a check's output to show when it missed a flaw.
TAIL_LINES: Final = 40


class PlantError(Exception):
    """A flaw can't be planted in this project."""


def has_flaws(language: str) -> bool:
    """Say whether a language has flaws to plant.

    Args:
        language: Language, or the name of a project with several.

    Returns:
        True when ``tests/languages`` lists some.
    """
    return (FLAWS_FOLDER / language / "flaws.py").is_file()


def read_flaws(language: str) -> tuple[Flaw, ...]:
    """Read a language's flaws.

    Args:
        language: Language with a ``flaws.py``.

    Returns:
        Its flaws, in the order to plant them.
    """
    module = importlib.import_module(f"tests.languages.{language}.flaws")
    flaws: tuple[Flaw, ...] = module.FLAWS
    return flaws


def read_checks(project: Path) -> dict[str, list[str]]:
    """Read which checks a project runs, and how.

    Args:
        project: Generated project.

    Returns:
        The arguments ``check-all.sh`` gives to each script.
    """
    text = (project / "scripts" / "check-all.sh").read_text(encoding="utf-8")
    return {match[1]: match[2].split() for match in RUN_CHECK.finditer(text)}


def plant(project: Path, flaw: Flaw) -> None:
    """Put a flaw into the project.

    Args:
        project: Generated project.
        flaw: What to plant.

    Raises:
        PlantError: If the project has changed so that the flaw no longer fits.
    """
    changed = {}
    for name, text in flaw.files.items():
        if (project / name).exists():
            msg = f"{name} is already there"
            raise PlantError(msg)
        changed[name] = text
    for name, (old, new) in flaw.edits.items():
        text = (project / name).read_text(encoding="utf-8")
        if text.count(old) != 1:
            msg = f"{name} doesn't have this text exactly once: {old!r}"
            raise PlantError(msg)
        changed[name] = text.replace(old, new)
    for name, text in changed.items():
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text(text, encoding="utf-8")


def take_out(project: Path, flaw: Flaw) -> None:
    """Remove a flaw, so that the next one is alone.

    Args:
        project: Generated project.
        flaw: What was planted.
    """
    for name in flaw.files:
        (project / name).unlink(missing_ok=True)
    for name in flaw.edits:
        command = ["git", "checkout", "--quiet", "--", name]
        subprocess.run(command, cwd=project, check=True)


def try_flaw(project: Path, flaw: Flaw, arguments: list[str]) -> str | None:
    """Plant one flaw and see whether its check catches it.

    Args:
        project: Generated project whose checks pass.
        flaw: What to plant.
        arguments: What ``check-all.sh`` gives to the check.

    Returns:
        What went wrong, or None when the check caught it.
    """
    plant(project, flaw)
    try:
        result = subprocess.run(
            [f"./scripts/{flaw.check}", *arguments],
            cwd=project,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
        )
    finally:
        take_out(project, flaw)
    output = ANSI_COLOR.sub("", result.stdout)
    if result.returncode == 0:
        reason = f"{flaw.check} passed with {flaw.name} in the project"
    elif not re.search(flaw.evidence, output, re.MULTILINE):
        reason = f"{flaw.check} failed, but its output doesn't name {flaw.name}"
    else:
        return None
    tail = "\n".join(output.splitlines()[-TAIL_LINES:])
    return f"{reason}. It said:\n{tail}"


def check_flaws(project: Path, flaws: tuple[Flaw, ...]) -> bool:
    """Try every flaw, and report each one.

    Args:
        project: Generated project whose checks pass.
        flaws: What to plant, one at a time.

    Returns:
        True when every flaw was caught.

    Raises:
        PlantError: If a flaw belongs to a check that the project doesn't run.
    """
    checks = read_checks(project)
    caught = True
    for flaw in flaws:
        if flaw.check not in checks:
            msg = f"check-all.sh doesn't run {flaw.check}"
            raise PlantError(msg)
        started = time.monotonic()
        problem = try_flaw(project, flaw, checks[flaw.check])
        seconds = time.monotonic() - started
        verdict = f"MISSED: {problem}" if problem else f"{flaw.check} caught it"
        emit(f"{flaw.name}: {verdict} ({seconds:.0f}s)")
        caught = caught and problem is None
    return caught


def emit(line: str) -> None:
    """Print a line immediately.

    Args:
        line: Text to print.
    """
    sys.stdout.write(f"{line}\n")
    sys.stdout.flush()


def main(argv: list[str] | None = None) -> int:
    """Run the command line in the project's folder.

    Args:
        argv: Arguments, defaulting to the process's own.

    Returns:
        Exit code: 0 when every flaw was caught, 1 otherwise.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    parser.add_argument("language")
    language = parser.parse_args(argv).language
    if not has_flaws(language):
        emit(f"FAILED: tests/languages has no flaws for {language}")
        return 1
    try:
        return 0 if check_flaws(Path.cwd(), read_flaws(language)) else 1
    except (PlantError, OSError, subprocess.CalledProcessError) as error:
        emit(f"FAILED: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
