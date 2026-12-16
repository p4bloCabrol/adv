# D-23 · Every step says where, and the group's city comes first

**Status:** accepted · 2026-12-16

- **Context:** the first real runs of the agent (stage 3) showed two gaps. Plans never said where each step was: `Step` had no venue or address, so not even Paraná's stored addresses reached the user, and Santa Fe events had no address at all because only the listings were read (D-14), which don't show it; each event's detail page does ("Dónde: Ríos de Gula, 1 de enero 1400, Santa Fe", checked on 2026-12-16). And both cities were searched the same way, so a group with no city stated got plans across the tunnel. Pablo: the place is key; looking it up on Google is a bad strategy; the group's own city comes first and the other one is plan B.
- **Decision:**
  - Each `Step` carries `venue`, `address` and `city`, filled in by code from what the tool returned (the event row, or the Places result), never by the model.
  - Santa Fe is crawled like Paraná: listings plus each event's detail page (amends D-14). That is about 35 more pages and model calls per daily pass (about 70 s of polite pauses and under one US cent of Haiku); failures stay capped as before.
  - The group's city comes first and the other city is plan B. If the request doesn't say the city, it is Paraná, and the profile shows it so the user can correct it.
  - Crossing the tunnel is decided in code from the steps' cities (`crosses_tunnel`, either way). It adds a signal against, and plans in the group's own city are ranked before plan-B plans, then by risk.
- **Discarded:** looking up event venues on Google Places (a second source can disagree with the agenda, costs a call per event, and the agenda already has the address); asking for the city on every request (one more question on almost every request, when most users are in Paraná).
- **Revisit if:** users from Santa Fe become the majority, or a source stops publishing addresses.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-23.
