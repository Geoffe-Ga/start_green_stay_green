"""Check every link in a clicklist: it must open, and open the right page.

"Opens" is not enough: a removed docs page often answers 200 with a "page
not found" body, or redirects to the site's home page. Each link therefore
gets a verdict:

=============== ====== =====================================================
verdict         passes meaning
=============== ====== =====================================================
ok              yes    2xx, not a soft 404, and every ``expect`` term found
signin          yes    an ``auth`` link that reached the product's sign-in
verified        yes    a person checked it by hand; ``verified`` says how
anchor-missing  yes    the page is right but its ``#fragment`` is not in the
                       HTML (often rendered by JavaScript); shown as a warning
broken          no     404/410, a soft-404 page, or no answer at all (DNS, TLS,
                       refused connection or timeout, after one retry)
moved           no     redirected to the site's home page
mismatch        no     the page lacks an ``expect`` term, or has none to check
blocked         no     bot wall, 401/403/429 on a public page, or a proxy that refuses
                       the site; verify by hand
error           no     5xx after one retry
=============== ====== =====================================================

Stdlib only: ``urllib`` with certificate verification left on.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import http.client
import ipaddress
import json
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from typing import Any

PASSING = ("ok", "signin", "verified", "anchor-missing")
MAX_BYTES = 2_000_000
MAX_AGE_DAYS = 7
# A check by hand counts for this long, then must be redone.
VERIFIED_MAX_DAYS = 90
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 clicklist-linkcheck/1.0"
)
# Anchored to the start of the title or h1, so "Fix 404 errors" or
# "Certificate not found: troubleshooting" are not mistaken for dead pages.
_SOFT_404 = re.compile(
    r"(?i)^\W*(?:error\W*)?(?:404\b|page not found|not found\b"
    r"|(?:this |the )?page (?:you requested|could not be found|does ?n[o']t exist"
    r"|is no longer available)|oops\b.*(?:found|exist))"
)
_SIGNIN = re.compile(r"(?i)(sign-?in|log-?in|/auth\b|\bauth\.|\bsso\b|\baccounts\.)")
# Anchored like _SOFT_404: a docs page titled "Fix 'Access denied' errors"
# is a real page, not a bot wall.
_BOT_WALL = re.compile(
    r"(?i)^\W*(?:just a moment|attention required|access denied|captcha"
    r"|verify(?:ing)? (?:you are|that you are) (?:a )?human)"
)


@dataclass
class Fetched:
    """What one GET returned."""

    status: int | None
    final_url: str
    title: str = ""
    h1: str = ""
    text: str = ""
    anchors: set[str] = field(default_factory=set)
    error: str = ""
    is_html: bool = True


@dataclass
class Result:
    """One URL's verdict, with every place it appears in the spec."""

    url: str
    verdict: str
    reason: str
    status: int | None
    final_url: str
    title: str
    where: list[str]

    @property
    def passed(self) -> bool:
        return self.verdict in PASSING


