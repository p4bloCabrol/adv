# ¿A dónde vamos? — Implementation plan and decisions

Dec 14, 2026 · Pablo Cabrol · [Versión en español](plan.es.md)

> This document rules. If anything in the code contradicts a decision, stop and ask. This document and `plan.es.md` are kept identical: every change goes to both in the same commit.

Domain terms stay in Spanish, as they appear in the code and the UI: `Plan` (an outing plan), `Paso` (a step or stop), `Evento` (event), `Recomendacion` (recommendation), *clavarse* (to have an outing go badly, to get burned), *a la gorra* (pay-what-you-want, passing the hat), *salida* (an outing).

## Working rules for Claude Code

- This document rules. If anything in the code contradicts a decision, stop and ask.
- One stage at a time, in order. Each stage gets its own branch, created from `dev`, and its own PR against `dev`; when it's done, stop and wait for Pablo's review. `main` is reached only through a release (D-11).
- Before introducing a library, a data source or an architecture change that is not in this document, write the decision in `docs/decisiones/` using the format below and ask for approval.
- No completion criterion counts as met without running the command that proves it and showing the output.
- No keys in the repo: everything through environment variables, with a documented `.env.example`.
- Do not store Google reviews or data beyond the `place_id`.
- Respect `robots.txt` and the terms of every crawled site, with at most one pass per day.
- Code and names in Spanish for the domain (`Plan`, `Paso`, `Evento`); in English for whatever belongs to the framework.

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
                  ├─> crawler ─> raw HTML ─> LLM extraction (Evento) ─> dedupe ─> SQLite
  Santa Fe agenda ┘

Per request
  web (PWA) ─> POST /chat (SSE) ─> agent (create_agent)
                                     ├─ buscar_eventos   ─> SQLite
                                     ├─ buscar_lugares   ─> Google Places (only place_id stored)
                                     └─ historial_salidas / registrar_salida ─> SQLite
                                   <─ Recomendacion (schema) ─> plan cards
