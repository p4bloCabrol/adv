# Decisions

One file per decision. The decision log in [plan.en.md](../plan.en.md) and [plan.es.md](../plan.es.md) is the source; these files repeat it so each decision has a stable link.

## How to add or change one

1. Write it in both plan files first, with the next number, before writing any code.
2. Copy it here as `D-XX-<short-name>.md`, using the fields below.
3. A decision that changes is never deleted: set its status to `superseded by D-YY` and link the new one.

```markdown
# D-XX · Title

**Status:** proposed | accepted | superseded by D-YY · YYYY-MM-DD

- **Context:** what problem or fact forces a choice.
- **Decision:** what we do.
- **Discarded:** what else we considered, and why not.
- **Validated by / Revisit if:** how we'll know it was a mistake.
```

## Index

| # | Decision | Status |
|---|---|---|
| [D-01](D-01-langchain-create-agent.md) | LangChain with create_agent, no LangGraph | accepted |
| [D-02](D-02-python-service-pwa.md) | Python service plus installable web app, no native app | accepted |
| [D-03](D-03-structured-answer.md) | Answer in structured blocks, not free text | accepted |
| [D-04](D-04-plan-not-venue.md) | The unit is the plan, not the venue | accepted |
| [D-05](D-05-three-risk-levels.md) | Risk of *clavarse* in three levels, not a score | accepted |
| [D-06](D-06-places-and-agendas.md) | Two data sources: Google Places for venues and crawled agendas for events | accepted |
| [D-07](D-07-daily-offline-load.md) | Offline daily load; the agent doesn't browse live | accepted |
| [D-08](D-08-llm-event-extraction.md) | LLM extraction of events to a fixed schema | accepted |
| [D-09](D-09-sqlite-only.md) | SQLite as the only database | partially superseded by D-19 |
| [D-10](D-10-how-did-it-go-memory.md) | Memory as a "how did it go?" log | accepted |
| [D-11](D-11-branches-and-semver.md) | `main` and `dev` branches, releases with semantic versioning | accepted |
| [D-12](D-12-official-docs-and-apis.md) | Official documentation for the API and official LangChain APIs for the agent | accepted |
| [D-13](D-13-code-in-english.md) | All code in English; the UI in Spanish | accepted |
| [D-14](D-14-event-sources.md) | Event sources: the municipal agendas of Santa Fe and Paraná | accepted |
| [D-15](D-15-ingestion-libraries.md) | Libraries for ingestion | accepted |
| [D-16](D-16-langsmith-tracing.md) | LangSmith tracing, optional and off by default | accepted |
| [D-17](D-17-haiku-default-model.md) | Claude Haiku 5.5 as the default model | accepted |
| [D-18](D-18-safeguards.md) | Safeguards: the agent only talks about outings | accepted |
| [D-19](D-19-supabase-postgres.md) | Supabase (Postgres) as the database of the published demo | accepted |
| [D-20](D-20-quality-before-pr.md) | Quality before every PR: review, tests without blind spots, CI | accepted |
| [D-21](D-21-crawler-security.md) | Crawler security: the sites and the model's output are untrusted | accepted |
| [D-22](D-22-google-places.md) | Google Places: Text Search (New) with reviews, a few calls per request | accepted |
| [D-23](D-23-where-and-city-first.md) | Every step says where, and the group's city comes first | accepted |
| [D-24](D-24-api-and-sessions.md) | The API: FastAPI with its built-in SSE, sessions in our own tables | accepted |
| [D-25](D-25-daily-limit.md) | Per-person daily limit (D-18 layer 4) | accepted |
| [D-26](D-26-web-app.md) | The web app: plain CSS, a hand-written PWA, Google Maps Embed for the map | accepted |
| [D-27](D-27-share-a-plan.md) | Share a plan: as text through the phone's share menu, then as an image | accepted |
| [D-28](D-28-outing-memory.md) | Outing memory: the screen logs, the agent reads, code enforces | accepted |
| [D-29](D-29-web-interaction-tests.md) | Web interaction tests: Testing Library on jsdom | accepted |
| [D-30](D-30-agent-eval.md) | The agent eval runs the real model in a fixed, made-up world | accepted |
