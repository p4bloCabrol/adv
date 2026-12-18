"""Outing memory (D-10, D-28): the group's log changes the next recommendation."""

import datetime as dt
import json
import sqlite3

import pytest

from agent.core import keep_backed_plans, recommend
from agent.memory import MAX_OUTINGS, Memory, venue_key
from agent.schemas import Plan, Recommendation, Risk, Step
from agent.tools import Returned, Where
from ingestion import store
from ingestion.models import City
from tests.test_agent import (
    NOW,
    SATURDAY,
    answer,
    call,
    event,
    on_topic,
    places_client,
    scripted,
    titeres_id,
)

DEVICE = "device-aaaa-1111"
PLACE_ID = "ChIJ123"  # the place tests.test_agent.places_client returns: Heladería Costanera


@pytest.fixture
def db():
    """An agenda with one event, Títeres en el parque, as in tests/test_agent.py."""
    connection = store.connect(":memory:", across_threads=True)
    seen = NOW - dt.timedelta(days=1)
    store.save_events(
        connection, [event("Títeres en el parque", SATURDAY)], "parana_municipal", "parana", seen
    )
    yield connection
    connection.close()


def outing(db, outing_id: str, steps: list[dict], chosen: str, result=None, aspects=None) -> None:
    store.save_outing(db, outing_id, DEVICE, "s", "2026-12-12", "Salida", steps, chosen)
    if result:
        store.save_result(db, outing_id, result, aspects or {}, None, chosen)


def place_step(place_id: str = PLACE_ID) -> dict:
    return {
        "time": "20:00",
        "cost": "paid",
        "event_id": None,
        "event_title": None,
        "place_id": place_id,
    }


def event_step(event_id: str, title: str = "Títeres en el parque") -> dict:
    return {
        "time": "18:00",
        "cost": "free",
        "event_id": event_id,
        "event_title": title,
        "place_id": None,
    }


def plan(*steps: Step, risk: str = "low", title: str = "Plan") -> Plan:
    return Plan(
        title=title,
        risk=risk,
        signals_for=[],
        signals_against=[],
        explanation="x",
        steps=list(steps),
    )


def place(place_id: str = PLACE_ID) -> Step:
    return Step(name="x", detail="Helado", cost="paid", place_id=place_id)


# --- The stage 6 test (done criterion) -----------------------------------------------------


def test_after_nos_clavamos_por_la_espera_the_venue_is_no_longer_low_risk(db, monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "test-key")
    outing(db, "o1", [place_step()], "2026-12-13T21:00:00", "bad", {"wait": "hated"})
    at_the_place = plan(place(), title="Helado en la costanera")
    at_the_park = plan(
        Step(name="x", detail="Títeres", cost="free", event_id=titeres_id(db)), title="Títeres"
    )
    rec = Recommendation(kind="plans", intro="Dos planes.", plans=[at_the_place, at_the_park])
    model = scripted(
        call("outing_history", {}, 1),
        call("search_events", {"date_from": "2026-12-19", "date_to": "2026-12-19"}, 2),
        call("search_places", {"query": "heladería", "city": "parana"}, 3),
        answer(rec),
    )

    result = recommend(
        "sábado a la tarde, 2 adultos y 2 chicos",
        model=model,
        connection=db,
        now=NOW,
        classify=on_topic,
        places_client=places_client(),
        outings=store.device_history(db, DEVICE),
    )

    assert [p.title for p in result.plans] == ["Títeres", "Helado en la costanera"]
    helado = result.plans[1]
    assert helado.risk == Risk.MEDIUM
    assert helado.signals_against == ["La última vez se clavaron en Heladería Costanera: la espera"]
    assert result.plans[0].risk == Risk.LOW and result.plans[0].signals_against == []


# --- The rule in code ----------------------------------------------------------------------


def remember(db, plans: list[Plan], returned: Returned) -> list[Plan]:
    rec = Recommendation(kind="plans", intro="x", plans=plans)
    memory = Memory.from_history(db, store.device_history(db, DEVICE))
    return keep_backed_plans(rec, returned, memory).plans


def heladeria() -> Returned:
    returned = Returned()
    returned.places[PLACE_ID] = Where(
        "Heladería Costanera", "Av. Laurencena 100", City.PARANA, "Heladería Costanera"
    )
    return returned


