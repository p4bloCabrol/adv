# agent/

Turns a natural-language request into up to 3 outing plans (stage 3).

| Module | What it does |
|---|---|
| `schemas.py` | The `Recommendation` the agent returns: profile, 1–3 `Plan`s of 1–3 `Step`s, risk with signals (D-03, D-04, D-05). |
| `tools.py` | `search_events` (SQLite; never returns events that ended) and `search_places`. They record what they return, with where each event or place is. |
| `places.py` | Google Places Text Search (New) with the D-22 field mask. Only `place_id` is ever stored (D-06). |
| `guards.py` | D-18 middleware: topic gate, call limits (at most 2 Places calls per request), refusals. |
| `core.py` | `create_agent` per request (D-12), then code checks: a plan citing an event or place no tool returned is dropped; each step gets its venue, address and city from the tools; the group's city (Paraná if not stated) ranks before plan B across the tunnel (D-23). |
| `cli.py` | `uv run python -m agent.cli "sábado a la tarde, 2 adultos y 2 chicos"`: prints the JSON. |

`outing_history` and `log_outing` (D-10) come in stage 6.

The command calls the real model and, when the agent needs venues, Google Places: each run costs a few cents. Tests use a scripted fake model and a mock transport, never the network.
