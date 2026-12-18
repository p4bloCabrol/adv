"""The extraction eval's scoring, checked without calling a model."""

import datetime as dt

from evals.extraction import evaluate
from evals.report import report_path
from ingestion.models import Cost, Event


def ev(title: str, day: int, hour: int | None, cost: Cost = Cost.PAID) -> Event:
    return Event(
        title=title,
        start_date=dt.date(2026, 12, day),
        start_time=dt.time(hour, 0) if hour is not None else None,
        venue="Teatro",
        cost=cost,
        source_url="https://x.org/e",
    )


def expected(title: str, day: int, hour: int | None, cost: str = "paid", page: str = "p1") -> dict:
    return {
        "page": page,
        "title": title,
        "start_date": f"2026-12-{day:02d}",
        "end_date": None,
        "start_time": f"{hour:02d}:00" if hour is not None else None,
        "cost": cost,
    }


TRUTH = {
    "events": [
        expected("La Ciudad Baila", 13, 17),
        expected("La Ciudad Baila", 13, 19),
        expected("Coro", 11, 20, "free"),
        expected("Feria", 12, 17, "free"),
    ]
}
CITIES = {"p1": "parana", "p2": "parana", "sf": "santa_fe"}


def test_scores_functions_by_time_and_counts_misses_and_inventions() -> None:
    got = {
        "p1": [
            ev("La Ciudad Baila", 13, 19),
            ev("LA CIUDAD BAILA", 13, 17),  # order and case don't matter
            ev("Coro", 11, 20, Cost.PAID),  # right date, wrong cost
            ev("Concierto inventado", 20, 21),  # not on the page
        ]
    }
    result = evaluate(TRUTH, got, CITIES)
    assert result["events_missed"] == 1  # Feria
    assert result["events_invented"] == 1
    assert result["date_time"] == 3 / 4
    assert result["cost"] == 2 / 4
    assert result["distinct_events_wrongly_merged"] == 0


def test_two_functions_collapsed_into_one_time_count_as_a_wrong_merge() -> None:
    got = {"p1": [ev("La Ciudad Baila", 13, 17), ev("La Ciudad Baila", 13, 17)]}
    assert evaluate(TRUTH, got, CITIES)["distinct_events_wrongly_merged"] == 1


def test_same_event_in_two_cities_is_not_a_wrong_merge() -> None:
    # Found in code review: the eval used a fake city, so this counted as a merge.
    truth = {
        "events": [
            expected("Feria navideña", 20, 18, page="p1"),
            expected("Feria navideña", 20, 18, page="sf"),
        ]
    }
    got = {"p1": [ev("Feria navideña", 20, 18)], "sf": [ev("Feria navideña", 20, 18)]}
    assert evaluate(truth, got, CITIES)["distinct_events_wrongly_merged"] == 0


def test_labeled_duplicate_pairs_are_measured() -> None:
    # Found in code review: the metric was hard-coded and measured nothing.
    truth = {
        "events": [expected("Coro", 11, 20, page="p1"), expected("Coro", 11, 20, page="p2")],
        "duplicate_pairs": [
            [
                {"page": "p1", "title": "Coro", "start_time": "20:00"},
                {"page": "p2", "title": "Coro", "start_time": "20:00"},
            ]
        ],
    }
    merged = {"p1": [ev("Coro", 11, 20)], "p2": [ev("Coro", 11, 20)]}
    result = evaluate(truth, merged, CITIES)
    assert result["duplicate_pairs_unmerged"] == 0
    assert result["distinct_events_wrongly_merged"] == 0

    apart = {"p1": [ev("Coro", 11, 20)], "p2": [ev("Coro", 11, 21)]}  # one time misread
    assert evaluate(truth, apart, CITIES)["duplicate_pairs_unmerged"] == 1


def test_report_path_never_overwrites(tmp_path) -> None:
    # Found in code review: a second run on the same day overwrote the first.
    first = report_path(tmp_path, "2026-12-15")
    assert first.name == "extraction-2026-12-15.md"
    first.write_text("x")
    second = report_path(tmp_path, "2026-12-15")
    assert second.name == "extraction-2026-12-15-run2.md"
    assert report_path(tmp_path, "2026-12-15", "agent").name == "agent-2026-12-15.md"


