# ingestion/

Loads local events into the database once a day, separate from the agent (D-07).

```bash
uv run python -m ingestion.run
```

| Module | Role |
|---|---|
| `fetch.py` | Polite HTTP: robots.txt and content signals checked on every pass, identifying user agent, 2 s between requests (D-14). |
| `sources.py` | The two agendas (D-14) and how to walk them, by URL patterns. Santa Fe: listing pages. Paraná: each event's detail page. |
| `clean.py` | Generic HTML cleanup for the model: no scripts, menus or share widgets; links as `text <URL>` (D-08). |
| `extract.py` | Claude Haiku 5.5 with native structured output into `Event` (D-12, D-17). Page text is data, never instructions (D-18). |
| `dates.py` | Fixes years the page doesn't give, using the stated weekday (D-14). |
| `store.py` | The only module that talks to the database. SQL that runs on SQLite and Postgres (D-19). |
| `run.py` | The daily pass. Raw HTML and a URL manifest go to `data/raw/<date>/<source>/`. A source with zero events raises an alert and a non-zero exit code (D-08). |
