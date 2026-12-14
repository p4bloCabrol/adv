# D-12 · Official documentation for the API and official LangChain APIs for the agent

**Status:** accepted · 2026-12-14

- **Context:** Pablo wants the API and the agent built and documented the standard way, so anyone who knows FastAPI or LangChain can read them without learning house conventions.
- **Decision:**
  - **API:** the documentation is the OpenAPI that FastAPI generates, served at `/docs` (Swagger UI) and `/redoc`. They stay enabled in every environment, including the published demo, so the project's web app and README can link to them. Every endpoint declares Pydantic request and response models, `summary`, `description`, `tags` and its error responses. The schema is exported to `docs/api/openapi.json`; a test fails if the file is out of date. The SSE events of `POST /chat` are Pydantic models too, referenced in the endpoint description, because OpenAPI can't describe a stream.
  - **Agent:** built as the LangChain v1 docs describe: `create_agent` from `langchain.agents`, the model as a `"provider:model"` string, tools with the `@tool` decorator, typed arguments and a docstring (the docstring is what the model reads), and `response_format=Recommendation` read from `result["structured_response"]`. Every schema field has a `Field(description=...)`. Before writing agent code, check the current official docs instead of relying on memory.
- **Discarded:** hand-written API docs (they drift from the code); a custom agent loop, or legacy APIs such as `AgentExecutor`, `initialize_agent` or `langgraph.prebuilt.create_react_agent` (replaced by `create_agent` in v1).
- **Validated by:** a test that compares `docs/api/openapi.json` with `app.openapi()`; a test that every tool has a docstring and every `Recommendation` field has a description.
- **Revisit if:** the SSE events need richer documentation than the endpoint description gives (for example, AsyncAPI).

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-12.
