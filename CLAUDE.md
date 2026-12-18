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

- `uv run pytest --cov --cov-report=term-missing`: Python tests with branch coverage (fake model only, no paid calls). Python 3.12, managed by uv.
- `uv run ruff check .` and `uv run ruff format --check .`: Python lint and format.
- `cd web && npm run build`: type-check and build the web app.
- `cd web && npm test` and `npm run lint`: web unit tests (Vitest) and lint.
- `cd web && npm run dev -- --host`: the web app, also on the LAN for the phone; it proxies `/api` to the local API.
- `cd web && npm run types`: regenerate the web's API types after any API change (CI checks them).
- `uv run python -m ingestion.run`: the daily ingestion pass (real sites, real model). One visit per site per day (D-14): it skips sites already visited today, even if that visit failed (the alert says why); `--force` visits again, on purpose only.
- `uv run python -m agent.cli "sábado a la tarde, 2 adultos y 2 chicos"`: the console agent (real model and Google Places: costs a few cents per run, run by hand).
- `uv run uvicorn api.main:app --reload`: the API on http://127.0.0.1:8000, docs at `/docs` (real model and Places when chatting).
- `uv run python -m api.export_openapi`: rewrites `docs/api/openapi.json` after any API change (a test checks it).
- `uv run python -m evals.extraction`: extraction eval with the real model (costs money: run by hand).
- `uv run python -m evals.agent`: agent eval with the real model in a made-up world (D-30): about US$ 0.03 a run; `--repeat 3` to see how much it varies. Run by hand.
- Never run `mutmut` locally: it needs `fork()` and hangs Windows. It runs on GitHub Actions: add the label `mutation` to a PR, or run the `mutation` workflow by hand.
- Python packages live at the repo root (no `src/`), so the plan's `python -m ingestion.run`-style commands work as written.

## Testing (D-20)

- `pytest` never touches the network or the real model: fakes and `httpx.MockTransport`. Real-model evals live in `evals/`.
- Tests check real behavior, not that a fake returns what it was told. Don't extract trivial functions just to test them.
- Every bug found with real data or in review leaves a test that fails without the fix.
- Pure functions with many possible inputs get a property test (`hypothesis`) in `tests/test_properties.py`.
- Coverage is a map of blind spots, not a target. Mutation testing (`mutmut`, on CI) proves them: write tests that kill surviving mutants.
- Every web component (`web/src/components/`) has a test: what it shows, rendered with `react-dom/server`, and, if it reacts to taps, keys or focus, an interaction test on jsdom (D-29). `web/src/components/rules.test.ts` enforces it in CI.
- Rules grow from evidence: add one when a mistake repeats, not in advance.

## Reuse (D-20)

Rules from stage 6 (2026-12-18), where a helper that already existed was written again and repeated blocks were found by Pablo, not by the review.

- Before writing a function, component or query, search the repo for one that already does it (`grep` the idea, not just the name) and reuse or extend it.
- Code repeated in two places becomes one shared piece: a component in `web/src/components/`, a function in the Python module it belongs to.
- Sharing doesn't mean extracting trivial functions just to test them (see Testing).

## Before a PR (D-20)

1. The `verify` skill: tests with coverage, ruff, and the web build if `web/` changed.
2. `/code-review medium --include-nits dev...HEAD`. It reads `CLAUDE.md` and `REVIEW.md`. Fix each finding or explain why not.
3. Only then propose the commit, and open the PR with a "Review" section: findings, what was fixed, what was skipped and why.
4. CI (`.github/workflows/ci.yml`) must pass. From stage 4 on, also `/security-review`.

## Git (D-11)

- `main` holds releases only: a PR from `dev`, then a `vX.Y.Z` tag and a GitHub release.
- Stage PRs into `dev` are squash-merged; release PRs into `main` use a merge commit. Never rebase-merge (the ruleset forbids it).
- Versioning: `0.N.0` when stage N closes, patch versions for fixes, `1.0.0` with the published demo.
- When a stage closes, before its release, audit the whole repo (not just the diff) against the rules in force in `CLAUDE.md` and `REVIEW.md`: rules grow, and older code isn't re-checked by diff reviews. Fix what it finds or list it in the release PR.
- Release steps: (1) a `release-X.Y.Z` branch from `dev` that bumps `pyproject.toml` and `web/package.json`, updates the README status table and adds a `CHANGELOG.md` entry, squash-merged into `dev`; (2) a PR from `dev` to `main`, merged with a merge commit; (3) tag `vX.Y.Z` on `main` and a GitHub release with the changelog entry as notes.
- When squash-merging, clean up the commit body that GitHub pre-fills (no stale commit lists, no `Co-authored-by` lines).
- **Never add AI attribution** (`Co-Authored-By: Claude…`, "Generated with Claude Code") to commits or PRs.
- Commit only when asked. Before committing, check that no secrets are staged.

## Language

- `CLAUDE.md` is in English. The plan is bilingual (see above).
- All code is in English (D-13): folders, modules, classes, tools, endpoints, tables, files and branches (`Plan`, `Step`, `Event`, `Recommendation`, `search_events`).
- UI text is in Spanish, as in the designs ("Contame cómo es la salida…", "Vamos con este plan").
