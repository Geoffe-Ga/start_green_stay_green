"""Unit tests for the Rust scaffold's names and files."""

from __future__ import annotations

import tomllib

import pytest

from start_green_stay_green.utils.rust import RUST_TOOLCHAIN
from start_green_stay_green.utils.rust import RUST_VERSION
from start_green_stay_green.utils.rust import cargo_lock
from start_green_stay_green.utils.rust import cargo_package_name
from start_green_stay_green.utils.rust import cargo_toml
from start_green_stay_green.utils.rust import crate_identifier


@pytest.mark.parametrize(
    ("project_name", "package", "identifier"),
    [
        ("wrist-timer", "wrist-timer", "wrist_timer"),
        ("MyApp", "myapp", "myapp"),
        ("3d-printer", "app-3d-printer", "app_3d_printer"),
        ("async", "app-async", "app_async"),
        ("proc-macro", "app-proc-macro", "app_proc_macro"),
        ("build", "app-build", "app_build"),
        ("app--x__y", "app-x-y", "app_x_y"),
    ],
)
def test_names_are_legal_for_cargo_and_rustc(
    project_name: str, package: str, identifier: str
) -> None:
    """Capitals, a leading digit and keywords would fail the first build."""
    assert cargo_package_name(project_name) == package
    assert crate_identifier(project_name) == identifier


def test_lockfile_matches_the_manifest() -> None:
    """--locked fails when the two name different packages."""
    manifest = tomllib.loads(cargo_toml("MyApp"))["package"]
    (locked,) = tomllib.loads(cargo_lock("MyApp"))["package"]
    assert locked == {"name": manifest["name"], "version": manifest["version"]}


def test_toolchain_carries_what_the_gates_need() -> None:
    """Clippy, rustfmt and coverage come with the pinned compiler."""
    toolchain = tomllib.loads(RUST_TOOLCHAIN)["toolchain"]
    assert toolchain["channel"] == RUST_VERSION
    assert toolchain["components"] == ["clippy", "llvm-tools", "rustfmt"]
