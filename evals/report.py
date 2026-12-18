"""What every eval's report shares: where it goes, what the run cost, and printing it."""

from __future__ import annotations

import datetime as dt
import json
import sys
from dataclasses import dataclass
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


@dataclass(frozen=True)
class RunCost:
    """What one eval run spent on the model."""

    model_id: str
    input_tokens: int
    output_tokens: int
    seconds: float

    @classmethod
    def of(cls, model_id: str, usage: dict, seconds: float) -> RunCost:
        return cls(model_id, *tokens(usage), seconds)

    @property
    def usd(self) -> float:
        return cost_usd(self.model_id, self.input_tokens, self.output_tokens)

    def line(self) -> str:
        """The report's "N s · input + output tokens ≈ US$" part."""
        return (
            f"{self.seconds:.0f} s · {self.input_tokens:,} input + {self.output_tokens:,} "
            f"output tokens ≈ US$ {self.usd:.4f}"
        )

    def summary(self) -> dict:
        return {
            "model": self.model_id,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cost_usd": round(self.usd, 6),
            "seconds": round(self.seconds, 1),
        }


def today_stamp() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d")


def save(folder: Path, name: str, stamp: str, lines: list[str], summary: dict) -> Path:
    """The report as <name>-<stamp>.md (never overwriting one) and the same name in .json."""
    folder.mkdir(exist_ok=True)
    path = report_path(folder, stamp, name)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return path


def print_report(text: str, stream=None) -> None:
    """Print in UTF-8: Windows consoles and pipes default to cp1252, which has no "≈"."""
    stream = stream or sys.stdout
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")
    print(text, file=stream)
