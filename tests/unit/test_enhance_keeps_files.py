"""``green enhance`` never pays for work that it would throw away (#654).

The files are real and the generators are real. Only the calls to Claude are
replaced, so counting those calls counts what a user would pay for.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC
from datetime import datetime
from datetime import timedelta
from pathlib import Path
from unittest.mock import AsyncMock
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
from typer.testing import CliRunner
from typer.testing import Result

from start_green_stay_green import cli
from start_green_stay_green.ai.batch import BatchSubmission
from start_green_stay_green.ai.orchestrator import AIOrchestrator
from start_green_stay_green.generators.subagents import REQUIRED_AGENTS
from start_green_stay_green.utils.enhance_state import BatchProgress
from start_green_stay_green.utils.enhance_state import EnhanceState
from start_green_stay_green.utils.enhance_state import load_state
from start_green_stay_green.utils.enhance_state import save_state

OWN_CLAUDE_MD = "# Claude Code Project Context: app\n\nmy own edits\n"
OWN_AGENT = "my own agent\n"
TUNED_CLAUDE_MD = "# Claude Code Project Context: app\n\n## Tuned\n\ntuned\n"
TUNED_AGENT_BODY = "tuned agent body"


@dataclass(frozen=True)
class PaidCalls:
    """Stand-ins for everything that reads the key or costs money."""

    open_key: MagicMock
    claude_md: MagicMock
    agent: AsyncMock
    submit_batch: AsyncMock
    orchestrator: MagicMock

    @property
    def count(self) -> int:
        """How many paid calls the run made."""
        return (
            self.claude_md.call_count
            + self.agent.await_count
            + self.submit_batch.await_count
        )


@pytest.fixture
def paid(monkeypatch: pytest.MonkeyPatch) -> PaidCalls:
    """Replace the calls to Claude with counted stand-ins."""
    orchestrator = MagicMock(spec=AIOrchestrator)
    orchestrator.model = "stand-in-model"
    orchestrator.generate.return_value = MagicMock(content=TUNED_CLAUDE_MD)
    orchestrator.submit_tool_use_batch.return_value = BatchSubmission(
        batch_id="msgbatch_1",
        submitted_at=datetime.now(UTC).isoformat(),
        custom_ids=[],
    )
    open_key = MagicMock(return_value=orchestrator)
    monkeypatch.setattr(cli, "_initialize_orchestrator", open_key)
    tune = AsyncMock(return_value=MagicMock(content=TUNED_AGENT_BODY, changes=[]))
    monkeypatch.setattr("start_green_stay_green.ai.tuner.ContentTuner.tune", tune)
    return PaidCalls(
        open_key=open_key,
        claude_md=orchestrator.generate,
        agent=tune,
        submit_batch=orchestrator.submit_tool_use_batch,
        orchestrator=orchestrator,
    )


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A project where every file that ``enhance`` writes already exists."""
    (tmp_path / "CLAUDE.md").write_text(OWN_CLAUDE_MD, encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
    agents = tmp_path / ".claude" / "agents"
    agents.mkdir(parents=True)
    for name in REQUIRED_AGENTS:
        (agents / f"{name}.md").write_text(OWN_AGENT, encoding="utf-8")
    return tmp_path


def _agent_file(project: Path, name: str) -> Path:
    return project / ".claude" / "agents" / f"{name}.md"


def _enhance(project: Path, *flags: str) -> Result:
    return CliRunner().invoke(
        cli.app, ["enhance", str(project), "--no-interactive", *flags]
    )


def _flat(result: Result) -> str:
    """Collapse whitespace, because Rich wraps lines at the terminal width."""
    return " ".join(result.output.split())


def _snapshot(project: Path) -> dict[Path, bytes]:
    return {p: p.read_bytes() for p in project.rglob("*") if p.is_file()}


def _record_batch(project: Path, *agents: str, age: timedelta = timedelta()) -> None:
    save_state(
        project,
        EnhanceState(
            batch=BatchProgress(
                batch_id="msgbatch_1",
                submitted_at=(datetime.now(UTC) - age).isoformat(),
                custom_id_map={f"subagent-{name}": "subagents" for name in agents},
            )
        ),
    )


class TestEveryFileExists:
    """Without ``--force`` there is nothing to write, so nothing is spent."""

    def test_stops_before_the_key_and_the_calls(
        self, project: Path, paid: PaidCalls
    ) -> None:
        """No key is read, no call is made and no file changes."""
        before = _snapshot(project)

        result = _enhance(project)

        paid.open_key.assert_not_called()
        assert paid.count == 0
        assert _snapshot(project) == before
        assert result.exit_code == 1

    def test_says_what_it_kept_and_how_to_overwrite(
        self, project: Path, paid: PaidCalls
    ) -> None:
        """The output names each kept file and never claims a re-tune."""
        flat = _flat(_enhance(project))

        assert "Kept the existing CLAUDE.md" in flat
        for name in REQUIRED_AGENTS:
            assert name in flat
        assert "--force" in flat
        assert "Nothing was re-tuned, and no AI call was made." in flat
        assert "Re-tuned" not in flat
        assert "Enhancement complete" not in flat
        assert paid.count == 0

    @pytest.mark.parametrize("target", ["claude-md", "subagents"])
    def test_one_target_stops_too(
        self, project: Path, paid: PaidCalls, target: str
    ) -> None:
        """Each target is checked by itself."""
        result = _enhance(project, "--targets", target)

        assert result.exit_code == 1
        assert paid.count == 0

    def test_later_force_run_still_tunes(self, project: Path, paid: PaidCalls) -> None:
        """A stopped run records nothing, so it can't block the next one."""
        _enhance(project)
        assert not load_state(project).completed

        result = _enhance(project, "--force")

        assert result.exit_code == 0, result.output
        assert paid.count == 1 + len(REQUIRED_AGENTS)

    def test_force_overwrites_and_records(self, project: Path, paid: PaidCalls) -> None:
        """``--force`` pays for every file, writes it and records the targets."""
        result = _enhance(project, "--force")

        assert result.exit_code == 0, result.output
        assert paid.claude_md.call_count == 1
        assert paid.agent.await_count == len(REQUIRED_AGENTS)
        assert "tuned" in (project / "CLAUDE.md").read_text(encoding="utf-8")
        for name in REQUIRED_AGENTS:
            text = _agent_file(project, name).read_text(encoding="utf-8")
            assert text.endswith(TUNED_AGENT_BODY)
        assert set(load_state(project).completed) == {"claude-md", "subagents"}
        flat = _flat(result)
        assert "Re-tuned CLAUDE.md" in flat
        assert f"Re-tuned {len(REQUIRED_AGENTS)} subagents" in flat
        assert "Kept" not in flat

    def test_run_after_force_has_nothing_to_do(
        self, project: Path, paid: PaidCalls
    ) -> None:
        """Up to date is a success, unlike files that are in the way."""
        _enhance(project, "--force")
        spent = paid.count

        result = _enhance(project)

        assert result.exit_code == 0
        assert paid.count == spent
        assert "CLAUDE.md unchanged" in _flat(result)

    def test_dry_run_still_previews_everything(
        self, project: Path, paid: PaidCalls
    ) -> None:
        """``--dry-run`` asks for the calls, so it keeps making them."""
        before = _snapshot(project)

        result = _enhance(project, "--dry-run")

        assert result.exit_code == 0, result.output
        assert paid.count == 1 + len(REQUIRED_AGENTS)
        assert _snapshot(project) == before


class TestSomeAgentsMissing:
    """Each agent is its own paid call, so only the missing ones are tuned."""

    MISSING = ("test-generator", "refactorer")

    @pytest.fixture
    def partial(self, project: Path) -> Path:
        """A project that lacks two of the agent files."""
        for name in self.MISSING:
            _agent_file(project, name).unlink()
        return project

    def test_pays_only_for_the_missing_agents(
        self, partial: Path, paid: PaidCalls
    ) -> None:
        """Two missing files mean two calls, and the rest stay as they are."""
        result = _enhance(partial)

        assert result.exit_code == 0, result.output
        assert paid.count == len(self.MISSING)
        assert (partial / "CLAUDE.md").read_text(encoding="utf-8") == OWN_CLAUDE_MD
        for name in REQUIRED_AGENTS:
            text = _agent_file(partial, name).read_text(encoding="utf-8")
            assert (text == OWN_AGENT) is (name not in self.MISSING)

    def test_reports_both_halves(self, partial: Path, paid: PaidCalls) -> None:
        """The count covers what was written, and the kept files are named."""
        flat = _flat(_enhance(partial))

        assert "Kept the existing CLAUDE.md" in flat
        assert "Kept the existing subagents chief-architect" in flat
        assert "Re-tuned 2 subagents" in flat
        assert "Re-tuned CLAUDE.md" not in flat
        assert paid.claude_md.call_count == 0

    def test_does_not_record_a_target_it_partly_kept(
        self, partial: Path, paid: PaidCalls
    ) -> None:
        """Six untouched agents are not at the recorded source hash."""
        _enhance(partial)

        assert paid.count == len(self.MISSING)
        assert not load_state(partial).completed

    def test_recorded_tune_does_not_hide_a_deleted_file(
        self, project: Path, paid: PaidCalls
    ) -> None:
        """A state file that says "completed" can't stop a missing agent."""
        _enhance(project, "--force")
        paid.agent.reset_mock()
        _agent_file(project, "documentation").unlink()

        result = _enhance(project, "--targets", "subagents")

        assert result.exit_code == 0, result.output
        assert paid.agent.await_count == 1
        assert _agent_file(project, "documentation").is_file()
        assert "subagents" in load_state(project).completed

    def test_all_agents_missing_counts_as_completed(
        self, project: Path, paid: PaidCalls
    ) -> None:
        """With nothing to keep, the whole target is written and recorded."""
        for name in REQUIRED_AGENTS:
            _agent_file(project, name).unlink()

        result = _enhance(project, "--targets", "subagents")

        assert result.exit_code == 0, result.output
        assert paid.agent.await_count == len(REQUIRED_AGENTS)
        assert set(load_state(project).completed) == {"subagents"}


class TestBatch:
    """A batch is paid for when it is submitted, so the check comes first."""

    FLAGS = ("--batch", "--targets", "subagents")

    @staticmethod
    def _submitted_agents(paid: PaidCalls) -> list[str]:
        (requests,) = paid.submit_batch.await_args_list[-1].args
        return [request.custom_id.removeprefix("subagent-") for request in requests]

    def test_nothing_missing_submits_nothing(
        self, project: Path, paid: PaidCalls
    ) -> None:
        """Every file exists, so no key is read and no batch is recorded."""
        result = _enhance(project, *self.FLAGS)

        assert result.exit_code == 1
        paid.open_key.assert_not_called()
        assert paid.count == 0
        assert not load_state(project).has_batch()

    def test_submits_only_the_missing_agent(
        self, project: Path, paid: PaidCalls
    ) -> None:
        """The batch holds one request per file that will be written."""
        _agent_file(project, "performance").unlink()

        result = _enhance(project, *self.FLAGS)

        assert result.exit_code == 0, result.output
        assert self._submitted_agents(paid) == ["performance"]
        assert "--targets subagents`" in _flat(result)

    def test_force_submits_all_and_says_to_resume_with_force(
        self, project: Path, paid: PaidCalls
    ) -> None:
        """The command to come back with is the one that saves the results."""
        result = _enhance(project, *self.FLAGS, "--force")

        assert result.exit_code == 0, result.output
        assert self._submitted_agents(paid) == list(REQUIRED_AGENTS)
        assert "`green enhance --batch --targets subagents --force`" in _flat(result)

    def test_paid_results_are_not_thrown_away(
        self, project: Path, paid: PaidCalls
    ) -> None:
        """Fetching would lose them, so the batch stays recorded instead."""
        _record_batch(project, "performance", "documentation")
        before = _snapshot(project)

        result = _enhance(project, *self.FLAGS)

        assert result.exit_code == 1
        paid.open_key.assert_not_called()
        assert _snapshot(project) == before
        flat = _flat(result)
        assert "Batch msgbatch_1 was not fetched" in flat
        assert "documentation, performance" in flat
        assert "--force" in flat

    @pytest.mark.parametrize(
        ("flags", "missing", "age"),
        [
            pytest.param(("--force",), False, timedelta(), id="force"),
            pytest.param((), True, timedelta(), id="file-still-missing"),
            pytest.param((), False, timedelta(hours=25), id="expired"),
        ],
    )
    def test_resumes_when_nothing_would_be_lost(
        self,
        project: Path,
        paid: PaidCalls,
        flags: tuple[str, ...],
        age: timedelta,
        *,
        missing: bool,
    ) -> None:
        """Results that can be saved, or no longer exist, are not held up."""
        _record_batch(project, "performance", age=age)
        if missing:
            _agent_file(project, "performance").unlink()

        with patch.object(cli, "_run_enhance_batch") as run_batch:
            result = _enhance(project, *self.FLAGS, *flags)

        assert result.exit_code == 0, result.output
        run_batch.assert_called_once()
        assert "Kept" not in _flat(result)
        assert paid.count == 0

    def test_provider_without_batch_falls_back_to_the_same_check(
        self, project: Path, paid: PaidCalls
    ) -> None:
        """The sequential fallback doesn't pay for kept files either."""
        _record_batch(project, "retired-agent")
        paid.orchestrator.capabilities.batch = False

        result = _enhance(project, *self.FLAGS)

        assert result.exit_code == 1
        assert paid.count == 0
        assert "Nothing was re-tuned" in _flat(result)
