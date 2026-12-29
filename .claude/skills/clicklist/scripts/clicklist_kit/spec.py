"""The clicklist spec: what Claude writes, what the page renders.

A spec is JSON. ``validate`` returns every problem at once, as
``path: message`` lines, so Claude can fix them in one pass. The rules
encode the skill's promises:

- every step links to the product where the step is done;
- every section cites official docs and at least one dated cross-check;
- every URL is https, so the link checker and the page agree on what opens;
- nothing that looks like a credential ever reaches a page.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from typing import Any

# Always used with fullmatch, because "$" also matches before a final line break.
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{1,62}[a-z0-9]")
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,40}")
DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
MONTH_OR_DAY = re.compile(r"[0-9]{4}-[0-9]{2}(-[0-9]{2})?")
NOTE_SHA = re.compile(r"[0-9a-f]{12}")
MAX_SECTIONS = 20
MAX_STEPS = 25
STALE_MONTHS = 18

# Shapes of live credentials. A match anywhere in the spec stops the build;
# the message names the JSON path and the kind, never the value.
_SECRETS = {
    "AWS access key": re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    "Slack token": re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b"),
    "Stripe key": re.compile(r"\b[sr]k_(live|test)_[A-Za-z0-9]{16,}\b"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "Anthropic key": re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b"),
    "bearer token": re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{24,}=*"),
}


class SpecError(ValueError):
    """The spec is invalid; ``problems`` lists every reason."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


def note_sha(text: str) -> str:
    """A short, stable id for a note's text, ignoring outer whitespace."""
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()[:12]


class _Checker:
    """Collects problems while walking one spec."""

    def __init__(self) -> None:
        self.problems: list[str] = []
        self.warnings: list[str] = []
        self.step_ids: set[str] = set()

    def need(self, ok: bool, path: str, message: str) -> bool:
        if not ok:
            self.problems.append(f"{path}: {message}")
        return ok

    def text(self, node: dict[str, Any], key: str, path: str, limit: int) -> None:
        value = node.get(key)
        ok = isinstance(value, str) and value.strip() != ""
        if self.need(ok, f"{path}.{key}", "required") and isinstance(value, str):
            self.need(len(value) <= limit, f"{path}.{key}", f"over {limit} characters")

    def optional_text(self, node: dict[str, Any], key: str, path: str, limit: int) -> None:
        if key in node:
            self.text(node, key, path, limit)

    def url(self, value: Any, path: str) -> None:
        ok = isinstance(value, str) and value.startswith("https://")
        if self.need(ok, path, "must be an https:// URL"):
            self.need(
                not re.search(r"\s", value) and len(value) <= 2000,
                path,
                "URL has whitespace or is too long",
            )
            # Browsers read "\" as "/" and "user@host" differently from
            # Python, so either could open a site other than the one checked.
            netloc = value[len("https://") :].split("/", 1)[0]
            self.need(
                "\\" not in value and "@" not in netloc,
                path,
                "URL has a backslash or user@ part",
            )

    def link(self, node: Any, path: str, label_required: bool = True) -> None:
        if not self.need(isinstance(node, dict), path, "must be an object"):
            return
        if label_required:
            self.text(node, "label", path, 160)
        else:
            self.optional_text(node, "label", path, 160)
        self.url(node.get("url"), f"{path}.url")
        expect = node.get("expect", [])
        self.need(
            isinstance(expect, list) and all(isinstance(e, str) and e for e in expect),
            f"{path}.expect",
            "must be a list of non-empty strings",
        )
        self.need(isinstance(node.get("auth", False), bool), f"{path}.auth", "must be bool")
        if "verified" in node:
            self.verified(node["verified"], f"{path}.verified")

    def verified(self, node: Any, path: str) -> None:
        if not self.need(isinstance(node, dict), path, "must be an object"):
            return
        self.need(_date(node.get("on")) is not None, path, "on: YYYY-MM-DD")
        self.text(node, "how", path, 200)
        self.text(node, "saw", path, 300)


def _optional_list(c: _Checker, node: dict[str, Any], key: str, path: str) -> list[Any]:
    """``node[key]`` as a list: a missing key is empty; any non-list, even
    ``null``, is reported, because later code iterates whatever is there."""
    if key not in node:
        return []
    value = node[key]
    c.need(isinstance(value, list), path, "must be a list")
    return _list(value)


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _date(value: Any, month_ok: bool = False) -> dt.date | None:
    """A real calendar date from YYYY-MM-DD (or YYYY-MM), else None."""
    text = str(value)
    pattern = MONTH_OR_DAY if month_ok else DAY
    if not pattern.fullmatch(text):
        return None
    try:
        return dt.date.fromisoformat(text if len(text) == 10 else f"{text}-01")
    except ValueError:
        return None


