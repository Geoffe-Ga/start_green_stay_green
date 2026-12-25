"""Tests for repositories with a folder for each language."""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys
from typing import Any

import pytest
from typer.testing import CliRunner
import yaml

from start_green_stay_green import cli
from start_green_stay_green.ai.orchestrator import GenerationError
from start_green_stay_green.cli import _get_sided_setup_instructions
from start_green_stay_green.cli import app
from start_green_stay_green.generators.ci import CIGenerator
from start_green_stay_green.generators.precommit import GenerationConfig
from start_green_stay_green.generators.precommit import PreCommitGenerator
from start_green_stay_green.generators.sides import SHARED_SCRIPTS
from start_green_stay_green.generators.sides import SIDE_LANGUAGES
from start_green_stay_green.generators.sides import Side
from start_green_stay_green.generators.sides import compose_workflow
from start_green_stay_green.generators.sides import merge_hooks
from start_green_stay_green.generators.sides import parse_sides
from start_green_stay_green.generators.sides import render_scripts

BACKEND = Side("python", "backend")
FRONTEND = Side("typescript", "frontend")
SIDES = (BACKEND, FRONTEND)


def _init(folder: Path, *options: str) -> Any:
    """Run ``green init`` with a folder for each language."""
    command = ["init", "--project-name", "demo-app", "--output-dir", str(folder)]
    return CliRunner().invoke(
        app, [*command, "--offline", "--no-interactive", *options]
    )


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a repository with both sides once."""
    folder = tmp_path_factory.mktemp("sides")
    result = _init(folder, "-l", "python:backend", "-l", "typescript:frontend")
    assert result.exit_code == 0, result.output
    generated: Path = folder / "demo-app"
    return generated


def _yaml(path: Path) -> dict[str, Any]:
    """Read a YAML file."""
    data: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data


class TestParseSides:
    """Reading ``language:folder`` values."""

    def test_keeps_the_users_order(self) -> None:
        assert parse_sides(["typescript:web", "python:api"]) == (
            Side("typescript", "web"),
            Side("python", "api"),
        )

    def test_plain_languages_have_no_sides(self) -> None:
        assert not parse_sides(["python", "typescript"])

    @pytest.mark.parametrize(
        ("values", "reason"),
        [
            (["python:backend", "typescript"], "Give every language a folder"),
            (["python:app", "typescript:app"], "Each folder can be used once"),
            (["python:one", "python:two"], "Each language can be used once"),
            (["go:backend"], "works for python and typescript, not for 'go'"),
            (["python:"], "Not a folder name: ''"),
            (["python:../up"], "Not a folder name"),
            (["python:Back end"], "Not a folder name"),
            (["python:a:b"], "Not a folder name: 'a:b'"),
            (["python:scripts"], "already has another use"),
            (["python:build"], "already has another use"),
        ],
    )
    def test_unusable_values_say_why(self, values: list[str], reason: str) -> None:
        with pytest.raises(ValueError, match=re.escape(reason)):
            parse_sides(values)


class TestCommandLine:
    """What ``green init`` accepts, refuses and prints."""

    @pytest.mark.parametrize("flag", ["--windows-ci", "--enable-live-dashboard"])
    def test_flags_for_one_language_are_refused(
        self, tmp_path: Path, flag: str
    ) -> None:
        result = _init(tmp_path, "-l", "python:backend", flag)

        assert result.exit_code == 1
        assert f"{flag} can't be used" in result.output
        assert not list(tmp_path.iterdir())

    def test_a_bad_folder_stops_before_anything_is_written(
        self, tmp_path: Path
    ) -> None:
        result = _init(tmp_path, "-l", "python:backend,typescript")

        assert result.exit_code == 1
        assert "Give every language a folder" in result.output
        assert not list(tmp_path.iterdir())

    def test_an_existing_file_is_kept(self, tmp_path: Path) -> None:
        mine = tmp_path / "demo-app" / "backend" / "README.md"
        mine.parent.mkdir(parents=True)
        mine.write_text("mine", encoding="utf-8")

        result = _init(tmp_path, "-l", "python:backend")

        assert result.exit_code == 0
        assert mine.read_text(encoding="utf-8") == "mine"

    def test_the_project_survives_a_failure_of_the_ai(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Only the files for AI assistants are missing, and the user hears why."""

        def fail(*_arguments: object) -> None:
            msg = "the model is busy"
            raise GenerationError(msg)

        monkeypatch.setattr(cli, "_generate_agent_files", fail)

        result = _init(tmp_path, "-l", "python:backend", "-l", "typescript:frontend")

        top = tmp_path / "demo-app"
        assert result.exit_code == 0
        assert "the model is busy" in result.output
        assert not (top / "CLAUDE.md").exists()
        for name in (".github/workflows/ci.yml", "backend/README.md", "README.md"):
            assert (top / name).is_file(), name

    def test_a_license_reaches_both_sides(self, tmp_path: Path) -> None:
        sides = ("-l", "python:backend", "-l", "typescript:frontend")

        _init(tmp_path, *sides, "--license", "apache-2.0")

        top = tmp_path / "demo-app"
        assert "Apache License" in (top / "LICENSE").read_text(encoding="utf-8")
        assert "Apache-2.0" in (top / "README.md").read_text(encoding="utf-8")
        for manifest in ("backend/pyproject.toml", "frontend/package.json"):
            assert "Apache-2.0" in (top / manifest).read_text(encoding="utf-8")

    @pytest.mark.parametrize(
        ("os_name", "activate", "check"),
        [
            ("posix", "source backend/.venv/bin/activate", "./scripts/check-all.sh"),
            ("nt", r"backend/.venv\Scripts\activate", "bash scripts/check-all.sh"),
        ],
    )
    def test_setup_runs_from_the_top(
        self, os_name: str, activate: str, check: str
    ) -> None:
        commands = _get_sided_setup_instructions(
            SIDES, Path("demo-app"), os_name=os_name, env={}
        )

        assert commands[1:] == [
            "python -m venv backend/.venv",
            activate,
            (
                "python -m pip install -r backend/requirements.txt "
                "-r backend/requirements-dev.txt"
            ),
            "npm ci --prefix frontend",
            "git init",
            "pre-commit install",
            check,
        ]


