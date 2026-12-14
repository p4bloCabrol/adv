# D-01 · LangChain with create_agent, no LangGraph

**Status:** accepted · 2026-12-14

- **Context:** the flow is ask, search, build plans and answer. The loops that show up (ask for what's missing, relax a constraint) are handled by the agent's own loop.
- **Decision:** a single agent with `create_agent` and tools. No explicit graphs or multiple agents.
- **Discarded:** LangGraph (complexity without a loop that needs it); several agents talking to each other (theater for this task).
- **Revisit if:** a flow appears that the agent can't handle alone, for example pausing for several days and resuming the same thread.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-01.
