# D-15 · Libraries for ingestion

**Status:** accepted · 2026-12-14

- **Context:** stage 2 needs an HTTP client, HTML cleanup, the event schema, an LLM call with structured output and time zones. None of these libraries was in the plan.
- **Decision:**
  - `pydantic` for the `Event` schema (the plan already names it for schemas);
  - `httpx` for HTTP: the modern standard client, with a mock transport so `pytest` never goes online;
  - `beautifulsoup4` to strip scripts, styles and menus generically before calling the model, with no per-site selectors (D-08), to save tokens;
  - `langchain-anthropic` with `init_chat_model("anthropic:<model>").with_structured_output(Event)` (D-12);
  - `anthropic`, the SDK under `langchain-anthropic`, declared directly because the code catches its error types (found in the D-20 review);
  - `tzdata`, because Python on Windows ships without the time zone database;
  - `robots.txt` is read with the standard library's `urllib.robotparser`.
- **Discarded:** `requests` (no built-in mock transport); `scrapy` (a whole framework for about 23 pages a day); `selectolax` or `lxml` alone (faster, but less known, and speed doesn't matter here).
- **Revisit if:** a source starts rendering its events with JavaScript, which would need a headless browser.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-15.
