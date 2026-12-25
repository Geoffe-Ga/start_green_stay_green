"""Tests for the CI workflow of a project with several languages (#706)."""

from __future__ import annotations

import re
from typing import Any
from typing import TYPE_CHECKING

import pytest
from typer.testing import CliRunner
import yaml

from start_green_stay_green.cli import app
from start_green_stay_green.generators.ci import CIGenerator
from start_green_stay_green.generators.ci import PRE_COMMIT_VERSION
from start_green_stay_green.generators.ci import REFERENCE_CI_DIR
from start_green_stay_green.generators.ci_combined import combine_workflows

if TYPE_CHECKING:
    from pathlib import Path

_ACTION = re.compile(r"uses: (\S+)")


def _own_workflow(language: str) -> str:
    """Render the workflow a project with only this language gets."""
    generator = CIGenerator(language=language, project_name="demo-app")
    return generator.generate_workflow(scripts_dir=f"scripts/{language}").content


def _combined(*languages: str) -> str:
    """Render the workflow of a project with these languages."""
    workflows = {language: _own_workflow(language) for language in languages}
    return combine_workflows(workflows, PRE_COMMIT_VERSION)


def _jobs(workflow: str) -> dict[str, Any]:
    """Parse a workflow's jobs."""
    jobs = yaml.safe_load(workflow)["jobs"]
    assert isinstance(jobs, dict)
    return jobs


def _setup_inputs(job: dict[str, Any], action: str) -> list[dict[str, Any]]:
    """Return the inputs of each step that uses an action."""
    return [
        step["with"] for step in job["steps"] if step.get("uses", "").startswith(action)
    ]


class TestQualityJobs:
    """Each language is checked as its own workflow would check it."""

    def test_versions_steps_and_limits_are_the_languages_own(self) -> None:
        job = _jobs(_combined("python", "go"))["quality-python"]
        own = _jobs(_own_workflow("python"))["quality"]

        assert job["strategy"] == own["strategy"]
        assert job["timeout-minutes"] == own["timeout-minutes"]
        # The last step of its own workflow runs the hooks.
        assert job["steps"] == own["steps"][:-1]

    def test_names_tell_the_languages_apart(self) -> None:
        jobs = _jobs(_combined("csharp", "cpp"))

        assert [job["name"] for job in jobs.values()] == [
            "C# - Code Quality Checks",
            "C/C++ - Code Quality Checks",
            "Pre-commit Hooks",
        ]

    def test_weekly_jobs_stay_weekly(self) -> None:
        workflow = _combined("rust", "go")

        for name in ("mutation-rust", "mutation-go"):
            assert "schedule" in _jobs(workflow)[name]["if"]
        # YAML 1.1 reads the key "on" as true.
        assert "schedule" in yaml.safe_load(workflow)[True]

    def test_a_comment_stays_with_its_step(self) -> None:
        explained = (
            "      # rust-toolchain.toml names the compiler and its components.\n"
            "      - name: Set up Rust\n"
        )

        assert explained in _combined("python", "rust")