```

Structure of the `adonde-vamos` repo:

| Folder | Contents |
|---|---|
| `ingesta/` | One crawler per source, LLM event extraction, deduplication. Run by hand or once a day |
| `agente/` | `create_agent`, tools and output schemas (Pydantic) |
| `api/` | FastAPI: `POST /chat` with SSE, `POST /salidas/{id}/resultado`, `GET /historial` |
| `web/` | React + Vite, installable on the phone, plan cards following the Claude Design layout |
| `datos/` | SQLite database: events, sessions, outings and results |
| `evals/` | Test cases for extraction and for the agent, with their script |
| `docs/decisiones/` | One file per decision, in the format of the decisions section |

## PoC design

The reference screens are in `docs/diseno/`. The web app (stage 5) and the schemas (stages 3 and 6) follow them.

- [`planes.png`](diseno/planes.png): chat with the agent's answer.
- [`como-les-fue.png`](diseno/como-les-fue.png): logging an outing.

### Plans screen
- **Header:** "VA" logo, "a dónde vamos?" and a `+` button to start a new request.
- **User message** in a dark bubble. **Agent intro** in a light bubble, with one short sentence (D-03).
- **Group profile chips** showing what the agent understood: people, kids' ages, day and time slot, transport and budget cap.
- **List / Map toggle.**
- **Plan card:**
  - rank number, title and risk tag (low in cyan, medium in gray);
  - summary: number of stops · duration · total cost;
  - steps on a timeline, each with time, name, short detail and cost tag (`Gratis`, `A la gorra`, `[$]`);
  - notice for crossing to Santa Fe through the tunnel, with the toll, when it applies;
  - signals for (✓, cyan) and against (!, pink) (D-05);
  - a 1–2 sentence explanation;
  - "Vamos con este plan" (primary, magenta) and "Cambiar algo" buttons.
- **Footer:** "El riesgo sale de reseñas de grupos parecidos al tuyo y de cómo les fue a ustedes en salidas anteriores." (Risk comes from reviews by groups like yours and from how your past outings went.)
- **Input:** "Contame cómo es la salida…" with a cyan send button.

### "¿Cómo les fue?" screen (how did it go?)
- Context at the top: day · plan name.
- **Result**, pick one: Salió bárbaro / great (cyan) · Zafó / it was OK (gray) · Nos clavamos / it went badly (magenta).
- **¿Qué pesó más? (what mattered most)**, several at once: Espera (wait), Ruido (noise), Precio (price), Nada para los chicos (nothing for the kids), Atención (service), Comida (food).
- **Actual spend per person**, in $.
- **"O contalo en un audio" (or tell it in a voice note):** audio needs transcription, which is not in the plan. A new decision must be written before implementing it (otherwise it stays out of the PoC).
- "Guardar" (save) button, magenta.

### What the design requires from the `Recomendacion` schema
- `perfil`: people, kids' ages, day and time slot, transport, budget cap.
- `Plan`: title, risk (`bajo | medio | alto`), signals (`a_favor[]`, `en_contra[]`), explanation, duration, total cost, crossing to Santa Fe (and toll).
- `Paso`: time, name, detail, cost (`gratis | a_la_gorra | pago`, with an approximate amount when paid), `place_id` or `evento_id`.
- The bracketed texts in the design (`[PRESUPUESTO]`, `[$ TOTAL]`, `[PEAJE]`, `[$]`) are data we don't have yet: they are never invented. They come from the request, from Places or from the database, and if there is no data no number is shown.

## Plan by stages

Claude Code builds the app one stage at a time: each stage is a branch and a PR, and work stops when it's done so Pablo can review it. A stage is done only when its criterion is met by a command that can be run, not by an opinion.

1. **Repo skeleton.**
   - Create `adonde-vamos` with the architecture folders, `pyproject.toml` (Python 3.12, uv), `web/` with Vite + React + TypeScript, an `.env.example` with no real keys and a `README.md` with the 2019 story and the goal.
   - Create `CLAUDE.md` with the working rules and `docs/decisiones/` with decisions D-01 to D-10 from this document, one file each.
   - **Done when:** `uv run pytest` and `npm run build` pass cleanly.
2. **Event ingestion.**
   - One crawler per source: one agenda from Paraná and one from Santa Fe. Before writing it, check `robots.txt` and whether there is RSS, iCal or open data (D-06).
   - LLM extraction to the `Evento` schema (title, date, time, venue, city, cost: free, pay-what-you-want or paid, kid-friendly, link to the source).
   - Deduplication and storage in SQLite. One command: `uv run python -m ingesta.correr`.
   - **Done when:** there are 30 hand-labeled events in `evals/eventos_esperados.json` and the extraction eval produces its number (validation section).
3. **Minimal console agent.**
   - `create_agent` with the tools `buscar_lugares` (Places, stores only `place_id`) and `buscar_eventos` (SQLite).
   - Structured output `Recomendacion`: group profile and 1 to 3 plans, each with 1 to 3 steps (D-04).
   - If a key fact about the group is missing, it asks instead of recommending.
   - **Done when:** `uv run python -m agente.cli "sábado a la tarde, 2 adultos y 2 chicos"` returns JSON valid against the schema.
4. **API.**
   - FastAPI with `POST /chat` (SSE, with `session_id`), `POST /salidas/{id}/resultado` and `GET /historial`.
   - **Done when:** every endpoint has tests with the mocked model, without real calls.
5. **Web app.**
   - Chat with progressive response, the plan cards from the design (steps with times, cost tag, Santa Fe crossing notice, risk with text) and the List / Map toggle.
   - Installable on the phone (manifest and service worker). Brand colors and logo.
   - **Done when:** the request → plans → pick a plan flow works on the phone against the local API.
6. **Outing memory.**
   - "¿Cómo les fue?" screen and tools `registrar_salida` and `historial_salidas`. The agent checks the history before recommending and mentions it if it changes the recommendation.
   - **Done when:** a test case shows that after logging "nos clavamos por la espera" (it went badly because of the wait) at a venue, that venue drops out of low risk.
7. **Agent evaluation.**
   - 10 to 15 requests with expectations checked by code (validation section). One command: `uv run python -m evals.agente`.
   - **Done when:** the report is generated and saved in `evals/reportes/` with its date.
8. **Published demo.**
   - Deploy of the API and the web app, README with screenshots, how to run it and the eval numbers.
   - **Done when:** there is a link that opens from someone else's phone.

## Decision log

Each decision records why it was chosen and how we'll know if it was a mistake. Each one is copied to `docs/decisiones/D-XX-<name>.md` with these same fields. A new decision or a change of course is added here before writing code, with the next number; a decision that changes is not deleted: it is marked as superseded and linked to the new one.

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
- **Decision:** the agent returns a schema-validated `Recomendacion`; the web app renders it as cards and text is kept for the intro sentence.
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
- **Decision:** the raw HTML is stored and a model extracts a schema-validated `Evento`; then duplicates across sources are removed.
- **Discarded:** hand-written CSS selectors per site (they break on every redesign).
- **Validated by:** the eval against 30 hand-labeled events. Plus an alert if a source returns zero events.

### D-09 · SQLite as the only database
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
  - `dev` is the integration branch. Each stage branches off `dev` as `etapa-N-<name>` and comes back through a PR.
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
  - **Agent:** built as the LangChain v1 docs describe: `create_agent` from `langchain.agents`, the model as a `"provider:model"` string, tools with the `@tool` decorator, typed arguments and a docstring (the docstring is what the model reads), and `response_format=Recomendacion` read from `result["structured_response"]`. Every schema field has a `Field(description=...)`. Before writing agent code, check the current official docs instead of relying on memory.
- **Discarded:** hand-written API docs (they drift from the code); a custom agent loop, or legacy APIs such as `AgentExecutor`, `initialize_agent` or `langgraph.prebuilt.create_react_agent` (replaced by `create_agent` in v1).
- **Validated by:** a test that compares `docs/api/openapi.json` with `app.openapi()`; a test that every tool has a docstring and every `Recomendacion` field has a description.
- **Revisit if:** the SSE events need richer documentation than the endpoint description gives (for example, AsyncAPI).

### Pending decisions
- Which model to use for the agent and which for extraction (decided in stage 2 with the eval in hand, comparing cost and accuracy).
- Where to deploy (stage 8).

## How we validate

Two evals run with one command each and leave a dated report in `evals/reportes/`. The thresholds are initial targets: if a threshold turns out to be wrong, it is changed with a new decision, not silently.

| What is measured | Data | How it's checked | Initial target |
|---|---|---|---|
| Extraction: correct date and time | 30 hand-labeled events | Exact match with expected | 90% or more |
| Extraction: cost correctly classified (free, pay-what-you-want, paid) | The same 30 | Exact match | 85% or more |
| Extraction: duplicates across sources | Hand-marked pairs | How many remain unmerged | None |
| Agent: valid answer | 10 to 15 requests | Validates against the `Recomendacion` schema | 100% |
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
- Which two agendas do we use? Decided at the start of stage 2.
