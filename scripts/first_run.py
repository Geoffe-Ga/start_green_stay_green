#!/usr/bin/env python3
"""Prove that a freshly generated project is green on its very first run.

For one language: generate a project into an empty folder, make the first
commit, then run every step of the CI workflow that project ships with. The
steps are read from the generated ``.github/workflows/ci.yml``, never copied
here, so this checks what a user would really get.

Three rules make the result mean "local and remote agree":

- CI may only run the two commands a developer runs (``check-all.sh`` and
  ``pre-commit run --all-files``) besides installing dependencies. Anything
  else could pass in one place and fail in the other.
- An unknown workflow feature is an error here, never skipped quietly.
- Afterwards the working tree must be clean: a check that rewrote a file, or
  output that ``.gitignore`` misses, fails.

Then flaws are planted in the project, one at a time, to see its checks catch
them: ``planted_flaws.py``. Once per language, whatever the matrix holds.

Python projects also run the scripts that a first push never reaches, such
as ``mutation.sh`` and ``fix-all.sh``, so a broken one shows up here too.

Python and TypeScript are also checked together, as one repository with a
folder for each, whenever both are asked for. ``python+typescript`` names that
project alone.

Usage:
    scripts/first_run.py run python [typescript ...]   # on this machine
    scripts/first_run.py plan [python ...]             # CI matrix, as JSON
    scripts/first_run.py prepare python --matrix JSON  # inside a CI job
    scripts/first_run.py verify                        # inside a CI job
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from dataclasses import replace
import itertools
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any
from typing import Final

from planted_flaws import has_flaws
import yaml

ROOT: Final = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from start_green_stay_green.generators.base import (  # noqa: E402  # needs ROOT
    SUPPORTED_LANGUAGES,
)

PROJECT_NAME: Final = "demo-app"
WORKFLOW: Final = Path(".github/workflows/ci.yml")

# The generated steps become a local action inside .git, where neither git
# status nor any linter of the project under test can see it.
ACTION_DIR: Final = Path(".git/first-run")

# Projects with two languages side by side, named as ``--language`` takes them.
# Together they cover each way a language's own workflow is laid out, and the
# one runner that isn't Linux.
MIXED_PROJECTS: Final = (
    "python,typescript",
    "go,ruby",
    "java,swift",
    "kotlin,swift",
)

# What CI runs must be what a developer runs.
GATE_COMMANDS: Final = (
    "./scripts/check-all.sh",
    "pre-commit run --all-files --show-diff-on-failure",
)

# A step with this name downloads and unpacks tools, in as many commands as
# that takes. Other steps may only use the installers listed below it.
INSTALL_STEP: Final = "Install "
INSTALL_PREFIXES: Final = (
    "apt-get ",
    "brew ",
    "bundle install",
    "cargo install ",
    "cmake -B ",
    "conan ",
    "dotnet restore",
    "go install ",
    "go mod download",
    "npm ci",
    "pip install ",
    "pipx install ",
    "python -m pip install ",
    "rustup ",
    "sudo apt-get ",
)

# Projects with a folder for each language: the name used here, and the
# ``--language`` values that make one.
TOGETHER: Final = {"python+typescript": ("python:backend", "typescript:frontend")}

# What an action does beyond picking a toolchain, for runs outside GitHub.
ACTION_EQUIVALENTS: Final = {"ruby/setup-ruby": "bundle install"}

# What a first push never runs: the scripts people start by hand, and the
# weekly mutation tests. pr-status.sh asks GitHub about a pull request, so a
# stand-in for gh answers with one that is green and approved.
HAND_RUN_STEPS: Final = {
    "python": (
        {"name": "Fix everything", "run": "./scripts/fix-all.sh"},
        {"name": "Report coverage", "run": "./scripts/coverage.sh"},
        {
            "name": "Test the tests",
            "run": "./scripts/mutation.sh\npython scripts/analyze_mutations.py",
        },
        {
            "name": "Read a pull request's status",
            "run": """\
