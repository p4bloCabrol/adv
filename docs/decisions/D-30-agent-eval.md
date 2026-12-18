# D-30 · The agent eval runs the real model in a fixed, made-up world

**Status:** accepted · 2026-12-18

- **Context:** stage 7 measures the agent with the real model (D-17) against the targets in "How we validate". Its tools read the agenda and Google Places. Real data changes every day, so runs wouldn't be comparable, and Google's terms and D-06 forbid storing Places answers to replay them.
- **Decision:**
  - The real model runs through `agent.core.recommend`, the same path as production: middleware, tools and code checks.
  - The world is fixed and made up by hand: a fixed "now" (Thursday 2026-12-17, 15:00, Argentina), a small made-up agenda (`evals/agent_world/agenda.json`) and made-up venues (`evals/agent_world/places.json`), served to the Places client with `httpx.MockTransport` in Places (New) shape. No Google data is stored, Places costs nothing, and the data never changes between runs.
  - 14 cases (`evals/agent_world/cases.json`) with expectations checked in code: the plan's metrics, off-topic requests (D-18), and the two real cases seen in use ("feria en Paraná" with a Santa Fe fair; "desde Paraná" shown as assumed).
  - The checks are pure functions tested without the model (D-20). The report goes to `evals/reports/agent-<date>.md` and `.json`, with tokens and cost. `--repeat N` runs each case N times, because runs vary.
- **Discarded:** recording real Places answers (forbidden by Google's terms and D-06); live Places and live agenda (they cost money each run and change every day, so a drop in score couldn't be told from a change in the data); an LLM judge (the targets can be checked in code).
- **Revisit if:** the made-up world drifts from what the real sites and Places return; then add a by-hand smoke run on real data.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-30.
