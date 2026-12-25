"""Tests for ``scripts/language_table.py`` and ``scripts/weekly_runs.py``.

The page itself is compared with freshly generated projects in
``tests/integration/test_language_page.py``. These tests cover how a script is
read, what counts as proof, and that nothing is left out quietly. GitHub's
answers are written here, so nothing needs the network.
"""

from __future__ import annotations

import importlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest

from start_green_stay_green.generators.base import SUPPORTED_LANGUAGES

sys.path.append(str(Path(__file__).resolve().parents[2] / "scripts"))
language_table = importlib.import_module("language_table")
weekly_runs = importlib.import_module("weekly_runs")

CHECK_ALL = """\
run_check "Format" "format.sh" --check
run_check "Lint" lint.sh
run_check "Tests" "test.sh" --coverage
"""
HOOKS = "repos: [{repo: x, hooks: [{id: gitleaks}, {id: check-yaml}]}]\n"


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Write the few files that the table reads."""
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "check-all.sh").write_text(CHECK_ALL, encoding="utf-8")
    (scripts / "format.sh").write_text("cargo fmt --all\n", encoding="utf-8")
    lint = 'MAX_CCN=10\ncargo clippy --locked\nlizard --CCN "$MAX_CCN" .\n'
    (scripts / "lint.sh").write_text(lint, encoding="utf-8")
    (scripts / "test.sh").write_text("cargo llvm-cov --locked\n", encoding="utf-8")
    (tmp_path / ".pre-commit-config.yaml").write_text(HOOKS, encoding="utf-8")
    return tmp_path


class TestReadChecks:
    """What the table says a project checks."""

    def test_each_tool_lands_in_the_column_of_its_script(self, project: Path) -> None:
        assert language_table.read_checks("rust", project) == {
            "Format": ["rustfmt"],
            "Lint and types": ["Clippy", "Lizard"],
            "Tests with coverage": ["cargo llvm-cov"],
            "Build": [],
            "Security": [],
            "Secrets": ["gitleaks"],
            "Complexity limit": ["10"],
        }

    def test_a_script_that_check_all_never_runs_is_left_out(
        self, project: Path
    ) -> None:
        (project / "scripts/security.sh").write_text("cargo audit\n", encoding="utf-8")

        assert language_table.read_checks("rust", project)["Security"] == []

    def test_a_check_without_a_column_is_an_error(self, project: Path) -> None:
        with (project / "scripts/check-all.sh").open("a", encoding="utf-8") as script:
            script.write('run_check "Spelling" spelling.sh\n')

        with pytest.raises(language_table.TableError, match=r"'spelling\.sh'.*column"):
            language_table.read_checks("rust", project)

    def test_a_script_without_a_known_tool_is_an_error(self, project: Path) -> None:
        (project / "scripts/lint.sh").write_text("new-linter .\n", encoding="utf-8")

        with pytest.raises(language_table.TableError, match=r"lint\.sh runs no tool"):
            language_table.read_checks("rust", project)

    def test_tests_that_skip_their_coverage_are_an_error(self, project: Path) -> None:
        check_all = CHECK_ALL.replace(" --coverage", "")
        (project / "scripts/check-all.sh").write_text(check_all, encoding="utf-8")

        with pytest.raises(language_table.TableError, match="coverage"):
            language_table.read_checks("rust", project)

    def test_a_loosened_complexity_limit_is_an_error(self, project: Path) -> None:
        settings = project / ".golangci.yml"
        settings.write_text("min-complexity: 10\n", encoding="utf-8")
        assert language_table.complexity_limit("go", project) == ["10"]

        settings.write_text("min-complexity: 100\n", encoding="utf-8")
        with pytest.raises(language_table.TableError, match=r"\.golangci\.yml"):
            language_table.complexity_limit("go", project)


def test_a_tool_that_is_only_talked_about_does_not_count() -> None:
    """Help texts, comments, hints and failure messages name tools too."""
    script = """\
#!/usr/bin/env bash
# black .
cat << EOF
black . runs here
EOF
if ! command -v black &> /dev/null; then
    echo "black . is missing"
    fail "black . is missing"
fi
isort \\
    . || { echo "black . failed" >&2; exit 1; }
