# D-08 · LLM extraction of events to a fixed schema

**Status:** accepted · 2026-12-14

- **Context:** each agenda has a different format and changes it without notice.
- **Decision:** the raw HTML is stored and a model extracts a schema-validated `Evento`; then duplicates across sources are removed.
- **Discarded:** hand-written CSS selectors per site (they break on every redesign).
- **Validated by:** the eval against 30 hand-labeled events. Plus an alert if a source returns zero events.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-08.
