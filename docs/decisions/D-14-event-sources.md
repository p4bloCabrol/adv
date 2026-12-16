# D-14 · Event sources: the municipal agendas of Santa Fe and Paraná

**Status:** accepted · 2026-12-14

- **Context:** D-06 calls for one agenda per city, preferring RSS, iCal or open data. Checked on 2026-12-14:
  - **Santa Fe:** `agenda.santafeciudad.gov.ar` (WordPress). `robots.txt` only blocks `/wp-admin/`. The RSS feed holds only the WordPress sample post, the events REST route answers 401, and there is no iCal. The data is current (with years), and each card has title, dates, time, venue, category and cost ("Gratuito" or "Arancelado", no amounts). The `/eventos/` listing has about 4 pages (`?pno=N`).
  - **Paraná:** `www.parana.gob.ar/agenda`. `robots.txt` has no rules, only a content-signals block with no values set. The RSS feed is news, not events, and the open data portal has no events dataset. The listing has 2 pages mixing past and upcoming events. Each event has a detail page (`/landingsagenda/<slug>`) with day, time, venue and address, organizer and a free-text price. Dates have no year.
- **Decision:** crawl the HTML of those two agendas:
  - Santa Fe: every page of `/eventos/` plus each event's detail page (amended 2026-12-16: the listing has no address, the detail page does; see D-23);
  - Paraná: every page of `/agenda` plus each event's detail page.
  - Rules: one pass per day; an identifying user agent with the repo URL; check `robots.txt` and the content signals on every pass, and stop if a signal forbids AI use (`ai-input=no`); a pause between requests; always store and show the source link.
  - For Paraná, the year is the one (last, this or next) where that day and month fall on the stated weekday, closest to today. Code checks it, not the model: "Jueves 10 de diciembre" seen on 14/12/2026 is 2026, even though it already happened.
- **Discarded:** the Santa Fe REST API (needs credentials); the Paraná news RSS (events are buried in news prose); news outlets that republish the agendas (secondhand and less structured); the provincial culture sites (they overlap with the municipal agendas).
- **Revisit if:** a site adds a restriction in `robots.txt` or in its content signals, publishes a feed or an open dataset, or the municipal-only bias (mostly free and official events) makes the plans poor.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-14.