"""
    ran = language_table.commands(script)

    assert not [line for line in ran if "black" in line]
    assert [line for line in ran if line.startswith("isort ")]


def test_every_supported_language_has_a_name_for_the_page() -> None:
    assert set(language_table.LANGUAGE_NAMES) == set(SUPPORTED_LANGUAGES)


class TestProof:
    """When a language counts as proven."""

    @staticmethod
    def _week(
        monkeypatch: pytest.MonkeyPatch, *weeks: dict[str, str | None]
    ) -> dict[str, Any]:
        """Answer with these weekly runs, newest first."""
        runs = [
            {"id": number, "created_at": f"2026-01-{30 - number}T06:41:00Z"}
            for number in range(len(weeks))
        ]
        monkeypatch.setattr(language_table, "read_weekly_runs", lambda _most: runs)
        monkeypatch.setattr(
            language_table,
            "read_jobs",
            lambda run: [weekly_runs.Job(*job) for job in weeks[run].items()],
        )
        proof: dict[str, Any] = language_table.find_proof(["go", "java"])
        return proof

    def test_the_newest_passing_week_counts(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        proof = self._week(
            monkeypatch,
            {"go": "success", "java 21": "failure"},
            {"go": "success", "java 21": "success"},
        )

        assert proof == {
            "go": {"date": "2026-01-30", "run": 0},
            "java": {"date": "2026-01-29", "run": 1},
        }

    @pytest.mark.parametrize("verdict", ["failure", "cancelled", "timed_out", None])
    def test_one_job_that_did_not_pass_is_enough_to_fail_the_language(
        self, monkeypatch: pytest.MonkeyPatch, verdict: str | None
    ) -> None:
        proof = self._week(monkeypatch, {"java 21": "success", "java 25": verdict})

        assert not proof

    def test_a_mixed_project_proves_neither_of_its_languages(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        proof = self._week(
            monkeypatch,
            {"go,java quality": "success", "go+java backend": "success"},
        )

        assert not proof

    def test_a_language_without_proof_is_marked_unproven(self) -> None:
        checks = {"go": {"Format": ["gofmt"]}, "java": {"Format": []}}

        page = language_table.render(checks, {"go": {"date": "2026-01-30", "run": 7}})

        link = "https://github.com/Geoffe-Ga/start_green_stay_green/actions/runs/7"
        assert f"| **Go** | gofmt | [2026-01-30]({link}) |\n" in page
        assert "| **Java** | — | unproven |\n" in page


class TestCommandLine:
    """What the script writes, and when it refuses."""

    @pytest.fixture(autouse=True)
    def _own_files(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Keep the repository's own page out of it."""
        monkeypatch.setattr(language_table, "PAGE", tmp_path / "LANGUAGES.md")
        monkeypatch.setattr(language_table, "PROOF", tmp_path / "proof.json")
        checks = {"go": {"Format": ["gofmt"]}, "java": {"Format": ["Spotless"]}}
        monkeypatch.setattr(language_table, "read_all_checks", lambda: checks)
        old = {"java": {"date": "2025-12-01", "run": 1}}
        language_table.PROOF.write_text(json.dumps(old), encoding="utf-8")

    def test_an_old_page_fails_the_check_until_it_is_written(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        language_table.PAGE.write_text("old\n", encoding="utf-8")

        assert language_table.main(["--check"]) == 1
        assert "run scripts/language_table.py" in capsys.readouterr().err
        assert language_table.PAGE.read_text(encoding="utf-8") == "old\n"

        assert language_table.main([]) == 0
        assert language_table.main(["--check"]) == 0

    def test_a_refresh_adds_new_proof_and_keeps_the_old(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        new = {"go": {"date": "2026-01-30", "run": 7}}
        monkeypatch.setattr(language_table, "find_proof", lambda _languages: new)

        assert language_table.main(["--refresh"]) == 0

        proof = json.loads(language_table.PROOF.read_text(encoding="utf-8"))
        assert proof == {"java": {"date": "2025-12-01", "run": 1}} | new
        page = language_table.PAGE.read_text(encoding="utf-8")
        assert "[2025-12-01]" in page
        assert "[2026-01-30]" in page

    def test_nothing_is_written_when_github_cannot_be_reached(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        def refuse(_languages: list[str]) -> None:
            raise subprocess.CalledProcessError(1, ["gh"])

        monkeypatch.setattr(language_table, "find_proof", refuse)

        assert language_table.main(["--refresh"]) == 1
        assert capsys.readouterr().err.startswith("FAILED: ")
        assert not language_table.PAGE.exists()


class TestWeeklyRuns:
    """How GitHub is asked."""

    def test_a_long_list_is_read_to_its_end(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked = []
        jobs = [{"name": f"go {n}", "conclusion": "success"} for n in range(101)]

        def answer(path: str) -> dict[str, Any]:
            asked.append(path)
            start = (len(asked) - 1) * 100
            return {"jobs": jobs[start : start + 100]}

        monkeypatch.setattr(weekly_runs, "read_page", answer)

        found = weekly_runs.read_jobs(7)

        assert [job.name for job in found] == [f"go {n}" for n in range(101)]
        base = "repos/Geoffe-Ga/start_green_stay_green/actions/runs/7/jobs"
        assert asked == [f"{base}?per_page=100&page={page}" for page in (1, 2)]

    def test_only_finished_weekly_runs_on_main_are_asked_for(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        commands = []

        def run(command: list[str], **_options: Any) -> Any:
            commands.append(command)
            answer = json.dumps({"workflow_runs": [{"id": 7}]})
            return subprocess.CompletedProcess(command, 0, stdout=answer)

        monkeypatch.setattr(subprocess, "run", run)

        assert weekly_runs.read_weekly_runs(3) == [{"id": 7}]
        ((program, action, path),) = commands
        assert (program, action) == ("gh", "api")
        assert "/actions/workflows/first-run.yml/runs?" in path
        query = set(path.partition("?")[2].split("&"))
        wanted = {"event=schedule", "branch=main", "status=completed", "per_page=3"}
        assert query == wanted
