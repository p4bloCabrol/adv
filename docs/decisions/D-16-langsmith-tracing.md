# D-16 · LangSmith tracing, optional and off by default

**Status:** accepted · 2026-12-14

- **Context:** to debug extraction and the agent, it helps to see each model call: input, output, tokens, cost and time. LangChain sends traces to LangSmith with environment variables only, no code.
- **Decision:** `LANGSMITH_TRACING`, `LANGSMITH_API_KEY` and `LANGSMITH_PROJECT` in `.env`, with tracing off by default. It is turned on to debug or to review an eval. What gets traced (agenda HTML, user requests) is stored on LangSmith's servers.
- **Discarded:** our own logging of every call (reinvents what LangSmith gives); OpenTelemetry (needs a backend we don't have).
- **Revisit if:** user requests include personal data that shouldn't leave our infrastructure.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-16.
