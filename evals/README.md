# evals/

Measures how well the system works, with checks written in code. Runs separately from `pytest` because it calls the real model, which costs money.

## Extraction (stage 2)

```bash
uv run python -m evals.extraction
```

- `pages/`: cleaned text of agenda pages captured on 2026-12-14 (what the model actually reads), plus `index.json` with each page's URL and city.
- `expected_events.json`: 31 events labeled by hand from those pages, not from model output. Includes a page with no events (to catch invented ones) and a show with three functions on the same day.
- Metrics: date and time correct (target ≥ 90%), cost classified correctly (≥ 85%), duplicates (0), plus missed and invented events, tokens and cost.

Each run writes `reports/extraction-<date>.md` and `.json`.

## Agent (stage 7)

10–15 requests checked for schema validity, constraints, number of steps, asking when data is missing, use of history and off-topic requests (D-18). Command: `uv run python -m evals.agent`.
