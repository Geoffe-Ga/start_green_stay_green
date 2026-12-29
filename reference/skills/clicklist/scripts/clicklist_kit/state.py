"""Progress on a clicklist: what the reader ticked, skipped and wrote.

The page can't reach the working folder, so progress arrives as JSON in a message the reader
pastes. It is data: parsed, rebuilt from known keys, and never run.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from typing import Any

from clicklist_kit import ARTIFACT, STATUSES

KEY = re.compile(r"[a-z0-9][a-z0-9-]{0,40}")
# The page's Copy for Claude puts the JSON in a fence. JSON has no raw line breaks inside its
# strings, so a note that holds a fence of its own can't end this one early.
FENCE = re.compile(r"^```json\n(.*?)\n```", re.DOTALL | re.MULTILINE)
MAX_STEPS = 500
MAX_NOTES = 50
MAX_NOTE = 20_000
MAX_COMMENTS = 50_000


class StateError(ValueError):
    """The text is not progress on this clicklist."""


def parse(text: str) -> Any:
    """The JSON in a pasted message, or in a file that holds nothing else."""
    fenced = FENCE.search(text)
    try:
        return json.loads(fenced.group(1) if fenced else text)
    except ValueError as exc:
        raise StateError(f"not JSON: {exc}") from exc


def _steps(value: Any) -> dict[str, str]:
    if not isinstance(value, dict) or len(value) > MAX_STEPS:
        raise StateError(f"steps must be an object of at most {MAX_STEPS} entries")
    for key, status in value.items():
        if not KEY.fullmatch(key) or status not in STATUSES:
            raise StateError(f"bad step entry {key[:40]!r}")
    return dict(value)


def _notes(value: Any) -> dict[str, str]:
    if not isinstance(value, dict) or len(value) > MAX_NOTES:
        raise StateError(f"notes must be an object of at most {MAX_NOTES} entries")
    for key, text in value.items():
        if not KEY.fullmatch(key) or not isinstance(text, str):
            raise StateError(f"bad note entry {key[:40]!r}")
        if len(text) > MAX_NOTE:
            raise StateError(f"note {key} is over {MAX_NOTE} characters")
    return dict(value)


def when(value: Any) -> dt.datetime | None:
    """A saved_at as a moment, or None when it is missing, unreadable or has no time zone."""
    try:
        # Python 3.9 and 3.10 don't read the Z that JavaScript writes.
        moment = dt.datetime.fromisoformat(re.sub(r"Z$", "+00:00", str(value)))
    except ValueError:
        return None
    return moment if moment.tzinfo else None


def clean(raw: Any, slug: str, now: dt.datetime) -> dict[str, Any]:
    """Rebuild progress from known keys only.

    ``saved_at`` is when the reader last changed something. It is kept, because the page compares
    it with its own draft, and whatever they ticked after copying has to win. A missing or future
    one becomes ``now``.
    """
    if not isinstance(raw, dict) or raw.get("artifact") != ARTIFACT:
        problem = "not progress from a clicklist"
        raise StateError(problem)
    if raw.get("slug") != slug:
        problem = "it belongs to a different clicklist"
        raise StateError(problem)
    comments = raw.get("comments", "")
    if not isinstance(comments, str) or len(comments) > MAX_COMMENTS:
        raise StateError(f"comments must be text of at most {MAX_COMMENTS} characters")
    saved = when(raw.get("saved_at"))
    return {
        "artifact": ARTIFACT,
        "slug": slug,
        "steps": _steps(raw.get("steps", {})),
        "notes": _notes(raw.get("notes", {})),
        "comments": comments,
        "saved_at": (saved if saved and saved <= now else now).isoformat(timespec="milliseconds"),
    }


def is_older(incoming: dict[str, Any], existing: dict[str, Any]) -> bool:
    """Whether ``incoming`` would replace different progress that was saved later."""
    kept = ("steps", "notes", "comments")
    if all(incoming[key] == existing[key] for key in kept):
        return False
    new, old = when(incoming["saved_at"]), when(existing["saved_at"])
    return new is not None and old is not None and new < old
