"""Polite and defensive HTTP fetching for the crawlers (D-14, D-21).

Polite: every pass checks robots.txt and its content signals before any page is requested,
identifies itself with a user agent that points to the repo, and waits between requests.

Defensive: the crawler never leaves the source's host (redirects are followed by hand and
checked before each hop), never reads more than a size cap (the body is streamed and cut),
and only accepts HTML pages. Nothing from a page is ever executed: no browser, no JavaScript.
"""

from __future__ import annotations

import time
import urllib.robotparser
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

import httpx

from ingestion.safety import has_url_tricks

USER_AGENT = "adonde-vamos-bot/0.1 (+https://github.com/p4bloCabrol/adv)"
REQUEST_PAUSE_SECONDS = 2.0
TIMEOUT_SECONDS = 30.0
MAX_PAGE_BYTES = 5 * 1024 * 1024
MAX_ROBOTS_BYTES = 512 * 1024  # RFC 9309 asks crawlers to read at least 500 KiB
MAX_REDIRECTS = 5
MAX_RESPONSE_SECONDS = 60.0  # whole response; httpx's timeout is per read, not per response


class CrawlNotAllowed(Exception):
    """The site's robots.txt or content signals do not allow this crawl."""


class RobotsUnreachable(CrawlNotAllowed):
    """robots.txt could not be read (network error): we can't know the rules, so we don't crawl."""


def _looks_like_html(content_type: str, text: str) -> bool:
    """HTML by its declared type or, when no type is declared, by how the body starts."""
    if content_type:
        return "html" in content_type
    start = text.lstrip()[:15].lower()
    return start.startswith(("<!doctype html", "<html"))


class UnsafeResponse(CrawlNotAllowed):
    """A response we refuse to read: off-site redirect, too large, or not an HTML page."""


@dataclass
class Fetched:
    status: int
    url: str
    content_type: str
    text: str


def parse_content_signals(robots_txt: str) -> dict[str, str]:
    """Read `Content-Signal:` lines from a robots.txt file.

    Example line: `Content-Signal: search=yes, ai-input=no, ai-train=no`.
    Comment lines are ignored. Returns e.g. {"search": "yes", "ai-input": "no"}.
    """
    signals: dict[str, str] = {}
    for raw_line in robots_txt.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        name, sep, value = line.partition(":")
        if not sep or name.strip().lower() != "content-signal":
            continue
        for pair in value.split(","):
            key, eq, setting = pair.partition("=")
            if eq:
                signals[key.strip().lower()] = setting.strip().lower()
    return signals


def ai_input_allowed(signals: dict[str, str]) -> bool:
    """We feed page text to a model to answer users: that is the `ai-input` use.

    Allowed unless the site sets `ai-input=no`. We never train models, so `ai-train`
    does not apply to us.
    """
    return signals.get("ai-input", "yes") != "no"


