# ¿A dónde vamos? — Implementation plan and decisions

Dec 14, 2026 · Pablo Cabrol · [Versión en español](plan.es.md)

> This document rules. If anything in the code contradicts a decision, stop and ask. This document and `plan.es.md` are kept identical: every change goes to both in the same commit.

The code is in English and the UI in Spanish (D-13). Spanish terms that appear in this plan and in the UI: *salida* (an outing, `Outing` in code), *paso* (a step or stop, `Step`), *clavarse* (to have an outing go badly, to get burned), *a la gorra* (pay-what-you-want, passing the hat, `pay_what_you_want`).

## Working rules for Claude Code

- This document rules. If anything in the code contradicts a decision, stop and ask.
- One stage at a time, in order. Each stage gets its own branch, created from `dev`, and its own PR against `dev`; when it's done, stop and wait for Pablo's review. `main` is reached only through a release (D-11).
- Before introducing a library, a data source or an architecture change that is not in this document, write the decision in `docs/decisions/` using the format below and ask for approval.
- No completion criterion counts as met without running the command that proves it and showing the output.
- No keys in the repo: everything through environment variables, with a documented `.env.example`.
- Do not store Google reviews or data beyond the `place_id`.
- Respect `robots.txt` and the terms of every crawled site, with at most one pass per day.
- All code in English, including domain names (`Plan`, `Step`, `Event`); UI text in Spanish (D-13).

## Goal and scope

The proof of concept is a project to showcase AI engineering skills, not a business to validate. If it later turns out to be useful to someone, all the better; but every decision is made with what it demonstrates in mind.

What it has to do: from a natural-language request ("Saturday afternoon, 2 adults and 2 kids, low budget"), return up to 3 outing plans in Paraná and Santa Fe. Each plan has 1 to 3 stops and is ranked by the risk of *clavarse* (the outing going badly).

### In scope

- Two cities: Paraná and Santa Fe.
- Two crawled event sources (one per city) and Google Places for venues.
- A LangChain agent that builds plans with structured output.
- A web app installable on the phone that shows the plans as cards.
- A "how did it go?" log that the agent checks the next time.
- Measurable tests of event extraction and of the agent.

### Out of scope

- Native app, bookings, payments, user accounts and advertising.
- Monetization: left open, and it does not shape the design.
- Other cities or more than two event sources.

**Origin:** the idea dates from 2019 ("¿Dónde vamos?", iupicode pre-incubation). The intuition from back then, ranking what's on offer by the user's intent, still holds; what changes is that today a model understands that intent without three fixed questions.

## Architecture

There are two separate paths: event loading runs on its own once a day, and the agent answers each request by reading what is already in SQLite.

```
Daily load (offline)
  Paraná agenda ──┐
                  ├─> crawler ─> raw HTML ─> LLM extraction (Event) ─> dedupe ─> SQLite
  Santa Fe agenda ┘

Per request
  web (PWA) ─> POST /chat (SSE) ─> agent (create_agent)
                                     ├─ search_events   ─> SQLite
                                     ├─ search_places   ─> Google Places (only place_id stored)
                                     └─ outing_history / log_outing ─> SQLite
                                   <─ Recommendation (schema) ─> plan cards
```

Structure of the `adonde-vamos` repo:

| Folder | Contents |
|---|---|
| `ingestion/` | One crawler per source, LLM event extraction, deduplication. Run by hand or once a day |
| `agent/` | `create_agent`, tools and output schemas (Pydantic) |
| `api/` | FastAPI: `POST /chat` with SSE, `POST /outings/{id}/result`, `GET /history` |
| `web/` | React + Vite, installable on the phone, plan cards following the Claude Design layout |
| `data/` | SQLite database: events, sessions, outings and results |
| `evals/` | Test cases for extraction and for the agent, with their script |
| `docs/decisions/` | One file per decision, in the format of the decisions section |

## PoC design

The reference screens are in `docs/design/`. The web app (stage 5) and the schemas (stages 3 and 6) follow them.

- [`planes.png`](design/planes.png): chat with the agent's answer.
- [`como-les-fue.png`](design/como-les-fue.png): logging an outing.

### Plans screen
- **Header:** "VA" logo, "a dónde vamos?" and a `+` button to start a new request.
- **User message** in a dark bubble. **Agent intro** in a light bubble, with one short sentence (D-03).
- **Group profile chips** showing what the agent understood: people, kids' ages, day and time slot, transport and budget cap.
- **List / Map toggle.**
- **Plan card:**
  - rank number, title and risk tag (low in cyan, medium in gray);
  - summary: number of stops · duration · total cost;
  - steps on a timeline, each with time, name, short detail and cost tag (`Gratis`, `A la gorra`, `[$]`);
  - notice for crossing the tunnel to the other city (either way), with the toll, when it applies (D-23);
  - signals for (✓, cyan) and against (!, pink) (D-05);
  - a 1–2 sentence explanation;
  - "Vamos con este plan" (primary, magenta) and "Cambiar algo" buttons.
