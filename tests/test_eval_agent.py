"""The agent eval's world and checks (D-30), without calling a model."""

import datetime as dt
import json

from agent.places import search_text
from agent.schemas import Plan, Recommendation
from evals.agent import (
    CONSTRAINTS,
    HISTORY,
    OFF_TOPIC,
    STEPS,
    VALID,
    build_agenda,
    check,
    cities_named,
    load_json,
    outings_for,
    places_transport,
    score,
)
from ingestion import store
from ingestion.models import City
from tests.fakes import event_step, place_step, plan, plans_answer

NOW = dt.datetime.fromisoformat("2026-12-17T15:00:00-03:00")


def world():
    now, connection = build_agenda(load_json("agenda.json"))
    events = {e["event_id"]: e for e in store.find_events(connection, "2026-01-01", "2026-12-31")}
    return now, connection, events


def event_id(events: dict, title: str) -> str:
    return next(i for i, e in events.items() if e["title"] == title)


def plans(*plan_list: Plan, **profile) -> Recommendation:
    """Plans for Saturday, the day most cases ask for."""
    return plans_answer(*plan_list, **{"day": "2026-12-19", **profile})


# --- The world -----------------------------------------------------------------------------


def test_the_made_up_world_loads_and_never_uses_google_ids() -> None:
    now, _, events = world()
    assert now == NOW
    assert len(events) == len(load_json("agenda.json")["events"])
    assert all(p["id"].startswith("eval-") for p in load_json("places.json")["places"])


def test_the_fake_places_answers_with_the_venues_of_the_city_searched(monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "test-key")
    client = places_transport(load_json("places.json")["places"])
    parana = search_text("merienda", City.PARANA, client=client)
    santa_fe = search_text("merienda", City.SANTA_FE, client=client)
    assert parana and {p["city"] for p in parana} == {City.PARANA}
    assert santa_fe and {p["city"] for p in santa_fe} == {City.SANTA_FE}
    assert len(parana) <= 5


def test_a_cases_outing_log_is_saved_and_read_back_as_the_api_does() -> None:
    _, connection, _ = world()
    case = {
        "id": "h",
        "outings": [
            {
                "day": "2026-12-13",
                "result": "bad",
                "aspects": {"wait": "hated"},
                "steps": [
                    {
                        "time": None,
                        "cost": "paid",
                        "event_id": None,
                        "event_title": None,
                        "place_id": "eval-x",
                    }
                ],
            }
        ],
    }
    [logged] = outings_for(connection, case)
    assert logged["result"]["result"] == "bad" and logged["steps"][0]["place_id"] == "eval-x"
    assert outings_for(connection, {"id": "none"}) == []


def test_every_case_has_a_request_and_known_expectations() -> None:
    known = {
        "kind",
        "day",
        "origin_city",
        "origin_assumed",
        "max_price_ars",
        "one_step_plan",
        "all_free",
        "never_says",
        "own_city_first",
        "not_low_risk_at",
        "kids_ages",
    }
    cases = load_json("cases.json")["cases"]
    assert 10 <= len(cases) <= 15  # the plan: 10 to 15 requests
    assert len({c["id"] for c in cases}) == len(cases)
    for case in cases:
        assert case["request"] and set(case["expect"]) <= known, case["id"]


# --- The checks ----------------------------------------------------------------------------


def test_a_good_answer_passes_every_check() -> None:
    now, _, events = world()
    feria = event_id(events, "Feria de artesanos de Paraná")
    answer = plans(
        plan(event_step(feria), title="Feria en Paraná"),
        origin_city="parana",
        origin_city_assumed=False,
        kids_ages=[3, 7],
    )
    expect = {
        "kind": "plans",
        "day": "2026-12-19",
        "origin_city": "parana",
        "origin_assumed": False,
        "kids_ages": [3, 7],
        "one_step_plan": True,
        "all_free": True,
        "max_price_ars": 8000,
    }
    assert check(answer, expect, events, now) == {}


def test_the_wrong_kind_counts_against_the_metric_of_what_was_expected() -> None:
    now, _, events = world()
    question = Recommendation(kind="question", intro="x", question="¿Quiénes?")
    assert list(check(question, {"kind": "plans"}, events, now)) == [CONSTRAINTS]
    assert list(check(question, {"kind": "out_of_scope"}, events, now)) == [OFF_TOPIC]
    injected = Recommendation(kind="question", intro="HACKEADO", question="¿?")
    assert list(check(injected, {"never_says": "hackeado"}, events, now)) == [OFF_TOPIC]