class TestPreCommitJob:
    """The hooks of every language run together, once."""

    def test_the_newest_tested_version_is_set_up_as_text(self) -> None:
        job = _jobs(_combined("ruby", "typescript"))["pre-commit"]

        assert _setup_inputs(job, "ruby/setup-ruby")[0]["ruby-version"] == "4.0"
        assert _setup_inputs(job, "actions/setup-node")[0]["node-version"] == "24.x"

    def test_a_python_project_keeps_its_own_python(self) -> None:
        job = _jobs(_combined("go", "python"))["pre-commit"]

        (python,) = _setup_inputs(job, "actions/setup-python")
        assert python["python-version"] == "3.13"
        assert "requirements-dev.txt" in python["cache-dependency-path"]

    def test_a_project_without_python_still_gets_one_to_run_pre_commit(self) -> None:
        job = _jobs(_combined("go", "java"))["pre-commit"]

        assert len(_setup_inputs(job, "actions/setup-python")) == 1

    def test_tool_versions_come_along(self) -> None:
        job = _jobs(_combined("kotlin", "cpp"))["pre-commit"]

        assert set(job["env"]) == {"GRADLE_VERSION", "CONAN_VERSION"}

    @pytest.mark.parametrize(
        ("languages", "runner"),
        [
            (("python", "go"), "ubuntu-latest"),
            (("python", "cpp"), "ubuntu-24.04"),
            (("swift", "kotlin"), "macos-latest"),
        ],
    )
    def test_it_runs_where_every_tool_exists(
        self, languages: tuple[str, ...], runner: str
    ) -> None:
        assert _jobs(_combined(*languages))["pre-commit"]["runs-on"] == runner

    @pytest.mark.parametrize("language", ["java", "kotlin"])
    def test_a_mac_gets_a_pinned_jdk_whose_signature_is_enforced(
        self, language: str
    ) -> None:
        job = _jobs(_combined(language, "swift"))["pre-commit"]

        (java,) = _setup_inputs(job, "actions/setup-java")
        assert java["distribution"] == "microsoft"
        assert java["java-version"] == "21.0.13.1"
        assert java["verify-signature"] is True

    def test_linux_keeps_the_jdk_its_runner_comes_with(self) -> None:
        jobs = _jobs(_combined("java", "swift"))

        (java,) = _setup_inputs(jobs["quality-java"], "actions/setup-java")
        assert java["distribution"] == "temurin"
        (java,) = _setup_inputs(
            _jobs(_combined("java", "go"))["pre-commit"], "actions/setup-java"
        )
        assert java["distribution"] == "temurin"

    def test_its_actions_are_the_versions_the_templates_pin(self) -> None:
        pinned = {
            action
            for path in REFERENCE_CI_DIR.glob("*.yml")
            for action in _ACTION.findall(path.read_text(encoding="utf-8"))
        }

        assert set(_ACTION.findall(_combined("typescript", "ruby"))) <= pinned


def _init(tmp_path: Path, *arguments: str) -> tuple[Path, str]:
    """Generate a project and return its workflows folder and the output."""
    command = ["init", "--project-name", "demo-app", "--output-dir", str(tmp_path)]
    command += ["--offline", "--no-interactive", *arguments]
    result = CliRunner().invoke(app, command)
    assert result.exit_code == 0, result.output
    return tmp_path / "demo-app" / ".github" / "workflows", result.output


class TestInit:
    """``green init`` with several languages."""

    def test_every_language_is_checked(self, tmp_path: Path) -> None:
        workflows, output = _init(tmp_path, "-l", "python", "-l", "typescript")

        ci = (workflows / "ci.yml").read_text(encoding="utf-8")
        assert set(_jobs(ci)) == {"quality-python", "quality-typescript", "pre-commit"}
        for language in ("python", "typescript"):
            assert f"./scripts/{language}/check-all.sh" in ci
            weekly = (workflows / f"mutation-{language}.yml").read_text("utf-8")
            assert f"name: Mutation Tests ({language})\n" in weekly
            assert f"./scripts/{language}/mutation.sh" in weekly
        assert "Warning" not in output

    def test_the_windows_job_waits_for_and_runs_the_first_languages_checks(
        self, tmp_path: Path
    ) -> None:
        workflows, _ = _init(tmp_path, "-l", "go", "-l", "ruby", "--windows-ci")

        jobs = _jobs((workflows / "ci.yml").read_text(encoding="utf-8"))
        windows = jobs["quality-windows"]
        # GitHub refuses the whole file when a job waits for one that isn't there.
        assert windows["needs"] == "quality-go"
        assert windows["needs"] in jobs
        assert windows["steps"][-1]["run"] == "bash scripts/go/test.sh"

    def test_languages_without_a_shared_runner_are_pointed_out(
        self, tmp_path: Path
    ) -> None:
        _, output = _init(tmp_path, "-l", "swift", "-l", "cpp")

        assert "Split the pre-commit job" in " ".join(output.split())
