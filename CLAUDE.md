# CLAUDE.md

**¿A dónde vamos?** is an AI-engineering proof of concept. From a natural-language request, it returns up to 3 outing plans in Paraná and Santa Fe (Argentina), ranked by the risk of the outing going badly.

## Source of truth

- The plan and the decision log live in [docs/plan.en.md](docs/plan.en.md) (English) and [docs/plan.es.md](docs/plan.es.md) (Spanish). **The plan rules.** If code contradicts a decision, stop and ask.
- Both versions must stay identical in content. Every change goes to both files in the same commit. If they disagree, stop and ask.
- Design references: [docs/design/](docs/design/). The plan's "PoC design" section describes them.

## Working rules

- One stage at a time, in the order of the plan. Each stage gets a branch `stage-N-<name>` created from `dev`, and a PR against `dev`. When the stage is done, stop and wait for Pablo's review.
- Before adding a library, a data source or an architecture change that is not in the plan, write the decision (next D-XX number) in both plan files and in `docs/decisions/`, and ask for approval.
- A completion criterion only counts as met after running the command that proves it and showing its output.
- No keys in the repo. Everything goes through environment variables, documented in `.env.example`.
- Store nothing from Google beyond the `place_id`: no reviews, no venue data.
- Respect `robots.txt` and the terms of every crawled site. At most one pass per day.

## Official APIs only (D-12)

- API docs are FastAPI's generated OpenAPI (`/docs`, `/redoc`, exported to `docs/api/openapi.json`). Never hand-write endpoint docs. Never disable `/docs` or `/redoc` (`docs_url=None`), not even in production: the web app and the README link to them.
- The agent uses LangChain v1's `create_agent` with `@tool` tools and `response_format`. No `AgentExecutor`, `initialize_agent` or `create_react_agent`. Check the current LangChain docs (the LangChain docs MCP) before writing agent code.

## Commands

- `uv run pytest`: Python tests (mocked model only, no paid calls). Python 3.12, managed by uv.
- `cd web && npm run build`: type-check and build the web app.
- `uv run python -m ingestion.run`: the daily ingestion pass (real sites, real model: at most once a day, D-14).
- `uv run python -m evals.extraction`: extraction eval with the real model (costs money: run by hand).
- Python packages live at the repo root (no `src/`), so the plan's `python -m ingestion.run`-style commands work as written.

## Git (D-11)

- `main` holds releases only: a PR from `dev`, then a `vX.Y.Z` tag and a GitHub release.
- Stage PRs into `dev` are squash-merged; release PRs into `main` use a merge commit. Never rebase-merge (the ruleset forbids it).
- Versioning: `0.N.0` when stage N closes, patch versions for fixes, `1.0.0` with the published demo.
- Release steps: (1) a `release-X.Y.Z` branch from `dev` that bumps `pyproject.toml` and `web/package.json`, updates the README status table and adds a `CHANGELOG.md` entry, squash-merged into `dev`; (2) a PR from `dev` to `main`, merged with a merge commit; (3) tag `vX.Y.Z` on `main` and a GitHub release with the changelog entry as notes.
- When squash-merging, clean up the commit body that GitHub pre-fills (no stale commit lists, no `Co-authored-by` lines).
- **Never add AI attribution** (`Co-Authored-By: Claude…`, "Generated with Claude Code") to commits or PRs.
- Commit only when asked. Before committing, check that no secrets are staged.

## Language

- `CLAUDE.md` is in English. The plan is bilingual (see above).
- All code is in English (D-13): folders, modules, classes, tools, endpoints, tables, files and branches (`Plan`, `Step`, `Event`, `Recommendation`, `search_events`).
- UI text is in Spanish, as in the designs ("Contame cómo es la salida…", "Vamos con este plan").
