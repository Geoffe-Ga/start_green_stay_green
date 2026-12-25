"""Anthropic-backed :class:`LLMProvider` implementation.

Houses *every* line of Anthropic-specific code for the AI subsystem:
the ``anthropic`` SDK imports, sync/async client construction and
caching, the retry/backoff loops, prompt-cache token accounting, and
the Message Batches API plumbing. Extracted from
:mod:`start_green_stay_green.ai.orchestrator` in tracer T1 (#381) so
the orchestrator can depend on the provider-neutral
:class:`~start_green_stay_green.ai.providers.base.LLMProvider`
interface instead of on ``anthropic`` directly.

This is a pure relocation: the behavior, model identifiers, retry
schedule, and telemetry are byte-for-byte the same as before the
split.

As of tracer T2 (#383) ``anthropic`` is an *optional* install extra
(``pip install 'start-green-stay-green[anthropic]'``). Every reference
to the SDK is therefore imported lazily inside the methods that need
it — never at module import time — so ``import start_green_stay_green``
and ``green --help`` work without the extra installed. The selection
layer (:mod:`start_green_stay_green.ai.provider_selection`) imports
this module lazily and translates the resulting :class:`ImportError`
into an actionable install hint.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterable
from datetime import UTC
from datetime import datetime
import re
import sys
import time
from typing import Final
from typing import Never
from typing import TYPE_CHECKING
from typing import TypeGuard
from typing import cast

from start_green_stay_green.ai.batch import BatchError
from start_green_stay_green.ai.batch import BatchPoll
from start_green_stay_green.ai.batch import BatchResultsBundle
from start_green_stay_green.ai.batch import BatchSubmission
from start_green_stay_green.ai.batch import parse_batch_result_entry
from start_green_stay_green.ai.providers.base import LLMProvider
from start_green_stay_green.ai.providers.base import OutputFormat
from start_green_stay_green.ai.providers.base import ProviderCapabilities
from start_green_stay_green.ai.providers.outcomes import AttemptOutcome
from start_green_stay_green.ai.providers.outcomes import ToolAttemptOutcome
from start_green_stay_green.ai.stop_reasons import raise_for_stop_reason
from start_green_stay_green.ai.types import GenerationError
from start_green_stay_green.ai.types import GenerationResult
from start_green_stay_green.ai.types import RetryableResponseError
from start_green_stay_green.ai.types import TokenUsage
from start_green_stay_green.ai.types import ToolUseResult
from start_green_stay_green.utils.timing import APICallRecord
from start_green_stay_green.utils.timing import get_active_report

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from collections.abc import Iterable
    from collections.abc import Iterator
    from collections.abc import Sequence

    from anthropic import Anthropic
    from anthropic import AsyncAnthropic
    from anthropic.types import Message
    from anthropic.types import TextBlock
    from anthropic.types import ToolUseBlock
    from anthropic.types.messages.batch_create_params import (
        Request as BatchCreateRequest,
    )

    from start_green_stay_green.ai.batch import ToolUseBatchRequest
    from start_green_stay_green.utils.timing import TimingReport

__all__ = ["AnthropicProvider"]

# ``pip`` extra that installs the SDK; named in the missing-dependency
# hint so users can copy/paste the fix.
_INSTALL_EXTRA: Final[str] = "anthropic"

# Registry name of this provider, echoed in the capability advertisement.
_PROVIDER_NAME: Final[str] = "anthropic"

# Capability advertisement (tracer T5, #389). Anthropic implements
# every optional capability group natively, including batch (the
# Message Batches API). This frozen record is the single source of
# truth negotiation code consults — see ``LLMProvider.capabilities``.
_CAPABILITIES: Final[ProviderCapabilities] = ProviderCapabilities(
    provider=_PROVIDER_NAME,
    batch=True,
    tool_use=True,
    token_accounting=True,
)

# Names this module exposes lazily from the ``anthropic`` SDK via
# :func:`__getattr__`. Resolved on first *attribute* access
# (``anthropic_provider.Anthropic``) rather than at import time, so the
# module imports without the optional extra. ``unittest.mock.patch``
# targets these exact attribute paths, so the lazy seam is also the
# test seam — existing patches keep working unchanged.
_SDK_EXPORTS: Final[dict[str, tuple[str, str]]] = {
    "Anthropic": ("anthropic", "Anthropic"),
    "AsyncAnthropic": ("anthropic", "AsyncAnthropic"),
    "TextBlock": ("anthropic.types", "TextBlock"),
    "ToolUseBlock": ("anthropic.types", "ToolUseBlock"),
}


def _raise_missing_sdk(exc: ImportError) -> Never:
    """Re-raise an SDK ``ImportError`` as an actionable error.

    The ``anthropic`` SDK is an optional install extra (#383). When a
    provider method needs it but it is absent, surface a
    :class:`~start_green_stay_green.ai.provider_selection.ProviderUnavailableError`
    carrying a ``pip install`` hint instead of a bare "No module named
    'anthropic'". The triggering :class:`ImportError` is chained.

    Args:
        exc: The original import failure.

    Raises:
        ProviderUnavailableError: Always.
    """
    from start_green_stay_green.ai.provider_selection import (  # noqa: PLC0415 — lazy to avoid an import cycle
        ProviderUnavailableError,
    )

    msg = (
        f"The {_INSTALL_EXTRA!r} provider requires an optional dependency "
        f"that is not installed. Install it with: "
        f"pip install 'start-green-stay-green[{_INSTALL_EXTRA}]' "
        f"(with pipx: pipx inject start-green-stay-green {_INSTALL_EXTRA})"
    )
    raise ProviderUnavailableError(msg) from exc


def __getattr__(name: str) -> object:
    """Lazily resolve SDK names off the optional ``anthropic`` extra.

    Implements PEP 562 module-level attribute access so
    ``anthropic_provider.Anthropic`` (and the other entries in
    :data:`_SDK_EXPORTS`) import the SDK on first use rather than at
    module import time. A missing extra is reported as an actionable
    :class:`ProviderUnavailableError`, never a raw :class:`ImportError`.

    Args:
        name: The attribute being accessed on the module.

    Returns:
        The requested SDK object.

    Raises:
        AttributeError: If ``name`` is not a known SDK export.
        ProviderUnavailableError: If the SDK extra is not installed.
    """
    target = _SDK_EXPORTS.get(name)
    if target is None:
        msg = f"module {__name__!r} has no attribute {name!r}"
        raise AttributeError(msg)
    module_name, attr = target
    from importlib import (  # noqa: PLC0415 — lazy, keeps import cost off hot path
        import_module,
    )

    try:
        module = import_module(module_name)
    except ImportError as exc:
        _raise_missing_sdk(exc)
    return getattr(module, attr)


def _sdk_attr(name: str) -> object:
    """Fetch an SDK export off *this module*, honoring any test patch.

    Reading through ``sys.modules[__name__]`` means a
    ``unittest.mock.patch("...anthropic_provider.Anthropic")`` (which
    sets the attribute in the module ``__dict__``) is found first, and
    otherwise :func:`__getattr__` resolves the real SDK lazily. This is
    what keeps the lazy-import seam and the existing test seam one and
    the same.
    """
    return getattr(sys.modules[__name__], name)


def _is_text_block(block: object) -> TypeGuard[TextBlock]:
    """Return whether ``block`` is an Anthropic ``TextBlock``.

    The SDK type is resolved lazily via :func:`__getattr__` so the
    module stays import-clean without the extra. Returning
    :class:`~typing.TypeGuard` preserves the type narrowing callers
    relied on before the SDK import was made lazy, so accessing
    ``block.text`` afterwards stays type-safe.
    """
    text_block_cls = cast("type[TextBlock]", _sdk_attr("TextBlock"))
    return isinstance(block, text_block_cls)


def _is_tool_use_block(block: object) -> TypeGuard[ToolUseBlock]:
    """Return whether ``block`` is an Anthropic ``ToolUseBlock``."""
    tool_use_block_cls = cast("type[ToolUseBlock]", _sdk_attr("ToolUseBlock"))
    return isinstance(block, tool_use_block_cls)


# Per-call max_tokens for every Claude request the provider issues —
# sync, async, tool-use, and batch alike. Single source of truth so a
# future limit change is one edit instead of four.
#
# Thinking counts toward it, and current Claude models think unless told
# otherwise, so it holds about 16,000 tokens on top of the answer. Above
# 21,333 the SDK refuses a request that doesn't stream.
_MAX_TOKENS: Final[int] = 20_000


# What the Message Batches API accepts as a ``custom_id``. One bad id
# makes it reject the whole batch.
_CUSTOM_ID_PATTERN: Final[re.Pattern[str]] = re.compile(r"[a-zA-Z0-9_-]{1,64}")


def _require_valid_custom_ids(custom_ids: Sequence[str]) -> None:
    """Raise ``ValueError`` naming every id that the API would reject."""
    rejected = [c for c in custom_ids if not _CUSTOM_ID_PATTERN.fullmatch(c)]
    if rejected:
        msg = (
            "custom_id must be 1 to 64 letters, digits, hyphens or "
            f"underscores: {rejected}"
        )
        raise ValueError(msg)


def _count(obj: object, name: str) -> int:
    """Read a count attribute off ``obj``, defaulting to ``0``.

    SDK response objects expose ``request_counts.processing`` etc. as
    plain ``int`` attributes; tests pass ``MagicMock`` doubles. Keeps
    ``poll_batch``'s body short enough to stay grade-A complex.
    """
    return int(getattr(obj, name, 0) or 0)


async def _aiter(
    stream: AsyncIterable[object] | Iterable[object],
) -> AsyncIterator[object]:
    """Yield from an async iterable OR a sync iterable.

    The Anthropic SDK's ``messages.batches.results`` returns an
    async iterator at runtime, but unit tests construct fakes that
    are easier to write as plain lists. Accept both shapes so the
    test seam is wide.

    ``isinstance(stream, AsyncIterable)`` narrows the union for
    mypy on both branches, so neither path needs a ``type: ignore``.
    """
    if isinstance(stream, AsyncIterable):
        async for item in stream:
            yield item
        return
    for item in stream:
        yield item


class AnthropicProvider(LLMProvider):
    """Anthropic SDK implementation of :class:`LLMProvider`.

    Wraps the exact request/retry/telemetry logic that previously
    lived on ``AIOrchestrator``. Construction is cheap and performs no
    I/O: the sync client is created per-call inside a context manager,
    and the async client is allocated lazily and cached for reuse
    across concurrent calls.

    Attributes:
        model: Claude model identifier used for every request.
        max_retries: Maximum number of retry attempts for failed
            requests.
        retry_delay: Initial delay in seconds between retry attempts
            (doubled each retry).
    """

    def __init__(
        self,
        api_key: str,
        *,
        model: str,
        max_retries: int = 3,
        retry_delay: float = 1.0,
    ) -> None:
        """Initialize the provider with credentials and retry policy.

        Args:
            api_key: Claude API key for authentication. Must be
                non-empty (validated by the caller; revalidated here is
                unnecessary because the orchestrator owns auth
                validation).
            model: Claude model identifier to generate with.
            max_retries: Maximum retry attempts. Defaults to 3.
            retry_delay: Initial retry delay in seconds. Defaults to
                1.0.
        """
        self._api_key = api_key
        self._model = model
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        # Lazily-created long-lived async client. Reusing one client across
        # all calls in an init run lets us share the underlying httpx pool,
        # which matters once later tracers fan out subagent tunings
        # concurrently.
        self._async_client: AsyncAnthropic | None = None

    @property
    def model(self) -> str:
        """Return the Claude model identifier this provider uses."""
        return self._model

    @classmethod
    def capabilities(cls) -> ProviderCapabilities:
        """Return the Anthropic capability advertisement.

        Every capability group is implemented natively — including
        batch, which maps directly onto the Message Batches API.
        """
        return _CAPABILITIES

    @staticmethod
    def _cache_tokens(usage: object) -> tuple[int, int]:
        """Extract ``(cache_read, cache_creation)`` token counts from ``usage``.

        The Anthropic SDK exposes ``cache_read_input_tokens`` and
        ``cache_creation_input_tokens`` only when prompt caching is
        active *and* the SDK version supports them; both fields can be
        ``None``. Coerce to ``int`` so downstream telemetry never has
        to defend against ``None``.
        """
        return (
            int(getattr(usage, "cache_read_input_tokens", 0) or 0),
            int(getattr(usage, "cache_creation_input_tokens", 0) or 0),
        )

    def _call_api(
        self,
        client: Anthropic,
        prompt: str,
        output_format: str,
    ) -> GenerationResult:
        """Call Claude API and build result.

        Args:
            client: Anthropic API client.
            prompt: Generation prompt.
            output_format: Desired output format.

        Returns:
            GenerationResult with content and metadata.

        Raises:
            GenerationError: If response is invalid.
        """
        response = client.messages.create(
            model=self._model,
            max_tokens=_MAX_TOKENS,
            system=(
                f"Generate {output_format} output. "
                "Follow the instructions precisely."
            ),
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
        )

        return self._text_result(response, output_format)

    @classmethod
    def _text_result(cls, response: Message, output_format: str) -> GenerationResult:
        """Build the result shared by the sync and async text paths.

        The text is found by block type: a response can open with one or
        more ``thinking`` blocks.

        Raises:
            GenerationError: If the response is unusable or has no text.
        """
        raise_for_stop_reason(response.stop_reason)
        text_block = next((b for b in response.content if _is_text_block(b)), None)
        if text_block is None:
            msg = "Expected TextBlock in response"
            raise GenerationError(msg)

        cache_read, cache_creation = cls._cache_tokens(response.usage)
        return GenerationResult(
            content=text_block.text,
            format=output_format,
            token_usage=TokenUsage(
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
            ),
            model=response.model,
            message_id=response.id,
            cache_read_tokens=cache_read,
            cache_creation_tokens=cache_creation,
        )

    def _retry_with_backoff(
        self,
        client: Anthropic,
        prompt: str,
        output_format: str,
    ) -> GenerationResult:
        """Retry API call with exponential backoff (sync).

        Telemetry is recorded by the call site once after the loop
        terminates (success or exhaustion). Failure paths never miss a
        recording because both branches end with ``_record_call``.
        """
        report = get_active_report()
        call_started = time.perf_counter()

        for attempt, sleep_s in self._retry_schedule():
            outcome = self._attempt_sync(client, prompt, output_format)
            if outcome.result is not None:
                self._record_call(report, call_started, attempt, outcome.result)
                return outcome.result
            if sleep_s is None:
                self._record_call(report, call_started, attempt, None)
                msg = "Failed to generate content"
                raise GenerationError(msg, cause=outcome.error) from outcome.error
            time.sleep(sleep_s)

        # ``_retry_schedule`` always yields at least one entry, so this
        # is unreachable; keep mypy/coverage happy.
        msg = "Failed to generate content"
        raise GenerationError(msg)

    def _retry_schedule(self) -> Iterator[tuple[int, float | None]]:
        """Yield ``(attempt_index, sleep_before_next_or_None)`` pairs."""
        for attempt in range(self.max_retries + 1):
            is_last = attempt == self.max_retries
            yield attempt, None if is_last else self.retry_delay * (2**attempt)

    def _attempt_sync(
        self,
        client: Anthropic,
        prompt: str,
        output_format: str,
    ) -> AttemptOutcome:
        """Run one sync attempt; return the result or capture the error."""
        try:
            return AttemptOutcome(
                result=self._call_api(client, prompt, output_format),
                error=None,
            )
        except GenerationError:
            raise
        except Exception as e:  # noqa: BLE001 — preserved for retry semantics
            return AttemptOutcome(result=None, error=e)

    @staticmethod
    def _build_api_call_record(
        latency_s: float,
        attempt: int,
        result: GenerationResult | ToolUseResult | None,
    ) -> APICallRecord:
        """Build an ``APICallRecord`` from a result, or zeros for failures.

        Extracted from :meth:`_record_call` to keep the recorder at
        cyclomatic grade A: the four-way ``result and X`` branch chain
        was tipping it into grade B.
        """
        if result is None:
            return APICallRecord(latency_s=latency_s, retries=attempt)
        return APICallRecord(
            latency_s=latency_s,
            retries=attempt,
            input_tokens=result.token_usage.input_tokens,
            output_tokens=result.token_usage.output_tokens,
            cache_read_tokens=result.cache_read_tokens,
            cache_creation_tokens=result.cache_creation_tokens,
        )

    @classmethod
    def _record_call(
        cls,
        report: TimingReport | None,
        start: float,
        attempt: int,
        result: GenerationResult | ToolUseResult | None,
    ) -> None:
        """Record a completed call (success or failure) on the active report.

        Args:
            report: Active timing collector, or ``None`` when telemetry is off.
            start: ``perf_counter`` value captured before the first attempt.
            attempt: Zero-indexed attempt number from
                :meth:`_retry_schedule`. ``attempt=0`` means the first
                try succeeded with no retries; ``attempt=N`` means
                ``N`` retries were used. Stored as ``retries`` on the
                resulting :class:`APICallRecord` because that's the
                telemetry consumer's preferred naming.
            result: Successful :class:`GenerationResult` or
                :class:`ToolUseResult`, or ``None`` when the call
                failed (so token counts default to 0).
        """
        if report is None:
            return
        latency_s = time.perf_counter() - start
        report.record_api_call(cls._build_api_call_record(latency_s, attempt, result))

    def generate(self, prompt: str, output_format: OutputFormat) -> GenerationResult:
        """Generate content using Claude API (synchronous).

        Args:
            prompt: Prompt describing what to generate.
            output_format: Desired output format (yaml, toml, markdown, bash).

        Returns:
            GenerationResult containing generated content and metadata.

        Raises:
            GenerationError: If API call fails or response invalid.
        """
        # Resolve the SDK client lazily through the module's __getattr__
        # seam so the module imports without the optional ``anthropic``
        # extra (#383); a missing extra becomes an actionable
        # ProviderUnavailableError, not a raw ImportError.
        client_cls = cast("type[Anthropic]", _sdk_attr("Anthropic"))

        # Use context manager to ensure httpx client is properly closed.
        with client_cls(api_key=self._api_key) as client:
            return self._retry_with_backoff(client, prompt, output_format)

    def _get_async_client(self) -> AsyncAnthropic:
        """Return the cached ``AsyncAnthropic`` client, creating it once.

        The check-then-set pattern is *not* thread-safe in the abstract,
        but it is safe under asyncio: there is no ``await`` between the
        ``is None`` check and the assignment, so no other coroutine can
        run between them on the same event loop. This method is only
        ever called from coroutines on a single event loop, never from
        a thread pool, so adding a lock would be over-engineering. Do
        *not* call this from ``ThreadPoolExecutor``.
        """
        if self._async_client is None:
            # Resolve lazily through the module __getattr__ seam so the
            # optional ``anthropic`` extra stays optional (#383); a
            # missing extra becomes an actionable ProviderUnavailableError.
            async_cls = cast("type[AsyncAnthropic]", _sdk_attr("AsyncAnthropic"))
            self._async_client = async_cls(api_key=self._api_key)
        return self._async_client

    async def _call_api_async(
        self,
        client: AsyncAnthropic,
        prompt: str,
        output_format: str,
    ) -> GenerationResult:
        """Async counterpart of :meth:`_call_api`."""
        response = await client.messages.create(
            model=self._model,
            max_tokens=_MAX_TOKENS,
            system=(
                f"Generate {output_format} output. "
                "Follow the instructions precisely."
            ),
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
        )

        return self._text_result(response, output_format)

    async def _retry_with_backoff_async(
        self,
        client: AsyncAnthropic,
        prompt: str,
        output_format: str,
    ) -> GenerationResult:
        """Async retry loop matching the sync semantics of ``_retry_with_backoff``."""
        report = get_active_report()
        call_started = time.perf_counter()

        for attempt, sleep_s in self._retry_schedule():
            outcome = await self._attempt_async(client, prompt, output_format)
            if outcome.result is not None:
                self._record_call(report, call_started, attempt, outcome.result)
                return outcome.result
            if sleep_s is None:
                self._record_call(report, call_started, attempt, None)
                msg = "Failed to generate content"
                raise GenerationError(msg, cause=outcome.error) from outcome.error
            await asyncio.sleep(sleep_s)

        msg = "Failed to generate content"
        raise GenerationError(msg)

    async def _attempt_async(
        self,
        client: AsyncAnthropic,
        prompt: str,
        output_format: str,
    ) -> AttemptOutcome:
        """Run one async attempt; return the result or capture the error."""
        try:
            return AttemptOutcome(
                result=await self._call_api_async(client, prompt, output_format),
                error=None,
            )
        except GenerationError:
            raise
        except Exception as e:  # noqa: BLE001 — preserved for retry semantics
            return AttemptOutcome(result=None, error=e)

    async def generate_async(
        self,
        prompt: str,
        output_format: OutputFormat,
    ) -> GenerationResult:
        """Async equivalent of :meth:`generate`.

        Reuses a single long-lived ``AsyncAnthropic`` client per
        provider instance so concurrent calls share the httpx
        connection pool. Callers should ``await`` :meth:`aclose` when
        the provider is no longer needed.
        """
        client = self._get_async_client()
        return await self._retry_with_backoff_async(client, prompt, output_format)

    async def _call_tool_api_async(
        self,
        client: AsyncAnthropic,
        prompt: str,
        *,
        system_blocks: list[dict[str, object]],
        tool_schema: dict[str, object],
    ) -> ToolUseResult:
        """Make one ``tool_use`` API call and return the parsed result.

        Extracts the :class:`ToolUseBlock` from the response. The
        block's ``input`` (validated against the tool's
        ``input_schema`` server-side when the tool sets ``strict``) is
        the structured payload the caller wants.

        Delegates the request-envelope construction to
        :meth:`_tool_request_params` so the sync and batch paths
        share one source of truth — a future change to ``system``,
        ``tool_choice``, or ``max_tokens`` shape lands in one place.
        """
        params = self._tool_request_params(prompt, system_blocks, tool_schema)
        # The Anthropic SDK exposes ``system``, ``tools``, and
        # ``tool_choice`` as deeply-nested TypedDict unions. Threading
        # those through the generic ``dict[str, object]`` shapes we
        # accept from callers would mean re-exporting half the SDK's
        # internal types just to satisfy mypy, with no runtime
        # benefit. The SDK validates the payload server-side; we
        # type-ignore the single call site instead.
        response = await client.messages.create(**params)  # type: ignore[call-overload]

        raise_for_stop_reason(response.stop_reason)
        tool_block = next(
            (b for b in response.content if _is_tool_use_block(b)),
            None,
        )
        if tool_block is None:
            msg = "Expected ToolUseBlock in response"
            raise RetryableResponseError(msg)
        if not isinstance(tool_block.input, dict):
            msg = "Tool input was not a JSON object"
            raise GenerationError(msg)

        cache_read, cache_creation = self._cache_tokens(response.usage)
        return ToolUseResult(
            tool_name=tool_block.name,
            tool_input=dict(tool_block.input),
            token_usage=TokenUsage(
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
            ),
            model=response.model,
            message_id=response.id,
            cache_read_tokens=cache_read,
            cache_creation_tokens=cache_creation,
        )

    async def _attempt_tool_async(
        self,
        client: AsyncAnthropic,
        prompt: str,
        *,
        system_blocks: list[dict[str, object]],
        tool_schema: dict[str, object],
    ) -> ToolAttemptOutcome:
        """Run one async ``tool_use`` attempt; capture errors for retry."""
        try:
            result = await self._call_tool_api_async(
                client,
                prompt,
                system_blocks=system_blocks,
                tool_schema=tool_schema,
            )
        except RetryableResponseError as e:
            return ToolAttemptOutcome(result=None, error=e)
        except GenerationError:
            raise
        except Exception as e:  # noqa: BLE001 — preserved for retry semantics
            return ToolAttemptOutcome(result=None, error=e)
        else:
            return ToolAttemptOutcome(result=result, error=None)

    async def _retry_tool_with_backoff_async(
        self,
        client: AsyncAnthropic,
        prompt: str,
        *,
        system_blocks: list[dict[str, object]],
        tool_schema: dict[str, object],
    ) -> ToolUseResult:
        """Async retry loop for the ``tool_use`` path."""
        report = get_active_report()
        call_started = time.perf_counter()

        for attempt, sleep_s in self._retry_schedule():
            outcome = await self._attempt_tool_async(
                client,
                prompt,
                system_blocks=system_blocks,
                tool_schema=tool_schema,
            )
            if outcome.result is not None:
                self._record_call(report, call_started, attempt, outcome.result)
                return outcome.result
            if sleep_s is None:
                self._record_call(report, call_started, attempt, None)
                if isinstance(outcome.error, RetryableResponseError):
                    raise outcome.error
                msg = "Failed to generate content"
                raise GenerationError(msg, cause=outcome.error) from outcome.error
            await asyncio.sleep(sleep_s)

        msg = "Failed to generate content"
        raise GenerationError(msg)

    async def generate_tool_use_async(
        self,
        prompt: str,
        *,
        system_blocks: list[dict[str, object]],
        tool_schema: dict[str, object],
    ) -> ToolUseResult:
        """Run a structured (``tool_use``) generation.

        The model answers by invoking ``tool_schema`` and the parsed
        ``input`` dict is returned to the caller — no free-form text
        parsing required. Current Claude models reject a forced
        ``tool_choice``, so ``system_blocks`` or ``prompt`` must tell
        the model to answer with the tool; a response without the call
        is retried. ``system_blocks`` is passed verbatim to the
        Anthropic API, so callers can attach
        ``cache_control={"type": "ephemeral"}`` to whichever blocks
        should participate in prompt caching.

        Args:
            prompt: User-message body (per-call delta — should NOT
                duplicate content already present in
                ``system_blocks``, otherwise cache-key mismatches will
                defeat the cache).
            system_blocks: Ordered list of system-prompt blocks, each
                a dict matching the Anthropic SDK's system-block
                schema (``{"type": "text", "text": "...",
                "cache_control": {...}}``).
            tool_schema: Anthropic-SDK-shaped tool definition with
                ``name``, ``description``, and ``input_schema`` keys.

        Returns:
            :class:`ToolUseResult` with the parsed ``tool_input`` dict
            and full token / cache telemetry.

        Raises:
            GenerationError: If the API call fails after retries or
                the response does not contain a tool-use block.
        """
        client = self._get_async_client()
        return await self._retry_tool_with_backoff_async(
            client,
            prompt,
            system_blocks=system_blocks,
            tool_schema=tool_schema,
        )

    async def aclose(self) -> None:
        """Release the cached async client, if any.

        Idempotent. Safe to call from a finally block even when no async
        calls were made.
        """
        if self._async_client is not None:
            await self._async_client.close()
            self._async_client = None

    async def submit_tool_use_batch(
        self,
        requests: Sequence[ToolUseBatchRequest],
    ) -> BatchSubmission:
        """Submit ``requests`` as a single Message Batches API call.

        Each :class:`ToolUseBatchRequest` is translated into the
        Batches-API request envelope (``custom_id`` + ``params``) and
        the whole list is passed to
        ``client.messages.batches.create``. Returns the batch id and
        an echo of the submitted ``custom_id`` order so callers can
        persist both for a later resume.

        As in :meth:`generate_tool_use_async`, the prompt asks for the
        tool call and nothing forces it, so a result can arrive without
        a ``ToolUseBlock``. :func:`parse_batch_result_entry` records
        that as the request's failure.

        Args:
            requests: One or more :class:`ToolUseBatchRequest`
                payloads. Empty input is rejected (the SDK would reject
                it server-side; failing locally keeps the error close
                to the caller).

        Returns:
            :class:`BatchSubmission` with the new ``batch_id`` and the
            ``custom_id`` echo list.

        Raises:
            ValueError: If ``requests`` is empty or contains duplicate
                or malformed ``custom_id`` values.
            GenerationError: If the API call fails.
        """
        custom_ids = self._validate_batch_requests(requests)
        payload = [self._batch_request_envelope(r) for r in requests]
        batch = await self._create_batch(payload)
        return BatchSubmission(
            batch_id=str(getattr(batch, "id", "") or ""),
            custom_ids=custom_ids.copy(),
            submitted_at=datetime.now(UTC).isoformat(),
        )

    @staticmethod
    def _validate_batch_requests(
        requests: Sequence[ToolUseBatchRequest],
    ) -> list[str]:
        """Pre-flight validation; returns the ordered ``custom_id`` list."""
        if not requests:
            msg = "submit_tool_use_batch requires at least one request"
            raise ValueError(msg)
        custom_ids = [r.custom_id for r in requests]
        if len(set(custom_ids)) != len(custom_ids):
            msg = "submit_tool_use_batch requests must have unique custom_id values"
            raise ValueError(msg)
        _require_valid_custom_ids(custom_ids)
        return custom_ids

    async def _create_batch(self, payload: list[dict[str, object]]) -> object:
        """Wrap the SDK call so callers see ``GenerationError`` on failure.

        The SDK signature is
        ``create(*, requests: Iterable[batch_create_params.Request])``.
        We construct each envelope as a ``dict[str, object]`` matching
        the ``Request`` ``TypedDict`` shape (verified by
        ``test_request_envelope_carries_tool_choice_and_system``).
        Mypy cannot prove the dict matches the TypedDict's deeply-nested
        ``MessageCreateParamsNonStreaming`` shape without re-typing the
        ``ToolUseBatchRequest.system_blocks`` chain end-to-end, so we
        use one ``cast()`` at the SDK boundary to assert the contract
        rather than a ``# type: ignore`` to suppress it. ``cast`` is
        documented narrowing; ``type: ignore`` is suppression.
        """
        client = self._get_async_client()
        try:
            return await client.messages.batches.create(
                requests=cast("Iterable[BatchCreateRequest]", payload),
            )
        except Exception as exc:
            msg = "Batch submission failed"
            raise GenerationError(msg, cause=exc) from exc

    async def poll_batch(self, batch_id: str) -> BatchPoll:
        """Return the current state of an in-flight batch.

        Single retrieve call — no internal polling loop. Callers that
        want a blocking wait drive their own sleep/poll cycle (see the
        ADR for why the two-call CLI pattern is preferred over a
        long-running command).

        Args:
            batch_id: Identifier returned from
                :meth:`submit_tool_use_batch`.

        Returns:
            :class:`BatchPoll` with status and per-state counts.

        Raises:
            ValueError: If ``batch_id`` is empty.
            GenerationError: If the API call fails.
        """
        self._require_batch_id(batch_id, "poll_batch")
        batch = await self._retrieve_batch(batch_id)
        return self._batch_poll_from_response(batch_id, batch)

    @staticmethod
    def _batch_poll_from_response(batch_id: str, batch: object) -> BatchPoll:
        """Pull the ``BatchPoll`` snapshot fields off a SDK response object."""
        counts = getattr(batch, "request_counts", None)
        return BatchPoll(
            batch_id=batch_id,
            status=str(getattr(batch, "processing_status", "") or ""),
            processing_count=_count(counts, "processing"),
            succeeded_count=_count(counts, "succeeded"),
            errored_count=_count(counts, "errored"),
            canceled_count=_count(counts, "canceled"),
            expired_count=_count(counts, "expired"),
        )

    async def fetch_batch_results(self, batch_id: str) -> BatchResultsBundle:
        """Stream a finished batch's results into ``(successes, failures)``.

        Calls ``client.messages.batches.results(batch_id)`` and folds
        each entry through :func:`parse_batch_result_entry`. Successes
        land in :attr:`BatchResultsBundle.successes` keyed by
        ``custom_id``; non-success entries (errored, canceled,
        expired) land in :attr:`BatchResultsBundle.failures`.

        Args:
            batch_id: Identifier of an ``ended`` batch.

        Returns:
            :class:`BatchResultsBundle` with per-``custom_id`` results.

        Raises:
            ValueError: If ``batch_id`` is empty.
            GenerationError: If the API call fails or any entry's
                shape is unrecoverably malformed (per-request
                failures do *not* raise — they populate ``failures``).
        """
        self._require_batch_id(batch_id, "fetch_batch_results")
        stream = await self._open_results_stream(batch_id)
        # Collect into local dicts and construct the frozen bundle at
        # the end. Mutating the bundle's fields in-place after
        # construction worked (``frozen=True`` doesn't deep-freeze
        # mutable containers) but read as a contradiction — a reader
        # seeing ``frozen=True`` reasonably expects the object to be
        # fully immutable.
        successes: dict[str, ToolUseResult] = {}
        failures: dict[str, BatchError] = {}
        async for entry in _aiter(stream):
            custom_id, outcome = parse_batch_result_entry(entry)
            if isinstance(outcome, ToolUseResult):
                successes[custom_id] = outcome
            else:
                failures[custom_id] = outcome
        return BatchResultsBundle(successes=successes, failures=failures)

    @staticmethod
    def _require_batch_id(batch_id: str, op: str) -> None:
        """Reject empty/missing ``batch_id`` close to the caller."""
        if not batch_id:
            msg = f"{op} requires a non-empty batch_id"
            raise ValueError(msg)

    async def _retrieve_batch(self, batch_id: str) -> object:
        """Wrap the SDK retrieve so callers see ``GenerationError`` on failure."""
        client = self._get_async_client()
        try:
            return await client.messages.batches.retrieve(batch_id)
        except Exception as exc:
            msg = f"Batch retrieve failed for {batch_id}"
            raise GenerationError(msg, cause=exc) from exc

    async def _open_results_stream(
        self,
        batch_id: str,
    ) -> AsyncIterable[object] | Iterable[object]:
        """Open the batch's result stream as an iterable.

        ``AsyncBatches.results()`` is ``async def`` (a coroutine
        function — *not* an async-generator function); it returns a
        coroutine that resolves to an
        ``AsyncJSONLDecoder[MessageBatchIndividualResponse]``. The
        decoder is itself an async iterable, hence the
        ``await`` then ``async for`` pattern in the caller.
        Verified against ``anthropic`` SDK 0.97.0 by reading
        ``inspect.iscoroutinefunction(AsyncBatches.results)``.

        Returns the iterable shape ``_aiter`` expects directly, so
        callers do not have to cast. SDK errors are remapped to
        :class:`GenerationError` to keep the public surface uniform
        with the sync path.
        """
        client = self._get_async_client()
        try:
            stream = await client.messages.batches.results(batch_id)
        except Exception as exc:
            msg = f"Batch results stream failed for {batch_id}"
            raise GenerationError(msg, cause=exc) from exc
        # The SDK returns an async iterator at runtime; tests pass a
        # plain list via ``AsyncMock``. Both satisfy the union, so
        # the cast is a type-check-only narrowing — no isinstance
        # at runtime.
        return cast("AsyncIterable[object] | Iterable[object]", stream)

    def _batch_request_envelope(
        self,
        request: ToolUseBatchRequest,
    ) -> dict[str, object]:
        """Wrap one :class:`ToolUseBatchRequest` in Batches-API shape.

        The Anthropic Batches API expects a list of
        ``{"custom_id": ..., "params": {...}}`` dicts where ``params``
        is a normal ``messages.create`` body. ``params`` is built by
        :meth:`_tool_request_params` — the same helper
        :meth:`_call_tool_api_async` uses — so sync and batch paths
        cannot drift apart on envelope shape.
        """
        return {
            "custom_id": request.custom_id,
            "params": self._tool_request_params(
                request.prompt,
                request.system_blocks,
                request.tool_schema,
                custom_id=request.custom_id,
            ),
        }

    def _tool_request_params(
        self,
        prompt: str,
        system_blocks: list[dict[str, object]],
        tool_schema: dict[str, object],
        *,
        custom_id: str = "",
    ) -> dict[str, object]:
        """Build the Anthropic ``messages.create`` body shared by sync + batch.

        Every field here is identical between the two transports —
        a single source of truth so a future change to ``system``,
        ``tool_choice``, ``max_tokens``, or ``messages`` shape lands
        once and applies to both. ``custom_id`` is optional context
        for the validation error (named in the message when present).

        Validates ``tool_schema["name"]`` is non-empty before
        construction; the API would otherwise reject a missing name
        with an opaque HTTP 400 wrapped in a generic
        ``GenerationError``.

        ``tool_choice`` is ``auto`` because Claude 5.5 and later reject
        a forced one (``any`` or ``tool``) with an HTTP 400.
        """
        raw_name = tool_schema.get("name")
        if not isinstance(raw_name, str) or not raw_name:
            qualifier = f" for custom_id {custom_id!r}" if custom_id else ""
            msg = f"tool_schema{qualifier} must include a non-empty " "'name' string"
            raise GenerationError(msg)
        return {
            "model": self._model,
            "max_tokens": _MAX_TOKENS,
            "system": system_blocks.copy(),
            "tools": [tool_schema],
            "tool_choice": {"type": "auto", "disable_parallel_tool_use": True},
            "messages": [
                {"role": "user", "content": prompt},
            ],
        }
