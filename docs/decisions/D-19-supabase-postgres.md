# D-19 · Supabase (Postgres) as the database of the published demo

**Status:** accepted · 2026-12-14

- **Context:** D-09 said to revisit SQLite if the deploy has no persistent disk. Pablo has no server of his own, and Supabase is easy to set up.
- **Decision:** in stage 8, the database moves to Supabase (Postgres). Until then, SQLite for local work and tests. From now on, SQL is written so it runs on both (for example `INSERT … ON CONFLICT`, not `INSERT OR REPLACE`), and all database access lives in one module, so the switch touches only that module. Partially supersedes D-09 (SQLite stays for local work).
- **Discarded:** a server with a persistent disk (Pablo has none); Turso (hosted SQLite: less code to change, but less known than Supabase).
- **Revisit if:** the Supabase free tier gets in the way, for example by pausing the project after a period without use.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-19.
