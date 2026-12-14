# D-07 · Offline daily load; the agent doesn't browse live

**Status:** accepted · 2026-12-14

- **Context:** browsing on every request is slow, expensive and impossible to test repeatably.
- **Decision:** ingestion runs separately and stores in SQLite; the agent only queries the database.
- **Discarded:** live web search as an agent tool.
- **Revisit if:** events that appear the same day turn out to matter and the daily load misses them.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-07.
