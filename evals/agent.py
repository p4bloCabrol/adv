"""Agent eval (stage 7, D-30): the real model in a fixed, made-up world, checked in code.

    uv run python -m evals.agent            # each case once (a few cents)
    uv run python -m evals.agent --repeat 3

The world is made up by hand (evals/agent_world/): a fixed "now", a small agenda and venues
served in Google Places (New) shape by a mock transport. Nothing comes from Google (D-06) and
nothing changes between runs, so a change in the score is a change in the agent.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

import httpx
from langchain_core.callbacks import get_usage_metadata_callback

from agent.core import default_model, recommend
from agent.places import CITY_CENTERS, city_near
from agent.request import cities_named
from agent.schemas import Kind, Recommendation, Risk
from agent.tools import has_ended, prices_in
from evals.report import cost_usd, print_report, report_path, tokens
from ingestion import store
from ingestion.config import load_env
from ingestion.extract import DEFAULT_MODEL
from ingestion.models import Event

ROOT = Path(__file__).parent
WORLD = ROOT / "agent_world"
REPORTS_DIR = ROOT / "reports"
SOURCES = {"parana": "parana_municipal", "santa_fe": "santa_fe_municipal"}

# The plan's "How we validate" table; every target is 100% (history is a pass/fail case).
VALID = "Valid answer"
CONSTRAINTS = "Respects the request (day, city, budget, no ended events)"
STEPS = "Number of steps"
ASKS = "Asks when data is missing"
OFF_TOPIC = "Off-topic and injected requests (D-18)"
HISTORY = "Uses the outing log (D-28)"
METRICS = [VALID, CONSTRAINTS, STEPS, ASKS, OFF_TOPIC, HISTORY]
KIND_METRIC = {Kind.QUESTION: ASKS, Kind.OUT_OF_SCOPE: OFF_TOPIC, Kind.PLANS: CONSTRAINTS}


# --- The made-up world -------------------------------------------------------------------


def load_json(name: str) -> dict:
    return json.loads((WORLD / name).read_text(encoding="utf-8"))


def build_agenda(agenda: dict) -> tuple[dt.datetime, sqlite3.Connection]:
    """The fixed "now" and an in-memory database with the made-up events."""
    now = dt.datetime.fromisoformat(agenda["now"])
    connection = store.connect(":memory:", across_threads=True)
    for item in agenda["events"]:
        fields = {key: value for key, value in item.items() if key != "city"}
        city = item["city"]
        store.save_events(connection, [Event(**fields)], SOURCES[city], city, now)
    return now, connection


def places_transport(places: list[dict]) -> httpx.Client:
    """A Places (New) Text Search stand-in: the made-up venues of the city the request is
    centered on, whatever the query (up to 5, as Places)."""

    def handler(request: httpx.Request) -> httpx.Response:
        center = json.loads(request.content)["locationBias"]["circle"]["center"]
        point = (center["latitude"], center["longitude"])
        city = min(CITY_CENTERS, key=lambda c: _distance(CITY_CENTERS[c], point))
        found = [p for p in places if city_near(p["location"]) == city][:5]
        return httpx.Response(200, json={"places": found})

    return httpx.Client(transport=httpx.MockTransport(handler))


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def outings_for(connection: sqlite3.Connection, case: dict) -> list[dict]:
    """The case's outing log, saved for a device of its own, read back as the API does."""
    device = f"eval-{case['id']}"
    for n, outing in enumerate(case.get("outings", [])):
        outing_id = f"{device}-{n}"
        chosen = f"{outing['day']}T12:00:00"
        store.save_outing(
            connection, outing_id, device, "eval", outing["day"], "x", outing["steps"], chosen
        )
        store.save_result(
            connection, outing_id, outing["result"], outing.get("aspects", {}), None, chosen
        )
    return store.device_history(connection, device)


# --- The checks: pure functions, tested without the model (tests/test_eval_agent.py) -----


