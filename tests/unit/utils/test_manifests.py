"""Tests for the pinned manifests every generated project starts from."""

from __future__ import annotations

import json
import re

import pytest

from start_green_stay_green.generators.ci import PRE_COMMIT_VERSION
from start_green_stay_green.utils.manifests import MANIFEST_PROJECT_NAME
from start_green_stay_green.utils.manifests import read_manifest

EXACT_NPM_VERSION = re.compile(r"^\d+\.\d+\.\d+$")


def _python_pins(filename: str) -> dict[str, str]:
    """Read ``name==version`` lines from a Python requirements file."""
    text = read_manifest("python", filename)
    pins = re.findall(r"^([\w.-]+)==(\S+)", text, re.MULTILINE)
    return {name.lower(): version for name, version in pins}


def test_every_python_tool_is_in_the_lock_at_its_version() -> None:
    wanted = _python_pins("requirements-dev.in")
    locked = _python_pins("requirements-dev.txt")

    assert wanted
    assert {name: locked.get(name) for name in wanted} == wanted


def test_python_lock_pins_everything_exactly() -> None:
    lines = read_manifest("python", "requirements-dev.txt").splitlines()
    requirements = [
        line for line in lines if line.strip() and not line.strip().startswith("#")
    ]

    assert [line for line in requirements if "==" not in line] == []


def test_all_languages_use_the_pre_commit_version_python_projects_pin() -> None:
    """Other languages install pre-commit from the CI template instead."""
    assert _python_pins("requirements-dev.in")["pre-commit"] == PRE_COMMIT_VERSION


def test_npm_manifest_pins_exact_versions_the_lock_agrees_with() -> None:
    manifest = json.loads(read_manifest("typescript", "package.json"))
    lock = json.loads(read_manifest("typescript", "package-lock.json"))
    tools = manifest["devDependencies"]

    assert all(EXACT_NPM_VERSION.match(version) for version in tools.values())
    assert lock["packages"][""]["devDependencies"] == tools
    assert lock["name"] == manifest["name"] == MANIFEST_PROJECT_NAME


def test_npm_overrides_reach_the_lock() -> None:
    """An override keeps a patched version; the lock must hold that one."""
    manifest = json.loads(read_manifest("typescript", "package.json"))
    lock = json.loads(read_manifest("typescript", "package-lock.json"))

    for parent, pinned in manifest["overrides"].items():
        for name, version in pinned.items():
            nested = f"node_modules/{parent}/node_modules/{name}"
            hoisted = f"node_modules/{name}"
            package = lock["packages"].get(nested) or lock["packages"][hoisted]
            assert package["version"] == version, name


def test_gemfile_lock_belongs_to_the_gemfile() -> None:
    gems = re.findall(
        r'^\s*gem "([\w-]+)", "([\d.]+)"',
        read_manifest("ruby", "Gemfile"),
        re.MULTILINE,
    )
    lock = read_manifest("ruby", "Gemfile.lock")

    assert gems
    for name, version in gems:
        assert f"\n  {name} (= {version})\n" in lock


def test_unknown_manifest_is_an_error() -> None:
    with pytest.raises(FileNotFoundError):
        read_manifest("python", "missing.txt")
