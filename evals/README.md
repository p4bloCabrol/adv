# evals/

Measures how well the system works, with checks written in code. Runs separately from `pytest` because it calls the real model.

- **Extraction:** compared with 30 hand-labeled events in `expected_events.json`.
- **Agent:** 10–15 requests checked for schema validity, constraints, number of steps, asking when data is missing, and use of history.

Each run saves a dated report to `evals/reports/`. Command: `uv run python -m evals.agent`. Stages 2 and 7.
