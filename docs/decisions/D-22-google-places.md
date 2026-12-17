# D-22 · Google Places: Text Search (New) with reviews, a few calls per request

**Status:** accepted · 2026-12-15

- **Context:** stage 3 needs venues for the plans, and D-05 says the risk comes from reviews by groups like the user's. Places bills each call by the most expensive field it asks for. Checked on 2026-12-15 in the Places API (New) documentation:
  - basic fields cost US$ 32 per 1,000 calls, with 5,000 free a month;
  - rating, price level and hours cost US$ 35, with 1,000 free a month;
  - reviews and "good for children" cost US$ 40, with 1,000 free a month.
  - Policy: only `place_id` may be stored. Reviews shown to users need their author and a Google Maps credit.
- **Decision:**
  - `search_places` calls Text Search (New) with `httpx` (no new library), in Spanish, for Argentina, biased to a circle around the city, with at most 5 results.
  - Fields: id, name, address, Google Maps link, rating, number of ratings, price level, opening hours, good for children, and reviews (Pablo's choice). Review text is cut short and reaches the model as data (D-18).
  - At most 2 Places calls per request, enforced by a tool-call limit. Pablo also sets a daily quota in Google Cloud, so a bug can't run up the bill.
  - The field mask also asks for `location` (a Pro field, below the tier already paid, so it costs nothing more). It is used only to tell whether a place is within 15 km of Paraná's or Santa Fe's center, and dropped otherwise; it is never stored. Added 2026-12-17: telling the city from the address text failed on short addresses and on towns like Villa Paranacito.
  - Nothing from Places is stored except `place_id` (D-06). Showing reviews with their author and the Google Maps credit is a stage 5 task.
  - `pytest` never calls Places: tests use a mock transport.
- **Discarded:** basic fields only (the agent would have nothing to judge risk with); rating without reviews (cheaper by US$ 5 per 1,000, but the risk would rest on a number with no reason behind it); the `googlemaps` Python package (it targets the legacy API, and `httpx` is already here).
- **Revisit if:** monthly calls get near the free 1,000, or the eval shows reviews don't change the risk the agent gives.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-22.
