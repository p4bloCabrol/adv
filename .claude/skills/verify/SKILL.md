---
name: verify
description: Runs this repo's checks before a commit or a PR - tests with coverage, ruff lint and format, and the web build when web/ changed. Use before every commit and before opening a PR.
---

# Verify

Run these from the repo root and show the output. Stop at the first failure and fix it before committing.

1. `uv run pytest --cov --cov-report=term-missing`
2. `uv run ruff check .`
3. `uv run ruff format --check .`
4. Only if `web/` changed: `cd web && npm run build`

Never run `mutmut` locally: it needs `fork()` and hangs Windows. It runs on GitHub Actions (label a PR with `mutation`).

Then, for a commit meant for a PR, run the review: `/code-review medium --include-nits dev...HEAD`, fix or explain each finding, and list them in the PR's "Review" section.
