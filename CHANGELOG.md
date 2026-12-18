# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/) as described in [D-11](docs/decisions/D-11-branches-and-semver.md): `0.N.0` closes stage N, and `1.0.0` is the published demo.

## [0.7.0] - 2026-12-18

Stage 7: agent evaluation (D-30). The agent is measured with the real model against the plan's targets, and what that found is fixed in code. Includes the stage-close audit.

### Added
- `uv run python -m evals.agent`: 14 requests to the real model in a fixed, made-up world (agenda and venues written by hand; nothing from Google), checked in code against the plan's targets, with a dated report. Latest: every metric at 100%, 42 of 42 runs with `--repeat 3`, about US$ 0.09.

### Fixed
- Found by the eval:
  - the group's city now comes from the user's own words. "Salimos desde Paraná" is no longer shown as assumed, and a city nobody said is;
  - a day the model left empty comes from the request ("el sábado", "hoy");
  - plans over the group's budget are dropped (agenda prices × people), and "gratis" drops paid steps;
  - free or short requests get free, one-step plans.
- Found in the stage 7 audit (the whole repo against the current rules): code repeated in two or more places became one piece. That covers the test builders for plans and steps (`tests/fakes.py`), the model ID (`ingestion.extract.model_id`), the eval's source names and city lookup, and the parts every eval report shares (`evals/report.py`). Also a property test for reading the city from a request.

## [0.6.0] - 2026-12-18

Stage 6: outing memory (D-28). After an outing the group says how it went, and the next recommendation takes it into account. Also hides plan sharing (D-27) and includes the stage-close audit of the whole repo.

### Added
- The "¿Cómo les fue?" screen. When an outing's day has passed, the app asks how it went: the overall result (salió bárbaro, zafó, nos clavamos), how each aspect went (espera, lugar, comida, ruido, precio, atención, para los chicos, clima: me gustó, neutro or lo odié) and the spend per person.
- The agent reads the group's log before recommending (`outing_history`), and search results at a venue they logged say how it went.
- A venue where the group "se clavó" never comes back as low risk, and the plan says why ("La última vez se clavaron en … : la espera"). Enforced in code, not left to the model.

### Changed
- `POST /outings/{id}/result` takes a map of `aspects` in place of the `reasons` list. Results logged before are migrated.
- The web's repeated pieces are shared components (`Bubble`, `ErrorNotice`, `ScreenTitle`, `Choices`, `Ask`). Choices work from the keyboard (one Tab stop, arrow keys) and a new screen opens with focus on its title.
- Web interaction tests on jsdom with Testing Library (D-29). Every component has a test, and a test in CI fails if one doesn't.

### Fixed
- Found in the stage 6 audit (the whole repo checked against the current rules):
  - the crawler checked "a plain https URL on the source's host" in three places, and two of them didn't check the port, so it could follow or fetch `https://host:8443/…`. There is now one check, in `ingestion/safety.py`;
  - choosing a plan used only the latest answer only by luck: an unreadable latest answer could save a plan from an earlier one;
  - the embedded map pinned the city center for an event with no venue or address; it now follows the same rule as the shared link.
- Code repeated in two or more places became one shared piece: the outing vocabulary (`agent/schemas.py`), test fakes (`tests/fakes.py`), event lookups in one query, the "when" label, a plan's steps (`PlanSteps`), time formatting and URL hosts.
- The "Compartir" button is hidden until the app is published and has logins (D-27). Google's terms don't allow taking Places content out of the app, and even the plan's title can name a Places venue. The way they allow is a link to the plan inside the app, which needs the published site and logins.

## [0.5.2] - 2026-12-17

Share a plan as text (D-27).

### Added
- A "Compartir" button on each plan and on the confirmation screen. It sends a text with the plan's day, its steps (time, where, cost), the summary and a Google Maps link with the route.
- It uses the phone's share menu when there is one, else it copies the text. Over plain HTTP, where neither exists, it shows the text with a "Copiar" button.
- No Google Places content goes into the text: Places steps point to the Maps link, which opens them by their ID.

## [0.5.1] - 2026-12-17

Fixes found by reviewing the API and the agent while building the web app.

