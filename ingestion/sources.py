"""The two event sources (D-14) and how to walk them.

Pages are discovered by URL patterns found in links, not by CSS selectors (D-08). In both
sources the listing pages only lead to the events: the model reads each event's detail page,
the only place with the address (D-23).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup

from ingestion.fetch import CrawlNotAllowed
from ingestion.models import City
from ingestion.safety import has_url_tricks

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Source:
    name: str
    city: City
    start_url: str
    page_pattern: re.Pattern[str]
    """Links to more listing pages (pagination)."""
    detail_pattern: re.Pattern[str] | None = None
    """Links to one event's page. None when the listing itself is what the model reads."""
    max_pages: int = 10
    max_details: int = 60
    """Event pages read per pass at most; the rest are logged, not counted as lost."""

    @property
    def host(self) -> str:
        """The only host this source may be crawled on or link to (D-21)."""
        return (urlsplit(self.start_url).hostname or "").lower()


SANTA_FE = Source(
    name="santa_fe_municipal",
    city=City.SANTA_FE,
    start_url="https://agenda.santafeciudad.gov.ar/eventos/",
    page_pattern=re.compile(r"/eventos/\?pno=\d+$"),
    # The listing has no address; each event's page does (D-23 amends D-14).
    detail_pattern=re.compile(r"/evento/[\w-]+/?$"),
)

PARANA = Source(
    name="parana_municipal",
    city=City.PARANA,
    start_url="https://www.parana.gob.ar/agenda",
    page_pattern=re.compile(r"/agenda\?page=\d+$"),
    detail_pattern=re.compile(r"/landingsagenda/[\w-]+/?$"),
)

SOURCES = [SANTA_FE, PARANA]


def links_matching(html: str, base_url: str, pattern: re.Pattern[str]) -> list[str]:
    """Absolute URLs of every link matching `pattern`, deduplicated, in page order.

    Only https links on the same host as `base_url` count: a link to another site whose path
    happens to match (e.g. https://other.example/landingsagenda/x) is never followed (D-21).
    """
    soup = BeautifulSoup(html, "html.parser")
    host = (urlsplit(base_url).hostname or "").lower()
    seen: dict[str, None] = {}
    for link in soup.find_all("a", href=True):
        try:
            url = urljoin(base_url, link["href"])
            parts = urlsplit(url)
        except ValueError:  # malformed href
            continue
        same_site = (
            parts.scheme == "https"
            and (parts.hostname or "").lower() == host
            and not has_url_tricks(url)
        )
        if same_site and pattern.search(url):
            seen.setdefault(url, None)
    return list(seen)


@dataclass
class Page:
    url: str
    html: str


def _fetch_or_skip(
    fetch: Callable[[str], str], url: str, on_skip: Callable[[str], None]
) -> Page | None:
    """One page that fails (404, timeout, disallowed) is skipped; the rest of the pass goes on."""
    try:
        return Page(url, fetch(url))
    except (httpx.HTTPError, CrawlNotAllowed) as error:
        log.warning("skipping %s: %s", url, error)
        on_skip(url)
        return None


def walk(
    source: Source,
    fetch: Callable[[str], str],
    on_skip: Callable[[str], None] = lambda url: None,
) -> list[Page]:
    """Fetch every page the model has to read for one source.

    Follows pagination up to `max_pages`. For sources with detail pages, returns the
    detail pages; otherwise the listing pages. If the start page fails, the error is
    raised (the source can't run); any other failing page is skipped and reported to
    `on_skip`, and so is every page left unvisited when too many pages failed.
    """
    listing = [Page(source.start_url, fetch(source.start_url))]
    queue, seen = [], {source.start_url}
    failures = 0
    while len(listing) < source.max_pages:
        for next_url in links_matching(listing[-1].html, listing[-1].url, source.page_pattern):
            if next_url not in seen:
                seen.add(next_url)
                queue.append(next_url)
        page = None
        while queue and page is None and failures < source.max_pages:
            page = _fetch_or_skip(fetch, queue.pop(0), on_skip)
            failures += page is None
        if page is None:
            for url in queue:  # too many failures: what is left is lost too, and counted
                on_skip(url)
            break
        listing.append(page)

    if source.detail_pattern is None:
        return listing

    detail_urls: dict[str, None] = {}
    for page in listing:
        for url in links_matching(page.html, page.url, source.detail_pattern):
            detail_urls.setdefault(url, None)
    details: list[Page] = []
    # A cap on event pages: each one is a request to the site and a paid model call, so a
    # listing that suddenly links hundreds can't run up either (found in review).
    remaining = list(detail_urls)[: source.max_details]
    if len(detail_urls) > source.max_details:
        # Logged, not reported as lost: they weren't failures, and the "pages lost" alert
        # must keep meaning the site is failing (found in review).
        log.warning(
            "%s: %s event pages over the cap of %s were not read",
            source.name,
            len(detail_urls) - source.max_details,
            source.max_details,
        )
    while remaining and failures < source.max_pages:
        page = _fetch_or_skip(fetch, remaining.pop(0), on_skip)
        if page is None:
            failures += 1
        else:
            details.append(page)
    for url in remaining:  # the site keeps failing: stop hammering it, count the rest as lost
        on_skip(url)
    return details