def test_an_event_returned_twice_is_reported_apart_from_wrong_merges() -> None:
    # Found in code review: a copy of the same event was counted as invented, and
    # later as a wrong merge. It is neither: production stores it as one row.
    got = {"p1": [ev("Coro", 11, 20, Cost.FREE), ev("Coro", 11, 20, Cost.FREE)]}
    truth = {"events": [expected("Coro", 11, 20, "free")]}
    result = evaluate(truth, got, CITIES)
    assert result["events_emitted_twice"] == 1
    assert result["events_invented"] == 0
    assert result["distinct_events_wrongly_merged"] == 0


def test_report_path_never_reuses_a_name_even_with_gaps(tmp_path) -> None:
    # Found in code review: counting files picked -run3 when run2 had been deleted.
    (tmp_path / "extraction-2026-12-15.md").write_text("x")
    (tmp_path / "extraction-2026-12-15-run3.md").write_text("x")
    path = report_path(tmp_path, "2026-12-15")
    assert not path.exists()


def test_a_pair_whose_refs_find_the_same_row_is_not_counted_as_merged() -> None:
    # Found in code review: a ref without start_time matched the same row as its partner.
    truth = {
        "events": [expected("La Ciudad Baila", 13, 17), expected("La Ciudad Baila", 13, 19)],
        "duplicate_pairs": [
            [
                {"page": "p1", "title": "La Ciudad Baila"},
                {"page": "p1", "title": "La Ciudad Baila", "start_time": "17:00"},
            ]
        ],
    }
    got = {"p1": [ev("La Ciudad Baila", 13, 17), ev("La Ciudad Baila", 13, 19)]}
    result = evaluate(truth, got, CITIES)
    assert result["duplicate_pairs_unmerged"] == 1
    assert result["distinct_events_wrongly_merged"] == 0


def test_extra_copies_are_counted_once_and_invented_is_never_negative() -> None:
    # Found in code review: two leftover copies of a matched event counted 3 times.
    got = {"p1": [ev("Coro", 11, 20, Cost.FREE)] * 3}
    truth = {"events": [expected("Coro", 11, 20, "free")]}
    result = evaluate(truth, got, CITIES)
    assert (result["events_emitted_twice"], result["events_invented"]) == (2, 0)


def test_repeated_copies_are_listed_apart_from_inventions() -> None:
    # Found in code review: the report's invented count and its list disagreed.
    got = {"p1": [ev("Coro", 11, 20, Cost.FREE), ev("Coro", 11, 20, Cost.FREE), ev("Otro", 12, 21)]}
    truth = {"events": [expected("Coro", 11, 20, "free")]}
    result = evaluate(truth, got, CITIES)
    assert [e["title"] for e in result["invented"]] == ["Otro"]
    assert [e["title"] for e in result["repeated"]] == ["Coro"]


# --- D-23: venue and address ---------------------------------------------------------------


def test_same_place_matches_venue_by_containment_and_address_by_street() -> None:
    from evals.extraction import same_place

    want = {"venue": "Teatro 3 de Febrero", "address": "25 de Junio 60"}
    assert same_place(
        want,
        {
            "venue": "Sala Mayor, Teatro 3 de Febrero",
            "address": "25 de Junio 60, Paraná, Entre Ríos",
        },
    )
    assert not same_place(want, {"venue": "Teatro 3 de Febrero", "address": "25 de Junio 600"})
    assert not same_place(want, {"venue": "Otro teatro", "address": "25 de Junio 60"})
    nothing = {"venue": None, "address": None}
    assert same_place(nothing, {"venue": None, "address": None})
    assert not same_place(nothing, {"venue": "Plaza inventada", "address": None})


def test_only_events_labeled_with_a_place_count_for_where() -> None:
    placed = {**expected("Coro", 11, 20, "free"), "venue": "Catedral", "address": "San Martín 1"}
    truth = {"events": [placed, expected("Feria", 12, 17, "free")]}
    coro = ev("Coro", 11, 20, Cost.FREE).model_copy(
        update={"venue": "Catedral", "address": "San Martín 1, Paraná"}
    )
    result = evaluate(truth, {"p1": [coro, ev("Feria", 12, 17, Cost.FREE)]}, CITIES)
    assert (result["where"], result["events_with_place"]) == (1.0, 1)

    wrong = coro.model_copy(update={"venue": "Teatro"})
    result = evaluate(truth, {"p1": [wrong, ev("Feria", 12, 17, Cost.FREE)]}, CITIES)
    assert result["where"] == 0.0


