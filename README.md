# ¿A dónde vamos?

Tell it what kind of outing you want ("sábado a la tarde, 2 adultos y 2 chicos, poca plata") and it returns up to 3 plans in Paraná and Santa Fe, Argentina. Each plan has 1 to 3 stops and is ranked by the risk of the outing going badly.

This is an AI-engineering proof of concept: an agent with structured output, LLM event extraction from local agendas, a "how did it go?" memory, and evals you can run with one command.

> Español: el plan completo está en [docs/plan.es.md](docs/plan.es.md).

## Where it comes from

The idea dates from 2019: "¿Dónde vamos?", a project in iupicode's pre-incubation program. The intuition back then was to rank what a city has to offer by what the group actually wants: who's going, how much they can spend, how much time they have. In 2019 that took three fixed questions. Today a model can understand the request as people say it.

What Google doesn't have is the free and pay-what-you-want local agenda, and how each outing actually went for groups like yours. Those two things are what this project adds.

## How it works

- **Ingestion** (`ingestion/`) runs once a day: it crawls one events agenda per city, extracts each event with an LLM into a fixed schema, removes duplicates and stores them in SQLite.
- **The agent** (`agent/`) answers each request using only what's in the database plus Google Places, and returns a schema-validated recommendation.
- **The API** (`api/`) streams the answer to the **web app** (`web/`), an installable PWA that shows each plan as a card.
- **Evals** (`evals/`) measure extraction accuracy and agent behavior, and save a dated report.

Every design choice is recorded with its reasons in [docs/decisions/](docs/decisions/).

## Running it

Requirements: [uv](https://docs.astral.sh/uv/) and Node 22+.

```bash
cp .env.example .env      # fill in the keys
uv run pytest             # Python tests
cd web && npm install && npm run build
```

## Status

| Stage | | Version |
|---|---|---|
| 1. Repo skeleton | done | 0.1.0 |
| 2. Event ingestion | done | 0.2.1 |
| 3. Minimal console agent | done | 0.3.1 |
| 4. API | done | 0.4.0 |
| 5. Web app | done | 0.5.2 |
| 6. Outing memory | done | 0.6.0 |
| 7. Agent evaluation | done | 0.7.0 |
| 8. Published demo | | 1.0.0 |
