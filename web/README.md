# web/

The installable web app (stage 5, D-02, D-26): React + Vite, plain CSS, built from `docs/design/`.

| Folder | What it holds |
|---|---|
| `src/api/` | `client.ts`, the calls to the API (the chat stream with one retry, choosing a plan), and `schema.d.ts`, the API types generated from `docs/api/openapi.json`. |
| `src/lib/` | Pure logic with tests: the chat stream parser, the card texts, the device ID, the map URL. |
| `src/components/` | The screens' pieces: header, chips, Lista / Mapa, plan card, map, composer. |
| `public/` | The PWA: `manifest.webmanifest`, `sw.js` (caches the app, never the API) and the logo. |

Commands (from `web/`):

- `npm run dev -- --host`: the app on http://localhost:5173 and on the LAN, for the phone. `/api` goes to the local API (`uv run uvicorn api.main:app --reload`).
- `npm run build`, `npm test`, `npm run lint`. On Windows, right after editing, Vitest sometimes fails every file with "Cannot read properties of undefined (reading 'config')" before running any test: wait a few seconds and run it again (seen 2026-12-17 and 2026-12-18, with `npm test` and with one file). If it keeps failing, `npx vitest run --no-cache` once cleared it (2026-12-18, with the dev server running).
- Tests: pure logic and what a component shows run in Node (`*.test.ts`, and `*.test.tsx` rendered with `react-dom/server`). Taps, keys and focus run on jsdom with Testing Library (D-29): name the file `*.interaction.test.tsx` and start it with `// @vitest-environment jsdom`. Find things by role and name, as a person would. Shared plans and profiles for tests live in `src/test/fixtures.ts`. `src/components/rules.test.ts` fails if a component has no test, or reacts to the user and has no interaction test.
- `npm run types`: regenerate `src/api/schema.d.ts` after an API change (CI checks it).

The map needs `VITE_GOOGLE_MAPS_EMBED_KEY` in the repo's `.env` (see `.env.example`).

Event and review text is always rendered as text, never as HTML (D-21).