class _Page(HTMLParser):
    """Title, first h1, visible text and element ids from an HTML page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.h1 = ""
        self.anchors: set[str] = set()
        self._text: list[str] = []
        self._stack: list[str] = []
        self._h1_done = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if name in ("id", "name") and value:
                self.anchors.add(value)
        if tag not in ("br", "img", "meta", "link", "input", "hr"):
            self._stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag == "h1" and self.h1:
            self._h1_done = True  # only the first heading counts
        if tag in self._stack:
            while self._stack and self._stack.pop() != tag:
                pass

    def handle_data(self, data: str) -> None:
        if any(t in ("script", "style", "noscript", "template") for t in self._stack):
            return
        if "title" in self._stack and not self.title:
            self.title = data.strip()
        if "h1" in self._stack and not self._h1_done and len(self.h1) < 200:
            self.h1 = (self.h1 + " " + data.strip()).strip()
        self._text.append(data)

    @property
    def text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self._text))


def _parse(body: bytes, charset: str | None) -> _Page:
    page = _Page()
    try:
        text = body.decode(charset or "utf-8", errors="replace")
    except LookupError:  # a charset Python does not know, e.g. "bogus"
        text = body.decode("utf-8", errors="replace")
    # HTMLParser can assert on badly broken markup; keep what it parsed.
    with contextlib.suppress(AssertionError):
        page.feed(text)
    return page


# Tests point the checker at a server on 127.0.0.1; real runs never may.
ALLOW_PRIVATE_HOSTS = False


def host_problem(url: str) -> str | None:
    """Why ``url`` must not be fetched: it resolves to a non-public address.

    Links come from research and from notes that other people can write. Fetching an internal or
    cloud-metadata address from this machine would leak what it returns into the report.

    Best effort: the name is resolved here and again when the connection is made, by ``urllib`` or
    by a proxy, so a DNS server that changes its answer in between (DNS rebinding) can get past
    it. Closing that means pinning the connection to the checked address, which isn't worth it for
    a checker that a person runs on links Claude wrote.
    """
    if ALLOW_PRIVATE_HOSTS:
        return None
    host = urllib.parse.urlsplit(url).hostname
    if not host:
        return "the URL has no host"
    try:
        infos = socket.getaddrinfo(host, None)
    except (socket.gaierror, UnicodeError):
        return None  # the fetch reports the failure, or a proxy resolves the name
    for info in infos:
        ip = ipaddress.ip_address(str(info[4][0]).split("%")[0])
        if not ip.is_global:
            return f"{host} resolves to a non-public address ({ip})"
    return None


class _GuardedRedirect(urllib.request.HTTPRedirectHandler):
    """Follow redirects, but never to a non-public address."""

    def redirect_request(  # type: ignore[no-untyped-def]
        self, req, fp, code, msg, headers, newurl
    ):
        scheme = urllib.parse.urlsplit(newurl).scheme
        # No other schemes (urllib also speaks ftp) and no https -> http downgrade.
        allowed = ("https", "http") if req.full_url.startswith("http:") else ("https",)
        if scheme not in allowed:
            raise urllib.error.URLError(f"redirect refused: {scheme}:// target")
        problem = host_problem(newurl)
        if problem:
            raise urllib.error.URLError(f"redirect refused: {problem}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


# Goes through the proxy that HTTPS_PROXY names, if any: many sandboxes have no other way out.
_OPENER = urllib.request.build_opener(_GuardedRedirect)
# What urllib says when that proxy won't connect to a host.
_PROXY_REFUSED = "Tunnel connection failed"


def fetch(url: str, timeout: float = 20.0) -> Fetched:
    """GET ``url``, following redirects; never raises for HTTP errors."""
    problem = host_problem(url)
    if problem:
        return Fetched(status=None, final_url=url, error=f"refused: {problem}")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "text/html,*/*;q=0.8"},
    )
    try:
        with _OPENER.open(request, timeout=timeout) as resp:  # nosec B310
            status, final, body = resp.status, resp.geturl(), resp.read(MAX_BYTES)
            headers = resp.headers
    except urllib.error.HTTPError as exc:
        status, final, body = exc.code, exc.geturl() or url, exc.read(MAX_BYTES)
        headers = exc.headers
    except (
        urllib.error.URLError,
        http.client.HTTPException,
        TimeoutError,
        OSError,
        ValueError,
    ) as exc:
        reason = getattr(exc, "reason", exc)
        return Fetched(status=None, final_url=url, error=str(reason))
    page = _parse(body, headers.get_content_charset())
    is_html = headers.get_content_type() == "text/html"
    return Fetched(status, final, page.title, page.h1, page.text, page.anchors, is_html=is_html)


def _is_home(original: str, final: str) -> bool:
    before, after = urllib.parse.urlsplit(original), urllib.parse.urlsplit(final)
    return before.path.strip("/") != "" and after.path.strip("/") == ""


# Hosted identity providers a product may send its sign-in to.
_IDENTITY_PROVIDERS = (
    "okta.com",
    "oktapreview.com",
    "auth0.com",
    "microsoftonline.com",
    "onelogin.com",
    "jumpcloud.com",
    "pingidentity.com",
    "clerk.accounts.dev",
)


# Second-level labels used under country codes, e.g. "co.uk", "com.au".
_SECOND_LEVEL = {"co", "com", "net", "org", "gov", "edu", "ac", "ne", "or", "go"}


def _site(host: str) -> str:
    """A cheap stand-in for a host's registrable domain.

    The last two labels, or three under a two-level country suffix such as
    "co.uk", so app.acme.co.uk and evil.co.uk are different sites.
    """
    labels = host.lower().split(".")
    take = 3 if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL else 2
    return ".".join(labels[-take:])


def _signin(original: str, final: str) -> bool:
    """Whether the redirect landed on a sign-in page (on any site)."""
    if final == original:
        return False
    parts = urllib.parse.urlsplit(final)
    return bool(_SIGNIN.search(parts.netloc + parts.path))


def _trusted_signin(original: str, final: str) -> bool:
    """A sign-in on the product's own site or a known identity provider."""
    host = (urllib.parse.urlsplit(final).hostname or "").lower()
    if _site(host) == _site(urllib.parse.urlsplit(original).hostname or ""):
        return True
    return any(host == d or host.endswith("." + d) for d in _IDENTITY_PROVIDERS)


