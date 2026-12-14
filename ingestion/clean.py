"""Turn raw agenda HTML into compact text for the model (D-08, D-15).

Generic cleanup only, no per-site selectors: drop scripts, styles, menus, headers and
footers; keep visible text; write each link as `text <absolute URL>` so the model can
copy an event's own URL.
"""

from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

_DROP_TAGS = ["script", "style", "noscript", "svg", "form", "header", "footer", "nav", "iframe"]
_SHARE_HOSTS = (
    "facebook.", "twitter.", "x.com", "whatsapp.", "wa.me", "linkedin.", "t.me", "telegram.",
    "mailto:", "tel:", "/cdn-cgi/",
)


def html_to_text(html: str, base_url: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(_DROP_TAGS):
        tag.decompose()
    for link in soup.find_all("a"):
        href = link.get("href", "")
        text = link.get_text(" ", strip=True)
        if not text:  # image-only links carry nothing the model can use
            link.decompose()
        elif not href or href.startswith("#") or any(host in href for host in _SHARE_HOSTS):
            link.replace_with(text)
        else:
            link.replace_with(f"{text} <{urljoin(base_url, href)}>")
    text = soup.get_text("\n")
    lines = (re.sub(r"\s+", " ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)
