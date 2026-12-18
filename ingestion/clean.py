"""Turn raw agenda HTML into compact text for the model (D-08, D-15).

Generic cleanup only, no per-site selectors: drop scripts, styles, menus and the page's own
header and footer; keep visible text; write each link as `text <absolute URL>` so the model
can copy an event's own URL. Share buttons and contact widgets keep their text, not their URL.
"""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from ingestion.safety import host_of

_DROP_TAGS = ["script", "style", "noscript", "svg", "form", "nav", "iframe"]
_PAGE_CHROME = ["header", "footer"]  # dropped only outside an <article> (event cards keep theirs)
_WIDGET_DOMAINS = (
    "facebook.com",
    "facebook.com.ar",
    "fb.com",
    "fb.me",
    "fb.watch",
    "twitter.com",
    "x.com",
    "whatsapp.com",
    "wa.me",
    "linkedin.com",
    "linkedin.com.ar",
    "lnkd.in",
    "t.me",
    "telegram.me",
    "telegram.org",
)
_WIDGET_SCHEMES = ("mailto", "tel", "javascript")


def is_widget_link(url: str) -> bool:
    """Share buttons, contact links and Cloudflare's email obfuscation: not event pages."""
    parts = urlsplit(url)
    host = host_of(url)
    return (
        parts.scheme in _WIDGET_SCHEMES
        or any(host == domain or host.endswith("." + domain) for domain in _WIDGET_DOMAINS)
        or parts.path.startswith("/cdn-cgi/")
    )


def html_to_text(html: str, base_url: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(_DROP_TAGS):
        tag.decompose()
    for tag in soup(_PAGE_CHROME):
        if tag.find_parent("article") is None:
            tag.decompose()
    for link in soup.find_all("a"):
        href = link.get("href", "")
        text = link.get_text(" ", strip=True)
        try:
            url = urljoin(base_url, href) if href else ""
            widget = bool(url) and is_widget_link(url)
        except ValueError:  # malformed URL (e.g. "http://[x"): keep the text, drop the link
            url, widget = "", True
        if not text:  # image-only links carry nothing the model can use
            link.decompose()
        elif not href or href.startswith("#") or widget:
            link.replace_with(text)
        else:
            link.replace_with(f"{text} <{url}>")
    text = soup.get_text("\n")
    lines = (re.sub(r"\s+", " ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)