def test_the_latest_outing_at_a_venue_wins(db) -> None:
    outing(db, "old", [place_step()], "2026-11-01T21:00:00", "bad", {"wait": "hated"})
    outing(db, "new", [place_step()], "2026-12-13T21:00:00", "great", {"food": "liked"})
    [kept] = remember(db, [plan(place())], heladeria())
    assert kept.risk == Risk.LOW
    assert kept.signals_for == ["La última vez les fue bárbaro en Heladería Costanera"]
    assert kept.signals_against == []


def test_zafo_only_warns_about_what_they_hated_and_never_the_weather(db) -> None:
    outing(
        db,
        "o1",
        [place_step()],
        "2026-12-13T21:00:00",
        "ok",
        {"noise": "hated", "weather": "hated", "food": "neutral"},
    )
    outing(db, "o2", [place_step("ChIJ999")], "2026-12-06T21:00:00", "ok", {"weather": "hated"})
    returned = heladeria()
    returned.places["ChIJ999"] = Where("Bar", "Calle 1", City.PARANA, "Bar")
    noisy, rainy = remember(db, [plan(place()), plan(place("ChIJ999"))], returned)
    assert (noisy.risk, rainy.risk) == (Risk.LOW, Risk.LOW)
    assert noisy.signals_against == ["La última vez en Heladería Costanera no les gustó: el ruido"]
    assert rainy.signals_against == []  # the rain wasn't the bar's fault


def test_a_bad_outing_never_lowers_a_high_risk_and_unlogged_outings_count_for_nothing(db) -> None:
    outing(db, "logged", [place_step()], "2026-12-13T21:00:00", "bad")
    outing(db, "unlogged", [place_step("ChIJ999")], "2026-12-14T21:00:00")
    returned = heladeria()
    returned.places["ChIJ999"] = Where("Bar", "Calle 1", City.PARANA, "Bar")
    # Ranked again by risk: the other plan (low) comes first.
    other, high = remember(db, [plan(place(), risk="high"), plan(place("ChIJ999"))], returned)
    assert high.risk == Risk.HIGH
    assert high.signals_against == ["La última vez se clavaron en Heladería Costanera"]
    assert (other.risk, other.signals_against) == (Risk.LOW, [])


def test_another_event_at_the_same_venue_counts_and_another_venue_does_not(db) -> None:
    titeres = titeres_id(db)  # before adding events: it reads the first row
    seen = NOW - dt.timedelta(days=1)
    store.save_events(
        db,
        [
            event("Feria de diseño", SATURDAY, venue="PARQUE URQUIZA."),
            event("Concierto", SATURDAY, venue="Teatro 3 de Febrero"),
        ],
        "parana_municipal",
        "parana",
        seen,
    )
    outing(db, "o1", [event_step(titeres)], "2026-12-13T21:00:00", "bad", {"noise": "hated"})
    ids = dict(db.execute("SELECT title, dedupe_key FROM events").fetchall())
    returned = Returned()
    for event_id in ids.values():
        found = store.find_event(db, event_id)
        returned.events[event_id] = Where(found["venue"], None, City.PARANA, found["title"])

    concierto, feria = remember(  # ranked again: the low-risk concierto first
        db,
        [
            plan(Step(name="x", detail="x", cost="free", event_id=ids["Feria de diseño"])),
            plan(Step(name="x", detail="x", cost="free", event_id=ids["Concierto"])),
        ],
        returned,
    )
    assert feria.risk == Risk.MEDIUM  # "PARQUE URQUIZA." is Parque Urquiza
    assert feria.signals_against == ["La última vez se clavaron en PARQUE URQUIZA.: el ruido"]
    assert (concierto.risk, concierto.signals_against) == (Risk.LOW, [])


def test_two_steps_at_the_same_venue_give_one_signal(db) -> None:
    outing(db, "o1", [place_step()], "2026-12-13T21:00:00", "bad")
    [kept] = remember(db, [plan(place(), place())], heladeria())
    assert kept.signals_against == ["La última vez se clavaron en Heladería Costanera"]


def test_a_venue_with_no_name_or_city_has_no_memory() -> None:
    assert venue_key(None, Where(None, "Calle 1", City.PARANA)) is None
    assert venue_key(None, None) is None
    assert venue_key("ChIJ1", None) == ("place", "ChIJ1")


# --- What the model reads ------------------------------------------------------------------


