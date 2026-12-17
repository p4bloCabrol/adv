# D-26 · The web app: plain CSS, a hand-written PWA, Google Maps Embed for the map

**Status:** accepted · 2026-12-17

- **Context:** stage 5 builds the installable web app from the design, on top of the stage 4 API. Checked on 2026-12-17: the Maps Embed API is free with unlimited use and has a `directions` mode that takes place IDs and addresses; Google's terms forbid showing Places content on a non-Google map (3.2.3(e)); `EventSource` can't send a POST; `crypto.randomUUID` only exists over HTTPS.
- **Decision:**
  - React + Vite as in D-02, with plain CSS and the brand colors as CSS variables. No CSS framework.
  - Two tools: `vitest` (a dev dependency) for the web's non-visual logic (the chat stream parser, formatting, the map URL), and `openapi-typescript` (run pinned with `npx`, not installed: it needs TypeScript 5 and the web uses 7) to generate the API types from `docs/api/openapi.json`, so the web can't drift from the API without the build failing; CI checks the generated file is up to date.
  - `POST /chat` is read with `fetch` and a stream reader. If the connection fails before the first event, the client retries once.
  - The device ID (D-24) comes from `crypto.getRandomValues` and lives in `localStorage`, so it also works over plain HTTP on the LAN.
  - The PWA is a hand-written `manifest.webmanifest` and a small service worker that caches the app shell, never the API. Icons are the "VA" logo as SVG.
  - The "Mapa" view is a Google Maps Embed in `directions` mode per plan, from its steps' `place_id`s and the agenda's addresses. It needs its own browser key, `VITE_GOOGLE_MAPS_EMBED_KEY`, restricted to the Maps Embed API and to the site; the Places key never leaves the server. Steps with Google data show the "Google Maps" credit (D-22); raw reviews are never shown.
  - The conversation is kept in `localStorage` until the end of the day, so reopening the app can pick it up; it first asks whether to carry on or start over. The plan saved with "Vamos con este plan" is kept with it, so it can't be saved twice. Google place names stay on the user's own device for at most that day; the server still keeps nothing from Google but `place_id` (D-06). Revisit with real sessions (accounts).
  - During development, Vite proxies `/api` to the local API and serves on the LAN for the phone; CORS waits for the deploy (stage 8).
- **Discarded:** Tailwind (a dependency and its setup for two or three screens); `vite-plugin-pwa` (a dependency for two short files); Leaflet with OpenStreetMap (Google's terms forbid showing Places content on it, and events would need geocoding); the Maps JavaScript API (paid after 10,000 loads a month, and Embed covers the need).
- **Revisit if:** the app grows past a few screens, or the map needs to be interactive beyond what Embed offers.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-26.
