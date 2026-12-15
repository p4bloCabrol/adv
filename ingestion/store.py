"""Event storage. The only module that talks to the database (D-09, D-19).

SQL here must run on SQLite now and on Postgres later (D-19): `INSERT ... ON CONFLICT`,
ISO dates as text, booleans as 0/1.
"""

from __future__ import annotations

import datetime as dt
import logging
import os
import re
import sqlite3
import unicodedata
from pathlib import Path

from ingestion.config import REPO_ROOT
from ingestion.models import Event

log = logging.getLogger("ingestion")

DEFAULT_DB_PATH = REPO_ROOT / "data" / "adonde_vamos.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    dedupe_key   TEXT PRIMARY KEY,
    source       TEXT NOT NULL,
    city         TEXT NOT NULL,
    title        TEXT NOT NULL,
    start_date   TEXT NOT NULL,
    end_date     TEXT,
    start_time   TEXT,
    end_time     TEXT,
    all_day      INTEGER NOT NULL,
    venue        TEXT NOT NULL,
    address      TEXT,
    cost         TEXT NOT NULL,
    price_text   TEXT,
    kid_friendly INTEGER,
    category     TEXT,
    source_url   TEXT NOT NULL,
    first_seen   TEXT NOT NULL,
    last_seen    TEXT NOT NULL
)
"""

UPSERT = """
INSERT INTO events (
    dedupe_key, source, city, title, start_date, end_date, start_time, end_time, all_day,
    venue, address, cost, price_text, kid_friendly, category, source_url, first_seen, last_seen
) VALUES (
    :dedupe_key, :source, :city, :title, :start_date, :end_date, :start_time, :end_time, :all_day,
    :venue, :address, :cost, :price_text, :kid_friendly, :category, :source_url, :seen, :seen
)
ON CONFLICT (dedupe_key) DO UPDATE SET
    title = excluded.title, end_date = excluded.end_date, start_time = excluded.start_time,
    end_time = excluded.end_time, all_day = excluded.all_day, venue = excluded.venue,
    address = excluded.address, cost = excluded.cost, price_text = excluded.price_text,
    kid_friendly = excluded.kid_friendly, category = excluded.category,
    source_url = excluded.source_url, last_seen = excluded.last_seen
"""


def normalize(text: str) -> str:
    """Lowercase, no accents, no punctuation: 'Diseña Santa Fe!' -> 'disena santa fe'."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", ascii_text.lower()).strip()


def dedupe_key(event: Event, city: str) -> str:
    """Same city, day, start time and title: the same event, whichever page it came from.

    The start time is part of the key because one show can have several functions the same
    day ("a las 17, 19 y 21 horas"): those are separate events, not duplicates.
    """
    start_time = event.start_time.isoformat(timespec="minutes") if event.start_time else ""
    return _key(city, event.start_date.isoformat(), start_time, event.title)


def _key(city: str, start_date: str, start_time: str, title: str) -> str:
    """The one place the key format lives: dedupe_key and the migration both use it."""
    return f"{city}|{start_date}|{start_time}|{normalize(title)}"


