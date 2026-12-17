# D-24 · The API: FastAPI with its built-in SSE, sessions in our own tables

**Status:** accepted · 2026-12-16

- **Context:** stage 4 needs an HTTP API between the web app and the agent: a chat that streams progress, sessions so the agent remembers what it asked, and outings to log how they went (D-10). Checked on 2026-12-16: FastAPI has had built-in Server-Sent Events (`fastapi.sse`) since 0.135 (latest 0.168), with events typed as Pydantic models. LangGraph's checkpointer keeps conversations in its own tables and needs one package per database.
- **Decision:**
  - `fastapi` (≥ 0.135, for `fastapi.sse.EventSourceResponse`) and `uvicorn` to run it.
  - `POST /chat` streams typed SSE events: `progress` (each tool the agent calls), then `answer` (with `session_id` and the `Recommendation`) or `error`.
  - The conversation lives in our own `sessions` and `messages` tables, in `store.py`, with portable SQL (D-19). Each turn passes the earlier turns to the agent.
  - `POST /outings` saves the chosen plan ("Vamos con este plan"): title, day, and each step's `event_id` or `place_id`, time and cost. Nothing from Google but `place_id` (D-06). `POST /outings/{id}/result` logs the result (great, ok, bad), the reasons from the design and the actual spend per person; `GET /history` lists outings with their results.
  - A plan with a Google Places step is stored without the model's words about it (title, explanation, signals): only its steps' IDs, times and costs, its risk and a generic title ("Salida del 19/12"). Those words repeat ratings and reviews, and opinions change, so they'd turn stale; the place is looked up again when needed. Plans made only of our agenda events are stored whole.
  - There are no accounts (out of scope): the web app sends a random device ID in a header, enough to group a person's outings and limits. It is not authentication.
- **Discarded:** `sse-starlette` (FastAPI has SSE built in now); LangGraph's checkpointer (its own tables outside `store.py`, against D-19, and another package for Postgres); keeping conversations in memory (lost on every restart).
- **Revisit if:** the web app needs accounts, or a conversation outgrows what fits in one request.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-24.
