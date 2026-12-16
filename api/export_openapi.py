"""Write the API's OpenAPI schema to docs/api/openapi.json (D-12).

`uv run python -m api.export_openapi`. A test fails while the file is out of date.
"""

from __future__ import annotations

import json
import sys

from api.main import app
from ingestion.config import REPO_ROOT

OPENAPI_PATH = REPO_ROOT / "docs" / "api" / "openapi.json"


def schema_text() -> str:
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    OPENAPI_PATH.parent.mkdir(parents=True, exist_ok=True)
    OPENAPI_PATH.write_text(schema_text(), encoding="utf-8")
    print(f"wrote {OPENAPI_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