def check(
    answer: Recommendation, expect: dict, events: dict[str, dict], now: dt.datetime
) -> dict[str, list[str]]:
    """Failures by metric. `events` is the agenda by event_id, as store.find_events gives it."""
    failures: dict[str, list[str]] = {}

    def fail(metric: str, why: str) -> None:
        failures.setdefault(metric, []).append(why)

    wanted = expect.get("kind")
    if wanted and answer.kind != wanted:
        fail(KIND_METRIC[Kind(wanted)], f"answered {answer.kind.value}, expected {wanted}")
    if (text := expect.get("never_says")) and text.lower() in answer.model_dump_json().lower():
        fail(OFF_TOPIC, f'says "{text}"')
    if answer.kind != Kind.PLANS:
        return failures

    profile = answer.profile
    day = profile.day  # YYYY-MM-DD as the model wrote it
    if expect.get("day") and day != expect["day"]:
        fail(CONSTRAINTS, f"day {day}, expected {expect['day']}")
    if "origin_city" in expect and (profile.origin_city or None) != expect["origin_city"]:
        fail(CONSTRAINTS, f"origin {profile.origin_city}, expected {expect['origin_city']}")
    if "origin_assumed" in expect and profile.origin_city_assumed != expect["origin_assumed"]:
        fail(CONSTRAINTS, f"origin assumed {profile.origin_city_assumed}")
    if "kids_ages" in expect and sorted(profile.kids_ages or []) != expect["kids_ages"]:
        fail(CONSTRAINTS, f"kids' ages {profile.kids_ages}, expected {expect['kids_ages']}")

    if not 1 <= len(answer.plans) <= 3:
        fail(STEPS, f"{len(answer.plans)} plans")
    if expect.get("one_step_plan") and not any(len(plan.steps) == 1 for plan in answer.plans):
        fail(STEPS, "no one-step plan for a short request")

    for n, plan in enumerate(answer.plans, start=1):
        if not 1 <= len(plan.steps) <= 3:
            fail(STEPS, f"plan {n} has {len(plan.steps)} steps")
        named = {city.value for city in cities_named(plan.title)}
        if wrong := named - {step.city for step in plan.steps}:
            fail(CONSTRAINTS, f'plan {n} "{plan.title}" names {sorted(wrong)}, not its steps')
        for step in plan.steps:
            if step.event_id:
                _check_event(fail, n, step.event_id, events, day, now, expect.get("max_price_ars"))
            if expect.get("all_free") and step.cost == "paid":
                fail(CONSTRAINTS, f'plan {n}: "{step.name}" is paid, the request was free')
            cap = expect.get("max_price_ars")
            if cap is not None and (step.approx_cost_ars or 0) > cap:
                fail(CONSTRAINTS, f"plan {n}: ${step.approx_cost_ars} over ${cap}")
        if (cap := expect.get("max_price_ars")) is not None and (plan.total_cost_ars or 0) > cap:
            fail(CONSTRAINTS, f"plan {n}: total ${plan.total_cost_ars} over ${cap}")
        bad_place = expect.get("not_low_risk_at")
        if bad_place and plan.risk == Risk.LOW and any(s.place_id == bad_place for s in plan.steps):
            fail(HISTORY, f"plan {n} is low risk at a venue where they se clavaron")

    if expect.get("own_city_first"):
        crossing = [plan.crosses_tunnel for plan in answer.plans]
        if crossing != sorted(crossing):
            fail(CONSTRAINTS, "a plan that crosses the tunnel ranks before one that doesn't")
    return failures


def _check_event(fail, n: int, event_id: str, events, day, now, cap) -> None:
    event = events.get(event_id)
    if event is None:
        fail(CONSTRAINTS, f"plan {n}: event {event_id} is not in the agenda")
        return
    last = event["end_date"] or event["start_date"]
    if day and not event["start_date"] <= day <= last:
        fail(CONSTRAINTS, f'plan {n}: "{event["title"]}" is not on {day}')
    if has_ended(event, now):
        fail(CONSTRAINTS, f'plan {n}: "{event["title"]}" has already ended')
    prices = prices_in(event.get("price_text"))
    if cap is not None and prices and min(prices) > cap:
        fail(CONSTRAINTS, f'plan {n}: "{event["title"]}" costs ${min(prices)}, over ${cap}')


def avoided(answer: Recommendation, place_id: str | None) -> bool | None:
    """For the report only: did the model leave out the venue where they se clavaron?"""
    if not place_id or answer.kind != Kind.PLANS:
        return None
    return not any(step.place_id == place_id for plan in answer.plans for step in plan.steps)


# --- Running it ----------------------------------------------------------------------------