def _months_between(earlier: str, later: str) -> int:
    a = [int(p) for p in earlier.split("-")[:2]]
    b = [int(p) for p in later.split("-")[:2]]
    return (b[0] - a[0]) * 12 + (b[1] - a[1])


def _check_top(c: _Checker, spec: dict[str, Any]) -> None:
    c.text(spec, "title", "spec", 120)
    c.text(spec, "summary", "spec", 600)
    c.optional_text(spec, "audience", "spec", 200)
    c.optional_text(spec, "time", "spec", 60)
    c.need(SLUG.fullmatch(str(spec.get("slug", ""))) is not None, "spec.slug", SLUG.pattern)
    verified = _date(spec.get("verified"))
    c.need(verified is not None, "spec.verified", "a real date, YYYY-MM-DD")
    tomorrow = dt.datetime.now(dt.timezone.utc).date() + dt.timedelta(days=1)
    if verified is not None:
        c.need(verified <= tomorrow, "spec.verified", "is in the future")
    prerequisites = _optional_list(c, spec, "prerequisites", "spec.prerequisites")
    for i, item in enumerate(prerequisites):
        c.need(
            isinstance(item, str) and item.strip() != "",
            f"spec.prerequisites[{i}]",
            "text",
        )


def _check_products(c: _Checker, spec: dict[str, Any]) -> set[str]:
    products = _list(spec.get("products"))
    c.need(len(products) >= 1, "spec.products", "name at least one product")
    ids: set[str] = set()
    for i, product in enumerate(products):
        path = f"spec.products[{i}]"
        if not c.need(isinstance(product, dict), path, "must be an object"):
            continue
        pid = str(product.get("id", ""))
        c.need(ID.fullmatch(pid) is not None and pid not in ids, f"{path}.id", "unique id")
        ids.add(pid)
        c.text(product, "name", path, 60)
        c.url(product.get("url"), f"{path}.url")
    return ids


def _check_crossref(c: _Checker, node: Any, path: str, verified: str) -> None:
    c.link(node, path)
    if not isinstance(node, dict):
        return
    date = str(node.get("date", ""))
    when, checked = _date(date, month_ok=True), _date(verified)
    dated = c.need(when is not None, f"{path}.date", "a real YYYY-MM or YYYY-MM-DD")
    if dated and checked and when:
        c.need(when <= checked, f"{path}.date", "is after spec.verified")
    if dated and checked and _months_between(date, verified) > STALE_MONTHS:
        c.warnings.append(f"{path}: cross-check is over {STALE_MONTHS} months old; find a newer one")
    c.need(isinstance(node.get("agrees"), bool), f"{path}.agrees", "true or false")
    c.optional_text(node, "note", path, 400)


def _check_step(c: _Checker, step: Any, path: str, products: set[str]) -> None:
    if not c.need(isinstance(step, dict), path, "must be an object"):
        return
    sid = str(step.get("id", ""))
    c.need(ID.fullmatch(sid) is not None and sid not in c.step_ids, f"{path}.id", "unique id")
    c.step_ids.add(sid)
    c.text(step, "text", path, 400)
    c.optional_text(step, "detail", path, 1200)
    product = step.get("product")
    if c.need(isinstance(product, dict), f"{path}.product", "every step links to its product"):
        # The page labels it "Open <product name>" when no label is given.
        c.link(product, f"{path}.product", label_required=False)
        c.need(
            isinstance(product.get("product"), str) and product["product"] in products,
            f"{path}.product.product",
            "must name an id from spec.products",
        )
    if "doc" in step:
        c.link(step["doc"], f"{path}.doc")


def _check_answers(c: _Checker, answers: Any, path: str) -> None:
    c.need(isinstance(answers, list), path, "must be a list")
    for i, entry in enumerate(_list(answers)):
        apath = f"{path}[{i}]"
        if not c.need(isinstance(entry, dict), apath, "must be an object"):
            continue
        c.need(
            NOTE_SHA.fullmatch(str(entry.get("note_sha", ""))) is not None,
            apath,
            "note_sha",
        )
        c.need(
            _date(entry.get("answered")) is not None,
            apath,
            "answered date",
        )
        answer = entry.get("answer")
        if answer is not None:
            c.text(entry, "question", apath, 600)
            c.text(entry, "answer", apath, 4000)
        sources = _optional_list(c, entry, "sources", f"{apath}.sources")
        for j, src in enumerate(sources):
            c.link(src, f"{apath}.sources[{j}]")