- **Footer:** "El riesgo sale de reseñas de grupos parecidos al tuyo y de cómo les fue a ustedes en salidas anteriores." (Risk comes from reviews by groups like yours and from how your past outings went.)
- **Input:** "Contame cómo es la salida…" with a cyan send button.

### "¿Cómo les fue?" screen (how did it go?)
- Context at the top: day · plan name.
- **Result**, pick one: Salió bárbaro / great (cyan) · Zafó / it was OK (gray) · Nos clavamos / it went badly (magenta).
- ~~**¿Qué pesó más? (what mattered most)**, several at once.~~ Replaced by a map of aspects (D-28): Espera (wait), Lugar (place), Comida (food), Ruido (noise), Precio (price), Atención (service), Para los chicos (for the kids) and Clima (weather), each "me gustó" (liked), "neutro" (neutral) or "lo odié" (hated), or left blank.
- **Actual spend per person**, in $.
- **"O contalo en un audio" (or tell it in a voice note):** audio needs transcription, which is not in the plan. A new decision must be written before implementing it (otherwise it stays out of the PoC).
- "Guardar" (save) button, magenta.

### What the design requires from the `Recommendation` schema
- `profile`: people, kids' ages, day and time slot, transport, budget cap.
- `Plan`: title, risk (`low | medium | high`), signals (`signals_for[]`, `signals_against[]`), explanation, duration, total cost, tunnel crossing (and toll) (D-23).
- `Step`: time, name, detail, venue, address and city (D-23), cost (`free | pay_what_you_want | paid`, with an approximate amount when paid), `place_id` or `event_id`.
- The bracketed texts in the design (`[PRESUPUESTO]`, `[$ TOTAL]`, `[PEAJE]`, `[$]`) are data we don't have yet: they are never invented. They come from the request, from Places or from the database, and if there is no data no number is shown.

## Plan by stages

Claude Code builds the app one stage at a time: each stage is a branch and a PR, and work stops when it's done so Pablo can review it. A stage is done only when its criterion is met by a command that can be run, not by an opinion.

1. **Repo skeleton.**
   - Create `adonde-vamos` with the architecture folders, `pyproject.toml` (Python 3.12, uv), `web/` with Vite + React + TypeScript, an `.env.example` with no real keys and a `README.md` with the 2019 story and the goal.
   - Create `CLAUDE.md` with the working rules and `docs/decisions/` with decisions D-01 to D-10 from this document, one file each.
   - **Done when:** `uv run pytest` and `npm run build` pass cleanly.
2. **Event ingestion.**
   - One crawler per source: one agenda from Paraná and one from Santa Fe. Before writing it, check `robots.txt` and whether there is RSS, iCal or open data (D-06).
   - LLM extraction to the `Event` schema (title, date, time, venue, city, cost: free, pay-what-you-want or paid, kid-friendly, link to the source).
   - Deduplication and storage in SQLite. One command: `uv run python -m ingestion.run`.
   - **Done when:** there are 30 hand-labeled events in `evals/expected_events.json` and the extraction eval produces its number (validation section).
3. **Minimal console agent.**
   - `create_agent` with the tools `search_places` (Places, stores only `place_id`) and `search_events` (SQLite).
   - Structured output `Recommendation`: group profile and 1 to 3 plans, each with 1 to 3 steps (D-04).
   - If a key fact about the group is missing, it asks instead of recommending.
   - **Done when:** `uv run python -m agent.cli "sábado a la tarde, 2 adultos y 2 chicos"` returns JSON valid against the schema.
4. **API.**
   - FastAPI with `POST /chat` (SSE, with `session_id`), `POST /outings/{id}/result` and `GET /history`.
   - **Done when:** every endpoint has tests with the mocked model, without real calls.
5. **Web app.**
   - Chat with progressive response, the plan cards from the design (steps with times, cost tag, tunnel crossing notice, risk with text) and the List / Map toggle.
   - Installable on the phone (manifest and service worker). Brand colors and logo.
   - **Done when:** the request → plans → pick a plan flow works on the phone against the local API.
6. **Outing memory.**
   - "¿Cómo les fue?" screen, which logs the result, and the `outing_history` tool, which reads it (D-28). The agent checks the history before recommending and mentions it if it changes the recommendation.
   - **Done when:** a test case shows that after logging "nos clavamos por la espera" (it went badly because of the wait) at a venue, that venue drops out of low risk.
7. **Agent evaluation.**
   - 10 to 15 requests with expectations checked by code (validation section). One command: `uv run python -m evals.agent`.
   - **Done when:** the report is generated and saved in `evals/reports/` with its date.
8. **Published demo.**
   - Deploy of the API and the web app, README with screenshots, how to run it and the eval numbers.
   - **Done when:** there is a link that opens from someone else's phone.

## Decision log

Each decision records why it was chosen and how we'll know if it was a mistake. Each one is copied to `docs/decisions/D-XX-<name>.md` with these same fields. A new decision or a change of course is added here before writing code, with the next number; a decision that changes is not deleted: it is marked as superseded and linked to the new one.

