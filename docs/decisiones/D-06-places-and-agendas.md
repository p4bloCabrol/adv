# D-06 · Two data sources: Google Places for venues and crawled agendas for events

**Status:** accepted · 2026-12-14

- **Context:** what's free, what's pay-what-you-want and what's happening this weekend isn't on Google. The Places API returns at most 5 reviews per venue and doesn't allow storing them; only the `place_id` can be stored without limit.
- **Decision:** from Places only the `place_id` is stored and the rest is fetched on demand. Events are crawled from one Paraná agenda and one Santa Fe agenda.
- **Discarded:** crawling Google Maps (against its terms); using Google only (loses the free offer).
- **Rules:** respect `robots.txt` and each site's terms; prefer RSS, iCal or open data when available; one pass per day; always store the source link and show it.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-06.
