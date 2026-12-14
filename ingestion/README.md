# ingestion/

Loads local events into the database once a day, separate from the agent (D-07).

1. One crawler per source: an events agenda from Paraná and one from Santa Fe. It respects `robots.txt`, makes at most one pass per day, and prefers RSS, iCal or open data when available (D-06).
2. The raw HTML is stored, and an LLM extracts each event into the `Event` schema (D-08).
3. Duplicates across sources are merged, and the result is saved to SQLite (D-09).

Command: `uv run python -m ingestion.run`. Stage 2.
