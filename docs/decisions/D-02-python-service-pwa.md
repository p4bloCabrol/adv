# D-02 · Python service plus installable web app, no native app

**Status:** accepted · 2026-12-14

- **Context:** the demo must open from a link; the frontend is Pablo's strong suit.
- **Decision:** FastAPI for the agent and React + Vite installable on the phone (PWA).
- **Discarded:** React Native (adds a front that doesn't serve the goal); everything in one process (mixes the agent with the UI).
- **Revisit if:** something is needed that the browser doesn't provide, such as reliable notifications on iPhone.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-02.
