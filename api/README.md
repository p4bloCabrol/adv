# api/

FastAPI service between the web app and the agent (stage 4, D-02, D-24).

| Module | What it does |
|---|---|
| `main.py` | The app and its endpoints. Dependencies (database, model, clock, Places client, limits) can be replaced, so tests use fakes. |
| `models.py` | Request, response and SSE event models. Their descriptions become the OpenAPI docs. |
| `limits.py` | The per-person daily limit (D-25): per device and per IP; the IP is stored only as a salted hash. |
| `export_openapi.py` | Writes `docs/api/openapi.json`; a test fails while it is out of date. |

Endpoints (every request carries an `X-Device-Id` header, a random ID the web app keeps on the device; it is not authentication):

- `POST /chat`: streams Server-Sent Events: `progress` while the agent calls its tools, then `answer` (the `Recommendation` and the `session_id` for the next message) or `error`.
- `POST /outings`: "Vamos con este plan": saves one plan of the latest answer as an outing.
- `POST /outings/{id}/result`: "¿Cómo les fue?": logs how it went, as a result plus a map of aspects (D-28). The agent reads the device's log before each answer.
- `GET /history`: this device's outings with their results.

Run it: `uv run uvicorn api.main:app --reload`. Docs at `/docs` and `/redoc`, always on (D-12).
