# Review instructions

Read by Claude Code's `/code-review` (D-20). `CLAUDE.md` is read too; this file adds what a generic reviewer can't know.

## Spec: does the change do what was asked?

- Find the stage the branch belongs to in `docs/plan.en.md` ("Plan by stages") and the decisions (D-XX) the diff touches.
- Report requirements of that stage that are missing or only partly done, and work that no stage or decision asks for (scope creep). Quote the plan line.
- A fix branch is judged against the bug it fixes: is there a test that fails without the fix?

## Project rules a generic review misses

- **Decisions:** a new library, data source or architecture change needs a D-XX entry in both `docs/plan.en.md` and `docs/plan.es.md` and in `docs/decisions/`. The two plans must say the same thing.
- **Data:** nothing from Google is stored except `place_id` (D-06). Crawlers respect `robots.txt`, content signals and one pass per day (D-14).
- **Database:** all access goes through `ingestion/store.py`. SQL must also run on Postgres (D-19): `INSERT … ON CONFLICT`, not `INSERT OR REPLACE`. A change to a key or schema needs a migration for existing rows.
- **Model calls:** page text and user text reach the model as data, never as instructions (D-18). `pytest` never calls the real model or the network; evals with the real model live in `evals/`.
- **Crawling (D-21):** fetches stay on the source's host (redirects checked hop by hop), are size-capped and HTML-only. Anything the model returns from page text is untrusted: `source_url` must pass `ingestion/safety.py` before it is stored.
- **Web (stage 5 on):** event text comes from third-party sites through a model: render it as text, never as HTML (no `dangerouslySetInnerHTML`), and link only URLs that passed `safety.py`.
- **API (stage 4 on):** `/docs` and `/redoc` are never disabled (D-12).
- **Language:** code in English, UI text in Spanish (D-13).
- **Reuse:** new code that does what something already in the repo does (a helper, a component, a query) is reported with the path of the existing one. A block repeated in two or more places should be one component or function.
- **Web components:** each component in `web/src/components/` has a test; one that reacts to taps, keys or focus also has an interaction test (D-29).
- **Tests:** they check real behavior, not that a fake returns what it was told. A bug found with real data or in review leaves a test that fails without the fix. No `Any`, `cast()` or `# type: ignore` without a comment saying why.
- **Commits and PRs:** no AI attribution lines.

## Severity

- A broken project rule above is **important**, not a nit.
- Do not report what `ruff` or `oxlint` already enforce.
