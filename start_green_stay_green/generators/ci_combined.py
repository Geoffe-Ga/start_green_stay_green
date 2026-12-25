"""One CI workflow for a project that holds several languages (#706).

Each language has its own ``reference/ci/<language>.yml``. A project with
one language gets that file as it is. A project with more gets their jobs
side by side in a single ``ci.yml``:

* ``quality-<language>`` sets up that language's toolchain and runs its
  ``scripts/<language>/check-all.sh``, on every version its own workflow
  tests.
* ``pre-commit`` runs once. The project has one ``.pre-commit-config.yaml``
  whose hooks call every language's tools, so this job sets up all of them.
* Any other job, such as a weekly mutation test, keeps its content and gets
  the language added to its name.

The jobs are cut out of the rendered workflows as text, so the comments
that explain a step stay with it and no version is written down twice.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any
from typing import Final
from typing import TYPE_CHECKING

import yaml

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Iterable
    from collections.abc import Mapping

_PRE_COMMIT: Final = "pre-commit"

_JOB: Final = re.compile(r"  ([\w-]+):")
_MATRIX_VALUE: Final = re.compile(
    r"(?P<key>-version: )?\$\{\{\s*matrix\.(?P<axis>[\w-]+)\s*\}\}"
)
# Steps the combined pre-commit job has its own version of, or doesn't need,
# told by their text. A Python project's own setup step has another name,
# because it picks the version under test.
_NOT_A_TOOLCHAIN: Final = (
    "uses: actions/checkout@",
    "/check-all.sh",
    "pre-commit run ",
    "- name: Install pre-commit\n",
    "- name: Set up Python\n",
    "path: ~/.cache/pre-commit\n",
)

# GitHub's runners, pickiest first. Swift's tools need a Mac, and C++ needs the
# Ubuntu release whose clang-tidy matches the clang-format pin.
_RUNNERS: Final = ("macos-latest", "ubuntu-24.04", "ubuntu-latest")

_HEADER: Final = """\
name: Quality Checks

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main, develop]
  # Weekly, so a new CVE or a decaying test suite shows up without a push
  schedule:
    - cron: "17 6 * * 1"
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

# CI runs what a developer runs: each language's check-all.sh, and pre-commit.
# Change a check in scripts/, not here, and it changes in both places.
jobs:
"""


# GitHub's Linux runners come with the JDK the templates name. On a Mac
# setup-java downloads it, and Temurin's download API can be offline, as it was
# during Adoptium's security incident of December 2026. Microsoft's build is
# one of the two whose signature setup-java can insist on.
_MAC_JDK: Final = (
    (re.compile(r'java-version: "21"\n'), 'java-version: "21.0.13.1"\n'),
    (
        re.compile(r"distribution: temurin\n"),
        "distribution: microsoft\n          verify-signature: true\n",
    ),
)

_CHECKOUT: Final = """\
      - name: Checkout code
        uses: actions/checkout@v7
"""

_PYTHON_SETUP: Final = """\
      - name: Set up Python
        uses: actions/setup-python@v7
        with:
          python-version: "3.13"
"""

_RUN_PRE_COMMIT: Final = """\
      - name: Cache the hooks
        uses: actions/cache@v6
        with:
          path: ~/.cache/pre-commit
          key: pre-commit-${{ runner.os }}-${{ hashFiles('.pre-commit-config.yaml') }}

      - name: Install pre-commit
        run: python -m pip install "pre-commit==PRE_COMMIT_VERSION"

      - name: Run every hook
        run: pre-commit run --all-files --show-diff-on-failure
"""


@dataclass(frozen=True)
class _Job:
    """One job of a rendered workflow.

    Attributes:
        job_id: Key under ``jobs``.
        head: Its lines up to and including ``steps:``, with any comment
            above the job.
        steps: The text of each step, with any comment above it.
        definition: The parsed job.
    """

    job_id: str
    head: str
    steps: tuple[str, ...]
    definition: dict[str, Any]


def combine_workflows(workflows: Mapping[str, str], pre_commit_version: str) -> str:
    """Put several languages' CI workflows into one.

    Args:
        workflows: Each language's rendered workflow, in project order. Its
            script paths must already name that language's folder.
        pre_commit_version: The pre-commit release to install.

    Returns:
        The YAML of the combined workflow.
    """
    blocks = []
    hook_jobs = {}
    for language, workflow in workflows.items():
        jobs = _split_jobs(workflow)
        blocks += _language_jobs(jobs, language, _title(workflow))
        hook_jobs[language] = _job_running_hooks(jobs)
    blocks.append(_pre_commit_job(hook_jobs, pre_commit_version))
    return _HEADER + "\n".join(blocks)


def _title(workflow: str) -> str:
    """Return a language's display name, as its own workflow spells it."""
    first_line = workflow.split("\n", maxsplit=1)[0]
    return first_line.removeprefix("name: ").removesuffix(" Quality Checks")


