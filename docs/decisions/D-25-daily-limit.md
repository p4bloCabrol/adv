# D-25 · Per-person daily limit (D-18 layer 4)

**Status:** accepted · 2026-12-16

- **Context:** the published demo calls a paid model and Google Places for anyone with the link. Pablo won't run it as a service: one search per person per day is enough to show it.
- **Decision:**
  - Per day, at most 10 messages and 1 answer with plans. Once the plans answer is given, the rest of the day gets `429` with a fixed Spanish message. Questions and out-of-scope answers count only toward the 10.
  - A person is counted by device ID and by IP, separately: either one reaching the limit blocks. The IP is stored only as a salted hash (`ADV_IP_SALT`). Trusting `X-Forwarded-For` waits for the deploy (stage 8), behind a known proxy.
  - `ADV_DAILY_MESSAGES` (10) and `ADV_DAILY_PLANS` (1) are settings; `0` means no limit, for local work.
  - The counters live in a `usage` table in `store.py`, so they move to Supabase with the rest (D-19).
  - The monthly spend cap is set in the Anthropic console (D-18).
- **Discarded:** `slowapi` (few releases in two years, and it keeps counters outside our database); a limit per IP only (a whole office or school shares one IP).
- **Revisit if:** people need more than one search a day, or the counts show abuse.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-25.