def test_outing_history_shows_logged_outings_newest_first_in_spanish(db) -> None:
    titeres = titeres_id(db)
    outing(
        db,
        "old",
        [event_step(titeres), place_step()],
        "2026-11-01T21:00:00",
        "bad",
        {"wait": "hated", "food": "liked", "mood": "hated"},
    )
    outing(db, "new", [place_step()], "2026-12-13T21:00:00", "great")
    outing(db, "unlogged", [place_step()], "2026-12-14T21:00:00")

    memory = Memory.from_history(db, store.device_history(db, DEVICE))

    assert [o["result"] for o in memory.outings] == ["salió bárbaro", "nos clavamos"]
    older = memory.outings[1]
    assert older["aspects"] == {"Espera": "lo odié", "Comida": "me gustó"}  # unknown keys dropped
    assert older["steps"] == [
        {"event_title": "Títeres en el parque", "venue": "Parque Urquiza", "city": "parana"},
        {"place_id": PLACE_ID},  # nothing from Google but its ID (D-06)
    ]


def test_outing_history_shows_at_most_ten_outings_but_remembers_every_venue(db) -> None:
    for n in range(MAX_OUTINGS + 2):
        outing(db, f"o{n}", [place_step(f"ChIJ{n}")], f"2026-12-{n + 1:02d}T21:00:00", "bad")
    memory = Memory.from_history(db, store.device_history(db, DEVICE))
    assert len(memory.outings) == MAX_OUTINGS
    assert ("place", "ChIJ0") in memory.latest  # the oldest still counts in code


# --- Results logged before D-28 ------------------------------------------------------------


def test_results_logged_with_reasons_are_migrated_to_aspects(tmp_path) -> None:
    path = str(tmp_path / "old.db")
    old = sqlite3.connect(path)
    old.execute(
        "CREATE TABLE outing_results (outing_id TEXT PRIMARY KEY, result TEXT NOT NULL, "
        "reasons TEXT NOT NULL, spend_per_person_ars INTEGER, logged_at TEXT NOT NULL)"
    )
    old.execute(
        "INSERT INTO outing_results VALUES ('o1', 'bad', ?, NULL, 't')",
        (json.dumps(["wait", "nothing_for_kids", "gone"]),),
    )
    old.commit()
    old.close()

    connection = store.connect(path)
    row = connection.execute("SELECT * FROM outing_results").fetchone()
    assert json.loads(row["aspects"]) == {"wait": "hated", "kids": "hated"}
    assert "reasons" not in row.keys()
    assert store.migrate_reasons_to_aspects(connection) == 0  # once only
    connection.close()


def test_search_results_at_a_logged_venue_say_how_it_went(db, monkeypatch) -> None:
    """The model sees the history where it chooses, without matching IDs by itself."""
    from tests.test_agent import tools_by_name

    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "test-key")
    titeres = titeres_id(db)
    outing(
        db,
        "o1",
        [place_step()],
        "2026-12-13T21:00:00",
        "bad",
        {"wait": "hated", "weather": "hated"},
    )
    outing(db, "o2", [event_step(titeres)], "2026-12-06T21:00:00", "great", {"noise": "hated"})
    memory = Memory.from_history(db, store.device_history(db, DEVICE))
    tools = tools_by_name(db, NOW, Returned(), places_client(), memory)

    [heladeria] = tools["search_places"].invoke({"query": "heladería", "city": "parana"})
    [titeres_event] = tools["search_events"].invoke(
        {"date_from": "2026-12-19", "date_to": "2026-12-19"}
    )
    assert heladeria["last_outing"] == "nos clavamos: la espera"  # the weather isn't the venue's
    assert titeres_event["last_outing"] == "salió bárbaro"

    fresh = tools_by_name(db, NOW, Returned(), places_client())  # no memory: nothing added
    [plain] = fresh["search_places"].invoke({"query": "heladería", "city": "parana"})
    assert "last_outing" not in plain


