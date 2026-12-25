"""Tests for ``scripts/weekly_issue.py``, which reports a broken week.

GitHub is played by a small stand-in that keeps the issues it's given, so
weeks can follow each other without the network.
"""

from __future__ import annotations

import importlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "scripts"))
weekly_issue = importlib.import_module("weekly_issue")
weekly_runs = importlib.import_module("weekly_runs")

BOT = "github-actions[bot]"


def _job(name: str, conclusion: str | None, *failed_steps: str) -> dict[str, Any]:
    """Write a job the way GitHub does, with one step that passed."""
    steps = [{"name": "Checkout code", "conclusion": "success"}]
    steps += [{"name": step, "conclusion": "failure"} for step in failed_steps]
    url = f"https://github.com/o/r/job/{name.replace(' ', '-')}"
    return {"name": name, "conclusion": conclusion, "steps": steps, "html_url": url}


SUMMARY = _job("First run is green", "failure", "Fail unless every job passed")
THIS_JOB = _job("Report a broken week", None)


class GitHub:
    """Keeps issues and comments, and answers with one run's jobs."""

    def __init__(self) -> None:
        self.jobs: list[dict[str, Any]] = []
        self.issues: list[dict[str, Any]] = []
        self.comments: list[tuple[int, str]] = []

    def read_page(self, path: str) -> Any:
        """Answer a read. Only open issues are ever asked for."""
        if "/actions/runs/7/jobs?" in path:
            return {"jobs": self.jobs}
        assert "/issues?state=open&" in path
        return [issue for issue in self.issues if issue["state"] == "open"]

    def post(self, path: str, payload: dict[str, Any]) -> None:
        """Keep what's created."""
        if path == "issues":
            self.add_issue(BOT, payload["body"])
        else:
            number = int(path.removeprefix("issues/").removesuffix("/comments"))
            self.comments.append((number, payload["body"]))

    def add_issue(self, author: str, body: str | None) -> dict[str, Any]:
        """Open an issue as somebody."""
        number = len(self.issues) + 1
        issue = {"number": number, "body": body, "state": "open"}
        self.issues.append(issue | {"user": {"login": author}})
        return self.issues[-1]


@pytest.fixture
def github(monkeypatch: pytest.MonkeyPatch) -> GitHub:
    """Stand in for GitHub, with a week in which Go broke."""
    stand_in = GitHub()
    steps = ("Run the project's own CI steps",)
    stand_in.jobs = [_job("python 3.13", "success"), _job("go", "failure", *steps)]
    stand_in.jobs += [SUMMARY, THIS_JOB]
    monkeypatch.setattr(weekly_runs, "read_page", stand_in.read_page)
    monkeypatch.setattr(weekly_issue, "post", stand_in.post)
    return stand_in


def test_the_first_broken_week_opens_an_issue(github: GitHub) -> None:
    assert weekly_issue.main(["--run", "7"]) == 0

    (issue,) = github.issues
    line = "- **go**: Run the project's own CI steps ([log](https://github.com/o/r/job/go))"
    assert line in issue["body"]
    assert "python 3.13" not in issue["body"]
    assert "First run is green" not in issue["body"]
    assert not github.comments


def test_two_broken_weeks_share_one_issue(github: GitHub) -> None:
    weekly_issue.report(7)
    github.jobs = [_job("rust", "timed_out"), SUMMARY]

    assert weekly_issue.report(7) == "Added this week to issue #1."

    assert len(github.issues) == 1
    ((number, comment),) = github.comments
    assert number == 1
    assert "- **rust**: it ended as timed_out ([log](" in comment
    assert "go" not in comment


def test_a_closed_issue_stays_closed_and_a_new_break_gets_its_own(
    github: GitHub,
) -> None:
    weekly_issue.report(7)
    github.issues[0]["state"] = "closed"

    weekly_issue.report(7)

    assert [issue["state"] for issue in github.issues] == ["closed", "open"]
    assert not github.comments


def test_somebody_elses_issue_is_never_taken_for_ours(github: GitHub) -> None:
    """Anybody can open an issue here and copy the hidden mark."""
    github.add_issue("somebody", f"{weekly_issue.MARK}\nMine")
    github.add_issue(BOT, "Another job's issue")
    github.add_issue(BOT, None)

    weekly_issue.report(7)

    assert len(github.issues) == 4
    assert not github.comments


def test_a_run_that_never_got_to_a_language_is_reported_too(github: GitHub) -> None:
    github.jobs = [_job("Plan", "failure", "Read the jobs"), SUMMARY]
    github.jobs.append(_job("first-run", "skipped"))

    weekly_issue.report(7)

    assert "- **Plan**: Read the jobs (" in github.issues[0]["body"]


def test_the_summary_is_reported_when_nothing_else_explains_it(github: GitHub) -> None:
    github.jobs = [_job("go", "success"), SUMMARY]

    weekly_issue.report(7)

    assert "- **First run is green**: Fail unless" in github.issues[0]["body"]


def test_a_green_run_reports_nothing(github: GitHub) -> None:
    github.jobs = [_job("go", "success"), THIS_JOB]

    assert "nothing to report" in weekly_issue.report(7)
    assert not github.issues


def test_a_new_issue_is_sent_to_github_as_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: dict[str, Any] = {}

    def run(command: list[str], **options: Any) -> None:
        sent["command"], sent["input"] = command, json.loads(options["input"])
        assert options["check"]

    monkeypatch.setattr(subprocess, "run", run)

    weekly_issue.post("issues", {"title": "A"})

    address = "repos/Geoffe-Ga/start_green_stay_green/issues"
    assert sent["command"] == ["gh", "api", address, "--input", "-"]
    assert sent["input"] == {"title": "A"}


def test_only_the_weekly_run_may_write_an_issue() -> None:
    """A pull request's run is watched already, and gets no such permission."""
    path = ROOT / ".github" / "workflows" / weekly_runs.WORKFLOW
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    report = workflow["jobs"].pop("report")

    assert report["if"] == "failure() && github.event_name == 'schedule'"
    assert report["needs"] == "result"
    assert report["permissions"]["issues"] == "write"
    assert workflow["permissions"] == {"contents": "read"}
    assert not [job for job in workflow["jobs"].values() if "permissions" in job]
    assert workflow["jobs"]["result"]["name"] == weekly_issue.SUMMARY_JOB
