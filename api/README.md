# api/

FastAPI service between the web app and the agent (D-02).

- `POST /chat`: streams the agent's answer over SSE, with a `session_id`.
- `POST /outings/{id}/result`: logs how an outing went.
- `GET /history`: past outings.

Docs are FastAPI's OpenAPI at `/docs` and `/redoc`, enabled in every environment and exported to `docs/api/openapi.json` (D-12). Stage 4.
