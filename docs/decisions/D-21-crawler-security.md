# D-21 · Crawler security: the sites and the model's output are untrusted

**Status:** accepted · 2026-12-15

- **Context:** Pablo asked how we defend against websites with unsafe parts, since we read web pages and not only APIs. Already covered: nothing from a page is executed (no browser, no JavaScript), TLS certificates are verified, page text reaches the model as data (D-18) and the extraction model has no tools, keys never leave, and Socket Security scans dependencies on every PR. A review of the code found five gaps: discovered links could leave the source's site (patterns matched only the path); redirects were followed anywhere; responses had no size or type limit; `source_url` from the model was stored unchecked, and it will be shown to users as a link (a `javascript:` or phishing URL could get through); and text fields had no maximum length.
- **Decision:**
  - Links are followed only if they are https on the source's own host.
  - Redirects are followed by hand, up to 5, and every hop must stay on the source's host: an off-site redirect is refused before it is requested.
  - Responses are streamed and cut at 5 MB (512 KiB for robots.txt), whatever `content-length` says; pages must be HTML.
  - Everything the model returns is untrusted input (`ingestion/safety.py`): `source_url` must be https on the source's host, or the event is rejected and counted; free-text fields are capped in code (not in the schema, because support for `maxLength` in structured output was not verified).
  - Stage 5 rule, in `REVIEW.md`: event text is rendered as text, never as HTML.
  - Each measure has a test that tries the attack and checks that it is blocked.
- **Discarded:** a headless browser (it would execute the sites' JavaScript, which is a larger attack surface, and there's no need: both agendas are server-rendered); an HTML sanitizer library (we never render the HTML, we only extract text from it).
- **Revisit if:** a source needs JavaScript to show its events, or events start linking to pages on other hosts (for example, ticket sites), which would need an allow-list.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-21.