class TestLayout:
    """Where the files go."""

    def test_each_folder_holds_a_whole_project(self, project: Path) -> None:
        for name in (
            "backend/pyproject.toml",
            "backend/demo_app/main.py",
            "backend/tests/test_main.py",
            "backend/scripts/check-all.sh",
            "frontend/package-lock.json",
            "frontend/src/index.ts",
            "frontend/tests/index.test.ts",
            "frontend/scripts/check-all.sh",
        ):
            assert (project / name).is_file(), name

    def test_no_language_is_left_at_the_top(self, project: Path) -> None:
        names = {path.name for path in project.iterdir()}

        assert names == {
            ".claude",
            ".gitattributes",
            ".github",
            ".gitignore",
            ".pre-commit-config.yaml",
            ".secrets.baseline",
            "CLAUDE.md",
            "README.md",
            "backend",
            "frontend",
            "scripts",
        }

    def test_every_side_has_every_shared_script(self, project: Path) -> None:
        for name in SHARED_SCRIPTS:
            for folder in ("backend", "frontend"):
                assert (project / folder / "scripts" / name).is_file(), name

    def test_scripts_named_in_claude_md_exist(self, project: Path) -> None:
        text = (project / "CLAUDE.md").read_text(encoding="utf-8")
        named = set(re.findall(r"scripts/([\w-]+\.sh)", text))

        assert named
        assert all((project / "scripts" / name).is_file() for name in named)
        assert "(python in backend/ and typescript in frontend/)" in text

    def test_readme_links_and_commands_are_real(self, project: Path) -> None:
        for readme in ("README.md", "backend/README.md", "frontend/README.md"):
            path = project / readme
            text = path.read_text(encoding="utf-8")
            links = re.findall(r"\]\((?!https)([^)]+)\)", text)
            scripts = re.findall(r"^(\./scripts/\S+)", text, re.MULTILINE)
            assert scripts
            for name in (*links, *scripts):
                assert (path.parent / name).exists(), f"{readme}: {name}"
            assert "__" not in text