stand_in="$(mktemp -d)"
cat > "$stand_in/gh" << 'GH'
#!/usr/bin/env bash
case "$1 $2" in
    "repo view") echo example/demo-app ;;
    "pr view") echo '{"title": "First", "headRefName": "first",
        "comments": [{"body": "Verdict: LGTM"}]}' ;;
    "run list") echo '[{"databaseId": 1, "conclusion": "success",
        "status": "completed"}]' ;;
    "run view") echo '{"jobs": [{"name": "Tests", "conclusion": "success"}]}' ;;
    *) echo "gh stand-in: unexpected call: $*" >&2; exit 1 ;;
esac
GH
chmod +x "$stand_in/gh"
PATH="$stand_in:$PATH" ./scripts/pr-status.sh status 1
""",
        },
    ),
}

# Jobs with one of these conditions never run on a push or pull request.
OFF_PUSH_CONDITION: Final = re.compile(
    r"^github\.event_name == '(schedule|workflow_dispatch)'"
    r"( \|\| github\.event_name == '(schedule|workflow_dispatch)')*$"
)
MATRIX_EXPRESSION: Final = re.compile(r"\$\{\{\s*matrix\.([\w-]+)\s*\}\}")
KNOWN_JOB_KEYS: Final = frozenset(
    {"env", "if", "name", "permissions", "runs-on", "steps", "strategy"}
    | {"timeout-minutes"}
)
KNOWN_STEP_KEYS: Final = frozenset(
    {"env", "name", "run", "uses", "with", "working-directory"}
)


class FirstRunError(Exception):
    """The generated project, or its workflow, breaks a first-run rule."""


@dataclass(frozen=True)
class Job:
    """One concrete CI job: a workflow job with its matrix values filled in.

    Attributes:
        language: Language the project was generated for.
        job_id: Job key in the generated workflow.
        runner: The ``runs-on`` label.
        matrix: This job's matrix values.
        steps: Steps after checkout, with matrix expressions resolved.
    """

    language: str
    job_id: str
    runner: str
    matrix: dict[str, str]
    steps: tuple[dict[str, Any], ...]


def generate(language: str, destination: Path) -> Path:
    """Generate a project with the real CLI and make its first commit.

    The optional extras are switched on: they only add files, so whatever is
    green with them is green without. The dashboard reads one language's
    project, so one made of several goes without it.

    Args:
        language: Language to generate, several joined with commas, or a name
            from :data:`TOGETHER`.
        destination: Empty folder to generate into.

    Returns:
        The project's root folder.
    """
    command = [sys.executable, "-m", "start_green_stay_green.cli", "init"]
    command += ["--project-name", PROJECT_NAME]
    for value in TOGETHER.get(language, (language,)):
        command += ["--language", value]
    command += ["--output-dir", str(destination), "--offline", "--no-interactive"]
    command += ["--with-ralph-loop"]
    if language not in TOGETHER:
        command += ["--enable-live-dashboard"]
    environment = os.environ | {"PYTHONPATH": str(ROOT)}
    subprocess.run(command, check=True, env=environment, stdout=subprocess.DEVNULL)
    project = destination / PROJECT_NAME
    first_commit(project)
    return project


def first_commit(project: Path) -> None:
    """Commit everything on ``main``, as a new user would.

    Args:
        project: Folder holding the generated files.
    """
    git(project, "init", "--quiet", "--initial-branch=main")
    git(project, "config", "user.name", "First Run")
    git(project, "config", "user.email", "first-run@example.invalid")
    git(project, "add", "--all")
    git(project, "commit", "--quiet", "--message", "chore: first commit")


def git(project: Path, *arguments: str) -> str:
    """Run git in the project and return what it printed.

    Args:
        project: Repository to run in.
        *arguments: Git arguments.

    Returns:
        Standard output.
    """
    result = subprocess.run(
        ["git", *arguments],  # noqa: S607  # git comes from PATH by design
        cwd=project,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def read_jobs(project: Path, language: str) -> list[Job]:
    """Read every job the generated workflow runs on a push.

    Args:
        project: Generated project.
        language: Language it was generated for.

    Returns:
        One entry per job and matrix combination, each ending with the steps
        in :data:`HAND_RUN_STEPS` for this language. The first one that runs
        the full check plants the language's flaws before those.
    """
    workflow = yaml.safe_load((project / WORKFLOW).read_text(encoding="utf-8"))
    if "defaults" in workflow:
        msg = "workflow-level defaults are not supported by this check"
        raise FirstRunError(msg)
    jobs = [
        job
        for job_id, definition in workflow["jobs"].items()
        if runs_on_push(job_id, definition)
        for job in expand_job(language, job_id, definition)
    ]
    check_gates(jobs, gate_commands(language))
    by_hand = HAND_RUN_STEPS.get(language, ())
    checker = next((job for job in jobs if runs_every_check(job)), None)
    planting = {id(checker): flaw_steps(language)}
    return [
        replace(job, steps=job.steps + planting.get(id(job), ()) + by_hand)
        for job in jobs
    ]


def runs_every_check(job: Job) -> bool:
    """Say whether a job runs ``check-all.sh``, so it has every tool.

    Args:
        job: The job.

    Returns:
        True when one of its steps does.
    """
    return any(GATE_COMMANDS[0] in commands(step.get("run", "")) for step in job.steps)


def flaw_steps(language: str) -> tuple[dict[str, Any], ...]:
    """Build the step that plants a language's flaws.

    Args:
        language: Language the project was generated for.

    Returns:
        The step, or none for a project with several languages: their checks
        are the same scripts.
    """
    if not has_flaws(language):
        return ()
    script = ROOT / "scripts" / "planted_flaws.py"
    run = shlex.join([sys.executable, str(script), language])
    return ({"name": "Plant flaws for the checks to catch", "run": run},)


def gate_commands(language: str) -> set[str]:
    """Name the commands that CI has to run, and may run.

    Args:
        language: Language, several joined with commas, or a name from
            :data:`TOGETHER`.

    Returns:
        A developer's two commands. With several languages, the full check
        runs once for each: by folder, or from ``scripts/<language>``.
    """
    check_all, pre_commit = GATE_COMMANDS
    if language in TOGETHER:
        folders = [value.partition(":")[2] for value in TOGETHER[language]]
        return {pre_commit, *(f"{check_all} {folder}" for folder in folders)}
    names = language.split(",")
    if len(names) == 1:
        return {check_all, pre_commit}
    return {pre_commit, *(f"./scripts/{name}/check-all.sh" for name in names)}


def runs_on_push(job_id: str, definition: dict[str, Any]) -> bool:
    """Decide whether a job is part of the first run.

    Args:
        job_id: Job key.
        definition: Job mapping from the workflow.

    Returns:
        False for jobs limited to a schedule or a manual start.
    """
    unknown = set(definition) - KNOWN_JOB_KEYS
    if unknown:
        msg = f"job {job_id} uses {sorted(unknown)}, which this check can't run"
        raise FirstRunError(msg)
    condition = definition.get("if")
    if condition is None:
        return True
    if OFF_PUSH_CONDITION.match(condition):
        return False
    msg = f"job {job_id} has a condition this check can't judge: {condition}"
    raise FirstRunError(msg)


def expand_job(language: str, job_id: str, definition: dict[str, Any]) -> list[Job]:
    """Turn one workflow job into a job per matrix combination.

    Args:
        language: Language the project was generated for.
        job_id: Job key.
        definition: Job mapping from the workflow.

    Returns:
        The concrete jobs.
    """
    axes = definition.get("strategy", {}).get("matrix", {})
    if {"include", "exclude"} & set(axes):
        msg = f"job {job_id} uses matrix include/exclude, which isn't supported"
        raise FirstRunError(msg)
    jobs = []
    for values in itertools.product(*axes.values()):
        matrix = {axis: str(value) for axis, value in zip(axes, values, strict=True)}
        steps = tuple(
            resolve_step(step, matrix, definition.get("env", {}))
            for step in definition["steps"]
            if not step.get("uses", "").startswith("actions/checkout@")
        )
        runner = fill(definition["runs-on"], matrix)
        jobs.append(Job(language, job_id, runner, matrix, steps))
    return jobs


def fill(text: str, matrix: dict[str, str]) -> str:
    """Replace ``${{ matrix.x }}`` expressions with this job's values.

    Args:
        text: Text from the workflow.
        matrix: Matrix values.

    Returns:
        The text with every matrix expression resolved.
    """
    return MATRIX_EXPRESSION.sub(lambda match: matrix[match[1]], text)


def resolve_step(
    step: dict[str, Any], matrix: dict[str, str], job_env: dict[str, str]
) -> dict[str, Any]:
    """Fill in a step's matrix values and the job's environment.

    Args:
        step: Step from the workflow.
        matrix: Matrix values.
        job_env: Environment set on the job.

    Returns:
        A step that stands on its own.
    """
    unknown = set(step) - KNOWN_STEP_KEYS
    if unknown:
        msg = f"step {step.get('name')} uses {sorted(unknown)}, which isn't supported"
        raise FirstRunError(msg)
    resolved: dict[str, Any] = json.loads(fill(json.dumps(step), matrix))
    environment = {**job_env, **resolved.get("env", {})}
    if environment:
        resolved["env"] = environment
    if "${{" in resolved.get("run", ""):
        msg = f"step {step.get('name')} reads a value only GitHub knows"
        raise FirstRunError(msg)
    return resolved


def commands(script: str) -> list[str]:
    """Split a ``run`` block into commands, joining continued lines.

    Args:
        script: The step's shell script.

    Returns:
        Its commands without comments or blank lines.
    """
    lines = script.replace("\\\n", " ").splitlines()
    # A "#" with a quote after it may be text, as in echo 'issue #1'.
    uncommented = (re.sub(r"(^|\s)#[^'\"]*$", "", line) for line in lines)
    stripped = (re.sub(r"\s+", " ", line).strip() for line in uncommented)
    return [line for line in stripped if line and not line.startswith("#")]


def check_gates(jobs: list[Job], expected: set[str]) -> None:
    """Check that CI runs exactly the commands a developer runs.

    Args:
        jobs: Jobs the workflow runs on a push.
        expected: Those commands, from :func:`gate_commands`.

    Raises:
        FirstRunError: If CI runs anything else, or leaves a gate out.
    """
    ran = [
        command
        for job in jobs
        for step in job.steps
        if not step.get("name", "").startswith(INSTALL_STEP)
        for command in commands(step.get("run", ""))
    ]
    gates = {command for command in ran if not command.startswith(INSTALL_PREFIXES)}
    if gates != expected:
        extra = sorted(gates - expected)
        missing = sorted(expected - gates)
        msg = f"CI and local checks differ. Only in CI: {extra}. Not in CI: {missing}."
        raise FirstRunError(msg)


def run_locally(language: str, work_dir: Path) -> list[str]:
    """Run a language's whole first run on this machine.

    Uses the toolchain that is installed, so matrix entries that would only
    pick another toolchain version run once.

    Args:
        language: Language to check.
        work_dir: Folder for the project and its tools.

    Returns:
        What failed, empty when everything passed.
    """
    project = generate(language, work_dir)
    environment = tool_environment(work_dir)
    failures = [
        f"{job.job_id}: {step.get('name')}"
        for job in first_of_each(read_jobs(project, language))
        for step in job.steps
        if not run_step(project, step, environment)
    ]
    return failures + dirty_files(project)


def first_of_each(jobs: list[Job]) -> list[Job]:
    """Keep one matrix combination of every job.

    Args:
        jobs: Jobs in workflow order.

    Returns:
        The first job for each job id.
    """
    chosen: dict[str, Job] = {}
    for job in jobs:
        chosen.setdefault(job.job_id, job)
    return list(chosen.values())


def tool_environment(work_dir: Path) -> dict[str, str]:
    """Create an isolated Python environment holding pip and pipx.

    GitHub's runners come with both. Everything the steps install lands in
    here instead of on this machine.

    Args:
        work_dir: Folder to create it in.

    Returns:
        Environment variables for the steps.
    """
    tools = work_dir / "tools"
    subprocess.run([sys.executable, "-m", "venv", str(tools)], check=True)
    binaries = tools / "bin"
    subprocess.run(
        [str(binaries / "python"), "-m", "pip", "install", "--quiet", "pipx==1.22.0"],
        check=True,
    )
    return os.environ | {
        "BUNDLE_PATH": str(work_dir / "gems"),
        "CI": "true",
        "PATH": f"{binaries}{os.pathsep}{os.environ['PATH']}",
        "PIPX_BIN_DIR": str(binaries),
        "PIPX_HOME": str(work_dir / "pipx"),
        "VIRTUAL_ENV": str(tools),
    }


def run_step(project: Path, step: dict[str, Any], environment: dict[str, str]) -> bool:
    """Run one step the way GitHub does.

    Args:
        project: Generated project.
        step: Resolved step.
        environment: Environment variables.

    Returns:
        True when it passed, or is an action only GitHub can run.
    """
    name = step.get("name", step.get("uses"))
    action = step.get("uses", "").partition("@")[0]
    if action:
        emit(f"-- {name}: action {action}, this machine's toolchain instead")
        if action not in ACTION_EQUIVALENTS:
            return True
        step = {"run": ACTION_EQUIVALENTS[action]}
    emit(f"== {name}")
    started = time.monotonic()
    with tempfile.NamedTemporaryFile("w", suffix=".sh", encoding="utf-8") as script:
        script.write(step["run"])
        script.flush()
        result = subprocess.run(
            ["bash", "-e", script.name],  # noqa: S607  # GitHub's default shell
            cwd=project / step.get("working-directory", "."),
            env={**environment, **step.get("env", {})},
            check=False,
        )
    verdict = "passed" if result.returncode == 0 else "FAILED"
    emit(f"== {name}: {verdict} in {time.monotonic() - started:.0f}s")
    return result.returncode == 0


def dirty_files(project: Path) -> list[str]:
    """List files the checks changed or left behind.

    Args:
        project: Generated project.

    Returns:
        One failure per file git reports.
    """
    status = git(project, "status", "--porcelain", "--untracked-files=all")
    return [f"left behind after the checks: {line}" for line in status.splitlines()]


def plan(languages: list[str]) -> list[dict[str, Any]]:
    """Build the GitHub matrix: one entry per job a first push would start.

    Args:
        languages: Languages to include.

    Returns:
        Matrix entries.
    """
    entries = []
    with tempfile.TemporaryDirectory() as folder:
        for language in languages:
            work_dir = Path(folder) / language
            work_dir.mkdir()
            entries += [
                {
                    "language": job.language,
                    "job": job.job_id,
                    "runner": job.runner,
                    "matrix": json.dumps(job.matrix),
                    "label": " ".join([*label_words(job), *job.matrix.values()]),
                }
                for job in read_jobs(generate(language, work_dir), language)
            ]
    return entries


def label_words(job: Job) -> list[str]:
    """Name a job's project, and its folder when there are several.

    Args:
        job: The job.

    Returns:
        Words for the start of the job's label.
    """
    if job.language in TOGETHER:
        return [job.language, job.job_id]
    return [job.language]


def with_projects_together(languages: list[str]) -> list[str]:
    """Add each project from :data:`TOGETHER` whose languages are all there.

    Args:
        languages: Languages that were asked for.

    Returns:
        The same names, and the ones this adds.
    """
    added = [
        name
        for name in TOGETHER
        if name not in languages and set(name.split("+")) <= set(languages)
    ]
    return [*languages, *added]


def prepare(language: str, job_id: str, matrix: dict[str, str], target: Path) -> None:
    """Put a generated project in a CI workspace, with its steps as an action.

    Args:
        language: Language to generate.
        job_id: Job to run.
        matrix: That job's matrix values.
        target: The workspace, emptied by the caller.
    """
    if any(target.iterdir()):
        msg = f"{target} is not empty"
        raise FirstRunError(msg)
    with tempfile.TemporaryDirectory() as folder:
        project = generate(language, Path(folder))
        shutil.copytree(project, target, dirs_exist_ok=True, symlinks=True)
    job = next(
        job
        for job in read_jobs(target, language)
        if job.job_id == job_id and job.matrix == matrix
    )
    action = {
        "name": "The generated project's own CI steps",
        "description": f"{language} {job_id}",
        "runs": {"using": "composite", "steps": [as_action(s) for s in job.steps]},
    }
    folder_path = target / ACTION_DIR
    folder_path.mkdir(parents=True)
    content = yaml.safe_dump(action, sort_keys=False)
    (folder_path / "action.yml").write_text(content, encoding="utf-8")


def as_action(step: dict[str, Any]) -> dict[str, Any]:
    """Name the shell explicitly, which steps inside an action must do.

    Args:
        step: Resolved workflow step.

    Returns:
        The step with GitHub's default shell spelled out.
    """
    return step | {"shell": "bash -e {0}"} if "run" in step else step


def emit(line: str) -> None:
    """Print a progress line immediately, in order with the steps' output.

    Args:
        line: Text to print.
    """
    sys.stdout.write(f"{line}\n")
    sys.stdout.flush()


def report(language: str, failures: list[str]) -> bool:
    """Print a language's verdict.

    Args:
        language: Language that was checked.
        failures: What failed.

    Returns:
        True when nothing failed.
    """
    for failure in failures:
        emit(f"FAILED {language}: {failure}")
    if not failures:
        emit(f"GREEN {language}: first commit, CI steps, check-all and pre-commit")
    return not failures


def run_command(arguments: argparse.Namespace) -> bool:
    """Handle ``run``: check languages on this machine."""
    results = []
    for language in arguments.languages:
        with tempfile.TemporaryDirectory(prefix=f"first-run-{language}-") as folder:
            results.append(report(language, run_locally(language, Path(folder))))
    return all(results)


def plan_command(arguments: argparse.Namespace) -> bool:
    """Handle ``plan``: print the CI matrix."""
    emit(json.dumps({"include": plan(arguments.languages)}))
    return True


def prepare_command(arguments: argparse.Namespace) -> bool:
    """Handle ``prepare``: fill this CI job's workspace."""
    language, job_id = arguments.language, arguments.job
    prepare(language, job_id, json.loads(arguments.matrix), Path.cwd())
    return True


