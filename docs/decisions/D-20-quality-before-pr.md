# D-20 · Quality before every PR: review, tests without blind spots, CI

**Status:** accepted · 2026-12-15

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

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-20.
