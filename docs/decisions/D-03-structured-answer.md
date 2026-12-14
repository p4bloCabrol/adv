# D-03 · Answer in structured blocks, not free text

**Status:** accepted · 2026-12-14

- **Context:** in a chat, a list of options is understood at first glance if it looks like cards.
- **Decision:** the agent returns a schema-validated `Recommendation`; the web app renders it as cards and text is kept for the intro sentence.
- **Discarded:** text only (hard to compare and to test in code).
- **Validated by:** zero answers failing the schema in the agent eval.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-03.
