"""Console agent (stage 3): `uv run python -m agent.cli "sábado a la tarde, 2 adultos y 2 chicos"`.

Prints the Recommendation as JSON. Calls the real model and, when the agent needs venues,
Google Places: each run costs a little money (D-17, D-22).
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import sys

from agent.core import default_model, recommend
from ingestion import store
from ingestion.config import load_env
from ingestion.dates import LOCAL_TZ


def main(argv: list[str] | None = None, model_factory=default_model) -> int:
    parser = argparse.ArgumentParser(description="Outing plans for one request (stage 3).")
    parser.add_argument("request", help='what the outing is like, e.g. "sábado a la tarde"')
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    logging.getLogger("agent").setLevel(logging.INFO)  # which tools ran, on stderr
    load_env()
    connection = store.connect(across_threads=True)
    try:
        answer = recommend(
            args.request,
            model=model_factory(),
            connection=connection,
            now=dt.datetime.now(LOCAL_TZ),
        )
    finally:
        connection.close()
    if hasattr(sys.stdout, "reconfigure"):  # Windows consoles default to a legacy code page
        sys.stdout.reconfigure(encoding="utf-8")
    print(answer.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
