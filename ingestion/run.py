"""Daily ingestion pass: `uv run python -m ingestion.run` (D-07, D-14).

For each source: check permissions, walk the pages, store the raw HTML (D-08), extract
events with the model, fix years, save to the database.

One visit per site per day (D-14): `visited.json` is written in the day's raw folder before
the first request. Any later run that day skips the source, even if the visit failed. The
alert says what went wrong; visiting again the same day is a deliberate `--force`.

Alerts (exit code 1): a source with zero events (D-08), a source that could not run, or a
source that lost half or more of its pages (failed to download or to extract).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ingestion import store
from ingestion.clean import html_to_text
from ingestion.config import REPO_ROOT, load_env
from ingestion.dates import LOCAL_TZ
from ingestion.extract import StructuredModel, default_model, extract_page
from ingestion.fetch import CrawlNotAllowed, PoliteClient
from ingestion.safety import safe_events
from ingestion.sources import SOURCES, Source, walk

log = logging.getLogger("ingestion")
RAW_DIR = REPO_ROOT / "data" / "raw"
VISITED_MARKER = "visited.json"
MANIFEST = "manifest.json"
LOST_ALERT_SHARE = 0.5


@dataclass
class SourceResult:
    source: str
    pages: int
    events: int
    skipped: int = 0  # pages lost while downloading (failed, or left unvisited)
    failed: int = 0  # pages whose extraction failed
    rejected: int = 0  # events dropped by the safety checks (D-21)
    error: str | None = None

    def alert(self) -> str | None:
        if self.error:
            return self.error
        if self.events == 0:
            return "zero events"
        lost = self.skipped + self.failed
        attempted = self.pages + self.skipped
        if attempted and lost / attempted >= LOST_ALERT_SHARE:
            return f"{lost} of {attempted} pages lost"
        return None


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def visited_today(source: Source, day: dt.date, raw_dir: Path | None = None) -> bool:
    """D-14: this site was already visited today, whether or not the visit went well.

    A folder counts if it has the visit marker, or a manifest (passes before the marker existed).
    """
    day_dir = (raw_dir or RAW_DIR) / day.isoformat()
    folders = [day_dir / source.name, *day_dir.glob(f"{source.name}-run*")]
    return any((f / VISITED_MARKER).exists() or (f / MANIFEST).exists() for f in folders)


def new_run_folder(raw_dir: Path, day: dt.date, source: Source) -> Path:
    """<day>/<source>, then <source>-run2... so a forced visit never mixes files."""
    folder = raw_dir / day.isoformat() / source.name
    run = 2
    while folder.exists():
        folder = raw_dir / day.isoformat() / f"{source.name}-run{run}"
        run += 1
    return folder


def start_visit(source: Source, now: dt.datetime, raw_dir: Path | None = None) -> Path:
    """Record today's visit before the first request to the site, robots.txt included (D-14)."""
    folder = new_run_folder(raw_dir or RAW_DIR, now.date(), source)
    folder.mkdir(parents=True)
    _write_json(folder / VISITED_MARKER, {"started": now.isoformat()})
    return folder


def run_source(
    source: Source,
    fetch: Callable[[str], str],
    model: StructuredModel,
    connection,
    now: dt.datetime,
    raw_dir: Path | None = None,
    folder: Path | None = None,
) -> SourceResult:
    """Visit one source, save its raw pages, extract and store its events.

    `folder` is today's visit folder if main() already opened it (before reading robots.txt).
    """
    folder = folder or start_visit(source, now, raw_dir)

    lost: list[str] = []
    pages = walk(source, fetch, on_skip=lost.append)
    for index, page in enumerate(pages):
        (folder / f"{index:03d}.html").write_text(page.html, encoding="utf-8")
    # The manifest goes last, so it never points at a file that wasn't written.
    _write_json(folder / MANIFEST, {f"{i:03d}.html": page.url for i, page in enumerate(pages)})

    events, failed, rejected = [], 0, 0
    for page in pages:
        text = html_to_text(page.html, page.url)
        found = extract_page(model, text, page.url, source.city, now.date())
        if found is None:
            failed += 1
            continue
        kept, dropped = safe_events(found, source.host)
        events += kept
        rejected += dropped
    store.save_events(connection, events, source.name, source.city.value, now)
    _write_json(folder / VISITED_MARKER, {"started": now.isoformat(), "lost": lost})
    return SourceResult(source.name, len(pages), len(events), len(lost), failed, rejected)


def main(
    argv: list[str] | None = None,
    client_factory: Callable[[str], PoliteClient] = PoliteClient,
    model_factory: Callable[[], StructuredModel] = default_model,
) -> int:
    parser = argparse.ArgumentParser(description="Daily ingestion pass (D-07, D-14).")
    parser.add_argument(
        "--force",
        action="store_true",
        help="visit again sites already visited today (breaks D-14: on purpose only)",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    load_env()
    now = dt.datetime.now(LOCAL_TZ)

    pending = []
    for source in SOURCES:
        if not args.force and visited_today(source, now.date()):
            log.info(
                "%s: already visited today, skipped (D-14; --force to visit again)", source.name
            )
        else:
            pending.append(source)
    if not pending:
        return 0

    model = model_factory()
    connection = store.connect()
    results = []
    for source in pending:
        try:
            folder = start_visit(source, now)  # before robots.txt: that is a request too
            client = client_factory(source.start_url)
            client.check_permissions()
            result = run_source(source, client.fetch, model, connection, now, folder=folder)
        except CrawlNotAllowed as error:
            result = SourceResult(source.name, 0, 0, error=f"crawl stopped: {error}")
        except Exception as error:  # one broken source must not stop the other
            log.exception("source %s failed", source.name)
            result = SourceResult(source.name, 0, 0, error=repr(error))
        results.append(result)

    failed = False
    for r in results:
        summary = f"{r.pages} pages, {r.skipped} not downloaded, {r.failed} not extracted"
        summary += f", {r.events} events, {r.rejected} rejected as unsafe"
        if (reason := r.alert()) is not None:
            failed = True
            log.error("ALERT %s: %s: %s", r.source, summary, reason)
        else:
            log.info("%s: %s", r.source, summary)
    log.info("database now holds %s events", store.count_events(connection))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