def test_a_labeled_page_that_never_came_back_counts_as_wrong_place() -> None:
    placed = {
        **expected("Coro", 11, 20, "free"),
        "page": "p2",
        "venue": "Catedral",
        "address": "San Martín 1",
    }
    truth = {"events": [expected("Feria", 12, 17, "free"), placed]}
    result = evaluate(truth, {"p1": [ev("Feria", 12, 17, Cost.FREE)]}, CITIES)
    assert (result["where"], result["events_with_place"]) == (0.0, 1)


def test_a_short_or_generic_venue_does_not_pass_for_the_full_one() -> None:
    # Found in review: any fragment ("Centro", "Santa Fe") used to count as the venue.
    from evals.extraction import same_place

    def place(venue: str) -> dict:
        return {"venue": venue, "address": "San Martín 2068"}

    full = place('Museo Municipal de Artes Visuales "Sor Josefa Díaz y Clucellas" | MMAV')
    assert same_place(full, place("Museo Sor Josefa"))  # three of its words: a real short name
    assert not same_place(full, place("Museo"))
    assert not same_place(place("Municipalidad de Santa Fe"), place("Santa Fe"))
    assert not same_place(place("Centro Cultural Juan L. Ortiz"), place("Centro"))


def test_each_page_is_read_with_the_day_it_was_captured() -> None:
    # Found with real data: Santa Fe pages saved on 2026-12-16 were read as if it were 12-14.
    from evals.extraction import captured_on

    truth = {"today": "2026-12-14"}
    assert captured_on({"page": "pr-03"}, truth) == dt.date(2026, 12, 14)
    assert captured_on({"page": "sf-01", "captured": "2026-12-16"}, truth) == dt.date(2026, 12, 16)


def test_the_report_prints_on_a_cp1252_stream() -> None:
    # Found with real data: printing "≈" to a redirected stdout on Windows crashed the eval.
    import io

    from evals.report import print_report

    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="cp1252")
    print_report("≈ US$ 0.02", stream)
    stream.flush()
    assert raw.getvalue().decode("utf-8").strip() == "≈ US$ 0.02"


def test_a_runs_cost_and_saving_a_report_never_overwriting(tmp_path) -> None:
    from evals.report import RunCost, save

    usage = {"claude-haiku-5-5": {"input_tokens": 1_000_000, "output_tokens": 200_000}}
    spent = RunCost.of("claude-haiku-5-5", usage, 12.3)
    assert spent.line() == "12 s · 1,000,000 input + 200,000 output tokens ≈ US$ 0.2000"
    assert spent.summary()["cost_usd"] == 0.2
    first = save(tmp_path / "r", "agent", "2026-12-18", ["# x"], {"ñandú": 1})
    second = save(tmp_path / "r", "agent", "2026-12-18", ["# y"], {})
    assert (first.name, second.name) == ("agent-2026-12-18.md", "agent-2026-12-18-run2.md")
    assert first.read_text(encoding="utf-8") == "# x\n"
    assert "ñandú" in first.with_suffix(".json").read_text(encoding="utf-8")


def test_the_extraction_report_is_written_without_a_model(tmp_path, monkeypatch) -> None:
    """Moved onto evals/report.py in the stage 7 audit: checked here so a change to the shared
    pieces shows before a paid run (found in review)."""
    import json

    import evals.extraction as extraction

    monkeypatch.setattr(extraction, "REPORTS_DIR", tmp_path)
    got = {"p1": [ev("Coro", 11, 20, Cost.FREE)]}
    truth = {"events": [expected("Coro", 11, 20, "free")]}
    result = evaluate(truth, got, CITIES)
    usage = {"claude-haiku-5-5": {"input_tokens": 1000, "output_tokens": 100}}
    path = extraction.write_report(
        result, "claude-haiku-5-5", usage, 3.0, (dt.date(2026, 12, 11), dt.date(2026, 12, 11))
    )
    text = path.read_text(encoding="utf-8")
    assert path.name.startswith("extraction-")
    assert "| Date and time correct | 100% | ≥ 90% | PASS |" in text
    assert "1,000 input + 100 output tokens" in text
    summary = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    assert summary["model"] == "claude-haiku-5-5" and summary["date_time"] == 1.0