### D-01 · LangChain with create_agent, no LangGraph
- **Context:** the flow is ask, search, build plans and answer. The loops that show up (ask for what's missing, relax a constraint) are handled by the agent's own loop.
- **Decision:** a single agent with `create_agent` and tools. No explicit graphs or multiple agents.
- **Discarded:** LangGraph (complexity without a loop that needs it); several agents talking to each other (theater for this task).
- **Revisit if:** a flow appears that the agent can't handle alone, for example pausing for several days and resuming the same thread.

### D-02 · Python service plus installable web app, no native app
- **Context:** the demo must open from a link; the frontend is Pablo's strong suit.
- **Decision:** FastAPI for the agent and React + Vite installable on the phone (PWA).
- **Discarded:** React Native (adds a front that doesn't serve the goal); everything in one process (mixes the agent with the UI).
- **Revisit if:** something is needed that the browser doesn't provide, such as reliable notifications on iPhone.

### D-03 · Answer in structured blocks, not free text
- **Context:** in a chat, a list of options is understood at first glance if it looks like cards.
- **Decision:** the agent returns a schema-validated `Recommendation`; the web app renders it as cards and text is kept for the intro sentence.
- **Discarded:** text only (hard to compare and to test in code).
- **Validated by:** zero answers failing the schema in the agent eval.

### D-04 · The unit is the plan, not the venue
- **Context:** in 2019 it came up that an outing is usually an activity plus eating, because the trip is already paid for; and today many people can only do one thing.
- **Decision:** a plan has 1 to 3 steps. A venue or an event is a step. Up to 3 plans per answer.
- **Discarded:** recommending standalone venues (doesn't cover the multi-stop outing).
- **Validated by:** test cases expecting a one-step plan and others expecting two.

### D-05 · Risk of *clavarse* in three levels, not a score
- **Context:** for someone with little money and a single outing, not getting it wrong matters more than finding the best place.
- **Decision:** each plan has low, medium or high risk, with the signals for and against that explain it.
- **Discarded:** stars or a 1–10 number (false precision, and they don't say why).
- **Validated by:** every signal being traceable to a review, a venue fact or the group's history.

### D-06 · Two data sources: Google Places for venues and crawled agendas for events
- **Context:** what's free, what's pay-what-you-want and what's happening this weekend isn't on Google. The Places API returns at most 5 reviews per venue and doesn't allow storing them; only the `place_id` can be stored without limit.
- **Decision:** from Places only the `place_id` is stored and the rest is fetched on demand. Events are crawled from one Paraná agenda and one Santa Fe agenda.
- **Discarded:** crawling Google Maps (against its terms); using Google only (loses the free offer).
- **Rules:** respect `robots.txt` and each site's terms; prefer RSS, iCal or open data when available; one pass per day; always store the source link and show it.

### D-07 · Offline daily load; the agent doesn't browse live
- **Context:** browsing on every request is slow, expensive and impossible to test repeatably.
- **Decision:** ingestion runs separately and stores in SQLite; the agent only queries the database.
- **Discarded:** live web search as an agent tool.
- **Revisit if:** events that appear the same day turn out to matter and the daily load misses them.

### D-08 · LLM extraction of events to a fixed schema
- **Context:** each agenda has a different format and changes it without notice.
- **Decision:** the raw HTML is stored and a model extracts a schema-validated `Event`; then duplicates across sources are removed.
- **Discarded:** hand-written CSS selectors per site (they break on every redesign).
- **Validated by:** the eval against 30 hand-labeled events. Plus an alert if a source returns zero events.

### D-09 · SQLite as the only database
- **Status:** partially superseded by D-19 (Postgres on Supabase for the published demo; SQLite stays for local work).
- **Context:** it's a proof of concept with a single user at a time.
- **Decision:** one SQLite file for events, sessions, outings and results.
- **Discarded:** Postgres or a vector database (no problem needs them yet).
- **Revisit if:** the deploy target doesn't allow a persistent disk.

### D-10 · Memory as a "how did it go?" log
- **Context:** the one thing Google doesn't have is how each outing went for each kind of group.
- **Decision:** after the outing, the result (bárbaro / great, zafó / OK, nos clavamos / went badly), reasons and actual spend are logged. The agent checks that history before recommending.
- **Discarded:** taste profiles inferred by the model (they can't be verified).
- **Validated by:** the stage 6 test.

### D-11 · `main` and `dev` branches, releases with semantic versioning
- **Context:** the plan calls for one branch and PR per stage but doesn't say against which branch. Pablo wants `main` to reflect only published versions.
- **Decision:**
  - `main` holds only releases. Every merge to `main` gets a `vX.Y.Z` tag and a GitHub release with notes.
  - `dev` is the integration branch. Each stage branches off `dev` as `stage-N-<name>` and comes back through a PR.
  - A release is a PR from `dev` to `main`, followed by the tag.
  - Stage PRs go into `dev` with squash (one commit per stage); releases go into `main` with a merge commit, so `dev` and `main` don't diverge. The repo ruleset only allows merge and squash.
  - Semantic versioning while it's a PoC: `0.N.0` when stage N closes, `0.N.1`, `0.N.2`… for fixes, and `1.0.0` with the published demo (stage 8).
  - Exception: the initial commit goes straight to `main` and `dev` branches off it.
  - Commits and PRs without AI authorship lines (`Co-Authored-By: Claude…`, "Generated with Claude Code").
- **Discarded:** `main` only with PRs (mixes what's published with work in progress); full git-flow with `release/*` and `hotfix/*` branches (too much ceremony for one person).
- **Revisit if:** keeping `dev` and `main` in sync costs more than it gives, for example if every stage always ends in a release.

### D-12 · Official documentation for the API and official LangChain APIs for the agent
- **Context:** Pablo wants the API and the agent built and documented the standard way, so anyone who knows FastAPI or LangChain can read them without learning house conventions.
- **Decision:**
  - **API:** the documentation is the OpenAPI that FastAPI generates, served at `/docs` (Swagger UI) and `/redoc`. They stay enabled in every environment, including the published demo, so the project's web app and README can link to them. Every endpoint declares Pydantic request and response models, `summary`, `description`, `tags` and its error responses. The schema is exported to `docs/api/openapi.json`; a test fails if the file is out of date. The SSE events of `POST /chat` are Pydantic models too, referenced in the endpoint description, because OpenAPI can't describe a stream.
  - **Agent:** built as the LangChain v1 docs describe: `create_agent` from `langchain.agents`, the model as a `"provider:model"` string, tools with the `@tool` decorator, typed arguments and a docstring (the docstring is what the model reads), and `response_format=Recommendation` read from `result["structured_response"]`. Every schema field has a `Field(description=...)`. Before writing agent code, check the current official docs instead of relying on memory.
- **Discarded:** hand-written API docs (they drift from the code); a custom agent loop, or legacy APIs such as `AgentExecutor`, `initialize_agent` or `langgraph.prebuilt.create_react_agent` (replaced by `create_agent` in v1).
- **Validated by:** a test that compares `docs/api/openapi.json` with `app.openapi()`; a test that every tool has a docstring and every `Recommendation` field has a description.
- **Revisit if:** the SSE events need richer documentation than the endpoint description gives (for example, AsyncAPI).

### D-13 · All code in English; the UI in Spanish
- **Context:** the repo is a portfolio piece, read by people who don't speak Spanish. Folder names like `ingesta/` or `datos/` meant nothing to them, and the earlier rule (Spanish for the domain, English for the framework) mixed both languages in every file.
- **Decision:** everything in code is in English: folders, modules, classes, functions, tools, endpoints, database tables, file names and branch names (`stage-N-<name>`). The UI text is in Spanish, because the users are in Paraná and Santa Fe. The plan stays bilingual. Supersedes the "Spanish for the domain" working rule.
- **Discarded:** keeping Spanish folder names with a README per folder as translation (the reader depends on opening each README); renaming only the folders (leaves a mix inside the code).
- **Revisit if:** a Spanish domain term has no faithful English equivalent; then keep the Spanish word in the code and explain it in the glossary.

### D-14 · Event sources: the municipal agendas of Santa Fe and Paraná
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

### D-15 · Libraries for ingestion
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

### D-16 · LangSmith tracing, optional and off by default
- **Context:** to debug extraction and the agent, it helps to see each model call: input, output, tokens, cost and time. LangChain sends traces to LangSmith with environment variables only, no code.
- **Decision:** `LANGSMITH_TRACING`, `LANGSMITH_API_KEY` and `LANGSMITH_PROJECT` in `.env`, with tracing off by default. It is turned on to debug or to review an eval. What gets traced (agenda HTML, user requests) is stored on LangSmith's servers.
- **Discarded:** our own logging of every call (reinvents what LangSmith gives); OpenTelemetry (needs a backend we don't have).
- **Revisit if:** user requests include personal data that shouldn't leave our infrastructure.

### D-17 · Claude Haiku 5.5 as the default model
- **Context:** the pending decision was which model to use for extraction and for the agent. Pablo has used Haiku with good prompts at a very low cost, and the tasks are narrow: extract fields and build plans from a few tools.
- **Decision:** `claude-haiku-5-5` for extraction and for the agent. The extraction eval confirms it: if it misses the targets (date and time ≥ 90%, cost ≥ 85%), try `claude-sonnet-5-5` and record the change as a new decision. The model ID lives in configuration, not in code.
- **Discarded:** starting with a larger model "just in case" (more cost without evidence that it's needed); comparing three models up front (spends on evals before there's a reason).
- **Validated by:** the extraction eval (stage 2) and the agent eval (stage 7).

### D-18 · Safeguards: the agent only talks about outings
- **Context:** a public chat will get requests to write code, discuss philosophy, or ignore its instructions. Each one costs money and can make the app say things it shouldn't.
- **Decision:** five layers, built with LangChain v1 middleware (D-12):
  1. **Topic gate:** a `before_agent` middleware asks Haiku to classify the request (an outing in Paraná or Santa Fe, or not). Off-topic requests get a fixed reply and end there, with no agent run and no tool calls.
  2. **Schema-bound answer:** the agent can only return a `Recommendation` (plans, a question, or out of scope). The only free text is a short intro with a maximum length (D-03).
  3. **Per-request caps:** `ModelCallLimitMiddleware`, `ToolCallLimitMiddleware`, a maximum length for the user message, and a bounded `max_tokens`.
  4. **API limits (stage 4):** requests per device and IP per day (D-25), plus a monthly spend limit set in the Anthropic console.
  5. **Crawled text is data:** event text reaches the model marked as event content, and tools return schema fields only, never loose text.
  - If Anthropic's safety filter refuses a request (`stop_reason: "refusal"`; Haiku has no automatic fallback), the user gets the same fixed reply.
- **Discarded:** relying on the system prompt alone (easy to get around); an external moderation service (another dependency for a problem the topic gate covers).
- **Validated by:** off-topic and manipulation requests in the agent eval (stage 7), all of which must end as out of scope. Target: 100%.

### D-19 · Supabase (Postgres) as the database of the published demo
- **Context:** D-09 said to revisit SQLite if the deploy has no persistent disk. Pablo has no server of his own, and Supabase is easy to set up.
- **Decision:** in stage 8, the database moves to Supabase (Postgres). Until then, SQLite for local work and tests. From now on, SQL is written so it runs on both (for example `INSERT … ON CONFLICT`, not `INSERT OR REPLACE`), and all database access lives in one module, so the switch touches only that module. Partially supersedes D-09 (SQLite stays for local work).
- **Discarded:** a server with a persistent disk (Pablo has none); Turso (hosted SQLite: less code to change, but less known than Supabase).
- **Revisit if:** the Supabase free tier gets in the way, for example by pausing the project after a period without use.

### D-20 · Quality before every PR: review, tests without blind spots, CI
- **Context:** the stage 2 code reached `main` without a code review. The second real pass stored every event twice: a key changed and old rows had no migration. A retro review then found 9 more real issues that tests and the eval had missed. Pablo wants every commit meant for a PR reviewed first, tests that hunt for blind spots, and only methods that still add value with current agents (verified, not assumed).
- **Decision:**
  - **Review with official tools.** Claude Code's built-in `/code-review medium --include-nits dev...HEAD` finds correctness bugs and follows `CLAUDE.md`. A root `REVIEW.md` adds the project rules a generic reviewer can't know and asks it to check the diff against its stage in the plan. `--include-nits` is needed: on Opus 5.5, `CLAUDE.md` violations come out as nits, which are hidden by default.
  - **No custom review skill for now.** Checking against a spec is not documented for `/code-review`. It is tested on the next PR by planting a requirement gap. Only if it misses it, a small `pr-spec-review` skill is added, adapted from Matt Pocock's MIT `code-review` (pinned, credited, with no recursive reviews).
  - **A `verify` skill** (`.claude/skills/verify/`): Claude Code runs a project skill with that name before each commit. It runs tests with coverage, `ruff`, and the web build when `web/` changed.
  - **Tests that hunt for blind spots:** branch coverage (`pytest-cov`) as a map; property-based tests (`hypothesis`) for pure functions; mutation testing (`mutmut`), which plants small bugs and shows the ones no test catches.
  - **`ruff`** for Python lint and format (`oxlint` already covers `web/`).
  - **CI on GitHub Actions:** `ci.yml` runs tests, ruff and the web build on every PR into `dev` or `main`, as a required status check. `mutation.yml` runs `mutmut` on Linux when a PR gets the `mutation` label or by hand: mutmut 3 needs `fork()` and hangs on native Windows.
  - **Rules grow from evidence:** a new rule is added when a mistake repeats. A new technology adds its linter and nothing else until then.
- **Discarded:** one review skill per language (PRs mix languages, and the common rules would be duplicated); installing the whole `mattpocock-skills` plugin (it collides with the built-in `/code-review`, has an open issue where sub-agents multiply, and updates itself); reusing Pablo's global reviewers as they are (written for a TypeScript and Supabase project, with an i18n rule that doesn't apply here); running `mutmut` locally (it hung Pablo's machine).
- **Validated by:** every PR has a "Review" section and a green CI run; the mutation score before and after each round of new tests is shown in the PR.
- **Revisit if:** `/code-review` misses spec gaps (then add `pr-spec-review`), or CI time grows enough to slow PRs down.

### D-21 · Crawler security: the sites and the model's output are untrusted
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

### D-22 · Google Places: Text Search (New) with reviews, a few calls per request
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

### D-23 · Every step says where, and the group's city comes first
- **Context:** the first real runs of the agent (stage 3) showed two gaps. Plans never said where each step was: `Step` had no venue or address, so not even Paraná's stored addresses reached the user, and Santa Fe events had no address at all because only the listings were read (D-14), which don't show it; each event's detail page does ("Dónde: Ríos de Gula, 1 de enero 1400, Santa Fe", checked on 2026-12-16). And both cities were searched the same way, so a group with no city stated got plans across the tunnel. Pablo: the place is key; looking it up on Google is a bad strategy; the group's own city comes first and the other one is plan B.
- **Decision:**
  - Each `Step` carries `venue`, `address` and `city`, filled in by code from what the tool returned (the event row, or the Places result), never by the model.
  - Santa Fe is crawled like Paraná: listings plus each event's detail page (amends D-14). That is about 35 more pages and model calls per daily pass (about 70 s of polite pauses and under one US cent of Haiku); failures stay capped as before.
  - The group's city comes first and the other city is plan B. If the request doesn't say the city, it is Paraná, and the profile shows it so the user can correct it.
  - Crossing the tunnel is decided in code from the steps' cities (`crosses_tunnel`, either way). It adds a signal against, and plans in the group's own city are ranked before plan-B plans, then by risk.
- **Discarded:** looking up event venues on Google Places (a second source can disagree with the agenda, costs a call per event, and the agenda already has the address); asking for the city on every request (one more question on almost every request, when most users are in Paraná).
- **Revisit if:** users from Santa Fe become the majority, or a source stops publishing addresses.

### D-24 · The API: FastAPI with its built-in SSE, sessions in our own tables
- **Context:** stage 4 needs an HTTP API between the web app and the agent: a chat that streams progress, sessions so the agent remembers what it asked, and outings to log how they went (D-10). Checked on 2026-12-16: FastAPI has had built-in Server-Sent Events (`fastapi.sse`) since 0.135 (latest 0.168), with events typed as Pydantic models. LangGraph's checkpointer keeps conversations in its own tables and needs one package per database.
- **Decision:**
  - `fastapi` (≥ 0.135, for `fastapi.sse.EventSourceResponse`) and `uvicorn` to run it.
  - `POST /chat` streams typed SSE events: `progress` (each tool the agent calls), then `answer` (with `session_id` and the `Recommendation`) or `error`.
  - The conversation lives in our own `sessions` and `messages` tables, in `store.py`, with portable SQL (D-19). Each turn passes the earlier turns to the agent.
  - `POST /outings` saves the chosen plan ("Vamos con este plan"): title, day, and each step's `event_id` or `place_id`, time and cost. Nothing from Google but `place_id` (D-06). `POST /outings/{id}/result` logs the result (great, ok, bad), the reasons from the design and the actual spend per person; `GET /history` lists outings with their results.
  - A plan with a Google Places step is stored without the model's words about it (title, explanation, signals): only its steps' IDs, times and costs, its risk and a generic title ("Salida del 19/12"). Those words repeat ratings and reviews, and opinions change, so they'd turn stale; the place is looked up again when needed. Plans made only of our agenda events are stored whole.
  - There are no accounts (out of scope): the web app sends a random device ID in a header, enough to group a person's outings and limits. It is not authentication.
- **Discarded:** `sse-starlette` (FastAPI has SSE built in now); LangGraph's checkpointer (its own tables outside `store.py`, against D-19, and another package for Postgres); keeping conversations in memory (lost on every restart).
- **Revisit if:** the web app needs accounts, or a conversation outgrows what fits in one request.

### D-25 · Per-person daily limit (D-18 layer 4)
- **Context:** the published demo calls a paid model and Google Places for anyone with the link. Pablo won't run it as a service: one search per person per day is enough to show it.
- **Decision:**
  - Per day, at most 10 messages and 1 answer with plans. Once the plans answer is given, the rest of the day gets `429` with a fixed Spanish message. Questions and out-of-scope answers count only toward the 10.
  - A person is counted by device ID and by IP, separately: either one reaching the limit blocks. The IP is stored only as a salted hash (`ADV_IP_SALT`). Trusting `X-Forwarded-For` waits for the deploy (stage 8), behind a known proxy.
  - `ADV_DAILY_MESSAGES` (10) and `ADV_DAILY_PLANS` (1) are settings; `0` means no limit, for local work.
  - The counters live in a `usage` table in `store.py`, so they move to Supabase with the rest (D-19).
  - The monthly spend cap is set in the Anthropic console (D-18).
- **Discarded:** `slowapi` (few releases in two years, and it keeps counters outside our database); a limit per IP only (a whole office or school shares one IP).
- **Revisit if:** people need more than one search a day, or the counts show abuse.

### D-26 · The web app: plain CSS, a hand-written PWA, Google Maps Embed for the map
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

### D-27 · Share a plan: as text through the phone's share menu, then as an image
- **Context:** Pablo asked to send a plan to WhatsApp or social networks. Checked on 2026-12-17: the Web Share API (`navigator.share`) opens the phone's share menu, but it and the Clipboard API only exist over HTTPS or on `localhost`; Google Maps URLs (`https://www.google.com/maps/dir/?api=1…`) open a route in Google Maps with no key and no cost; Places content shown without a Google map needs the Google Maps credit (D-22).
- **Decision:**
  - Each plan card and the confirmation screen get a "Compartir" button. It builds a plain-text message: the title, the day and time of day, each step (time, name, where, cost), the summary and a Google Maps link with the route.
  - It uses `navigator.share` when the browser has it. Otherwise it copies the text with the Clipboard API. Without either (plain HTTP on the LAN), it shows the text with a "Copiar" button that uses `document.execCommand('copy')`, deprecated but the only copy that works there; if the browser refuses, the text is copied by hand. Closing the share menu does nothing.
  - Google Places content stays in the app and on Google's map: a Places step goes into the text as only its time, its cost and "Lugar en el link de Google Maps" (not even the model's line about it, written from Places data), and the Maps link opens the venue by its `place_id` (D-06, D-22). Nothing goes to the server, and no library is added.
  - First the text, in its own PR. Then the image, in another one: a card drawn with canvas and shared as a file. The image shows agenda data only; Places steps point to the Maps link.
  - A link that shows a preview card when pasted needs the published site and a page per plan, so it waits for stage 8.
- **Discarded:** a sharing library (Web Share is built into the browser); a `wa.me` link (WhatsApp only).
- **Status (2026-12-18): hidden until the app is published and has logins.** Testing the image showed that Google's terms forbid taking Places content out of the service: they bar resharing it, copying business names or addresses, and creating content based on it (Maps Platform Terms 3.2.3(a) and (c)). So a shared text or image can't name a Places venue, and even the model's title is written from Places data. The way the terms allow is a link to the plan in our app, where the content is shown inside the service; that needs the published site, saved plans and logins. The "Compartir" button is removed from the screens and a test keeps it out. Its share and copy mechanism stays (`shareOrCopy`, `copyFromBox` in `web/src/lib/share.ts`, and `ShareButton.tsx`) for then; the message itself must be redone, because the model's title can name a Places venue.
- **Revisit when:** the app is published and has logins.

### D-28 · Outing memory: the screen logs, the agent reads, code enforces
- **Context:** stage 6 (D-10). The API from stage 4 already saves outings and their results. Pablo asked for a map of how each aspect went ("me gustó / neutro / lo odié", not stars) in place of the design's "¿Qué pesó más?" list.
- **Decision:**
  - **Logging:** only from the "¿Cómo les fue?" screen, through the API. There is no `log_outing` tool, so the model never writes to the database (D-18).
  - **What is logged:** the overall result (salió bárbaro / zafó / nos clavamos), then a map of 8 aspects, each "me gustó", "neutro" or "lo odié", any of them blank: Espera, Lugar, Comida, Ruido, Precio, Atención, Para los chicos and Clima. Then the actual spend per person. Results logged earlier with the reasons list are migrated: each reason becomes "lo odié" in its aspect.
  - **Reading:** the `outing_history` tool gives the device's logged outings, newest first, at most 10: day, result, aspects in Spanish, spend and steps. A Places step goes as its `place_id`, since nothing else from Google is stored (D-06); an event step as its title, venue and city from our agenda. Search results at a venue the group logged also carry `last_outing` ("nos clavamos: la espera"), so the model sees it where it chooses (found running it with the real model).
  - **Enforced in code** after the model's answer, like the other checks in D-23:
    - a plan with a step at a venue whose latest result was "nos clavamos" gets at least medium risk, and a signal against: "La última vez se clavaron en {lugar}", with the aspects they hated;
    - "salió bárbaro" adds a signal for: "La última vez les fue bárbaro en {lugar}";
    - "zafó" adds a signal against only if they hated some aspect: "La última vez en {lugar} no les gustó: {aspectos}";
    - Clima is logged but never counted against a venue;
    - once the log speaks for a venue of the plan, the model's own signals about earlier outings are dropped from that plan, so it isn't said twice;
    - the latest visit is the outing whose day came last; an agenda event with no venue counts as its own venue;
    - the per-request call limits (D-18) grow by one each for the `outing_history` call: 7 tool calls and 9 model calls;
    - the plans are ranked again.
  - **Same venue:** a Places step by `place_id`; an event step by venue and city, without accents or case, so another event at the same venue counts.
  - **When the screen is offered:** on opening the app, if an outing's day has passed with no result, a banner asks "¿Cómo les fue en {plan}?", with "Contar" and "Ahora no" (hidden until the next day).
- **Discarded:** `log_outing` in the chat (the topic gate would have to let those messages in, and the model would write to the database); stars (Pablo: a three-level feeling per aspect says where it hurt); the voice note in the design (needs transcription and its own decision).
- **Revisit if:** results logged in the chat are needed, or one device is shared by several groups.

### D-29 · Web interaction tests: Testing Library on jsdom
- **Context:** the web's tests render components to HTML (`react-dom/server`, D-26), so they check what a screen shows but not what tapping or typing does. Stage 6 added a screen with choices, keyboard handling and focus, and a review found bugs only interaction shows ("+" on that screen, focus lost). Checked on 2026-12-18: `@testing-library/react` 16.3 supports React 19; it needs `@testing-library/dom` 10; `jsdom` 31 runs on the Node 22 in use.
- **Decision:**
  - Three dev dependencies: `jsdom` (a browser in Node), `@testing-library/react` and its required `@testing-library/dom`. Taps and keys go through `fireEvent`, which comes with them; no `user-event`.
  - Vitest stays on the `node` environment; only interaction tests opt in to jsdom, with `// @vitest-environment jsdom` at the top of the file. Pure logic tests stay fast.
  - Interaction tests query the screen the way a person finds things: by role and name ("Guardar", "Espera: Lo odié"), not by CSS class.
- **Discarded:** `@testing-library/user-event` (closer to a real user, but `fireEvent` covers taps and arrow keys here, and it is one more dependency); `happy-dom` (faster, but less complete than jsdom for focus and ARIA); Playwright or another browser runner (a real browser, but heavy for a few screens; the manual phone test covers the real browser).
- **Revisit if:** the tests need real typing behavior (IME, selection) or a real browser.

### D-30 · The agent eval runs the real model in a fixed, made-up world
- **Context:** stage 7 measures the agent with the real model (D-17) against the targets in "How we validate". Its tools read the agenda and Google Places. Real data changes every day, so runs wouldn't be comparable, and Google's terms and D-06 forbid storing Places answers to replay them.
- **Decision:**
  - The real model runs through `agent.core.recommend`, the same path as production: middleware, tools and code checks.
  - The world is fixed and made up by hand: a fixed "now" (Thursday 2026-12-17, 15:00, Argentina), a small made-up agenda (`evals/agent_world/agenda.json`) and made-up venues (`evals/agent_world/places.json`), served to the Places client with `httpx.MockTransport` in Places (New) shape. No Google data is stored, Places costs nothing, and the data never changes between runs.
  - 14 cases (`evals/agent_world/cases.json`) with expectations checked in code: the plan's metrics, off-topic requests (D-18), and the two real cases seen in use ("feria en Paraná" with a Santa Fe fair; "desde Paraná" shown as assumed).
  - The checks are pure functions tested without the model (D-20). The report goes to `evals/reports/agent-<date>.md` and `.json`, with tokens and cost. `--repeat N` runs each case N times, because runs vary.
- **Discarded:** recording real Places answers (forbidden by Google's terms and D-06); live Places and live agenda (they cost money each run and change every day, so a drop in score couldn't be told from a change in the data); an LLM judge (the targets can be checked in code).
- **Revisit if:** the made-up world drifts from what the real sites and Places return; then add a by-hand smoke run on real data.

### Pending decisions
- ~~Which model to use for the agent and which for extraction.~~ Decided in D-17.
- Where to deploy the API and the web app (stage 8). The database is decided in D-19.

## How we validate

Two evals run with one command each and leave a dated report in `evals/reports/`. The thresholds are initial targets: if a threshold turns out to be wrong, it is changed with a new decision, not silently.

| What is measured | Data | How it's checked | Initial target |
|---|---|---|---|
| Extraction: correct date and time | 51 hand-labeled events (30 at first; Santa Fe event pages added with D-23) | Exact match with expected | 90% or more |
| Extraction: cost correctly classified (free, pay-what-you-want, paid) | The same 51 | Exact match | 85% or more |
| Extraction: venue and address (D-23) | Events labeled with their place, including events with none | Venue name contained either way; street and number exactly the same | 90% or more |
| Extraction: duplicates across sources | Hand-marked pairs | How many remain unmerged | None |
| Agent: valid answer | 10 to 15 requests | Validates against the `Recommendation` schema | 100% |
| Agent: respects constraints | The same requests | Budget, city and date of the request; no expired events | 100% |
| Agent: number of steps | Requests asking for something short or free | At least one one-step plan | 100% |
| Agent: asks when data is missing | Deliberately incomplete requests | Returns a question, not plans | 100% |
| Agent: uses history | A case with "nos clavamos" logged | That venue doesn't come back as low risk | Pass |

Agent tests that don't depend on the model (schemas, endpoints, SQLite queries) run with the mocked model and are part of `uv run pytest`. Evals with the real model are run separately because they cost money.

Beyond the numbers, Pablo uses the app on real outings and logs how they went. Those outings are added as new eval cases.

## Risks and open questions

| Risk | What happens | What we do |
|---|---|---|
| An agenda doesn't allow crawling or has no structured data | Only one city has events | Look for another source in that city before writing code; if there is none, settle it with a new decision |
| Agendas change their HTML | Ingestion returns zero events without warning | Per-source alert on zero events (D-08) |
| Few reviews per venue (max 5 in Places) | The *clavarse* risk rests on little evidence | Show where each signal comes from and lower confidence when evidence is thin |
| Model cost in evals | Running them often gets expensive | Mocked model in pytest; real evals run by hand |
| Google's Ask Maps arrives in Argentina | Reading reviews stops being a differentiator | Doesn't affect the goal of showcasing skills; what's ours is still local events and history |

Open questions:
- Does the price gap for eating out between Paraná and Santa Fe still exist? It's a 2019 data point. Until it's verified, the agent doesn't claim it.
- ~~Which two agendas do we use?~~ Decided in D-14.
