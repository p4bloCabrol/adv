"""The extraction eval's scoring, checked without calling a model."""

import datetime as dt

from evals.extraction import evaluate
from ingestion.models import Cost, Event


def ev(title: str, day: int, hour: int | None, cost: Cost = Cost.PAID) -> Event:
    return Event(
        title=title, start_date=dt.date(2026, 12, day),
        start_time=dt.time(hour, 0) if hour is not None else None,
        venue="Teatro", cost=cost, source_url="https://x.org/e",
    )


def expected(title: str, day: int, hour: int | None, cost: str = "paid") -> dict:
    return {"page": "p1", "title": title, "start_date": f"2026-12-{day:02d}", "end_date": None,
            "start_time": f"{hour:02d}:00" if hour is not None else None, "cost": cost}


TRUTH = {"events": [
    expected("La Ciudad Baila", 13, 17), expected("La Ciudad Baila", 13, 19),
    expected("Coro", 11, 20, "free"), expected("Feria", 12, 17, "free"),
]}


def test_scores_functions_by_time_and_counts_misses_and_inventions() -> None:
    got = {"p1": [
        ev("La Ciudad Baila", 13, 19), ev("LA CIUDAD BAILA", 13, 17),  # order and case don't matter
        ev("Coro", 11, 20, Cost.PAID),                                  # right date, wrong cost
        ev("Concierto inventado", 20, 21),                              # not on the page
    ]}
    result = evaluate(TRUTH, got)
    assert result["events_missed"] == 1          # Feria
    assert result["events_invented"] == 1
    assert result["date_time"] == 3 / 4
    assert result["cost"] == 2 / 4
    assert result["distinct_events_wrongly_merged"] == 0


def test_two_functions_collapsed_into_one_time_count_as_a_wrong_merge() -> None:
    got = {"p1": [ev("La Ciudad Baila", 13, 17), ev("La Ciudad Baila", 13, 17)]}
    assert evaluate(TRUTH, got)["distinct_events_wrongly_merged"] == 1
