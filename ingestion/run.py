"""Daily ingestion pass: `uv run python -m ingestion.run` (D-07, D-14).

For each source: check permissions, walk the pages, store the raw HTML (D-08), extract
events with the model, fix years, save to the database. A source that yields zero
events raises an alert and makes the command exit with an error (D-08).
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ingestion import store
from ingestion.clean import html_to_text
from ingestion.config import load_env
from ingestion.dates import LOCAL_TZ
from ingestion.extract import StructuredModel, default_model, extract_events
from ingestion.fetch import CrawlNotAllowed, PoliteClient
from ingestion.sources import SOURCES, Source, walk

log = logging.getLogger("ingestion")
RAW_DIR = Path("data/raw")


@dataclass
class SourceResult:
    source: str
    pages: int
    events: int
    error: str | None = None


def run_source(
    source: Source,
    fetch: Callable[[str], str],
    model: StructuredModel,
    connection,
    now: dt.datetime,
    raw_dir: Path | None = RAW_DIR,
) -> SourceResult:
    pages = walk(source, fetch)
    events = []
    folder = raw_dir / now.date().isoformat() / source.name if raw_dir is not None else None
    if folder is not None:
        folder.mkdir(parents=True, exist_ok=True)
        manifest = {f"{index:03d}.html": page.url for index, page in enumerate(pages)}
        (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    for index, page in enumerate(pages):
        if folder is not None:
            (folder / f"{index:03d}.html").write_text(page.html, encoding="utf-8")
        text = html_to_text(page.html, page.url)
        events += extract_events(model, text, page.url, source.city, now.date())
    store.save_events(connection, events, source.name, source.city.value, now)
    return SourceResult(source.name, len(pages), len(events))


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    load_env()
    now = dt.datetime.now(LOCAL_TZ)
    model = default_model()
    connection = store.connect()
    results = []
    for source in SOURCES:
        client = PoliteClient(source.start_url)
        try:
            client.check_permissions()
            results.append(run_source(source, client.fetch, model, connection, now))
        except CrawlNotAllowed as error:
            results.append(SourceResult(source.name, 0, 0, f"not allowed: {error}"))
        except Exception as error:  # one broken source must not stop the other
            log.exception("source %s failed", source.name)
            results.append(SourceResult(source.name, 0, 0, repr(error)))

    failed = False
    for result in results:
        if result.error or result.events == 0:
            failed = True
            log.error("ALERT %s: %s pages, %s events, %s",
                      result.source, result.pages, result.events, result.error or "zero events")
        else:
            log.info("%s: %s pages, %s events", result.source, result.pages, result.events)
    log.info("database now holds %s events", store.count_events(connection))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
