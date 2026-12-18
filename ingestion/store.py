"""Event storage. The only module that talks to the database (D-09, D-19).

SQL here must run on SQLite now and on Postgres later (D-19): `INSERT ... ON CONFLICT`,
ISO dates as text, booleans as 0/1.
"""

from __future__ import annotations

import datetime as dt
import json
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

# The API's tables (D-24, D-25). Plain SQL that also runs on Postgres (D-19).
API_SCHEMA = [
    """
CREATE TABLE IF NOT EXISTS sessions (
    id          TEXT PRIMARY KEY,
    device_id   TEXT NOT NULL,
    created_at  TEXT NOT NULL
)
""",
    """
CREATE TABLE IF NOT EXISTS messages (
    session_id  TEXT NOT NULL,
    turn        INTEGER NOT NULL,
    role        TEXT NOT NULL,
    content     TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    PRIMARY KEY (session_id, turn)
)
""",
    """
CREATE TABLE IF NOT EXISTS usage (
    who       TEXT NOT NULL,
    day       TEXT NOT NULL,
    messages  INTEGER NOT NULL,
    plans     INTEGER NOT NULL,
    PRIMARY KEY (who, day)
)
""",
    """
CREATE TABLE IF NOT EXISTS outings (
    id          TEXT PRIMARY KEY,
    device_id   TEXT NOT NULL,
    session_id  TEXT NOT NULL,
    day         TEXT,
    title       TEXT NOT NULL,
    steps       TEXT NOT NULL,
    chosen_at   TEXT NOT NULL
)
""",
    """
CREATE TABLE IF NOT EXISTS outing_results (
    outing_id             TEXT PRIMARY KEY,
    result                TEXT NOT NULL,
    aspects               TEXT NOT NULL DEFAULT '{}',
    spend_per_person_ars  INTEGER,
    logged_at             TEXT NOT NULL
)
""",
]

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


def hhmm(value: dt.time | None) -> str | None:
    """A time as HH:MM, the way it is stored; None stays None."""
    return value.isoformat(timespec="minutes") if value else None


def dedupe_key(event: Event, city: str) -> str:
    """Same city, day, start time and title: the same event, whichever page it came from.

    The start time is part of the key because one show can have several functions the same
    day ("a las 17, 19 y 21 horas"): those are separate events, not duplicates.
    """
    start_time = hhmm(event.start_time) or ""
    return _key(city, event.start_date.isoformat(), start_time, event.title)


def _key(city: str, start_date: str, start_time: str, title: str) -> str:
    """The one place the key format lives: dedupe_key and the migration both use it."""
    return f"{city}|{start_date}|{start_time}|{normalize(title)}"


def connect(path: str | None = None, *, across_threads: bool = False) -> sqlite3.Connection:
    """Open the database (`:memory:` for tests), make sure the schema exists, migrate old rows.

    `across_threads` lets other threads use the connection: the agent runs its tools in a
    thread pool. Safe because this sqlite3 build is serialized (sqlite3.threadsafety == 3).
    """
    connection = open_database(path, across_threads=across_threads)
    connection.execute(SCHEMA)
    for table in API_SCHEMA:
        connection.execute(table)
    if moved := migrate_dedupe_keys(connection):
        log.info("%s rows saved with the old dedupe key were migrated", moved)
    if moved := migrate_reasons_to_aspects(connection):
        log.info("%s outing results moved from reasons to aspects", moved)
    return connection


# The reasons list ("¿Qué pesó más?") each became "hated" on its aspect (D-28).
REASON_ASPECTS = {
    "wait": "wait",
    "noise": "noise",
    "price": "price",
    "nothing_for_kids": "kids",
    "service": "service",
    "food": "food",
}


