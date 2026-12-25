#!/usr/bin/env python3
"""Say in one issue that the weekly first-run check broke.

``first-run.yml`` runs this when its weekly run fails. The first broken week
opens an issue. Each later one adds a comment to it for as long as it's open,
so a long breakage stays in one place.

Only an issue that GitHub Actions opened counts, because anybody can open one
here and copy the hidden mark.

Usage:
    scripts/weekly_issue.py --run 123    # needs gh, signed in with a token
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from typing import Any
from typing import Final

from weekly_runs import REPOSITORY
from weekly_runs import WORKFLOW
from weekly_runs import read_list

MARK: Final = "<!-- weekly-first-run -->"
AUTHOR: Final = "github-actions[bot]"
TITLE: Final = "A new project isn't green on its first run"

# The job that only sums the others up.
SUMMARY_JOB: Final = "First run is green"
FINE: Final = frozenset({"success", "skipped", None})

OPENING: Final = """\
{mark}
Every week, `{workflow}` generates a brand new project in each language and
runs all of its checks. This time something failed:

{failures}

To see it on your machine, run `python scripts/first_run.py run` with the
language.

Each later week that fails adds a comment here. Close this issue once the
weekly run is green again.
"""
STILL_BROKEN: Final = "Another weekly run failed:\n\n{failures}\n"


def find_failures(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pick the jobs that didn't pass.

    Args:
        jobs: GitHub's entries for one run. This script's own job is still
            going, so it has no verdict yet.

    Returns:
        The failed ones. The summary only counts when nothing else failed.
    """
    failed = [job for job in jobs if job["conclusion"] not in FINE]
    return [job for job in failed if job["name"] != SUMMARY_JOB] or failed


def describe(job: dict[str, Any]) -> str:
    """Write one line about a failed job.

    Args:
        job: GitHub's entry.

    Returns:
        A Markdown list item with the steps that failed and a link to the log.
    """
    steps = [
        step["name"] for step in job["steps"] if step["conclusion"] not in FINE
    ] or [f"it ended as {job['conclusion']}"]
    return f"- **{job['name']}**: {', '.join(steps)} ([log]({job['html_url']}))"


def find_issue(issues: list[dict[str, Any]]) -> int | None:
    """Find the issue that an earlier broken week opened.

    Args:
        issues: The repository's open issues.

    Returns:
        Its number, or None when there's none.
    """
    for issue in issues:
        ours = issue["user"]["login"] == AUTHOR
        if ours and (issue["body"] or "").startswith(MARK):
            number: int = issue["number"]
            return number
    return None


def post(path: str, payload: dict[str, Any]) -> None:
    """Create something on GitHub.

    Args:
        path: Address below the repository.
        payload: What to create.
    """
    address = f"repos/{REPOSITORY}/{path}"
    subprocess.run(
        ["gh", "api", address, "--input", "-"],  # noqa: S607  # gh is on PATH
        input=json.dumps(payload),
        check=True,
        stdout=subprocess.DEVNULL,
        text=True,
    )


def report(run: int) -> str:
    """Open the issue, or add this week to the one that's open.

    Args:
        run: Id of the weekly run that failed.

    Returns:
        What was done, for the log.
    """
    failed = find_failures(read_list(f"actions/runs/{run}/jobs", "jobs"))
    if not failed:
        return "Every job passed, so there's nothing to report."
    failures = "\n".join(describe(job) for job in failed)
    number = find_issue(read_list("issues?state=open"))
    if number is not None:
        body = STILL_BROKEN.format(failures=failures)
        post(f"issues/{number}/comments", {"body": body})
        return f"Added this week to issue #{number}."
    body = OPENING.format(mark=MARK, workflow=WORKFLOW, failures=failures)
    post("issues", {"title": TITLE, "body": body, "labels": ["bug"]})
    return "Opened an issue."


def main(argv: list[str] | None = None) -> int:
    """Run the command line.

    Args:
        argv: Arguments, defaulting to the process's own.

    Returns:
        Exit code 0. When GitHub refuses, the error ends the script.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    parser.add_argument("--run", type=int, required=True, help="the failed run's id")
    arguments = parser.parse_args(argv)
    sys.stdout.write(f"{report(arguments.run)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
