"""Make a Python app and run its own CI, without pushing anything.

Run by the "Generated Python app" job in ``.github/workflows/ci.yml``::

    python -m tests.generated_app.verify

It generates an app in a temporary folder and commits it there, with no
remote. Then it reads the workflows the app was given and runs each job's
steps the way GitHub does: in a fresh checkout, with a fresh Python, in
bash. After that come the app's commit hooks and the scripts its CI never
calls. It fails when any of them fails, when one leaves changed files
behind, or when a script in the app's ``scripts/`` folder was never run.

It needs the network, for PyPI and the hook repositories, so it is not a
test. ``tests/integration/test_generated_app_job.py`` tests it offline.
"""

from __future__ import annotations

from collections.abc import Iterable
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import field
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any

from typer import echo
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
APP_NAME = "sample-app"

#: The app's workflows that run its checks. The third one, the Claude
#: review, needs a pull request and a token.
WORKFLOWS = ("ci.yml", "mutation.yml")

#: Actions this script stands in for: a clone and a virtual environment.
KNOWN_ACTIONS = frozenset({"actions/checkout", "actions/setup-python"})

#: Scripts that people run by hand, after the job whose files they need.
HAND_RUN = {
    ("ci.yml", "quality"): (
        "./scripts/fix-all.sh",
        "./scripts/lock.sh",
        "./scripts/pr-status.sh status 1",
    ),
    ("mutation.yml", "mutation"): ("python scripts/analyze_mutations.py",),
}

#: A GitHub CLI that knows one green, approved pull request.
FAKE_GH = """\
#!/usr/bin/env bash
case "$1 $2" in
    "repo view") echo "example/sample-app" ;;
    "pr view") echo '{"title": "First", "headRefName": "first",
        "comments": [{"body": "Verdict: LGTM"}]}' ;;
    "run list") echo '[{"databaseId": 1, "conclusion": "success",
        "status": "completed"}]' ;;
    "run view") echo '{"jobs": [{"name": "Tests", "conclusion": "success"}]}' ;;
    *) echo "gh stand-in: unexpected call: $*" >&2; exit 1 ;;
esac
"""

#: Every bash script reads this file first, and so writes down its name.
TRACE_SCRIPT = 'echo "${0##*/}" >> "$SCRIPT_TRACE"\n'

#: What an app's checks must not see: this machine's keys and paths.
PRIVATE_VARIABLES = (
    "ANTHROPIC_API_KEY",
    "CLAUDE_API_KEY",
    "GH_TOKEN",
    "GITHUB_TOKEN",
    "PYTHONPATH",
)


class VerificationError(Exception):
    """The generated app is not green."""


@dataclass(frozen=True)
class Job:
    """One job of a generated workflow, as the commands it runs."""

    workflow: str
    name: str
    commands: tuple[str, ...]


@dataclass
class Workspace:
    """The temporary folder everything happens in."""

    root: Path
    commands: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Create the folders, the script trace and the GitHub stand-in."""
        self.runner_temp.mkdir()
        self.trace.touch()
        self.trace_script.write_text(TRACE_SCRIPT, encoding="utf-8")
        self.tools.mkdir()
        fake_gh = self.tools / "gh"
        fake_gh.write_text(FAKE_GH, encoding="utf-8")
        fake_gh.chmod(0o755)

    @property
    def runner_temp(self) -> Path:
        """GitHub's scratch folder, outside every checkout."""
        return self.root / "runner-temp"

    @property
    def tools(self) -> Path:
        """Stand-ins for programs that need GitHub."""
        return self.root / "tools"

    @property
    def trace(self) -> Path:
        """The names of the bash scripts that ran."""
        return self.root / "trace.txt"

    @property
    def trace_script(self) -> Path:
        """What bash reads before each script."""
        return self.root / "trace.sh"

    def environment(self, *first_on_path: Path) -> dict[str, str]:
        """Return the variables a step sees."""
        env = {k: v for k, v in os.environ.items() if k not in PRIVATE_VARIABLES}
        paths = [str(self.tools), *map(str, first_on_path), env["PATH"]]
        return env | {
            "PATH": os.pathsep.join(paths),
            "BASH_ENV": self.trace_script.as_posix(),
            "SCRIPT_TRACE": self.trace.as_posix(),
            "RUNNER_TEMP": str(self.runner_temp),
            "PYTHONUTF8": "1",
        }

    def bash(self, command: str, cwd: Path, env: Mapping[str, str]) -> None:
        """Run one step's command with the options GitHub gives bash."""
        self.commands.append(command)
        echo(f"$ {command.strip()}")
        run([bash_path(), "-e", "-c", command], cwd, env)


def bash_path() -> str:
    """Find bash."""
    bash = shutil.which("bash")
    if bash is None:
        msg = "bash not found on PATH"
        raise VerificationError(msg)
    return bash


def run(command: list[str], cwd: Path, env: Mapping[str, str] | None = None) -> None:
    """Run a command and show its output.

    Raises:
        VerificationError: If it exits with anything but 0.
    """
    result = subprocess.run(  # noqa: S603  # app-goblin#73: runs what sgsg generated
        command, cwd=cwd, env=env, check=False
    )
    if result.returncode != 0:
        msg = f"exit code {result.returncode} from: {command[-1].strip()}"
        raise VerificationError(msg)