def migrate_reasons_to_aspects(connection: sqlite3.Connection) -> int:
    """Results logged with the old reasons list get the aspects map (D-28). SQLite only
    (PRAGMA); the Postgres database of stage 8 starts with the new table."""
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(outing_results)")}
    if "reasons" not in columns:
        return 0
    with connection:
        if "aspects" not in columns:
            connection.execute(
                "ALTER TABLE outing_results ADD COLUMN aspects TEXT NOT NULL DEFAULT '{}'"
            )
        rows = connection.execute("SELECT outing_id, reasons FROM outing_results").fetchall()
        for row in rows:
            aspects = {
                REASON_ASPECTS[reason]: "hated"
                for reason in json.loads(row["reasons"])
                if reason in REASON_ASPECTS
            }
            connection.execute(
                "UPDATE outing_results SET aspects = :aspects WHERE outing_id = :id",
                {"aspects": json.dumps(aspects), "id": row["outing_id"]},
            )
        connection.execute("ALTER TABLE outing_results DROP COLUMN reasons")
    return len(rows)


def open_database(path: str | None = None, *, across_threads: bool = False) -> sqlite3.Connection:
    """Open the database without touching the schema: for the API's per-request connections,
    once connect() has prepared it at startup (found in review: every request ran the DDL
    and the migration scan)."""
    path = path or os.environ.get("ADV_DB_PATH") or str(DEFAULT_DB_PATH)
    if path != ":memory:":
        if not Path(path).is_absolute():  # relative settings mean "relative to the repo"
            path = str(REPO_ROOT / path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    if across_threads and sqlite3.threadsafety != 3:
        raise RuntimeError("this sqlite3 build can't share a connection across threads")
    connection = sqlite3.connect(path, check_same_thread=not across_threads)
    connection.row_factory = sqlite3.Row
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
            "start_time": hhmm(event.start_time),
            "end_time": hhmm(event.end_time),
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


# --- The API: sessions, messages, daily usage and outings (D-24, D-25) ---


def create_session(
    connection: sqlite3.Connection, session_id: str, device_id: str, now: str
) -> None:
    with connection:
        connection.execute(
            "INSERT INTO sessions (id, device_id, created_at) VALUES (:id, :device_id, :now)",
            {"id": session_id, "device_id": device_id, "now": now},
        )


def session_device(connection: sqlite3.Connection, session_id: str) -> str | None:
    """The device that opened the session, or None if there is no such session."""
    row = connection.execute(
        "SELECT device_id FROM sessions WHERE id = :id", {"id": session_id}
    ).fetchone()
    return row["device_id"] if row else None


def add_turn(
    connection: sqlite3.Connection, session_id: str, request: str, answer: str, now: str
) -> None:
    """One request and its answer, stored together in one transaction (D-24)."""
    with connection:
        for role, content in (("user", request), ("assistant", answer)):
            connection.execute(
                """
                INSERT INTO messages (session_id, turn, role, content, created_at)
                SELECT :id, COALESCE(MAX(turn), 0) + 1, :role, :content, :now
                FROM messages WHERE session_id = :id
                """,
                {"id": session_id, "role": role, "content": content, "now": now},
            )


def session_messages(connection: sqlite3.Connection, session_id: str) -> list[dict]:
    """Every turn of a session, oldest first, as {role, content}."""
    rows = connection.execute(
        "SELECT role, content FROM messages WHERE session_id = :id ORDER BY turn",
        {"id": session_id},
    )
    return [{"role": row["role"], "content": row["content"]} for row in rows]


def usage_today(connection: sqlite3.Connection, who: str, day: str) -> tuple[int, int]:
    """(messages, plans) counted today for one device or IP hash."""
    row = connection.execute(
        "SELECT messages, plans FROM usage WHERE who = :who AND day = :day",
        {"who": who, "day": day},
    ).fetchone()
    return (row["messages"], row["plans"]) if row else (0, 0)


def count_usage(
    connection: sqlite3.Connection, who: str, day: str, messages: int, plans: int
) -> tuple[int, int]:
    """Add to today's counters for one device or IP hash; returns the new (messages, plans).

    Adding and reading are one statement (RETURNING works on SQLite and Postgres), so two
    requests at the same time each see their own count.
    """
    with connection:
        row = connection.execute(
            """
            INSERT INTO usage (who, day, messages, plans) VALUES (:who, :day, :messages, :plans)
            ON CONFLICT (who, day) DO UPDATE SET
                messages = usage.messages + excluded.messages,
                plans = usage.plans + excluded.plans
            RETURNING messages, plans
            """,
            {"who": who, "day": day, "messages": messages, "plans": plans},
        ).fetchone()
    return row["messages"], row["plans"]


def find_event(connection: sqlite3.Connection, event_id: str) -> dict | None:
    """One stored event by its event_id (the dedupe key), or None."""
    return find_events_by_id(connection, [event_id]).get(event_id)


def find_events_by_id(connection: sqlite3.Connection, event_ids: list[str]) -> dict[str, dict]:
    """Stored events by event_id, in one query; IDs not found are left out."""
    ids = list(dict.fromkeys(event_ids))
    if not ids:
        return {}
    params = {f"id{n}": event_id for n, event_id in enumerate(ids)}
    rows = connection.execute(
        "SELECT dedupe_key AS event_id, city, title, venue, address, cost, price_text "
        "FROM events "
        f"WHERE dedupe_key IN ({', '.join(':' + name for name in params)})",
        params,
    )
    return {row["event_id"]: dict(row) for row in rows}


def save_outing(
    connection: sqlite3.Connection,
    outing_id: str,
    device_id: str,
    session_id: str,
    day: str | None,
    title: str,
    steps: list[dict],
    now: str,
) -> None:
    """The plan a group chose. Steps keep IDs, times and costs: from Google only place_id."""
    with connection:
        connection.execute(
            "INSERT INTO outings (id, device_id, session_id, day, title, steps, chosen_at) "
            "VALUES (:id, :device_id, :session_id, :day, :title, :steps, :now)",
            {
                "id": outing_id,
                "device_id": device_id,
                "session_id": session_id,
                "day": day,
                "title": title,
                "steps": json.dumps(steps, ensure_ascii=False),
                "now": now,
            },
        )


def outing_device(connection: sqlite3.Connection, outing_id: str) -> str | None:
    row = connection.execute(
        "SELECT device_id FROM outings WHERE id = :id", {"id": outing_id}
    ).fetchone()
    return row["device_id"] if row else None


def save_result(
    connection: sqlite3.Connection,
    outing_id: str,
    result: str,
    aspects: dict[str, str],
    spend_per_person_ars: int | None,
    now: str,
) -> None:
    """How the outing went (D-10). Logging again replaces the earlier result."""
    with connection:
        connection.execute(
            """
            INSERT INTO outing_results (outing_id, result, aspects, spend_per_person_ars, logged_at)
            VALUES (:id, :result, :aspects, :spend, :now)
            ON CONFLICT (outing_id) DO UPDATE SET
                result = excluded.result,
                aspects = excluded.aspects,
                spend_per_person_ars = excluded.spend_per_person_ars,
                logged_at = excluded.logged_at
            """,
            {
                "id": outing_id,
                "result": result,
                "aspects": json.dumps(aspects),
                "spend": spend_per_person_ars,
                "now": now,
            },
        )


def device_history(connection: sqlite3.Connection, device_id: str) -> list[dict]:
    """A device's outings, newest first, each with its result if one was logged."""
    rows = connection.execute(
        """
        SELECT o.id, o.day, o.title, o.steps, o.chosen_at,
               r.result, r.aspects, r.spend_per_person_ars, r.logged_at
        FROM outings o LEFT JOIN outing_results r ON r.outing_id = o.id
        WHERE o.device_id = :device_id
        ORDER BY o.chosen_at DESC
        """,
        {"device_id": device_id},
    )
    history = []
    for row in rows:
        entry = {
            "id": row["id"],
            "day": row["day"],
            "title": row["title"],
            "steps": json.loads(row["steps"]),
            "chosen_at": row["chosen_at"],
            "result": None,
        }
        if row["result"] is not None:
            entry["result"] = {
                "result": row["result"],
                "aspects": json.loads(row["aspects"]),
                "spend_per_person_ars": row["spend_per_person_ars"],
                "logged_at": row["logged_at"],
            }
        history.append(entry)
    return history
