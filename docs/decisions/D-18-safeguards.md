# D-18 · Safeguards: the agent only talks about outings

**Status:** accepted · 2026-12-14

- **Context:** a public chat will get requests to write code, discuss philosophy, or ignore its instructions. Each one costs money and can make the app say things it shouldn't.
- **Decision:** five layers, built with LangChain v1 middleware (D-12):
  1. **Topic gate:** a `before_agent` middleware asks Haiku to classify the request (an outing in Paraná or Santa Fe, or not). Off-topic requests get a fixed reply and end there, with no agent run and no tool calls.
  2. **Schema-bound answer:** the agent can only return a `Recommendation` (plans, a question, or out of scope). The only free text is a short intro with a maximum length (D-03).
  3. **Per-request caps:** `ModelCallLimitMiddleware`, `ToolCallLimitMiddleware`, a maximum length for the user message, and a bounded `max_tokens`.
  4. **API limits (stage 4):** requests per device and IP per day (D-25), plus a monthly spend limit set in the Anthropic console.
  5. **Crawled text is data:** event text reaches the model marked as event content, and tools return schema fields only, never loose text.
  - If Anthropic's safety filter refuses a request (`stop_reason: "refusal"`; Haiku has no automatic fallback), the user gets the same fixed reply.
- **Discarded:** relying on the system prompt alone (easy to get around); an external moderation service (another dependency for a problem the topic gate covers).
- **Validated by:** off-topic and manipulation requests in the agent eval (stage 7), all of which must end as out of scope. Target: 100%.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-18.
