"""The skills in new apps are exact copies of one commit of their source.

``reference/skills.lock.json`` names that commit and a SHA-256 for every file. App
Goblin's plugin has a lock like it, written by the same script, so an app gets the
same files from both.
"""

import hashlib
import json
from pathlib import Path
import re
from typing import Any

import pytest

from start_green_stay_green import cli
from start_green_stay_green.generators.skills import REQUIRED_SKILLS

ROOT = Path(__file__).parents[3]


@pytest.fixture(name="lock", scope="module")
def read_lock() -> dict[str, Any]:
    """Return the lock file."""
    path = ROOT / "reference" / "skills.lock.json"
    lock: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return lock


def fingerprints(folder: Path) -> dict[str, str]:
    """Return a SHA-256 for every file in a folder, by its path inside."""
    return {
        path.relative_to(folder).as_posix(): hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
        for path in folder.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }


def test_the_lock_pins_every_skill_a_new_app_gets(lock: dict[str, Any]) -> None:
    """One full commit of the source stands behind all of them."""
    assert lock["source"] == "https://github.com/Geoffe-Ga/well-worn-tools"
    assert re.fullmatch(r"[0-9a-f]{40}", lock["commit"])
    assert set(lock["skills"]) == set(REQUIRED_SKILLS)


@pytest.mark.parametrize("parent", ["reference/skills", ".claude/skills"])
@pytest.mark.parametrize("name", REQUIRED_SKILLS)
def test_each_copy_matches_its_lock(
    lock: dict[str, Any], parent: str, name: str
) -> None:
    """A skill is changed at its source, and never here."""
    assert fingerprints(ROOT / parent / name) == lock["skills"][name]


def test_a_new_app_gets_exactly_the_locked_files(
    lock: dict[str, Any], tmp_path: Path
) -> None:
    """Nothing is added, left out or rewritten on the way."""
    cli._copy_reference_skills(tmp_path)  # noqa: SLF001

    assert {
        folder.name: fingerprints(folder) for folder in tmp_path.iterdir()
    } == lock["skills"]
