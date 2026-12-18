# tests/

Run with `uv run pytest`. Never calls a real model: anything that depends on the LLM uses a mocked one. Real-model evals live in `evals/`.

Shared pieces live in one place (stage 6 audit): the scripted fake model, the Google Places fake and agenda helpers in `fakes.py`, and the `db` fixture (an agenda with one event) in `conftest.py`. A test file never imports from another test file.