class TestWorkflow:
    """One CI file with jobs for each side."""

    def test_sides_run_at_the_same_time_under_their_own_names(
        self, project: Path
    ) -> None:
        jobs = _yaml(project / ".github/workflows/ci.yml")["jobs"]

        assert list(jobs) == ["backend", "frontend", "shared"]
        assert not any("needs" in job for job in jobs.values())
        assert jobs["backend"]["name"].startswith("backend: Python ${{ matrix.")
        assert jobs["frontend"]["name"].startswith("frontend: TypeScript ${{ matrix.")

    @pytest.mark.parametrize("side", SIDES)
    def test_a_side_is_checked_like_a_project_of_its_own(
        self, project: Path, side: Side
    ) -> None:
        """Only the folder differs from the single-language workflow."""
        content = CIGenerator(language=side.language).generate_workflow().content
        (alone,) = yaml.safe_load(content)["jobs"].values()
        job = _yaml(project / ".github/workflows/ci.yml")["jobs"][side.folder]

        assert job["strategy"] == alone["strategy"]
        assert [s["name"] for s in job["steps"]] == [
            s["name"] for s in alone["steps"] if s["name"] != "Run pre-commit hooks"
        ]
        assert job["steps"][-1]["run"] == f"./scripts/check-all.sh {side.folder}"
        assert job["steps"][-2]["working-directory"] == side.folder

    def test_caches_follow_each_sides_lockfiles(self, project: Path) -> None:
        for name in ("ci.yml", "mutation.yml"):
            jobs = _yaml(project / ".github/workflows" / name)["jobs"]
            paths = [
                path
                for folder in ("backend", "frontend")
                for path in jobs[folder]["steps"][1]["with"][
                    "cache-dependency-path"
                ].split()
            ]
            assert paths == [
                "backend/requirements.txt",
                "backend/requirements-dev.txt",
                "frontend/package-lock.json",
            ]
            assert all((project / path).is_file() for path in paths)

    def test_a_second_job_stops_it_instead_of_getting_lost(self) -> None:
        workflow = "name: Checks\njobs:\n  test: {steps: []}\n  lint: {steps: []}\n"

        with pytest.raises(ValueError, match="Python workflow has these jobs: test, l"):
            compose_workflow("Checks", [BACKEND], {"python": workflow})

    def test_the_projects_name_reaches_the_templates(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        names: list[str | None] = []

        class Listening(CIGenerator):
            """Notes the project's name it was given."""

            def __init__(self, *args: Any, **named: Any) -> None:
                names.append(named.get("project_name"))
                super().__init__(*args, **named)

        monkeypatch.setattr(cli, "CIGenerator", Listening)
        result = _init(tmp_path, "-l", "python:backend", "-l", "typescript:frontend")

        assert result.exit_code == 0, result.output
        assert names == ["demo-app", "demo-app"]

    def test_every_job_has_a_time_limit_and_a_cache(self, project: Path) -> None:
        jobs = _yaml(project / ".github/workflows/ci.yml")["jobs"]

        for name, job in jobs.items():
            assert job["timeout-minutes"] <= 15, name
            inputs = [step["with"] for step in job["steps"] if "with" in step]
            assert any({"cache", "key"} & set(given) for given in inputs), name

    def test_readme_says_how_long_each_job_took(self, project: Path) -> None:
        text = (project / "README.md").read_text(encoding="utf-8")
        table = text.partition("## How long CI takes")[2].partition("\n## ")[0]

        assert re.search(r"on [A-Z][a-z]+ \d+, 20\d\d:", table)
        for job in ("backend", "frontend", "Shared files"):
            assert re.search(rf"^\| {job} \| \d+ .*\|$", table, re.MULTILINE), job

    def test_mutation_tests_run_weekly_for_both_sides(self, project: Path) -> None:
        text = (project / ".github/workflows/mutation.yml").read_text(encoding="utf-8")
        jobs = yaml.safe_load(text)["jobs"]

        assert text.startswith("name: Mutation Tests\n")
        assert "schedule:" in text
        for folder in ("backend", "frontend"):
            last = jobs[folder]["steps"][-1]
            assert last["run"] == "./scripts/mutation.sh"
            assert last["working-directory"] == folder


class TestHooks:
    """One pre-commit configuration for the whole repository."""

    def test_a_sides_hooks_run_its_scripts_on_its_files(self, project: Path) -> None:
        repos = _yaml(project / ".pre-commit-config.yaml")["repos"]
        hooks = [h for repo in repos if repo["repo"] == "local" for h in repo["hooks"]]

        assert {hook["files"] for hook in hooks} == {"^backend/", "^frontend/"}
        for hook in hooks:
            folder = hook["files"].strip("^/")
            script = hook["entry"].split()[0]
            assert hook["id"].startswith(f"{folder}-")
            assert script.startswith(f"./{folder}/scripts/")
            assert (project / script).is_file()

    def test_what_ci_skips_is_what_check_all_runs(self, project: Path) -> None:
        """A side's hook that check-all.sh didn't cover would go unchecked."""
        jobs = _yaml(project / ".github/workflows/ci.yml")["jobs"]
        skipped = jobs["shared"]["steps"][-1]["env"]["SKIP"].split(",")
        repos = _yaml(project / ".pre-commit-config.yaml")["repos"]
        entries = {
            hook["id"]: hook["entry"]
            for repo in repos
            if repo["repo"] == "local"
            for hook in repo["hooks"]
        }

        assert sorted(skipped) == sorted(entries)
        for entry in entries.values():
            script = Path(entry.split()[0])
            check_all = project / script.parent / "check-all.sh"
            assert f'"{script.name}"' in check_all.read_text(encoding="utf-8")

    @pytest.mark.parametrize("sides", [SIDES, SIDES[::-1]])
    def test_shared_hooks_are_listed_once_whatever_the_order(
        self, sides: tuple[Side, ...]
    ) -> None:
        configs = {
            language: PreCommitGenerator().generate(
                GenerationConfig("demo-app", language, {})
            )["content"]
            for language in SIDE_LANGUAGES
        }
        wanted = {
            hook["id"]
            for config in configs.values()
            for repo in yaml.safe_load(config)["repos"]
            if repo["repo"] != "local"
            for hook in repo["hooks"]
        }

        merged = merge_hooks(sides, configs)

        listed = [
            hook["id"]
            for repo in merged["repos"]
            if repo["repo"] != "local"
            for hook in repo["hooks"]
        ]
        assert sorted(listed) == sorted(wanted)


@pytest.mark.skipif(sys.platform == "win32", reason="runs the scripts in bash")
class TestScripts:
    """The scripts at the top, with stand-ins for the sides' own."""

    @pytest.fixture
    def repo(self, tmp_path: Path) -> Path:
        """Make both sides, each with a check that passes."""
        for name, content in render_scripts(SIDES).items():
            self._script(tmp_path / "scripts" / name, content)
        for side in SIDES:
            self._check(tmp_path, side.folder, exit_code=0)
        return tmp_path

    @staticmethod
    def _script(path: Path, content: str) -> None:
        """Write a script that can be run."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        path.chmod(0o755)

    def _check(self, repo: Path, folder: str, exit_code: int) -> None:
        """Give a side a check that prints its options and then exits."""
        body = f'#!/bin/sh\necho "{folder} got: $*"\nexit {exit_code}\n'
        self._script(repo / folder / "scripts" / "check-all.sh", body)

    @staticmethod
    def _run(repo: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
        """Run the full check from another folder."""
        return subprocess.run(  # noqa: S603  # app-goblin#75: this repo's own script
            [str(repo / "scripts" / "check-all.sh"), *arguments],
            cwd="/",
            capture_output=True,
            text=True,
            check=False,
        )

    def test_both_sides_run_with_the_same_options(self, repo: Path) -> None:
        result = self._run(repo, "--verbose")

        assert result.returncode == 0
        assert "backend got: --verbose" in result.stdout
        assert "frontend got: --verbose" in result.stdout
        assert "✓ check-all.sh passed in: backend frontend" in result.stdout

    @pytest.mark.parametrize("broken", ["backend", "frontend"])
    def test_a_broken_side_is_named_and_the_other_still_runs(
        self, repo: Path, broken: str
    ) -> None:
        self._check(repo, broken, exit_code=1)

        result = self._run(repo)

        assert result.returncode == 1
        assert result.stderr == f"✗ check-all.sh failed in: {broken}\n"
        assert "backend got: " in result.stdout
        assert "frontend got: " in result.stdout

    def test_sides_run_at_the_same_time(self, repo: Path) -> None:
        """Each side waits for the other to start, so taking turns would hang."""
        for folder, other in (("backend", "frontend"), ("frontend", "backend")):
            waiting = repo / other / "scripts" / "started"
            script = repo / folder / "scripts" / "check-all.sh"
            body = (
                f'#!/bin/sh\ntouch "{script.parent}/started"\n'
                f'until [ -e "{waiting}" ]; do sleep 0.01; done\n'
            )
            self._script(script, body)

        assert self._run(repo).returncode == 0

    def test_output_stays_in_one_piece_with_its_time(self, repo: Path) -> None:
        lines = self._run(repo).stdout.splitlines()

        for folder in ("backend", "frontend"):
            start = lines.index(f"##### {folder}: check-all.sh")
            assert lines[start + 1] == f"{folder} got: "
            assert re.fullmatch(rf"##### {folder} took \d+s", lines[start + 2])

    @pytest.mark.parametrize(
        ("slow", "quick"), [("backend", "frontend"), ("frontend", "backend")]
    )
    def test_a_side_that_ends_first_takes_nothing_away(
        self, repo: Path, slow: str, quick: str
    ) -> None:
        """The end of one side must not clean up what the other still writes."""
        body = "#!/bin/sh\necho early\nsleep 1\necho late\nexit 1\n"
        self._script(repo / slow / "scripts" / "check-all.sh", body)

        result = self._run(repo)

        assert result.returncode == 1
        assert result.stderr == f"✗ check-all.sh failed in: {slow}\n"
        assert f"##### {slow}: check-all.sh\nearly\nlate\n##### {slow} took" in (
            result.stdout
        )
        assert f"{quick} got: \n##### {quick} took" in result.stdout

    def test_one_side_can_be_picked(self, repo: Path) -> None:
        self._check(repo, "backend", exit_code=1)

        result = self._run(repo, "frontend", "--verbose")

        assert result.returncode == 0
        assert "frontend got: --verbose" in result.stdout
        assert "backend" not in result.stdout

    def test_a_misspelled_side_checks_nothing(self, repo: Path) -> None:
        result = self._run(repo, "backnd")

        assert result.returncode == 2
        assert "no side is called 'backnd'" in result.stderr
        assert result.stdout == ""

    def test_help_explains_the_sides(self, repo: Path) -> None:
        result = self._run(repo, "--help")

        assert result.returncode == 0
        assert "./scripts/check-all.sh [SIDE...]" in result.stdout
        assert "backend frontend" in result.stdout
        assert "got:" not in result.stdout

    def test_each_side_needs_a_script(self, repo: Path) -> None:
        result = subprocess.run(  # noqa: S603  # app-goblin#75: as above
            [str(repo / "scripts" / "each-side.sh")],
            capture_output=True,
            text=True,
            check=False,
        )

        assert result.returncode == 2
        assert "Usage:" in result.stderr