### Fixed
- The day's search can't be lost anymore. It used to be lost when a request failed before the answer started, or when someone closed the app mid-answer.
- A failed request no longer leaves a question without an answer in the conversation history.
- Each request has its own database connection, so one request's error can't undo another's data.
- Plans no longer show names, prices or totals the model wrote:
  - names come from the agenda or Google Places;
  - a price is shown only if the agenda published it;
  - a total of $0 is shown only when the agenda says everything is free;
  - no toll is shown.
- Google Places venues are placed by their location, within 15 km of Paraná or Santa Fe. Venues from other towns are left out.
- Smaller fixes:
  - refused messages count for the IP too;
  - an event's source link must use the site's default port;
  - each daily pass reads at most 60 event pages per agenda.

## [0.5.0] - 2026-12-17

Stage 5: web app. The installable web app, built from the design and the stage 4 API, tested on a phone.

### Added
- A chat that shows progress while the agent searches, then the plans:
  - profile chips; an assumed city can be corrected;
  - plan cards with steps, times, venue and address, cost tags, the tunnel notice, signals for and against, and the risk;
  - a Lista / Mapa toggle; the map is a Google Maps Embed per plan.
- "Vamos con este plan" saves the outing and opens a confirmation screen. "Cambiar algo" prefills the message box.
- The day's conversation is kept on the device and can be resumed when the app reopens.
- A message box that grows with the text, with the send button inside it.
- Installable as a PWA, with the "VA" logo and the brand colors.
- API types generated from the OpenAPI, and unit tests for the web logic. CI runs the web tests and lint.

### Fixed
- The agent now leaves an unstated city empty, so the app can show Paraná as assumed and offer to change it.

### Decisions
- D-26: the web app. It uses plain CSS, a hand-written PWA and Google Maps Embed for the map.

## [0.4.0] - 2026-12-17

Stage 4: API. A FastAPI service between the web app (stage 5) and the agent.

### Added
- `POST /chat` streams Server-Sent Events: progress while the agent searches events and places, then the answer (plans, a question or out of scope) with a `session_id` to continue the chat.
- `POST /outings` saves the chosen plan ("Vamos con este plan"); `POST /outings/{id}/result` logs how it went; `GET /history` lists past outings.
- A daily limit per person: 10 messages and one answer with plans, counted by device and by IP. IPs are stored only as salted hashes.
- Nothing from Google is stored except the `place_id`, and plans with Google places are stored without the model's words about them, which would go stale.
- Documentation is FastAPI's OpenAPI at `/docs` and `/redoc`, exported to `docs/api/openapi.json`.
- `uv run uvicorn api.main:app --reload` runs it locally.

### Decisions
- D-24: the API, with FastAPI's built-in SSE and sessions in our own tables.
- D-25: the per-person daily limit.

## [0.3.1] - 2026-12-16

Fixes from the first real runs of the stage 3 agent: plans now say where each step is, and the group's own city comes first.

### Fixed
- Every plan step shows its venue, address and city. Code copies them from the event in the database or from Google Places, never from the model.
- The group's city comes first and the other city is plan B. A request with no city is treated as Paraná, and the profile says so. Crossing the tunnel adds one signal against the plan.
- Santa Fe events now have an address: each event's own page is read, as in Paraná (amends D-14).
- Extraction keeps full titles (with the part after "|"), so the same event is stored once. The venue stays empty when the page names none, and an event only mentioned with a link to its own page is read there.

### Added
- The extraction eval covers 20 Santa Fe event pages and checks venue and address, with a new target of at least 90%. It also checks 8 cases of the same event seen on two pages. Result: 100% on every metric.

### Decisions
- D-23: every step says where, and the group's city comes first.

## [0.3.0] - 2026-12-15

Stage 3: console agent. From a request in Spanish, it returns up to 3 outing plans in Paraná and Santa Fe, ranked by the risk of the outing going badly.

### Added
- `uv run python -m agent.cli "sábado a la tarde, 2 adultos y 2 chicos"` prints a `Recommendation` as JSON:
  - plans of 1 to 3 steps, ranked by risk;
  - a question when the group or the day is missing;
  - out of scope for anything that isn't an outing.
- A LangChain v1 `create_agent` with two tools:
  - `search_events`: the crawled agenda, never returning events that have ended;
  - `search_places`: Google Places, with ratings and reviews.
