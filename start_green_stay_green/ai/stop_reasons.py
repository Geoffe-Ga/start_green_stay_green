"""Turn an unusable Claude response into an error that says why.

Claude returns HTTP 200 for a response that it declined, that ran out
of tokens, or that never matched a strict tool's schema. Only
``stop_reason`` tells those apart from a finished answer, and the
``content`` beside it can be empty or cut short, so it must be checked
before any block is read. The live and batch paths share this check.
"""

from __future__ import annotations

from typing import Final

from start_green_stay_green.ai.types import GenerationError
from start_green_stay_green.ai.types import RetryableResponseError

_FINAL_PROBLEMS: Final[dict[str, str]] = {
    "refusal": "Claude declined the request",
    "max_tokens": "The response was cut off at the output token limit",
    "model_context_window_exceeded": (
        "The response was cut off because the context window is full"
    ),
}

_RETRYABLE_PROBLEMS: Final[dict[str, str]] = {
    "schema_enforcement_failed": "The response did not match the tool's schema",
}


def raise_for_stop_reason(stop_reason: object) -> None:
    """Raise when ``stop_reason`` marks a response as unusable.

    Args:
        stop_reason: The response's ``stop_reason``. Any value that is
            not a known problem, ``None`` included, is accepted.

    Raises:
        RetryableResponseError: If sending the request again can work.
        GenerationError: If it would only fail (and be billed) again.
    """
    reason = str(stop_reason)
    if reason in _RETRYABLE_PROBLEMS:
        msg = f"{_RETRYABLE_PROBLEMS[reason]} (stop_reason: {reason})"
        raise RetryableResponseError(msg)
    if reason in _FINAL_PROBLEMS:
        msg = f"{_FINAL_PROBLEMS[reason]} (stop_reason: {reason})"
        raise GenerationError(msg)
