# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/) as described in [D-11](docs/decisions/D-11-branches-and-semver.md): `0.N.0` closes stage N, and `1.0.0` is the published demo.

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

[0.1.0]: https://github.com/p4bloCabrol/adv/releases/tag/v0.1.0
