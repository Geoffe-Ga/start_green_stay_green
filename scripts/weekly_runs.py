"""Read the first-run check's results from GitHub.

``first-run.yml`` generates a project in each language and runs its checks,
once a week and on pull requests. These helpers read what it found. They use
the ``gh`` CLI, which brings its own sign-in.
"""

from __future__ import annotations

from dataclasses import dataclass
import itertools
import json
import subprocess
from typing import Any
from typing import Final

REPOSITORY: Final = "Geoffe-Ga/start_green_stay_green"
WORKFLOW: Final = "first-run.yml"
PAGE_SIZE: Final = 100


@dataclass(frozen=True)
class Job:
    """One finished job of a first-run check.

    Attributes:
        name: The job's label, such as ``python 3.13`` or ``go``.
        conclusion: GitHub's verdict, or None while the job is still going.
    """

    name: str
    conclusion: str | None

    @property
    def project(self) -> str:
        """Name the project the job checked: a label starts with it."""
        return self.name.split(" ", maxsplit=1)[0]


def read_page(path: str) -> dict[str, Any]:
    """Ask GitHub's REST API for one page.

    Args:
        path: Address below ``https://api.github.com/``, with its query.

    Returns:
        The decoded answer.
    """
    result = subprocess.run(
        ["gh", "api", path],  # noqa: S607  # gh comes from PATH by design
        check=True,
        capture_output=True,
        text=True,
    )
    page: dict[str, Any] = json.loads(result.stdout)
    return page


def read_list(path: str, key: str) -> list[dict[str, Any]]:
    """Read a whole list, however many pages it takes.

    Args:
        path: Address below the repository, with its query if it has one.
        key: Where each answer keeps the list.

    Returns:
        Every entry.
    """
    joiner = "&" if "?" in path else "?"
    entries: list[dict[str, Any]] = []
    for number in itertools.count(1):
        address = f"repos/{REPOSITORY}/{path}{joiner}per_page={PAGE_SIZE}&page={number}"
        page = read_page(address)[key]
        entries += page
        if len(page) < PAGE_SIZE:
            break
    return entries


def read_jobs(run: int) -> list[Job]:
    """Read the jobs of one run, from its newest attempt.

    Args:
        run: The run's id.

    Returns:
        Its jobs.
    """
    jobs = read_list(f"actions/runs/{run}/jobs", "jobs")
    return [Job(job["name"], job["conclusion"]) for job in jobs]


def read_weekly_runs(most: int) -> list[dict[str, Any]]:
    """Read the latest weekly runs that finished on ``main``.

    Args:
        most: How many to return at most.

    Returns:
        GitHub's own entries, newest first.
    """
    query = f"event=schedule&branch=main&status=completed&per_page={most}"
    path = f"repos/{REPOSITORY}/actions/workflows/{WORKFLOW}/runs?{query}"
    runs: list[dict[str, Any]] = read_page(path)["workflow_runs"]
    return runs
