"""Polite HTTP fetching for the crawlers (D-14).

Every pass checks robots.txt and its content signals before any page is requested,
identifies itself with a user agent that points to the repo, and waits between requests.
"""

from __future__ import annotations

import time
import urllib.robotparser
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import httpx

USER_AGENT = "adonde-vamos-bot/0.1 (+https://github.com/p4bloCabrol/adv)"
REQUEST_PAUSE_SECONDS = 2.0
TIMEOUT_SECONDS = 30.0


class CrawlNotAllowed(Exception):
    """The site's robots.txt or content signals do not allow this crawl."""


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
    client: httpx.Client = field(default_factory=lambda: httpx.Client(
        headers={"User-Agent": USER_AGENT},
        timeout=TIMEOUT_SECONDS,
        follow_redirects=True,
    ))
    pause_seconds: float = REQUEST_PAUSE_SECONDS
    _robots: urllib.robotparser.RobotFileParser | None = None
    _last_request_at: float = 0.0

    def check_permissions(self) -> dict[str, str]:
        """Read robots.txt and its content signals. Raises CrawlNotAllowed if we must stop."""
        robots_url = f"{self._origin()}/robots.txt"
        response = self._get(robots_url)
        robots_txt = response.text if response.status_code == 200 else ""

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
        response = self._get(url)
        response.raise_for_status()
        return response.text

    def _get(self, url: str) -> httpx.Response:
        wait = self.pause_seconds - (time.monotonic() - self._last_request_at)
        if self._last_request_at and wait > 0:
            time.sleep(wait)
        try:
            return self.client.get(url)
        finally:
            self._last_request_at = time.monotonic()

    def _origin(self) -> str:
        parts = urlsplit(self.base_url)
        return f"{parts.scheme}://{parts.netloc}"
