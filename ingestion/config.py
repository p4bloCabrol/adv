"""Load settings from `.env` into the environment, without printing them.

A tiny reader (KEY=value lines, # comments) so we don't need another library.
Variables already set in the environment win over the file.
"""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
"""Paths are anchored here, so commands behave the same from any working directory."""


def load_env(path: str | Path | None = None) -> None:
    env_file = Path(path) if path is not None else REPO_ROOT / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value
