"""Extraction eval: `uv run python -m evals.extraction` (D-08, D-17).

Runs the real model on the saved pages in evals/pages/ and compares its output with the
hand-labeled events in evals/expected_events.json. Calls the API, so it costs money:
run it by hand, not in pytest.

Metrics (plan, "How we validate"):
- date_time: start date, end date and start time all correct. Target >= 90%.
- cost: free / pay_what_you_want / paid classified correctly. Target >= 85%.
- duplicates: hand-marked pairs left unmerged, and distinct events wrongly merged. Target 0.
Also reported: missed events, invented events, tokens and cost.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

from langchain_core.callbacks import get_usage_metadata_callback

from ingestion.config import load_env
from ingestion.extract import DEFAULT_MODEL, default_model, extract_page
from ingestion.models import City, Event
from ingestion.safety import safe_events
from ingestion.store import dedupe_key, normalize

ROOT = Path(__file__).parent
PAGES_DIR = ROOT / "pages"
REPORTS_DIR = ROOT / "reports"
TARGETS = {"date_time": 0.90, "cost": 0.85}
# USD per million tokens (input, output), from Anthropic's pricing; used only for the report.
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.00, 10.00)}


def _time(value: dt.time | None) -> str | None:
    return value.isoformat(timespec="minutes") if value else None


def as_comparable(event: Event, city: str) -> dict:
    return {
        "title": event.title,
        "start_date": event.start_date.isoformat(),
        "end_date": event.end_date.isoformat() if event.end_date else None,
        "start_time": _time(event.start_time),
        "cost": event.cost.value,
        "key": dedupe_key(event, city),  # the key production would store it under
    }


def _same_event(row: dict, ref: dict) -> bool:
    return (
        row["page"] == ref["page"]
        and normalize(row["title"]) == normalize(ref["title"])
        and row["expected"]["start_time"] == ref.get("start_time", row["expected"]["start_time"])
    )


def match(
    expected: list[dict], predicted: list[dict]
) -> tuple[list[tuple[dict, dict | None]], list[dict]]:
    """Pair each expected event with a predicted one from the same page.

    Same normalized title first; among several (functions of one show), same start time.
    Returns (pairs, leftovers). A None in a pair means the event was missed.
    """
    remaining = list(predicted)
    pairs = []
    for exp in expected:
        candidates = [p for p in remaining if normalize(p["title"]) == normalize(exp["title"])]
        best = next((p for p in candidates if p["start_time"] == exp["start_time"]), None)
        best = best or (candidates[0] if candidates else None)
        if best is not None:
            remaining.remove(best)
        pairs.append((exp, best))
    return pairs, remaining


def evaluate(truth: dict, extracted: dict[str, list[Event]], cities: dict[str, str]) -> dict:
    """Score extracted events against the hand-labeled truth.

    `cities` maps each page to its city, so dedupe keys are the ones production would use.
    `truth["duplicate_pairs"]` lists pairs of {page, title, start_time} that are the same
    event seen twice: each pair must end up with the same key.
    """
    by_page: dict[str, list[dict]] = {}
    for exp in truth["events"]:
        by_page.setdefault(exp["page"], []).append(exp)

    rows, invented = [], []
    for page, events in extracted.items():
        predicted = [as_comparable(e, cities[page]) for e in events]
        pairs, leftovers = match(by_page.get(page, []), predicted)
        invented += [{"page": page, **p} for p in leftovers]
        for exp, got in pairs:
            date_ok = got is not None and all(
                got[k] == exp[k] for k in ("start_date", "end_date", "start_time")
            )
            rows.append(
                {
                    "page": page,
                    "title": exp["title"],
                    "expected": exp,
                    "got": got,
                    "date_time_ok": date_ok,
                    "cost_ok": got is not None and got["cost"] == exp["cost"],
                }
            )

    unmerged = merged_pairs = 0
    pairs_once = {
        json.dumps(pair, sort_keys=True): pair for pair in truth.get("duplicate_pairs", [])
    }
    for first, second in pairs_once.values():
        a = next((r for r in rows if _same_event(r, first)), None)
        b = next((r for r in rows if _same_event(r, second)), None)
        found = a is not None and b is not None and a is not b and a["got"] and b["got"]
        if found and a["got"]["key"] == b["got"]["key"]:
            merged_pairs += 1
        else:
            unmerged += 1
    # Two different expected events stored under one key: production would merge them.
    matched_keys = [r["got"]["key"] for r in rows if r["got"] is not None]
    collisions = len(matched_keys) - len(set(matched_keys))
    # The model returned the same event twice: harmless in production (one row), but shown.
    seen_keys, inventions, repeats = set(matched_keys), [], []
    for event in invented:  # the first copy of an unmatched event is invented; the rest repeat
        (repeats if event["key"] in seen_keys else inventions).append(event)
        seen_keys.add(event["key"])

    total = len(truth["events"])
    return {
        "events_expected": total,
        "events_missed": sum(r["got"] is None for r in rows),
        "events_invented": len(inventions),
        "date_time": sum(r["date_time_ok"] for r in rows) / total,
        "cost": sum(r["cost_ok"] for r in rows) / total,
        "duplicate_pairs_unmerged": unmerged,
        "distinct_events_wrongly_merged": collisions - merged_pairs,
        "events_emitted_twice": len(repeats),
        "rows": rows,
        "invented": inventions,
        "repeated": repeats,
    }


def report_path(folder: Path, stamp: str) -> Path:
    """extraction-<date>.md, then -run2, -run3... on the same day: never overwrite a report."""
    path = folder / f"extraction-{stamp}.md"
    run = 2
    while path.exists():
        path = folder / f"extraction-{stamp}-run{run}.md"
        run += 1
    return path


def write_report(result: dict, model_id: str, usage: dict, seconds: float, today: dt.date) -> Path:
    REPORTS_DIR.mkdir(exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y-%m-%d")
    input_tokens = sum(u.get("input_tokens", 0) for u in usage.values())
    output_tokens = sum(u.get("output_tokens", 0) for u in usage.values())
    price_in, price_out = PRICES.get(model_id, (0.0, 0.0))
    cost_usd = input_tokens / 1e6 * price_in + output_tokens / 1e6 * price_out

    def verdict(name: str) -> str:
        return "PASS" if result[name] >= TARGETS[name] else "FAIL"

    failed_pages = result.get("pages_failed", [])
    warning = (
        [
            f"**Warning:** {len(failed_pages)} page(s) failed to extract "
            f"({', '.join(failed_pages)}): "
            "API or parse errors, not model mistakes. Scores are not comparable; run again.",
            "",
        ]
        if failed_pages
        else []
    )
    lines = [
        f"# Extraction eval · {stamp}",
        "",
        *warning,
        f"Model `{model_id}` · {result['events_expected']} hand-labeled events · "
        f"pages captured {today.isoformat()} · {seconds:.0f} s · "
        f"{input_tokens:,} input + {output_tokens:,} output tokens ≈ US$ {cost_usd:.4f}",
        "",
        "| Metric | Result | Target | |",
        "|---|---|---|---|",
        f"| Date and time correct | {result['date_time']:.0%} | ≥ 90% | {verdict('date_time')} |",
        f"| Cost classified correctly | {result['cost']:.0%} | ≥ 85% | {verdict('cost')} |",
        f"| Duplicate pairs left unmerged | {result['duplicate_pairs_unmerged']} | 0 | "
        f"{'PASS' if result['duplicate_pairs_unmerged'] == 0 else 'FAIL'} |",
        f"| Distinct events wrongly merged | {result['distinct_events_wrongly_merged']} | 0 | "
        f"{'PASS' if result['distinct_events_wrongly_merged'] == 0 else 'FAIL'} |",
        f"| Events missed | {result['events_missed']} | | |",
        f"| Events invented | {result['events_invented']} | | |",
        f"| Events returned twice by the model | {result['events_emitted_twice']} | | |",
        f"| Events production would reject as unsafe (D-21) "
        f"| {result.get('events_rejected_by_safety', 0)} | 0 | |",
        "",
    ]
    errors = [r for r in result["rows"] if not (r["date_time_ok"] and r["cost_ok"])]
    if errors:
        lines += ["## Errors", "", "| Page | Event | Expected | Got |", "|---|---|---|---|"]
        for r in errors:
            exp = r["expected"]
            fields = ("start_date", "end_date", "start_time", "cost")
            want = ", ".join(f"{k}={exp[k]}" for k in fields)
            got = "missed" if r["got"] is None else ", ".join(f"{k}={r['got'][k]}" for k in fields)
            lines.append(f"| {r['page']} | {r['title']} | {want} | {got} |")
        lines.append("")
    if result["invented"]:
        lines += ["## Invented events", ""]
        lines += [
            f"- {e['page']}: {e['title']} ({e['start_date']} {e['start_time']})"
            for e in result["invented"]
        ]
        lines.append("")

    path = report_path(REPORTS_DIR, stamp)
    path.write_text("\n".join(lines), encoding="utf-8")
    summary = {k: v for k, v in result.items() if k not in ("rows", "invented", "repeated")}
    summary.update(
        model=model_id,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=round(cost_usd, 6),
        seconds=round(seconds, 1),
    )
    path.with_suffix(".json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return path


def main() -> int:
    load_env()
    truth = json.loads((ROOT / "expected_events.json").read_text(encoding="utf-8"))
    index = json.loads((PAGES_DIR / "index.json").read_text(encoding="utf-8"))
    today = dt.date.fromisoformat(truth["today"])
    model_id = os.environ.get("ADV_MODEL", DEFAULT_MODEL)
    model = default_model()

    extracted: dict[str, list[Event]] = {}
    failed_pages: list[str] = []
    rejected_by_safety = 0
    started = time.monotonic()
    with get_usage_metadata_callback() as usage:
        for page in index:
            text = (PAGES_DIR / f"{page['page']}.txt").read_text(encoding="utf-8")
            city = City.SANTA_FE if page["city"] == "santa_fe" else City.PARANA
            found = extract_page(model, text, page["url"], city, today)
            if found is None:  # API or parse failure: not a model mistake, so not scored
                failed_pages.append(page["page"])
            extracted[page["page"]] = found or []
            # Production drops events that fail the D-21 checks; scoring keeps them, but the
            # report says how many production would have rejected.
            _, dropped = safe_events(found or [], urlsplit(page["url"]).hostname or "")
            rejected_by_safety += dropped
            print(f"{page['page']}: {len(extracted[page['page']])} events", flush=True)
    seconds = time.monotonic() - started

    result = evaluate(truth, extracted, {page["page"]: page["city"] for page in index})
    result["pages_failed"] = failed_pages
    result["events_rejected_by_safety"] = rejected_by_safety
    report = write_report(result, model_id, usage.usage_metadata, seconds, today)
    print(report.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
