"""What every eval's report shares: where it goes, what the run cost, and printing it."""

from __future__ import annotations

import sys
from pathlib import Path

# US$ per million input and output tokens (D-17).
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.00, 10.00)}


def report_path(folder: Path, stamp: str, name: str = "extraction") -> Path:
    """<name>-<date>.md, then -run2, -run3... on the same day: never overwrite a report."""
    path = folder / f"{name}-{stamp}.md"
    run = 2
    while path.exists():
        path = folder / f"{name}-{stamp}-run{run}.md"
        run += 1
    return path


def tokens(usage: dict) -> tuple[int, int]:
    """Input and output tokens from get_usage_metadata_callback's usage_metadata."""
    return (
        sum(u.get("input_tokens", 0) for u in usage.values()),
        sum(u.get("output_tokens", 0) for u in usage.values()),
    )


def cost_usd(model_id: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = PRICES.get(model_id, (0.0, 0.0))
    return input_tokens / 1e6 * price_in + output_tokens / 1e6 * price_out


def print_report(text: str, stream=None) -> None:
    """Print in UTF-8: Windows consoles and pipes default to cp1252, which has no "≈"."""
    stream = stream or sys.stdout
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")
    print(text, file=stream)