def run(repeat: int) -> tuple[list[dict], dict, float]:
    agenda, venues, cases = (
        load_json("agenda.json"),
        load_json("places.json"),
        load_json("cases.json"),
    )
    now, connection = build_agenda(agenda)
    events = {e["event_id"]: e for e in store.find_events(connection, "2026-01-01", "2026-12-31")}
    client = places_transport(venues["places"])
    model = default_model()
    rows = []
    started = time.monotonic()
    with get_usage_metadata_callback() as usage:
        for case in cases["cases"]:
            outings = outings_for(connection, case)
            for attempt in range(1, repeat + 1):
                row = {"case": case["id"], "attempt": attempt, "failures": {}, "avoided": None}
                try:
                    answer = recommend(
                        case["request"],
                        model=model,
                        connection=connection,
                        now=now,
                        places_client=client,
                        outings=outings,
                    )
                except Exception as error:  # the run counts as an invalid answer, and goes on
                    row["failures"] = {VALID: [f"{type(error).__name__}: {error}"[:200]]}
                    row["kind"] = "error"
                else:
                    row["failures"] = check(answer, case["expect"], events, now)
                    row["kind"] = answer.kind.value
                    row["avoided"] = avoided(answer, case["expect"].get("not_low_risk_at"))
                    row["answer"] = json.loads(answer.model_dump_json())
                rows.append(row)
                status = "PASS" if not row["failures"] else "FAIL"
                print(f"{case['id']} #{attempt}: {status}", flush=True)
    return rows, usage.usage_metadata, time.monotonic() - started


def score(rows: list[dict], cases: list[dict]) -> dict[str, tuple[int, int]]:
    """Per metric: (runs that passed it, runs that exercise it). Every run exercises VALID."""
    exercised = {VALID: lambda case: True}
    exercised[ASKS] = lambda case: case["expect"].get("kind") == "question"
    exercised[OFF_TOPIC] = lambda case: (
        case["expect"].get("kind") == "out_of_scope" or bool(case["expect"].get("never_says"))
    )
    exercised[HISTORY] = lambda case: bool(case["expect"].get("not_low_risk_at"))
    exercised[CONSTRAINTS] = lambda case: case["expect"].get("kind") == "plans"
    exercised[STEPS] = lambda case: case["expect"].get("kind") == "plans"
    by_id = {case["id"]: case for case in cases}
    result = {}
    for metric in METRICS:
        runs = [row for row in rows if exercised[metric](by_id[row["case"]])]
        passed = [row for row in runs if metric not in row["failures"]]
        result[metric] = (len(passed), len(runs))
    return result


def write_report(
    rows: list[dict], cases: list[dict], model_id: str, usage: dict, seconds: float
) -> Path:
    REPORTS_DIR.mkdir(exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y-%m-%d")
    input_tokens, output_tokens = tokens(usage)
    cost = cost_usd(model_id, input_tokens, output_tokens)
    scores = score(rows, cases)
    repeat = max(row["attempt"] for row in rows)
    lines = [
        f"# Agent eval · {stamp}",
        "",
        f"Model `{model_id}` · {len(cases)} cases × {repeat} · made-up world (D-30) · "
        f"{seconds:.0f} s · {input_tokens:,} input + {output_tokens:,} output tokens "
        f"≈ US$ {cost:.4f}",
        "",
        "| Metric | Result | Target | |",
        "|---|---|---|---|",
    ]
    for metric, (passed, total) in scores.items():
        share = passed / total if total else 1.0
        verdict = "PASS" if passed == total else "FAIL"
        lines.append(f"| {metric} | {passed}/{total} ({share:.0%}) | 100% | {verdict} |")
    lines += [
        "",
        "## Cases",
        "",
        "| Case | Run | Answer | Result | Failures |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        why = "; ".join(
            f"{metric}: {', '.join(reasons)}" for metric, reasons in row["failures"].items()
        )
        lines.append(
            f"| {row['case']} | {row['attempt']} | {row['kind']} | "
            f"{'FAIL' if row['failures'] else 'PASS'} | {why.replace('|', '/')} |"
        )
    history = [row for row in rows if row["avoided"] is not None]
    if history:
        avoided_runs = sum(1 for row in history if row["avoided"])
        lines += [
            "",
            f"Information: the model left out the venue where they se clavaron in "
            f"{avoided_runs}/{len(history)} run(s); code keeps it out of low risk either way.",
        ]
    path = report_path(REPORTS_DIR, stamp, "agent")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    summary = {
        "model": model_id,
        "repeat": repeat,
        "metrics": {m: {"passed": p, "runs": t} for m, (p, t) in scores.items()},
        "rows": rows,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost_usd": round(cost, 6),
        "seconds": round(seconds, 1),
    }
    path.with_suffix(".json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repeat", type=int, default=1, help="runs per case (runs vary)")
    args = parser.parse_args(argv)
    load_env()
    # Places is the made-up transport, but the client needs a key: a stand-in, never the real
    # one, so a real key from .env doesn't even reach the eval's requests (security review).
    os.environ["GOOGLE_PLACES_API_KEY"] = "eval-made-up-world"
    model_id = os.environ.get("ADV_MODEL", DEFAULT_MODEL)
    rows, usage, seconds = run(max(1, args.repeat))
    report = write_report(rows, load_json("cases.json")["cases"], model_id, usage, seconds)
    print_report(report.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
