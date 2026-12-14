# D-11 · `main` and `dev` branches, releases with semantic versioning

**Status:** accepted · 2026-12-14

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

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-11.