def verify_command(arguments: argparse.Namespace) -> bool:
    """Handle ``verify``: check nothing changed after the steps ran."""
    return report(arguments.language, dirty_files(Path.cwd()))


def build_parser() -> argparse.ArgumentParser:
    """Build the command line.

    Returns:
        Parser whose result carries the chosen handler.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    actions = parser.add_subparsers(required=True)
    run_parser = actions.add_parser("run", help="check languages on this machine")
    run_parser.add_argument("languages", nargs="*", metavar="LANGUAGE")
    run_parser.set_defaults(handler=run_command)
    plan_parser = actions.add_parser("plan", help="print the CI matrix")
    plan_parser.add_argument("languages", nargs="*", metavar="LANGUAGE")
    plan_parser.set_defaults(handler=plan_command)
    prepare_parser = actions.add_parser("prepare", help="fill a CI workspace")
    prepare_parser.add_argument("language")
    prepare_parser.add_argument("--job", required=True)
    prepare_parser.add_argument("--matrix", default="{}")
    prepare_parser.set_defaults(handler=prepare_command)
    verify_parser = actions.add_parser("verify", help="check the tree is clean")
    verify_parser.add_argument("language")
    verify_parser.set_defaults(handler=verify_command)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the command line.

    Args:
        argv: Arguments, defaulting to the process's own.

    Returns:
        Exit code: 0 when green, 1 otherwise.
    """
    arguments = build_parser().parse_args(argv)
    if getattr(arguments, "languages", None) == []:
        arguments.languages = [*SUPPORTED_LANGUAGES, *MIXED_PROJECTS]
    if hasattr(arguments, "languages"):
        arguments.languages = with_projects_together(arguments.languages)
    try:
        return 0 if arguments.handler(arguments) else 1
    except (FirstRunError, subprocess.CalledProcessError, FileNotFoundError) as error:
        emit(f"FAILED: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
