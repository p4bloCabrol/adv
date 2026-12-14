"""The two event sources (D-14) and how to walk them.

Pages are discovered by URL patterns found in links, not by CSS selectors (D-08):
- Santa Fe: the listing pages hold every field, so the model reads the listing pages.
- Paraná: the listing only links to events; the model reads each event's detail page.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ingestion.models import City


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


SANTA_FE = Source(
    name="santa_fe_municipal",
    city=City.SANTA_FE,
    start_url="https://agenda.santafeciudad.gov.ar/eventos/",
    page_pattern=re.compile(r"/eventos/\?pno=\d+$"),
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
    """Absolute URLs of every link matching `pattern`, deduplicated, in page order."""
    soup = BeautifulSoup(html, "html.parser")
    seen: dict[str, None] = {}
    for link in soup.find_all("a", href=True):
        url = urljoin(base_url, link["href"])
        if pattern.search(url):
            seen.setdefault(url, None)
    return list(seen)


@dataclass
class Page:
    url: str
    html: str


def walk(source: Source, fetch: Callable[[str], str]) -> list[Page]:
    """Fetch every page the model has to read for one source.

    Follows pagination up to `max_pages`. For sources with detail pages, returns the
    detail pages; otherwise the listing pages.
    """
    listing: list[Page] = []
    queue, seen = [source.start_url], {source.start_url}
    while queue and len(listing) < source.max_pages:
        url = queue.pop(0)
        page = Page(url, fetch(url))
        listing.append(page)
        for next_url in links_matching(page.html, url, source.page_pattern):
            if next_url not in seen:
                seen.add(next_url)
                queue.append(next_url)

    if source.detail_pattern is None:
        return listing

    detail_urls: dict[str, None] = {}
    for page in listing:
        for url in links_matching(page.html, page.url, source.detail_pattern):
            detail_urls.setdefault(url, None)
    return [Page(url, fetch(url)) for url in detail_urls]
