"""How often a run opens the OS keyring, and what it says while macOS asks.

macOS can show two dialogs for a single keychain read, so every read that a
run doesn't need costs the person two of them.
"""

import io
from pathlib import Path
import platform
import threading
from unittest.mock import Mock
from unittest.mock import patch

import keyring
import pytest
from rich.console import Console
from typer.testing import CliRunner

from start_green_stay_green import cli

_NEVER = 3600.0


@pytest.fixture
def output(monkeypatch: pytest.MonkeyPatch) -> io.StringIO:
    """Capture what the CLI prints, without wrapping."""
    stream = io.StringIO()
    monkeypatch.setattr(cli, "console", Console(file=stream, width=400))
    return stream


@pytest.fixture
def get_password(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Count reads at the keyring library, below all of the CLI's own code."""
    reader = Mock(return_value="stored-key")
    monkeypatch.setattr(keyring, "get_password", reader)
    return reader


class TestKeyringReadsPerRun:
    """One ``green init`` opens the keyring at most once."""

    @staticmethod
    def _init(tmp_path: Path, *flags: str) -> None:
        """Run ``green init`` for a small project and require success."""
        args = ["init", "-n", "app", "-l", "python", "--output-dir", str(tmp_path)]
        result = CliRunner().invoke(cli.app, [*args, "--no-interactive", *flags])
        assert result.exit_code == 0, result.output

    def test_stored_key_is_read_once(
        self, tmp_path: Path, get_password: Mock, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A stored key is read once, however often the run needs it."""
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        self._init(tmp_path, "--no-enhance")
        get_password.assert_called_once_with("sgsg", "claude_api_key")

    def test_exported_key_leaves_the_keyring_closed(
        self, tmp_path: Path, get_password: Mock, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """An exported key means no keychain dialog at all."""
        monkeypatch.setenv("ANTHROPIC_API_KEY", "env-key")
        self._init(tmp_path, "--no-enhance")
        get_password.assert_not_called()


class TestKeychainExplanation:
    """The terminal explains the dialogs only while macOS shows them."""

    def test_explains_while_macos_holds_the_read(
        self, output: io.StringIO, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The advice is on screen before the read comes back."""
        explained = threading.Event()
        explain = cli._explain_keychain_dialogs

        def explain_and_signal() -> None:
            explain()
            explained.set()

        def read_behind_a_dialog() -> str:
            assert explained.wait(timeout=30)
            return "stored-key"

        monkeypatch.setattr(platform, "system", lambda: "Darwin")
        monkeypatch.setattr(cli, "_KEYCHAIN_DIALOG_SECONDS", 0.0)
        monkeypatch.setattr(cli, "_explain_keychain_dialogs", explain_and_signal)
        monkeypatch.setattr(cli, "get_api_key_from_keyring", read_behind_a_dialog)

        assert cli._read_stored_api_key() == "stored-key"
        assert "Always Allow" in output.getvalue()
        assert "twice" in output.getvalue()

    def test_quiet_when_macos_does_not_ask(
        self, output: io.StringIO, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A read that macOS lets straight through prints nothing."""
        monkeypatch.setattr(platform, "system", lambda: "Darwin")
        monkeypatch.setattr(cli, "_KEYCHAIN_DIALOG_SECONDS", _NEVER)
        monkeypatch.setattr(cli, "get_api_key_from_keyring", lambda: "stored-key")

        assert cli._read_stored_api_key() == "stored-key"
        assert not output.getvalue()

    @pytest.mark.parametrize("system", ["Linux", "Windows"])
    def test_other_systems_start_no_timer(
        self, system: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Only macOS asks twice, so only macOS gets the explanation."""
        monkeypatch.setattr(platform, "system", lambda: system)
        monkeypatch.setattr(cli, "get_api_key_from_keyring", lambda: None)
        with patch.object(threading, "Timer") as timer:
            assert cli._read_stored_api_key() is None
        timer.assert_not_called()

    def test_timer_is_cancelled_when_the_read_fails(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """No advice turns up after the read is over, even a failed one."""
        monkeypatch.setattr(platform, "system", lambda: "Darwin")
        monkeypatch.setattr(
            cli, "get_api_key_from_keyring", Mock(side_effect=RuntimeError("closed"))
        )
        with (
            patch.object(threading, "Timer") as timer,
            pytest.raises(RuntimeError, match="closed"),
        ):
            cli._read_stored_api_key()
        timer.return_value.start.assert_called_once_with()
        timer.return_value.cancel.assert_called_once_with()