def connect(path: str | None = None, *, across_threads: bool = False) -> sqlite3.Connection:
    """Open the database (`:memory:` for tests), make sure the schema exists, migrate old rows.

    `across_threads` lets other threads use the connection: the agent runs its tools in a
    thread pool. Safe because this sqlite3 build is serialized (sqlite3.threadsafety == 3).
    """
    path = path or os.environ.get("ADV_DB_PATH") or str(DEFAULT_DB_PATH)
    if path != ":memory:":
        if not Path(path).is_absolute():  # relative settings mean "relative to the repo"
            path = str(REPO_ROOT / path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    if across_threads and sqlite3.threadsafety != 3:
        raise RuntimeError("this sqlite3 build can't share a connection across threads")
    connection = sqlite3.connect(path, check_same_thread=not across_threads)
    connection.row_factory = sqlite3.Row
    connection.execute(SCHEMA)
    if moved := migrate_dedupe_keys(connection):
        log.info("%s rows saved with the old dedupe key were migrated", moved)
    return connection


def migrate_dedupe_keys(connection: sqlite3.Connection) -> int:
    """Move rows saved with the old key (city|date|title, before start time was added).

    If today's pass already saved the same event with the new key, the two rows are merged:
    the new row stays and keeps the earliest first_seen. Returns how many old-key rows were
    handled (renamed or merged). Runs on every connect; old keys are found in SQL that stays
    portable to Postgres (D-19): they have two "|", new ones three.
    """
    old_rows = [
        row
        for row in connection.execute(
            "SELECT dedupe_key, city, start_date, start_time, title, first_seen FROM events "
            "WHERE dedupe_key NOT LIKE '%|%|%|%'"
        )
        if row["dedupe_key"].count("|") == 2
    ]
    with connection:
        for row in old_rows:
            new_key = _key(row["city"], row["start_date"], row["start_time"] or "", row["title"])
            params = {"old": row["dedupe_key"], "new": new_key, "first_seen": row["first_seen"]}
            exists = connection.execute(
                "SELECT 1 FROM events WHERE dedupe_key = :new", params
            ).fetchone()
            if exists:
                connection.execute(
                    "UPDATE events SET first_seen = :first_seen "
                    "WHERE dedupe_key = :new AND first_seen > :first_seen",
                    params,
                )
                connection.execute("DELETE FROM events WHERE dedupe_key = :old", params)
            else:
                connection.execute(
                    "UPDATE events SET dedupe_key = :new WHERE dedupe_key = :old", params
                )
    return len(old_rows)


def _optional_bool(value: bool | None) -> int | None:
    return None if value is None else int(value)


def save_events(
    connection: sqlite3.Connection, events: list[Event], source: str, city: str, seen: dt.datetime
) -> int:
    """Insert new events and refresh known ones. Returns how many rows were written."""
    rows = [
        {
            "dedupe_key": dedupe_key(event, city),
            "source": source,
            "city": city,
            "title": event.title,
            "start_date": event.start_date.isoformat(),
            "end_date": event.end_date.isoformat() if event.end_date else None,
            "start_time": event.start_time.isoformat(timespec="minutes")
            if event.start_time
            else None,
            "end_time": event.end_time.isoformat(timespec="minutes") if event.end_time else None,
            "all_day": int(event.all_day),
            "venue": event.venue,
            "address": event.address,
            "cost": event.cost.value,
            "price_text": event.price_text,
            "kid_friendly": _optional_bool(event.kid_friendly),
            "category": event.category,
            "source_url": event.source_url,
            "seen": seen.isoformat(timespec="seconds"),
        }
        for event in events
    ]
    with connection:
        connection.executemany(UPSERT, rows)
    return len(rows)


def count_events(connection: sqlite3.Connection, source: str | None = None) -> int:
    if source is None:
        return connection.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    return connection.execute(
        "SELECT COUNT(*) FROM events WHERE source = :source", {"source": source}
    ).fetchone()[0]


def find_events(
    connection: sqlite3.Connection,
    date_from: str,
    date_to: str,
    city: str | None = None,
    kid_friendly: bool | None = None,
    free_only: bool = False,
) -> list[dict]:
    """Events overlapping [date_from, date_to] (YYYY-MM-DD), in date and time order.

    An event with no kid_friendly value counts as possibly kid-friendly. free_only keeps free
    and pay-what-you-want events. The row's dedupe_key is returned as event_id.
    """
    sql = """
        SELECT dedupe_key AS event_id, city, title, start_date, end_date, start_time, end_time,
               all_day, venue, address, cost, price_text, kid_friendly, category, source_url
        FROM events
        WHERE start_date <= :date_to AND COALESCE(end_date, start_date) >= :date_from
    """
    params: dict = {"date_from": date_from, "date_to": date_to}
    if city is not None:
        sql += " AND city = :city"
        params["city"] = city
    if kid_friendly is not None:
        sql += " AND (kid_friendly IS NULL OR kid_friendly = :kid_friendly)"
        params["kid_friendly"] = int(kid_friendly)
    if free_only:
        sql += " AND cost IN ('free', 'pay_what_you_want')"
    sql += " ORDER BY start_date, start_time"
    events = []
    for row in connection.execute(sql, params):
        event = dict(row)
        event["all_day"] = bool(event["all_day"])
        if event["kid_friendly"] is not None:
            event["kid_friendly"] = bool(event["kid_friendly"])
        events.append(event)
    return events
