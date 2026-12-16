# ingestion/

Loads local events into the database once a day, separate from the agent (D-07).

```bash
uv run python -m ingestion.run
```

| Module | Role |
|---|---|
| `fetch.py` | Polite HTTP: robots.txt and content signals checked on every pass, identifying user agent, 2 s between requests (D-14). Defensive: never leaves the source's host (redirects checked hop by hop), streams and cuts responses at 5 MB, HTML only (D-21). |
| `sources.py` | The two agendas (D-14) and how to walk them, by URL patterns. Both: listing pages, then each event's detail page, which has the address (D-23). |
| `clean.py` | Generic HTML cleanup for the model: no scripts, menus or share widgets; links as `text <URL>` (D-08). |
| `extract.py` | Claude Haiku 5.5 with native structured output into `Event` (D-12, D-17). Page text is data, never instructions (D-18). |
| `safety.py` | Everything the model returns is untrusted (D-21): `source_url` must be https on the source's host or the event is rejected; text fields are capped. |
| `dates.py` | Fixes years the page doesn't give, using the stated weekday (D-14). |
| `store.py` | The only module that talks to the database. SQL that runs on SQLite and Postgres (D-19). |
| `run.py` | The daily pass. Raw HTML and a URL manifest go to `data/raw/<date>/<source>/`. One visit per site per day (D-14): `visited.json` is written before the first request, and any later run that day skips the site, even if the visit failed. Alerts and exit code 1: zero events, a source that couldn't run, or half or more of its pages lost (D-08). `--force` visits again, on purpose only. |