def _command(step: Mapping[str, Any], where: str) -> str | None:
    """Return the command a step runs, or ``None`` for a known action.

    Raises:
        VerificationError: If the step uses something this script would
            skip without noticing.
    """
    action = str(step.get("uses", "")).split("@")[0]
    if action in KNOWN_ACTIONS:
        return None
    unknown = sorted(set(step) - {"name", "run"})
    if unknown or "${{" in step["run"]:
        msg = f"{where}: this script can't run a step with {unknown or '${{ }}'}"
        raise VerificationError(msg)
    return str(step["run"])


def read_jobs(app: Path, workflow: str) -> list[Job]:
    """Read the jobs and commands of one of the app's workflows."""
    path = app / ".github" / "workflows" / workflow
    parsed = yaml.safe_load(path.read_text(encoding="utf-8"))
    jobs = []
    for name, job in parsed["jobs"].items():
        found = [_command(step, f"{workflow} {name}") for step in job["steps"]]
        commands = tuple(command for command in found if command is not None)
        jobs.append(Job(workflow, name, commands))
    return jobs


def make_app(root: Path) -> Path:
    """Generate the app and commit it to a repository with no remote."""
    init = "init --language python --offline --no-interactive --project-name"
    command = [sys.executable, "-m", "start_green_stay_green.cli", *init.split()]
    run([*command, APP_NAME, "--output-dir", str(root)], PROJECT_ROOT)
    app = root / APP_NAME
    commit_app(app)
    return app


def commit_app(app: Path) -> None:
    """Commit everything in the app that its .gitignore lets through."""
    author = ["-c", "user.name=sgsg", "-c", "user.email=sgsg@example.com"]
    run(["git", "init", "--quiet", "--initial-branch", "first-push"], app)
    run(["git", "add", "--all"], app)
    run(["git", *author, "commit", "--quiet", "--message", "chore: start"], app)


def check_out(app: Path, folder: Path) -> Path:
    """Clone the app, so only committed files are there."""
    run(["git", "clone", "--quiet", str(app), str(folder)], app)
    return folder


def require_unchanged(checkout: Path, after: str) -> None:
    """Fail if a job changed the app or left files that aren't ignored."""
    status = subprocess.run(
        ["git", "status", "--porcelain"],  # noqa: S607  # app-goblin#73: git on PATH
        cwd=checkout,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    if status:
        msg = f"{after} left changes behind:\n{status}"
        raise VerificationError(msg)


def make_python(folder: Path) -> Path:
    """Create an empty virtual environment and return its programs' folder."""
    run([sys.executable, "-m", "venv", str(folder)], folder.parent)
    return folder / ("Scripts" if os.name == "nt" else "bin")


def run_job(workspace: Workspace, app: Path, job: Job) -> None:
    """Run one job, then the hand-run scripts that need its files."""
    title = f"{job.workflow} {job.name}"
    echo(f"\n=== {title} ===")
    folder = f"{Path(job.workflow).stem}-{job.name}"
    checkout = check_out(app, workspace.root / folder)
    env = workspace.environment(make_python(workspace.root / f"{folder}-python"))
    for command in (*job.commands, *HAND_RUN.get((job.workflow, job.name), ())):
        workspace.bash(command, checkout, env)
    require_unchanged(checkout, title)


def run_hooks(workspace: Workspace, app: Path) -> None:
    """Run every commit hook on every file."""
    echo("\n=== Commit hooks ===")
    checkout = check_out(app, workspace.root / "hooks")
    env = workspace.environment(Path(sys.executable).parent)
    workspace.bash("pre-commit run --all-files", checkout, env)
    require_unchanged(checkout, "The commit hooks")


def scripts_never_run(app: Path, trace: Iterable[str], commands: str) -> list[str]:
    """Name the app's scripts that nothing above ran."""
    ran = set(trace)
    scripts = [p.name for p in (app / "scripts").iterdir() if p.suffix != ".md"]
    return sorted(
        name
        for name in scripts
        if name not in ran and not (name.endswith(".py") and name in commands)
    )


def verify(root: Path) -> None:
    """Generate an app under ``root`` and run everything it came with.

    Raises:
        VerificationError: If anything isn't green.
    """
    workspace = Workspace(root)
    app = make_app(root)
    jobs = [job for name in WORKFLOWS for job in read_jobs(app, name)]
    for job in jobs:
        run_job(workspace, app, job)
    run_hooks(workspace, app)
    trace = workspace.trace.read_text(encoding="utf-8").split()
    missed = scripts_never_run(app, trace, "\n".join(workspace.commands))
    if missed:
        msg = f"nothing ran {', '.join(missed)}: add each one to HAND_RUN"
        raise VerificationError(msg)


def main() -> int:
    """Verify an app in a temporary folder and say how it went."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        try:
            verify(Path(folder).resolve())
        except VerificationError as error:
            echo(f"\n✗ A new Python app is not green: {error}", err=True)
            echo(
                "If pip-audit reported a locked version, run "
                "./scripts/refresh-python-lock.sh",
                err=True,
            )
            return 1
    echo("\n✓ A new Python app is green on its first push")
    return 0


if __name__ == "__main__":
    sys.exit(main())
