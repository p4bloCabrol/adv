# agent/

Turns a natural-language request into up to 3 outing plans.

- A single LangChain v1 `create_agent` (D-01, D-12).
- Tools: `search_events` (SQLite), `search_places` (Google Places; stores only `place_id`, D-06), `outing_history` and `log_outing` (D-10).
- Output: a Pydantic `Recommendation` with the group profile and 1–3 `Plan`s of 1–3 `Step`s each, every plan with a low, medium or high risk (D-03, D-04, D-05).

Command: `uv run python -m agent.cli "sábado a la tarde, 2 adultos y 2 chicos"`. Stage 3.
