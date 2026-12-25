"""The CI job that makes a Python app would notice a broken one.

The job itself needs the network. These tests run the same code on small
stand-in apps, offline. Geoffe-Ga/app-goblin#73.
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

import pytest
from typer.testing import CliRunner
import yaml

from start_green_stay_green.cli import app as cli
from tests.generated_app import verify

CI_WORKFLOW = verify.PROJECT_ROOT / ".github" / "workflows" / "ci.yml"


@pytest.fixture
def job() -> dict[str, Any]:
    """Read the job from sgsg's own CI."""
    parsed = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))
    found: dict[str, Any] = parsed["jobs"]["generated-app"]
    return found


@pytest.fixture
def new_app(tmp_path: Path) -> Path:
    """Generate a real Python app."""
    options = "init -n sample-app -l python --offline --no-interactive -o"
    result = CliRunner().invoke(cli, [*options.split(), str(tmp_path)])
    assert result.exit_code == 0, result.output
    return tmp_path / "sample-app"


def _stand_in(root: Path, script: str) -> Path:
    """Commit an app whose only script holds ``script``."""
    app = root / "stand-in"
    (app / "scripts").mkdir(parents=True)
    (app / ".gitattributes").write_text("* text=auto eol=lf\n", encoding="utf-8")
    path = app / "scripts" / "check.sh"
    path.write_text(f"#!/usr/bin/env bash\n{script}\n", encoding="utf-8", newline="\n")
    path.chmod(0o755)
    verify.commit_app(app)
    return app


def _run_check(root: Path, script: str) -> verify.Workspace:
    """Run a one-step job in a fresh checkout of a stand-in app."""
    app = _stand_in(root, script)
    (root / "work").mkdir()
    workspace = verify.Workspace(root / "work")
    checkout = verify.check_out(app, workspace.root / "checkout")
    workspace.bash("./scripts/check.sh", checkout, workspace.environment())
    verify.require_unchanged(checkout, "The job")
    return workspace


class TestJob:
    """The job in sgsg's CI."""

    def test_it_cannot_push(self, job: dict[str, Any]) -> None:
        """It has read access only, and Git keeps no token."""
        checkout = job["steps"][0]

        assert job["permissions"] == {"contents": "read"}
        assert checkout["uses"].startswith("actions/checkout@")
        assert checkout["with"] == {"persist-credentials": False}

    def test_it_stays_within_fifteen_minutes(self, job: dict[str, Any]) -> None:
        """GitHub stops it there."""
        assert job["timeout-minutes"] <= 15

    def test_it_uses_the_versions_the_app_uses(
        self, job: dict[str, Any], new_app: Path
    ) -> None:
        """A version added to the app's CI is one sgsg tries first."""
        workflow = (new_app / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        app_jobs = yaml.safe_load(workflow)["jobs"]

        assert job["strategy"] == app_jobs["quality"]["strategy"]


class TestReadJobs:
    """What the script takes from the app's workflows."""

    def test_it_reads_every_command(self, new_app: Path) -> None:
        """The commands come from the app's files, in order."""
        jobs = {
            (job.workflow, job.name): "\n".join(job.commands)
            for workflow in verify.WORKFLOWS
            for job in verify.read_jobs(new_app, workflow)
        }

        assert set(verify.HAND_RUN) < set(jobs)
        assert "./scripts/check-all.sh" in jobs["ci.yml", "quality"]
        assert "python -m build" in jobs["ci.yml", "build"]
        assert "./scripts/mutation.sh" in jobs["mutation.yml", "mutation"]

    def test_every_workflow_is_run_or_named_as_left_out(self, new_app: Path) -> None:
        """A workflow added to new apps can't be forgotten here."""
        workflows = {path.name for path in (new_app / ".github/workflows").iterdir()}

        assert workflows == {*verify.WORKFLOWS, "code-review.yml"}

    @pytest.mark.parametrize(
        ("step", "problem"),
        [
            ("uses: actions/cache@v4", "'uses'"),
            ("{run: make, if: always()}", "'if'"),
            ("run: echo ${{ github.sha }}", "${{ }}"),
        ],
    )
    def test_a_step_it_cannot_run_is_an_error(
        self, tmp_path: Path, step: str, problem: str
    ) -> None:
        """Skipping it quietly would be a false green."""
        folder = tmp_path / ".github" / "workflows"
        folder.mkdir(parents=True)
        workflow = f"jobs:\n  a:\n    steps:\n      - {step}\n"
        (folder / "ci.yml").write_text(workflow, encoding="utf-8")

        with pytest.raises(verify.VerificationError, match=re.escape(problem)):
            verify.read_jobs(tmp_path, "ci.yml")


class TestRun:
    """What makes the job red."""

    def test_a_script_that_passes(self, tmp_path: Path) -> None:
        """A script that does nothing wrong is fine, and is written down."""
        workspace = _run_check(tmp_path, "true")

        assert "check.sh" in workspace.trace.read_text(encoding="utf-8").split()

    @pytest.mark.parametrize(
        ("script", "problem"),
        [
            ("exit 3", "exit code 3 from: ./scripts/check.sh"),
            ("no-such-program", "exit code 127"),
            ("echo x > left-over.txt", "left changes behind:\n?? left-over.txt"),
            ("echo '# x' >> scripts/check.sh", " M scripts/check.sh"),
        ],
    )
    def test_a_script_that_breaks(
        self, tmp_path: Path, script: str, problem: str
    ) -> None:
        """A failure, or a file that isn't ignored, stops the job."""
        with pytest.raises(verify.VerificationError, match=re.escape(problem)):
            _run_check(tmp_path, script)

    def test_a_failure_in_the_middle_of_a_step(self, tmp_path: Path) -> None:
        """Bash stops at the first command that fails, as on GitHub."""
        workspace = verify.Workspace(tmp_path)

        with pytest.raises(verify.VerificationError, match="exit code 1"):
            workspace.bash("false\ntrue", tmp_path, workspace.environment())

    def test_the_app_sees_no_keys(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """This machine's tokens stay out of the app's checks."""
        for name in verify.PRIVATE_VARIABLES:
            monkeypatch.setenv(name, "secret")

        env = verify.Workspace(tmp_path).environment()

        assert not set(verify.PRIVATE_VARIABLES) & set(env)


class TestScriptsNeverRun:
    """A script nobody ran could be broken."""

    def test_each_is_named(self, new_app: Path) -> None:
        """With nothing run, every script is reported, and no document."""
        scripts = new_app / "scripts"
        expected = sorted(p.name for p in scripts.iterdir() if p.suffix != ".md")

        assert verify.scripts_never_run(new_app, [], "") == expected
        assert "check-all.sh" in expected

    def test_what_ran_is_not(self, new_app: Path) -> None:
        """Bash scripts count when traced, Python ones when called."""
        missed = verify.scripts_never_run(
            new_app, ["lint.sh"], "python scripts/analyze_mutations.py"
        )

        assert "lint.sh" not in missed
        assert "analyze_mutations.py" not in missed
        assert "test.sh" in missed
