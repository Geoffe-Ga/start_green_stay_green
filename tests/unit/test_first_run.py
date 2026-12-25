"""Tests for ``scripts/first_run.py``, the first-commit check.

The networked half (installing every tool and running the gates) is what
the script itself does. These tests cover the rules it applies: which jobs
count, how matrix values are filled in, and that CI may not run anything a
developer doesn't.
"""

from __future__ import annotations

import importlib.util
import itertools
import json
from pathlib import Path
import shlex
import subprocess
import sys
from typing import Any
from typing import TYPE_CHECKING

import pytest
import yaml

from start_green_stay_green.generators.ci import CIGenerator
from start_green_stay_green.generators.ci import PRE_COMMIT_VERSION
from start_green_stay_green.generators.ci_combined import combine_workflows

if TYPE_CHECKING:
    from types import ModuleType

_SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "first_run.py"
# The script imports the one beside it.
sys.path.append(str(_SCRIPT_PATH.parent))

# Languages whose CI runs the two shared commands and nothing else. Add a
# language here once its template follows the same rule.
ALIGNED_LANGUAGES = (
    "python",
    "typescript",
    "ruby",
    "java",
    "kotlin",
    "csharp",
    "cpp",
    "go",
    "rust",
    "swift",
)


def _load_script_module() -> ModuleType:
    """Load the script from its path; ``scripts/`` is not a package."""
    spec = importlib.util.spec_from_file_location("first_run", _SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # dataclasses look their module up by name while the class is built.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


first_run = _load_script_module()

CHECK_ALL, PRE_COMMIT = first_run.GATE_COMMANDS


def _workflow(**quality: Any) -> dict[str, Any]:
    """Build a workflow whose one job follows every rule."""
    job = {
        "runs-on": "ubuntu-latest",
        "steps": [
            {"uses": "actions/checkout@v7"},
            {"name": "Install", "run": "npm ci"},
            {"name": "Gates", "run": CHECK_ALL},
            {"name": "Hooks", "run": PRE_COMMIT},
        ],
    }
    return {"jobs": {"quality": job | quality}}


def _project(tmp_path: Path, workflow: dict[str, Any]) -> Path:
    """Write a workflow where a generated project keeps it."""
    path = tmp_path / ".github" / "workflows" / "ci.yml"
    path.parent.mkdir(parents=True)
    path.write_text(yaml.safe_dump(workflow), encoding="utf-8")
    return tmp_path


class TestReadJobs:
    """Which steps of the generated workflow the check runs."""

    def test_checkout_is_left_out_because_the_project_is_already_there(
        self, tmp_path: Path
    ) -> None:
        (job,) = first_run.read_jobs(_project(tmp_path, _workflow()), "demo")

        assert [step["name"] for step in job.steps] == ["Install", "Gates", "Hooks"]

    def test_every_matrix_combination_is_a_job_with_its_values(
        self, tmp_path: Path
    ) -> None:
        steps = [
            {"uses": "actions/setup-x@v1", "with": {"version": "${{ matrix.x }}"}},
            {"run": CHECK_ALL},
            {"run": PRE_COMMIT},
        ]
        workflow = _workflow(
            strategy={"matrix": {"x": ["1", 2], "os": ["ubuntu-latest"]}},
            steps=steps,
            **{"runs-on": "${{ matrix.os }}"},
        )

        jobs = first_run.read_jobs(_project(tmp_path, workflow), "demo")

        assert [job.steps[0]["with"]["version"] for job in jobs] == ["1", "2"]
        assert {job.runner for job in jobs} == {"ubuntu-latest"}

    def test_job_environment_reaches_every_step(self, tmp_path: Path) -> None:
        project = _project(tmp_path, _workflow(env={"A": "1"}))

        (job,) = first_run.read_jobs(project, "demo")

        assert [step["env"] for step in job.steps] == [{"A": "1"}] * 3

    @pytest.mark.parametrize(
        "condition",
        [
            "github.event_name == 'schedule'",
            (
                "github.event_name == 'schedule' || "
                "github.event_name == 'workflow_dispatch'"
            ),
        ],
    )
    def test_scheduled_jobs_are_not_part_of_a_first_push(
        self, tmp_path: Path, condition: str
    ) -> None:
        workflow = _workflow()
        workflow["jobs"]["mutation"] = {
            "if": condition,
            "runs-on": "ubuntu-latest",
            "steps": [{"run": "./scripts/mutation.sh"}],
        }

        jobs = first_run.read_jobs(_project(tmp_path, workflow), "demo")

        assert [job.job_id for job in jobs] == ["quality"]


class TestRules:
    """What makes a workflow unacceptable."""

    def test_a_check_only_ci_runs_is_refused(self, tmp_path: Path) -> None:
        workflow = _workflow()
        workflow["jobs"]["quality"]["steps"].append({"run": "npx eslint ."})

        with pytest.raises(first_run.FirstRunError, match="npx eslint"):
            first_run.read_jobs(_project(tmp_path, workflow), "demo")

    def test_downloading_a_tool_takes_several_commands(self, tmp_path: Path) -> None:
        workflow = _workflow()
        download = {"name": "Install osv-scanner", "run": "curl -O x\nsha256sum -c y"}
        workflow["jobs"]["quality"]["steps"].insert(1, download)

        (job,) = first_run.read_jobs(_project(tmp_path, workflow), "demo")

        assert job.steps[0] == download

    def test_a_gate_missing_from_ci_is_refused(self, tmp_path: Path) -> None:
        workflow = _workflow(steps=[{"run": CHECK_ALL}])

        with pytest.raises(first_run.FirstRunError, match=r"Not in CI.*pre-commit"):
            first_run.read_jobs(_project(tmp_path, workflow), "demo")

    @pytest.mark.parametrize(
        "extra",
        [
            {"if": "github.ref == 'refs/heads/main'"},
            {"continue-on-error": True},
            {"strategy": {"matrix": {"include": [{"x": "1"}]}}},
            {"steps": [{"run": CHECK_ALL, "continue-on-error": True}]},
            {"steps": [{"run": "echo ${{ github.sha }}"}]},
        ],
    )
    def test_anything_it_cannot_judge_is_an_error_not_a_skip(
        self, tmp_path: Path, extra: dict[str, Any]
    ) -> None:
        with pytest.raises(first_run.FirstRunError):
            first_run.read_jobs(_project(tmp_path, _workflow(**extra)), "demo")

    def test_workflow_wide_defaults_are_refused(self, tmp_path: Path) -> None:
        workflow = _workflow() | {"defaults": {"run": {"shell": "sh"}}}

        with pytest.raises(first_run.FirstRunError, match="defaults"):
            first_run.read_jobs(_project(tmp_path, workflow), "demo")

    @pytest.mark.parametrize("language", ALIGNED_LANGUAGES)
    def test_generated_ci_runs_exactly_the_local_commands(
        self, tmp_path: Path, language: str
    ) -> None:
        generator = CIGenerator(language=language, project_name="demo-app")
        workflow = yaml.safe_load(generator.generate_workflow().content)

        assert first_run.read_jobs(_project(tmp_path, workflow), language)

    @pytest.mark.parametrize("pair", list(itertools.combinations(ALIGNED_LANGUAGES, 2)))
    def test_a_mixed_projects_ci_runs_every_languages_check_all(
        self, tmp_path: Path, pair: tuple[str, str]
    ) -> None:
        rendered = {
            name: CIGenerator(language=name, project_name="demo-app")
            .generate_workflow(scripts_dir=f"scripts/{name}")
            .content
            for name in pair
        }
        workflow = yaml.safe_load(combine_workflows(rendered, PRE_COMMIT_VERSION))

        jobs = first_run.read_jobs(_project(tmp_path, workflow), ",".join(pair))

        expected = {f"quality-{name}" for name in pair} | {"pre-commit"}
        assert {job.job_id for job in jobs} == expected


@pytest.mark.skipif(sys.platform == "win32", reason="runs steps in a POSIX shell")
class TestRunStep:
    """Running one step the way GitHub does."""

    def test_a_failing_line_fails_the_step(self, tmp_path: Path) -> None:
        step = {"name": "Two lines", "run": "false\ntrue"}

        assert not first_run.run_step(tmp_path, step, {"PATH": "/usr/bin:/bin"})

    def test_step_environment_wins(self, tmp_path: Path) -> None:
        step = {"run": '[ "$A" = step ]', "env": {"A": "step"}}

        environment = {"PATH": "/usr/bin:/bin", "A": "job"}
        assert first_run.run_step(tmp_path, step, environment)

    def test_toolchain_actions_use_this_machine(self, tmp_path: Path) -> None:
        assert first_run.run_step(tmp_path, {"uses": "actions/setup-node@v7"}, {})

    @pytest.mark.parametrize(("gems", "verdict"), [("ok", True), ("missing", False)])
    def test_an_action_that_installs_is_replaced_by_its_command(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        gems: str,
        verdict: bool,  # noqa: FBT001  # pytest passes parameters by name
    ) -> None:
        action = "ruby/setup-ruby"
        monkeypatch.setitem(first_run.ACTION_EQUIVALENTS, action, "test -f ok")
        (tmp_path / gems).touch()

        assert first_run.run_step(tmp_path, {"uses": f"{action}@v1"}, {}) is verdict

    def test_comments_are_not_part_of_a_command(self) -> None:
        script = "# why\n./a.sh  # and how\necho 'issue #1' \\\n  --flag\n"

        assert first_run.commands(script) == ["./a.sh", "echo 'issue #1' --flag"]


@pytest.fixture(scope="module")
def workspace(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Fill a CI job's workspace once; generating a project takes a while."""
    target: Path = tmp_path_factory.mktemp("workspace")
    first_run.prepare("ruby", "quality", {"ruby-version": "4.0"}, target)
    return target


class TestGeneratedProject:
    """The parts that generate a real project, without its tools."""

    def test_steps_become_an_action_git_cannot_see(self, workspace: Path) -> None:
        text = (workspace / ".git/first-run/action.yml").read_text(encoding="utf-8")
        action = yaml.safe_load(text)

        steps = action["runs"]["steps"]
        assert action["runs"]["using"] == "composite"
        assert steps[0]["with"]["ruby-version"] == "4.0"
        assert all(step["shell"] == "bash -e {0}" for step in steps if "run" in step)
        assert first_run.dirty_files(workspace) == []

    def test_files_a_check_leaves_behind_are_failures(self, workspace: Path) -> None:
        leftover = workspace / "leftover.txt"
        leftover.write_text("x", encoding="utf-8")

        failures = first_run.dirty_files(workspace)
        leftover.unlink()

        assert failures == ["left behind after the checks: ?? leftover.txt"]

    def test_a_workspace_in_use_is_left_alone(self, workspace: Path) -> None:
        with pytest.raises(first_run.FirstRunError, match="not empty"):
            first_run.prepare("ruby", "quality", {"ruby-version": "4.0"}, workspace)


def test_optional_extras_are_checked_too(workspace: Path) -> None:
    assert (workspace / "docs" / "metrics.json").is_file()
    assert (workspace / "scripts" / "ralph" / "fleet.sh").is_file()


def test_naming_no_language_means_all_and_the_mixed_projects(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(first_run, "run_locally", lambda _language, _folder: [])

    assert first_run.main(["run"]) == 0

    output = capsys.readouterr().out
    for name in (*first_run.SUPPORTED_LANGUAGES, *first_run.MIXED_PROJECTS):
        assert f"GREEN {name}: " in output


def test_plan_prints_one_entry_per_job(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    job = first_run.Job("go", "quality", "ubuntu-latest", {"go-version": "1.26"}, ())
    monkeypatch.setattr(first_run, "generate", lambda _language, folder: folder)
    monkeypatch.setattr(first_run, "read_jobs", lambda _project, _language: [job])

    assert first_run.main(["plan", "go"]) == 0

    assert json.loads(capsys.readouterr().out) == {
        "include": [
            {
                "language": "go",
                "job": "quality",
                "runner": "ubuntu-latest",
                "matrix": '{"go-version": "1.26"}',
                "label": "go 1.26",
            }
        ]
    }


def test_exit_code_follows_the_verdict(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    results = {"go": [], "rust": ["quality: Run every quality gate"]}
    monkeypatch.setattr(
        first_run, "run_locally", lambda language, _folder: results[language]
    )

    assert first_run.main(["run", "go"]) == 0
    assert first_run.main(["run", "rust", "go"]) == 1

    assert "FAILED rust: quality: Run every quality gate" in capsys.readouterr().out


@pytest.mark.parametrize(
    "error",
    [
        subprocess.CalledProcessError(2, ["green", "init"]),
        FileNotFoundError("git"),
    ],
)
def test_a_tool_that_breaks_is_reported_not_raised(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    error: Exception,
) -> None:
    def broken(*_args: object) -> None:
        raise error

    monkeypatch.setattr(first_run, "generate", broken)

    assert first_run.main(["plan", "ruby"]) == 1
    assert "FAILED: " in "".join(capsys.readouterr())


def test_flaws_are_planted_once_where_every_tool_is(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    project = first_run.generate("typescript", tmp_path_factory.mktemp("flaws"))
    jobs = first_run.read_jobs(project, "typescript")
    planting = ["planted_flaws.py" in str(job.steps) for job in jobs]

    assert planting == [True] + [False] * (len(jobs) - 1)
    # After the checks passed: a flaw proves nothing in a project that's red.
    _, script, language = shlex.split(jobs[0].steps[-1]["run"])
    assert (Path(script).name, language) == ("planted_flaws.py", "typescript")
    assert PRE_COMMIT in jobs[0].steps[-2]["run"]


def test_the_workflow_checks_every_supported_language() -> None:
    path = _SCRIPT_PATH.parents[1] / ".github" / "workflows" / "first-run.yml"
    steps = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]["plan"]["steps"]

    # Naming no language means all of them, so a new one is covered from day one.
    assert 'matrix="$(python scripts/first_run.py plan)"' in steps[-1]["run"]


def test_the_workflow_starts_when_its_own_parts_change() -> None:
    root = _SCRIPT_PATH.parents[1]
    path = root / ".github" / "workflows" / "first-run.yml"
    # PyYAML reads the key "on" as true.
    paths = yaml.safe_load(path.read_text(encoding="utf-8"))[True]["pull_request"]

    parts = {"scripts/first_run.py", "scripts/planted_flaws.py", "tests/languages/**"}
    assert parts <= set(paths["paths"])
    assert all((root / part.removesuffix("/**")).exists() for part in parts)


@pytest.fixture(scope="module")
def jobs(tmp_path_factory: pytest.TempPathFactory) -> list[Any]:
    """Generate a project with both languages once, and read its CI jobs."""
    name = "python+typescript"
    project = first_run.generate(name, tmp_path_factory.mktemp("both"))
    return list(first_run.read_jobs(project, name))


class TestLanguagesTogether:
    """A repository with a folder for Python and one for TypeScript."""

    @pytest.mark.parametrize(
        ("asked", "checked"),
        [
            (["python"], ["python"]),
            (
                ["python", "go", "typescript"],
                ["python", "go", "typescript", "python+typescript"],
            ),
            (["python+typescript"], ["python+typescript"]),
        ],
    )
    def test_checked_whenever_both_are(
        self, asked: list[str], checked: list[str]
    ) -> None:
        assert first_run.with_projects_together(asked) == checked

    def test_each_side_and_the_shared_files_have_a_job(self, jobs: list[Any]) -> None:
        labels = {" ".join(first_run.label_words(job)) for job in jobs}

        assert labels == {
            "python+typescript backend",
            "python+typescript frontend",
            "python+typescript shared",
        }

    def test_ci_must_check_every_folder(self, jobs: list[Any]) -> None:
        expected = first_run.gate_commands("python+typescript")
        without = [job for job in jobs if job.job_id != "frontend"]

        first_run.check_gates(jobs, expected)
        with pytest.raises(first_run.FirstRunError, match=r"check-all\.sh frontend"):
            first_run.check_gates(without, expected)

    @pytest.mark.skipif(sys.platform == "win32", reason="runs a POSIX shell")
    def test_a_step_runs_in_its_folder(self, tmp_path: Path) -> None:
        (tmp_path / "backend").mkdir()
        step = {"run": "touch here", "working-directory": "backend"}

        assert first_run.run_step(tmp_path, step, {"PATH": "/usr/bin:/bin"})
        assert (tmp_path / "backend" / "here").is_file()
