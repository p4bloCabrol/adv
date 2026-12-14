# D-09 · SQLite as the only database

**Status:** partially superseded by D-19 · 2026-12-14

- **Status:** partially superseded by D-19 (Postgres on Supabase for the published demo; SQLite stays for local work).
- **Context:** it's a proof of concept with a single user at a time.
- **Decision:** one SQLite file for events, sessions, outings and results.
- **Discarded:** Postgres or a vector database (no problem needs them yet).
- **Revisit if:** the deploy target doesn't allow a persistent disk.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-09.