def _split_jobs(workflow: str) -> list[_Job]:
    """Cut a rendered workflow into its jobs.

    Args:
        workflow: Workflow text whose last top-level key is ``jobs``.

    Returns:
        The jobs in order.
    """
    definitions: dict[str, dict[str, Any]] = yaml.safe_load(workflow)["jobs"]
    body = workflow.partition("\njobs:\n")[2]
    blocks = _split_items(body, "  ", lambda line: _JOB.fullmatch(line) is not None)
    jobs = []
    for job_id, block in zip(definitions, blocks, strict=True):
        head, marker, steps = block.partition("    steps:\n")
        items = _split_items(steps, "      ", lambda line: line.startswith("      - "))
        jobs.append(_Job(job_id, head + marker, tuple(items), definitions[job_id]))
    return jobs


def _split_items(text: str, indent: str, starts: Callable[[str], bool]) -> list[str]:
    """Cut a block of YAML into its items, each with the comment above it.

    Args:
        text: The YAML lines of a mapping or a list.
        indent: Indentation of the items.
        starts: Whether a line is the first of an item.

    Returns:
        The items without blank lines around them, each ending in a newline.
        A comment after the last item belongs to none and is left out.
    """
    items: list[list[str]] = [[]]
    comment: list[str] = []
    for line in text.splitlines():
        if starts(line):
            items.append([*comment, line])
            comment = []
        elif line.startswith(f"{indent}#"):
            comment.append(line)
        else:
            items[-1].append(line)
    # What comes before the first item is only the blank line under its parent.
    return ["\n".join(item).rstrip() + "\n" for item in items[1:]]


def _language_jobs(jobs: Iterable[_Job], language: str, title: str) -> list[str]:
    """Rename a language's jobs and leave the hooks to their own job.

    Args:
        jobs: Jobs of the language's own workflow.
        language: The language.
        title: Its display name.

    Returns:
        The YAML of each job but the one that only runs the hooks.
    """
    blocks = []
    for job in jobs:
        if job.job_id == _PRE_COMMIT:
            continue
        key = f"  {job.job_id}"
        head = job.head.replace(f"{key}:\n", f"{key}-{language}:\n", 1)
        head = head.replace("    name: ", f"    name: {title} - ", 1)
        steps = (step for step in job.steps if "pre-commit run " not in step)
        blocks.append(head + "\n".join(steps))
    return blocks


def _job_running_hooks(jobs: Iterable[_Job]) -> _Job:
    """Return the job of one language's workflow that runs the hooks."""
    return next(job for job in jobs if "pre-commit run " in job.steps[-1])


def _pre_commit_job(jobs: Mapping[str, _Job], pre_commit_version: str) -> str:
    """Build the job that runs every hook, with every language's toolchain.

    Args:
        jobs: The job that runs the hooks in each language's own workflow.
        pre_commit_version: The pre-commit release to install.

    Returns:
        The job's YAML.
    """
    runner = _pickiest_runner(jobs.values())
    lines = [
        "  # Every language's hooks run together, so this job has all their tools.",
        f"  {_PRE_COMMIT}:",
        "    name: Pre-commit Hooks",
        f"    runs-on: {runner}",
        "    timeout-minutes: 15",
        *_environment(jobs.values()),
        "    steps:",
        _CHECKOUT,
    ]
    steps = dict.fromkeys(
        _for_runner(step, runner) for job in jobs.values() for step in _toolchain(job)
    )
    python = [] if "python" in jobs else [_PYTHON_SETUP]
    run = _RUN_PRE_COMMIT.replace("PRE_COMMIT_VERSION", pre_commit_version)
    return "\n".join([*lines, *steps, *python, run])


def _pickiest_runner(jobs: Iterable[_Job]) -> str:
    """Return the runner that has what every job needs."""
    needed = {job.definition["runs-on"] for job in jobs}
    return next(runner for runner in _RUNNERS if runner in needed)


def _for_runner(step: str, runner: str) -> str:
    """Give a Mac a JDK it can fetch and check, and leave other steps alone.

    Args:
        step: A step that puts a tool in place.
        runner: The runner it will run on.

    Returns:
        The step for that runner.
    """
    if not runner.startswith("macos"):
        return step
    for pattern, replacement in _MAC_JDK:
        step = pattern.sub(replacement, step)
    return step


def _environment(jobs: Iterable[_Job]) -> list[str]:
    """Return the ``env`` lines of the jobs together, if they have any."""
    variables: dict[str, str] = {}
    for job in jobs:
        variables |= job.definition.get("env", {})
    if not variables:
        return []
    return ["    env:", *(f'      {key}: "{variables[key]}"' for key in variables)]


def _toolchain(job: _Job) -> list[str]:
    """Return the steps that put a language's tools in place.

    Args:
        job: The job that runs the hooks in the language's own workflow.

    Returns:
        Those steps, set to the newest version the job tests.
    """
    axes = job.definition.get("strategy", {}).get("matrix", {})

    def newest(match: re.Match[str]) -> str:
        """Quote a whole value, or YAML would read version 4.0 as 4."""
        version = str(axes[match["axis"]][-1])
        return f'{match["key"]}"{version}"' if match["key"] else version

    return [
        _MATRIX_VALUE.sub(newest, step)
        for step in job.steps
        if not any(text in step for text in _NOT_A_TOOLCHAIN)
    ]