def test_the_models_own_signals_about_earlier_outings_give_way_to_the_log(db) -> None:
    """Found with the real model: it wrote "En la última visita ... la espera fue un problema"
    next to the code's signal, so the plan said it twice."""
    outing(db, "o1", [place_step()], "2026-12-13T21:00:00", "bad", {"wait": "hated"})
    model_says = plan(place())
    model_says = model_says.model_copy(
        update={
            "signals_against": [
                "En la última visita de este grupo a Gunda la espera fue un problema",
                "Cierra temprano",
            ],
            "signals_for": ["Les gustó en una salida anterior", "Buena calificación"],
        }
    )
    [kept] = remember(db, [model_says], heladeria())
    assert kept.signals_against == [
        "Cierra temprano",
        "La última vez se clavaron en Heladería Costanera: la espera",
    ]
    assert kept.signals_for == ["Buena calificación"]

    # With nothing logged at the plan's venues, the model's words stay.
    other = plan(place("ChIJ999")).model_copy(
        update={"signals_against": ["La última vez había mucha gente"]}
    )
    returned = heladeria()
    returned.places["ChIJ999"] = Where("Bar", "Calle 1", City.PARANA, "Bar")
    [untouched] = remember(db, [other], returned)
    assert untouched.signals_against == ["La última vez había mucha gente"]


def test_a_model_signal_equal_to_the_logs_does_not_take_it_away(db) -> None:
    """Found in review: dropping the model's copy also dropped the code's identical one."""
    outing(db, "o1", [place_step()], "2026-12-13T21:00:00", "bad", {"wait": "hated"})
    same = "La última vez se clavaron en Heladería Costanera: la espera"
    model_says = plan(place()).model_copy(update={"signals_against": [same]})
    [kept] = remember(db, [model_says], heladeria())
    assert kept.signals_against == [same]


def test_an_event_with_no_venue_is_remembered_by_its_id(db) -> None:
    """Found in review: a show running for weeks keeps its ID even with no venue stored."""
    store.save_events(
        db,
        [event("Muestra de fotos", SATURDAY, venue="", end_date=SATURDAY + dt.timedelta(days=14))],
        "parana_municipal",
        "parana",
        NOW - dt.timedelta(days=1),
    )
    [muestra] = [
        r[0] for r in db.execute("SELECT dedupe_key FROM events WHERE title LIKE 'Muestra%'")
    ]
    outing(db, "o1", [event_step(muestra, "Muestra de fotos")], "2026-12-13T21:00:00", "bad")
    returned = Returned()
    returned.events[muestra] = Where(None, None, City.PARANA, "Muestra de fotos")
    [kept] = remember(
        db, [plan(Step(name="x", detail="x", cost="free", event_id=muestra))], returned
    )
    assert kept.risk == Risk.MEDIUM
    assert kept.signals_against == ["La última vez se clavaron en Muestra de fotos"]
    assert venue_key(None, None, muestra) == ("event", muestra)


def test_the_latest_visit_is_the_one_whose_day_came_last(db) -> None:
    """Found in review: chosen first for the 20th, then for the 14th; the 20th is the latest."""
    store.save_outing(
        db, "for-20", DEVICE, "s", "2026-12-20", "x", [place_step()], "2026-12-10T10:00"
    )
    store.save_outing(
        db, "for-14", DEVICE, "s", "2026-12-14", "x", [place_step()], "2026-12-12T10:00"
    )
    store.save_result(db, "for-14", "bad", {"wait": "hated"}, None, "2026-12-15T10:00")
    store.save_result(db, "for-20", "great", {}, None, "2026-12-21T10:00")
    [kept] = remember(db, [plan(place())], heladeria())
    assert kept.risk == Risk.LOW
    assert kept.signals_for == ["La última vez les fue bárbaro en Heladería Costanera"]


def test_a_plan_day_that_is_not_a_date_falls_back_to_the_day_it_was_chosen(db) -> None:
    """Found in review: the model writes profile.day; "sábado" sorted above every date."""
    store.save_outing(db, "words", DEVICE, "s", "sábado", "x", [place_step()], "2026-11-01T10:00")
    store.save_outing(
        db, "dated", DEVICE, "s", "2026-12-14", "x", [place_step()], "2026-12-12T10:00"
    )
    store.save_result(db, "words", "bad", {}, None, "2026-11-02T10:00")
    store.save_result(db, "dated", "great", {}, None, "2026-12-15T10:00")
    [kept] = remember(db, [plan(place())], heladeria())
    assert kept.risk == Risk.LOW  # the dated outing is the latest
    assert kept.signals_for == ["La última vez les fue bárbaro en Heladería Costanera"]


def test_events_are_looked_up_in_one_query_and_missing_ones_skipped(db) -> None:
    titeres = titeres_id(db)
    found = store.find_events_by_id(db, [titeres, "gone", titeres])
    assert list(found) == [titeres]
    assert found[titeres]["venue"] == "Parque Urquiza"
    assert store.find_events_by_id(db, []) == {}
