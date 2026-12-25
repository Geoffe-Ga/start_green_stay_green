"""Pinned Claude model ids: the one place to change them.

Everything that needs a Claude model id reads it from here: the
selection layer's default, :class:`AIOrchestrator`'s default, and
``scripts/audit_tool_configs.py``. The module imports nothing from the
package, so any of them can use it without an import cycle.

Before moving a pin, read the target model's migration guide and check
the request shapes in
:mod:`start_green_stay_green.ai.providers.anthropic_provider` against
it: https://platform.claude.com/docs/en/about-claude/models/migration-guide
"""

from __future__ import annotations

from typing import Final


class ModelConfig:
    """Claude model configuration constants.

    Attributes:
        OPUS: The stronger, dearer tier. Requires an organization with
            30-day data retention.
        SONNET: The tier every AI feature uses unless told otherwise.
    """

    OPUS: Final[str] = "claude-opus-5-6"
    SONNET: Final[str] = "claude-sonnet-5-6"