def _missing(expect: list[str], got: Fetched) -> list[str]:
    haystack = f"{got.title} {got.h1} {got.text}".lower()
    return [term for term in expect if term.lower() not in haystack]


def _gate(link: dict[str, Any], got: Fetched, status: int) -> tuple[str, str] | None:
    """A sign-in, rate limit or bot wall in front of the page, if any."""
    walled = status == 429 or bool(_BOT_WALL.search(got.title))
    # A proxy that refuses the site answers 403 too, but with a line of text or JSON.
    if status in (401, 403) and link["auth"] and got.is_html and not walled:
        return "signin", f"HTTP {status}: sign-in required, as expected"
    if walled or status in (401, 403):
        # None of these prove anything about the page behind them.
        return "blocked", f"HTTP {status} {got.title!r}: verify in a browser"
    return None


def _http_failure(link: dict[str, Any], got: Fetched) -> tuple[str, str] | None:
    """The verdict for a non-2xx answer, or None when the answer was 2xx."""
    status = got.status
    if status is None:
        if _PROXY_REFUSED in got.error:
            # This says nothing about the page, only about the network this runs in.
            return "blocked", f"the network here doesn't allow this site ({got.error}): verify another way"
        return "broken", f"no answer: {got.error}"
    if status in (404, 410):
        return "broken", f"HTTP {status}"
    gate = _gate(link, got, status)
    if gate:
        return gate
    if status >= 300:  # below 500: a 4xx, or a 3xx that was not followed (no Location, a loop)
        return "error" if status >= 500 else "broken", f"HTTP {status}"
    return None


def _landing_failure(link: dict[str, Any], got: Fetched) -> tuple[str, str] | None:
    """A 2xx that landed somewhere wrong: a soft 404, sign-in, or the home page."""
    url = link["url"]
    if _SOFT_404.search(got.title) or _SOFT_404.search(got.h1):
        return "broken", f"soft 404: {got.title or got.h1!r}"
    if link["auth"] and _signin(url, got.final_url):
        if _trusted_signin(url, got.final_url):
            return "signin", "redirected to sign-in, as expected"
        host = urllib.parse.urlsplit(got.final_url).hostname
        return (
            "blocked",
            f"redirected to a sign-in page on another site ({host}): verify",
        )
    if _is_home(url, got.final_url):
        return "moved", f"redirected to the home page {got.final_url}"
    return None


def classify(link: dict[str, Any], got: Fetched) -> tuple[str, str]:
    """Verdict and reason for one fetched link."""
    early = _http_failure(link, got) or _landing_failure(link, got)
    if early:
        return early
    url = link["url"]
    if not link["expect"]:
        if link["auth"]:
            return "ok", "reachable; no expect terms to check"
        return (
            "mismatch",
            "add expect terms (the page heading) so the page can be checked",
        )
    missing = _missing(link["expect"], got)
    if missing:
        return "mismatch", f"page lacks {missing!r}; title {got.title!r}"
    fragment = urllib.parse.urlsplit(url).fragment
    if fragment and fragment not in got.anchors:
        return "anchor-missing", f"#{fragment} not in the HTML (may be rendered by JS)"
    return "ok", got.title or "ok"


def _overridable(link: dict[str, Any], verdict: str, got: Fetched) -> bool:
    """Whether a check by hand may stand in for this verdict.

    Bot walls, sites the network here refuses and JavaScript-rendered pages (``blocked``,
    ``mismatch``) can be checked by hand. Of the ``broken`` cases only one: some products (GitHub,
    GitLab) answer 404, not a sign-in page, when a signed-out visitor asks for
    a private resource. DNS and TLS failures, 410s and soft 404s never pass.
    """
    if verdict in ("blocked", "mismatch"):
        return True
    return verdict == "broken" and link["auth"] and got.status == 404


def _manual_age(manual: dict[str, Any], today: dt.date) -> int | None:
    try:
        return (today - dt.date.fromisoformat(str(manual.get("on")))).days
    except ValueError:
        return None


