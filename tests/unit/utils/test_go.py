"""Unit tests for the Go scaffold's versions and configs."""

from __future__ import annotations

import yaml

from start_green_stay_green.utils.go import GOLANGCI_CONFIG
from start_green_stay_green.utils.go import GOLANGCI_LINT
from start_green_stay_green.utils.go import GO_VERSION
from start_green_stay_green.utils.go import go_mod
from start_green_stay_green.utils.go import golangci_lint_hook


def test_go_mod_names_the_module_and_the_release() -> None:
    """go.mod is where every tool reads the Go release from."""
    assert go_mod("demo") == f"module demo\n\ngo {GO_VERSION}\n"


def test_hook_runs_the_pinned_linter_with_the_projects_go() -> None:
    """The hook and the scripts share one linter."""
    entry = golangci_lint_hook("run")
    assert f"go run {GOLANGCI_LINT} run'" in entry
    assert "GOTOOLCHAIN=$(go env GOVERSION)" in entry


def test_config_caps_complexity_at_10() -> None:
    """The complexity gate matches the other languages'."""
    config = yaml.safe_load(GOLANGCI_CONFIG)
    assert config["version"] == "2"
    assert config["linters"]["settings"]["gocyclo"]["min-complexity"] == 10
