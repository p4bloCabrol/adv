# D-17 · Claude Haiku 5.5 as the default model

**Status:** accepted · 2026-12-14

- **Context:** the pending decision was which model to use for extraction and for the agent. Pablo has used Haiku with good prompts at a very low cost, and the tasks are narrow: extract fields and build plans from a few tools.
- **Decision:** `claude-haiku-5-5` for extraction and for the agent. The extraction eval confirms it: if it misses the targets (date and time ≥ 90%, cost ≥ 85%), try `claude-sonnet-5-5` and record the change as a new decision. The model ID lives in configuration, not in code.
- **Discarded:** starting with a larger model "just in case" (more cost without evidence that it's needed); comparing three models up front (spends on evals before there's a reason).
- **Validated by:** the extraction eval (stage 2) and the agent eval (stage 7).

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-17.
