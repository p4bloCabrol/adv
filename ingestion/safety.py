"""Checks on what the model returns before anything is stored or shown (D-21).

The model reads text from websites, and that text may be crafted to steer it (D-18). So its
output is treated as untrusted input:
- `source_url` must be https and on the source's own host. It is shown to users as "the
  source" (D-06), so a `javascript:` URL or a phishing link must never get through.
- Free-text fields have a maximum length, so a page can't push huge text into the database
  or the UI.
"""

from __future__ import annotations

import logging
from urllib.parse import urlsplit

from ingestion.models import Event

log = logging.getLogger(__name__)

MAX_LENGTHS = {
    "title": 300,
    "venue": 200,
    "address": 300,
    "price_text": 300,
    "category": 100,
    "source_url": 2000,
}


def has_url_tricks(url: str) -> bool:
    """Characters that make parsers disagree on the host.

    `https://evil.com\\@site.gov.ar/x` reads as site.gov.ar to Python's urlsplit, but a browser
    treats the backslash as a slash and opens evil.com. A real event URL needs none of these.
    """
    return any(c in url for c in "\\@") or any(c.isspace() or ord(c) < 32 for c in url)


def host_of(url: str) -> str:
    """The URL's host, lowercase; empty if it has none."""
    return (urlsplit(url).hostname or "").lower()


def is_safe_source_url(url: str, host: str) -> bool:
    """A plain https URL on `host`, on the default port (D-21). The one rule for every URL
    the crawler follows, fetches or stores (found in the stage 6 audit: two copies of it
    skipped the port)."""
    if has_url_tricks(url):
        return False
    try:
        parts = urlsplit(url)
        port = parts.port  # raises for a port that isn't a number
    except ValueError:
        return False
    # The default port only: https://host:8443/ is another service on the same host, and
    # this URL is shown to users as the event's source (found in review).
    return (
        parts.scheme == "https"
        and (parts.hostname or "").lower() == host.lower()
        and port in (None, 443)
    )


def cap_lengths(event: Event) -> Event:
    """Cut free-text fields that are longer than MAX_LENGTHS (with an ellipsis)."""
    updates = {}
    for name, limit in MAX_LENGTHS.items():
        value = getattr(event, name)
        if isinstance(value, str) and len(value) > limit:
            updates[name] = value[: limit - 1] + "…"
    return event.model_copy(update=updates) if updates else event


def safe_events(events: list[Event], host: str) -> tuple[list[Event], int]:
    """The events that pass the checks, lengths capped, and how many were rejected."""
    kept, rejected = [], 0
    for event in events:
        if len(event.source_url) > MAX_LENGTHS["source_url"] or not is_safe_source_url(
            event.source_url, host
        ):
            log.warning(
                "rejected event %r: unsafe source_url %r", event.title[:80], event.source_url[:200]
            )
            rejected += 1
            continue
        kept.append(cap_lengths(event))
    return kept, rejected