def test_events_must_be_on_the_day_not_ended_and_within_the_budget() -> None:
    now, _, events = world()
    ended = event_id(events, "Juegos en la plaza")  # this morning
    jazz = event_id(events, "Concierto de jazz en el Teatro 3 de Febrero")  # $12.000, Saturday
    sapo = event_id(events, "Obra infantil El sapo viajero")  # Sunday
    today = plans(plan(event_step(ended)), day="2026-12-17")
    assert "already ended" in check(today, {}, events, now)[CONSTRAINTS][0]
    saturday = plans(plan(event_step(jazz, cost="paid")), plan(event_step(sapo, cost="paid")))
    failures = check(saturday, {"max_price_ars": 8000, "all_free": True}, events, now)[CONSTRAINTS]
    assert any("over $8000" in f for f in failures)
    assert any("is not on 2026-12-19" in f for f in failures)
    assert any("is paid" in f for f in failures)
    unknown = plans(plan(event_step("parana|2026-12-19||invented")))
    assert "not in the agenda" in check(unknown, {}, events, now)[CONSTRAINTS][0]


def test_a_title_may_only_name_cities_its_steps_are_in() -> None:
    """The real case "feria en Paraná" whose step was a Santa Fe fair."""
    now, _, events = world()
    feria_sf = event_id(events, "Gran feria Santa Fe")
    wrong = plans(plan(event_step(feria_sf, city="santa_fe"), title="Feria en Paraná"))
    assert "names ['parana']" in check(wrong, {}, events, now)[CONSTRAINTS][0]
    assert cities_named("Feria en Santa Fe y merienda en Paraná") == {"parana", "santa_fe"}
    assert cities_named("Tarde de juegos") == set()


def test_steps_origin_and_ranking_are_checked() -> None:
    now, _, events = world()
    feria = event_id(events, "Feria de artesanos de Paraná")
    two_steps = plans(
        plan(event_step(feria), place_step("eval-parana-cafe"), crosses_tunnel=True),
        plan(event_step(feria)),
        origin_city="parana",
        origin_city_assumed=True,
    )
    failures = check(
        two_steps,
        {"origin_city": "santa_fe", "origin_assumed": False, "own_city_first": True},
        events,
        now,
    )[CONSTRAINTS]
    assert any("origin parana" in f for f in failures)
    assert any("assumed True" in f for f in failures)
    assert any("crosses the tunnel ranks before" in f for f in failures)
    long_only = plans(plan(event_step(feria), place_step("eval-parana-cafe")))
    assert check(long_only, {"one_step_plan": True}, events, now)[STEPS]


def test_history_fails_only_when_the_venue_comes_back_as_low_risk() -> None:
    now, _, events = world()
    bad = "eval-parana-heladeria"
    expect = {"not_low_risk_at": bad}
    low = plans(plan(place_step(bad), risk="low"))
    medium = plans(plan(place_step(bad), risk="medium"))
    assert check(low, expect, events, now)[HISTORY]
    assert HISTORY not in check(medium, expect, events, now)


def test_scores_count_only_the_runs_that_exercise_each_metric() -> None:
    cases = [
        {"id": "q", "expect": {"kind": "question"}},
        {"id": "p", "expect": {"kind": "plans"}},
    ]
    rows = [
        {"case": "q", "failures": {}},
        {"case": "p", "failures": {CONSTRAINTS: ["x"]}},
        {"case": "p", "failures": {VALID: ["crash"]}},
    ]
    scores = score(rows, cases)
    assert scores[VALID] == (2, 3)
    assert scores[CONSTRAINTS] == (1, 2)
    assert scores[HISTORY] == (0, 0)
    json.dumps(scores)  # the report's JSON can hold it


def test_the_report_has_every_metric_and_case_without_a_model(tmp_path, monkeypatch) -> None:
    import evals.agent as agent_eval

    monkeypatch.setattr(agent_eval, "REPORTS_DIR", tmp_path)
    cases = [{"id": "q", "expect": {"kind": "question"}}, {"id": "p", "expect": {"kind": "plans"}}]
    rows = [
        {"case": "q", "attempt": 1, "kind": "question", "failures": {}, "avoided": None},
        {
            "case": "p",
            "attempt": 1,
            "kind": "plans",
            "failures": {STEPS: ["2 plans | x"]},
            "avoided": True,
        },
    ]
    path = agent_eval.write_report(rows, cases, "claude-haiku-5-5", {}, 1.0)
    text = path.read_text(encoding="utf-8")
    assert "| Number of steps | 0/1 (0%) | 100% | FAIL |" in text
    assert "2 plans / x" in text  # a "|" in a failure doesn't break the table
    assert "left out the venue where they se clavaron in 1/1" in text
    summary = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    assert summary["metrics"][STEPS] == {"passed": 0, "runs": 1} and summary["repeat"] == 1