def _apply_manual(link: dict[str, Any], verdict: str, reason: str, got: Fetched) -> tuple[str, str, Fetched]:
    """Apply a recorded check by hand, if it is allowed and recent."""
    manual = link.get("verified")
    if not _overridable(link, verdict, got):
        return verdict, reason, got
    if not manual:
        if verdict == "broken":
            reason += "; private resources often 404 when signed out: check it signed in and add `verified`"
        return verdict, reason, got
    age = _manual_age(manual, dt.datetime.now(dt.timezone.utc).date())
    if age is None or age < 0 or age > VERIFIED_MAX_DAYS:
        return (
            verdict,
            (
                f"{reason}; the check by hand from {manual.get('on')} is not from the last "
                f"{VERIFIED_MAX_DAYS} days: check again and update `verified`"
            ),
            got,
        )
    return (
        "verified",
        f"{reason}; checked by hand {manual['on']}: {manual['saw']}",
        got,
    )


def check_one(link: dict[str, Any], retry_delay: float = 2.0) -> tuple[str, str, Fetched]:
    """Fetch and classify one link, retrying once on a transient failure."""
    got = fetch(link["url"])
    verdict, reason = classify(link, got)
    # Policy refusals (a non-public host, a refused redirect) never change.
    refused = got.error.startswith(("refused", "redirect refused"))
    transient = got.status is None and not refused
    if verdict == "error" or (verdict == "broken" and transient):
        time.sleep(retry_delay)
        got = fetch(link["url"])
        verdict, reason = classify(link, got)
    return _apply_manual(link, verdict, reason, got)


def _merge(links: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """One entry per URL; the strictest expectations of all its appearances."""
    merged: dict[str, dict[str, Any]] = {}
    for link in links:
        entry = merged.setdefault(
            link["url"],
            {
                "url": link["url"],
                "expect": [],
                "auth": True,
                "where": [],
                "verified": None,
            },
        )
        entry["where"].append(link["where"])
        entry["expect"] += [e for e in link["expect"] if e not in entry["expect"]]
        entry["auth"] = entry["auth"] and link["auth"]
        entry["verified"] = entry["verified"] or link.get("verified")
    return merged


def check_links(links: list[dict[str, Any]], workers: int = 8, retry_delay: float = 2.0) -> list[Result]:
    """Check each distinct URL once; failures first, then by URL."""
    merged = list(_merge(links).values())

    def run(entry: dict[str, Any]) -> Result:
        verdict, reason, got = check_one(entry, retry_delay)
        return Result(
            entry["url"],
            verdict,
            reason,
            got.status,
            got.final_url,
            got.title,
            entry["where"],
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(run, merged))
    return sorted(results, key=lambda r: (r.passed, r.url))


def link_set_hash(links: list[dict[str, Any]]) -> str:
    """Hash of what the checker looks at, so text edits need no re-check."""
    keyed = sorted(
        json.dumps(
            [lk["url"], sorted(lk["expect"]), lk["auth"], lk.get("verified")],
            sort_keys=True,
        )
        for lk in links
    )
    return hashlib.sha256("\n".join(keyed).encode("utf-8")).hexdigest()


def report(links: list[dict[str, Any]], results: list[Result]) -> dict[str, Any]:
    """The JSON written to ``links.json``."""
    return {
        "link_set": link_set_hash(links),
        "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "passed": all(r.passed for r in results),
        "results": [asdict(r) for r in results],
    }


def _date_problem(checked_at: Any, now: dt.datetime) -> str | None:
    """Why the date of a report rules it out, or None if it's recent."""
    try:
        checked = dt.datetime.fromisoformat(str(checked_at))
    except ValueError:
        checked = None
    if checked is None or checked.tzinfo is None:  # a time without a zone can't be compared
        return "the link report has no valid checked_at"
    if checked > now + dt.timedelta(hours=1):  # a future date would never go stale
        return "the link report is dated in the future"
    if now - checked > dt.timedelta(days=MAX_AGE_DAYS):
        return f"the link report is over {MAX_AGE_DAYS} days old"
    return None


def report_problem(saved: Any, links: list[dict[str, Any]], now: dt.datetime) -> str | None:
    """Why a saved report cannot back a build, or None if it can."""
    if not isinstance(saved, dict):
        problem: str | None = "there is no link report"
    elif saved.get("link_set") != link_set_hash(links):
        problem = "links changed since the last check"
    else:
        problem = _date_problem(saved.get("checked_at"), now)
        if not problem and saved.get("passed") is not True:
            problem = "some links failed"
    return f"{problem}; run `clicklist.py links`" if problem else None


def format_line(result: Result) -> str:
    """One human-readable report line."""
    status = str(result.status) if result.status is not None else "---"
    mark = "PASS" if result.passed else "FAIL"
    return f"{mark} {result.verdict:<14} {status:>3}  {result.url}\n       {result.reason}"
