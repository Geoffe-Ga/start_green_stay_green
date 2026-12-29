"""Render a spec into one page that needs nothing else: no network, no other files.

The spec, the progress and the link summary travel as JSON in a script block that isn't run, and
the page draws all of it with ``textContent``. ``unpack`` reads them back out, so the page is also
the backup of the folder it came from.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

TEMPLATE = Path(__file__).resolve().parent.parent.parent / "assets" / "template.html"
_MARKER = re.compile(r"__CLICKLIST_(TITLE|DATA)__")
_DATA = re.compile(r'<script type="application/json" id="clicklist-data">(.*?)</script>', re.DOTALL)


class PageError(ValueError):
    """The file is not a clicklist page."""


def link_summary(report: dict[str, Any]) -> dict[str, Any]:
    """The counts the page shows under "How this guide was checked"."""
    verdicts = [result.get("verdict") for result in report.get("results", [])]
    return {
        "checked_at": report.get("checked_at", ""),
        "total": len(verdicts),
        "ok": verdicts.count("ok") + verdicts.count("anchor-missing"),
        "signin": verdicts.count("signin"),
        "verified": verdicts.count("verified"),
    }


def render(spec: dict[str, Any], report: dict[str, Any], state: dict[str, Any] | None = None) -> str:
    """The page for ``spec``; ``state`` fills in progress. Plain ASCII, so no viewer can misread it."""
    data = json.dumps({"spec": spec, "state": state, "links": link_summary(report)})
    # Keep the JSON inert inside <script>: no "</script>" and no "<!--".
    for char, escaped in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026")):
        data = data.replace(char, escaped)
    title = html.escape(spec["title"]).encode("ascii", "xmlcharrefreplace").decode("ascii")
    values = {"TITLE": title, "DATA": data}
    # One pass, so text in the spec that looks like a marker is never filled in.
    return _MARKER.sub(lambda match: values[match.group(1)], TEMPLATE.read_text(encoding="utf-8"))


def unpack(page: str) -> tuple[Any, Any]:
    """The spec and the progress that a built page carries."""
    found = _DATA.search(page)
    try:
        data = json.loads(found.group(1)) if found else None
    except ValueError as exc:
        raise PageError(f"its data is damaged: {exc}") from exc
    if not isinstance(data, dict) or "spec" not in data:
        problem = "not a page that this skill built"
        raise PageError(problem)
    return data["spec"], data.get("state")
