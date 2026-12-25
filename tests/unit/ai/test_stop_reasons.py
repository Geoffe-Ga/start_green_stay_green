"""Unit tests for :mod:`start_green_stay_green.ai.stop_reasons`."""

from __future__ import annotations

import pytest

from start_green_stay_green.ai.stop_reasons import raise_for_stop_reason
from start_green_stay_green.ai.types import GenerationError
from start_green_stay_green.ai.types import RetryableResponseError


@pytest.mark.parametrize("stop_reason", ["end_turn", "tool_use", None, "new_reason"])
def test_usable_and_unknown_reasons_pass(stop_reason: str | None) -> None:
    """Only known problems raise, so a new API value can't break generation."""
    raise_for_stop_reason(stop_reason)


@pytest.mark.parametrize(
    ("stop_reason", "message"),
    [
        ("refusal", "Claude declined the request (stop_reason: refusal)"),
        (
            "max_tokens",
            (
                "The response was cut off at the output token limit "
                "(stop_reason: max_tokens)"
            ),
        ),
        (
            "model_context_window_exceeded",
            (
                "The response was cut off because the context window is full "
                "(stop_reason: model_context_window_exceeded)"
            ),
        ),
    ],
)
def test_final_problems_raise_and_are_not_retryable(
    stop_reason: str, message: str
) -> None:
    """Resending these would only be billed again."""
    with pytest.raises(GenerationError) as exc:
        raise_for_stop_reason(stop_reason)
    assert str(exc.value) == message
    assert not isinstance(exc.value, RetryableResponseError)


def test_schema_failure_is_retryable() -> None:
    """The API documents that a resend can succeed."""
    with pytest.raises(RetryableResponseError) as exc:
        raise_for_stop_reason("schema_enforcement_failed")
    assert str(exc.value) == (
        "The response did not match the tool's schema "
        "(stop_reason: schema_enforcement_failed)"
    )