@dataclass
class PoliteClient:
    """An HTTP client for one site: checks permissions once, then fetches politely."""

    base_url: str
    client: httpx.Client = field(
        default_factory=lambda: httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT_SECONDS,
            follow_redirects=False,  # followed by hand in _get, checking the host of each hop
        )
    )
    pause_seconds: float = REQUEST_PAUSE_SECONDS
    _robots: urllib.robotparser.RobotFileParser | None = None
    _last_request_at: float = 0.0

    def check_permissions(self) -> dict[str, str]:
        """Read robots.txt and its content signals. Raises CrawlNotAllowed if we must stop."""
        robots_url = f"{self._origin()}/robots.txt"
        try:
            response = self._get(robots_url, MAX_ROBOTS_BYTES, truncate=True)
        except httpx.HTTPError as error:
            raise RobotsUnreachable(f"network error reading {robots_url}: {error}") from error
        # RFC 9309: 5xx means "assume everything is disallowed"; 401/403 are treated the same
        # way by Python's own RobotFileParser, and 429 (too many requests) like a 5xx.
        # Any other 4xx means there is no robots.txt. A 3xx still here (no Location, or a
        # 304) means the rules could not be read: stop, as for a 5xx (D-21 fails closed).
        status = response.status
        if status in (401, 403, 429) or 300 <= status < 400 or status >= 500:
            raise CrawlNotAllowed(f"{robots_url} answered {status}: not crawling")
        robots_txt = response.text if status == 200 else ""

        parser = urllib.robotparser.RobotFileParser()
        parser.parse(robots_txt.splitlines())
        self._robots = parser

        signals = parse_content_signals(robots_txt)
        if not ai_input_allowed(signals):
            raise CrawlNotAllowed(f"{robots_url} sets ai-input=no")
        return signals

    def fetch(self, url: str) -> str:
        """Fetch one page and return its HTML. Call check_permissions() first."""
        if self._robots is None:
            raise RuntimeError("call check_permissions() before fetch()")
        if not self._robots.can_fetch(USER_AGENT, url):
            raise CrawlNotAllowed(f"robots.txt disallows {url}")
        response = self._get(url, MAX_PAGE_BYTES)
        if not 200 <= response.status < 300:  # a 3xx without Location, 304, 4xx, 5xx
            request = httpx.Request("GET", response.url)
            raise httpx.HTTPStatusError(
                f"{response.status} for {response.url}",
                request=request,
                response=httpx.Response(response.status, request=request),
            )
        if not _looks_like_html(response.content_type, response.text):
            raise UnsafeResponse(
                f"{url} is not an HTML page ({response.content_type or 'no type'})"
            )
        return response.text

    @property
    def host(self) -> str:
        return (urlsplit(self.base_url).hostname or "").lower()

    def _get(self, url: str, max_bytes: int, truncate: bool = False) -> Fetched:
        """GET within the source's host, following up to MAX_REDIRECTS redirects by hand.

        Every hop must be https on the source's host and, once robots.txt is read, allowed
        by it. `truncate` cuts an oversized body instead of refusing it (for robots.txt).
        """
        for hop in range(MAX_REDIRECTS + 1):
            parts = urlsplit(url)
            if (
                parts.scheme != "https"
                or (parts.hostname or "").lower() != self.host
                or has_url_tricks(url)
            ):
                raise UnsafeResponse(f"{url} is not a plain https URL on {self.host}")
            if hop and self._robots is not None and not self._robots.can_fetch(USER_AGENT, url):
                raise CrawlNotAllowed(f"robots.txt disallows {url} (reached by a redirect)")
            fetched, location = self._get_once(url, max_bytes, truncate)
            if location is None:
                return fetched
            url = urljoin(url, location)
        raise UnsafeResponse(f"more than {MAX_REDIRECTS} redirects from {url}")

    def _get_once(
        self, url: str, max_bytes: int, truncate: bool = False
    ) -> tuple[Fetched, str | None]:
        wait = self.pause_seconds - (time.monotonic() - self._last_request_at)
        if self._last_request_at and wait > 0:
            time.sleep(wait)
        try:
            with self.client.stream("GET", url) as response:
                content_type = response.headers.get("content-type", "").lower()
                location = response.headers.get("location")
                if response.is_redirect and location:
                    return Fetched(response.status_code, url, content_type, ""), location
                # A 3xx without Location (or a 304) is not followed: fetch() reports it as a
                # failure, since only 2xx counts as a page.
                declared = response.headers.get("content-length", "")
                if declared.isdigit() and int(declared) > max_bytes and not truncate:
                    raise UnsafeResponse(f"{url} declares {declared} bytes (cap {max_bytes})")
                body = bytearray()
                started = time.monotonic()
                for chunk in response.iter_bytes():
                    if time.monotonic() - started > MAX_RESPONSE_SECONDS:  # slow-drip server
                        raise UnsafeResponse(f"{url} took more than {MAX_RESPONSE_SECONDS:.0f} s")
                    body += chunk
                    if len(body) > max_bytes:  # also catches a missing or lying content-length
                        if truncate:  # RFC 9309: parse the first 500 KiB, ignore the rest
                            del body[max_bytes:]
                            break
                        raise UnsafeResponse(f"{url} is larger than {max_bytes} bytes")
                text = bytes(body).decode(response.encoding or "utf-8", errors="replace")
                return Fetched(response.status_code, url, content_type, text), None
        finally:
            self._last_request_at = time.monotonic()

    def _origin(self) -> str:
        parts = urlsplit(self.base_url)
        return f"{parts.scheme}://{parts.netloc}"