- Risk signals come from what the tools returned, such as ratings, reviews and opening hours.
- Code checks after the model: a plan citing an event or place that no tool returned is dropped. Counts, lengths and risk order are enforced in code.
- Safeguards (D-18):
  - a topic gate before the agent runs;
  - limits on model and tool calls, with at most 2 Places calls per request;
  - a fixed reply when the model refuses.

### Decisions
- D-22: Google Places Text Search (New) with reviews, a few calls per request. Only `place_id` is stored.

## [0.2.1] - 2026-12-15

Hardening of stage 2: crawler security, a quality process before every PR, and a fix for events stored twice.

### Added
- Crawler security (D-21):
  - only https pages on each source's own host;
  - redirects followed by hand, at most 5, with robots.txt checked on every hop;
  - size and time caps on responses, and HTML-only pages;
  - events from the model must link to the source's own host, and long fields are capped;
  - pages sent to the model are capped at 100,000 characters.
- Quality before every PR (D-20):
  - CI on GitHub Actions (tests, ruff, web build), required to merge into `main` and `dev`;
  - `REVIEW.md` for code review;
  - ruff, branch coverage and property tests;
  - mutation testing on demand (mutation score 87%).
- One visit per site per day: a site already visited today is skipped, even if that visit failed. The alert says why; `--force` visits again.

### Fixed
- Events stored twice after the dedupe key gained the start time: old rows are migrated when the database opens.
- One failing page, or an API error caused by one page, no longer stops its whole source.
- A robots.txt that cannot be read now stops the crawl instead of allowing it.
- Ticket links were dropped as if they were share buttons; 29 February broke the year fix.
- The extraction eval now uses the real dedupe key, counts invented and repeated events separately, and never overwrites a report.

### Decisions
- D-20: quality before every PR. D-21: crawler security.

## [0.2.0] - 2026-12-14

Stage 2: event ingestion. Local events from the municipal agendas of Santa Fe and Paraná are crawled once a day, extracted with Claude Haiku 5.5 and stored in SQLite.

### Added
- Daily ingestion pass: `uv run python -m ingestion.run`.
  - Polite fetching: robots.txt and content signals are checked on every pass, with an identifying user agent and a pause between requests.
  - Pages are walked by URL patterns: Santa Fe's listing pages, and each event's detail page in Paraná.
  - Generic HTML cleanup, then LLM extraction into a validated `Event` schema with native structured output.
  - Years missing from the page are fixed in code using the stated weekday.
  - Upsert storage keyed by city, date, start time and title, with SQL portable to Postgres.
  - Raw HTML and a URL manifest are kept locally; a source with zero events raises an alert.
- Extraction eval: `uv run python -m evals.extraction`, with 31 hand-labeled events from real pages, and dated reports in `evals/reports/`. First result: 100% date and time, 100% cost, no invented events, about US$ 0.009 per run.

### Fixed
- Several functions of one show on the same day were merged into a single event.

### Decisions
- D-14: event sources. D-15: ingestion libraries. D-16: optional LangSmith tracing.
- D-17: Claude Haiku 5.5 as the default model. D-18: safeguards so the agent only talks about outings.
- D-19: Postgres on Supabase for the published demo.

## [0.1.0] - 2026-12-14

Stage 1: repo skeleton. Nothing runs yet. This release sets up the structure, the decisions and the way of working.

### Added
- Implementation plan in English and Spanish ([plan.en.md](docs/plan.en.md), [plan.es.md](docs/plan.es.md)), and the reference designs in `docs/design/`.
- Decision log D-01 to D-13 in `docs/decisions/`, one file per decision.
- Python 3.12 project with uv: `ingestion/`, `agent/`, `api/` and `evals/` packages, plus a smoke test (`uv run pytest`).
- `web/`: React + Vite + TypeScript from the official template (`npm run build`).
- `.env.example`, `data/` for the SQLite file, and a README in each folder.

### Decisions
- D-11: `main` holds releases only and `dev` is for integration. Stage PRs use squash, releases use a merge commit.
- D-12: the API is documented with FastAPI's OpenAPI (`/docs` and `/redoc`, always enabled). The agent uses LangChain v1 `create_agent`.
- D-13: all code is in English; the UI is in Spanish.

[0.2.0]: https://github.com/p4bloCabrol/adv/releases/tag/v0.2.0
[0.1.0]: https://github.com/p4bloCabrol/adv/releases/tag/v0.1.0