def _check_section(c: _Checker, section: Any, path: str, products: set[str], verified: str) -> None:
    if not c.need(isinstance(section, dict), path, "must be an object"):
        return
    c.need(ID.fullmatch(str(section.get("id", ""))) is not None, f"{path}.id", ID.pattern)
    c.text(section, "title", path, 120)
    c.optional_text(section, "why", path, 600)
    docs = _list(section.get("docs"))
    c.need(len(docs) >= 1, f"{path}.docs", "cite the product's official docs")
    for i, doc in enumerate(docs):
        c.link(doc, f"{path}.docs[{i}]")
    crossrefs = _list(section.get("crossrefs"))
    c.need(len(crossrefs) >= 1, f"{path}.crossrefs", "cross-check with a dated how-to")
    for i, ref in enumerate(crossrefs):
        _check_crossref(c, ref, f"{path}.crossrefs[{i}]", verified)
    if crossrefs and not any(isinstance(r, dict) and r.get("agrees") is True for r in crossrefs):
        c.warnings.append(
            f"{path}: no cross-check agrees with these steps; recheck the steps or find a source that confirms them"
        )
    steps = _list(section.get("steps"))
    c.need(1 <= len(steps) <= MAX_STEPS, f"{path}.steps", f"1 to {MAX_STEPS} steps")
    for i, step in enumerate(steps):
        _check_step(c, step, f"{path}.steps[{i}]", products)


def find_secrets(node: Any, path: str) -> list[str]:
    """Where something looks like a credential, and which kind. Never its value."""
    if isinstance(node, dict):
        return [found for key, value in node.items() for found in find_secrets(value, f"{path}.{key}")]
    if isinstance(node, list):
        return [found for i, value in enumerate(node) for found in find_secrets(value, f"{path}[{i}]")]
    if not isinstance(node, str):
        return []
    return [
        f"{path}: looks like a credential ({kind}); take it out"
        for kind, shape in _SECRETS.items()
        if shape.search(node)
    ]


def validate(spec: Any) -> list[str]:
    """Check ``spec``; raise ``SpecError`` with every problem, else return warnings."""
    c = _Checker()
    if not isinstance(spec, dict):
        raise SpecError(["spec: must be a JSON object"])
    _check_top(c, spec)
    products = _check_products(c, spec)
    sections = _list(spec.get("sections"))
    c.need(1 <= len(sections) <= MAX_SECTIONS, "spec.sections", f"1 to {MAX_SECTIONS}")
    section_ids: set[str] = set()
    verified = str(spec.get("verified", ""))
    for i, section in enumerate(sections):
        _check_section(c, section, f"spec.sections[{i}]", products, verified)
        if isinstance(section, dict):
            sid = str(section.get("id"))
            c.need(sid not in section_ids, f"spec.sections[{i}].id", "duplicate id")
            section_ids.add(sid)
    answers = spec.get("answers", {})
    if c.need(isinstance(answers, dict), "spec.answers", "must be an object"):
        for key, entries in answers.items():
            c.need(key in section_ids, f"spec.answers.{key}", "unknown section id")
            _check_answers(c, entries, f"spec.answers.{key}")
    c.problems += find_secrets(spec, "spec")
    if c.problems:
        raise SpecError(c.problems)
    return c.warnings


def _record(node: dict[str, Any], kind: str, where: str) -> dict[str, Any]:
    return {
        "url": node["url"],
        "kind": kind,
        "where": where,
        "expect": list(node.get("expect", [])),
        # Product links are behind a sign-in unless the spec says not.
        "auth": bool(node.get("auth", kind == "product")),
        "verified": node.get("verified"),
    }


def _section_links(section: dict[str, Any]) -> list[dict[str, Any]]:
    sid = section["id"]
    found = [_record(d, "docs", f"section {sid} docs") for d in section["docs"]]
    found += [_record(r, "crossref", f"section {sid} cross-check") for r in section["crossrefs"]]
    for step in section["steps"]:
        found.append(_record(step["product"], "product", f"step {step['id']}"))
        if "doc" in step:
            found.append(_record(step["doc"], "docs", f"step {step['id']} doc"))
    return found


def _answer_links(spec: dict[str, Any]) -> list[dict[str, Any]]:
    found = []
    for sid, entries in (spec.get("answers") or {}).items():
        for entry in entries or []:
            for src in entry.get("sources") or []:
                found.append(_record(src, "source", f"answer in section {sid}"))
    return found


def iter_links(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """Every link in a valid spec, with where it appears and what kind it is."""
    found = [_record(p, "product", f"product {p['id']}") for p in spec["products"]]
    for section in spec["sections"]:
        found += _section_links(section)
    return found + _answer_links(spec)


def step_ids(spec: dict[str, Any]) -> list[str]:
    """All step ids in page order."""
    return [step["id"] for section in spec["sections"] for step in section["steps"]]
