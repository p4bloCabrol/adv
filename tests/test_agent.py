"""Stage 3 agent, with a scripted fake model: no network, no real model, no cost (D-20)."""

import datetime as dt
import json
import typing

import httpx
import pytest
from langchain.messages import AIMessage, ToolCall
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from pydantic import BaseModel

from agent import places
from agent.core import NO_BACKED_PLANS, OUT_OF_SCOPE, recommend
from agent.guards import MAX_REQUEST_CHARS
from agent.schemas import Kind, Plan, Profile, Recommendation, Step
from agent.tools import MAX_DAYS, MAX_EVENTS, Returned, Where, make_tools, query_events
from ingestion import store
from ingestion.dates import LOCAL_TZ
from ingestion.models import City, Cost, Event

NOW = dt.datetime(2026, 12, 17, 15, 0, tzinfo=LOCAL_TZ)  # a Thursday afternoon
SATURDAY = dt.date(2026, 12, 19)


class FakeModel(GenericFakeChatModel):
    """The official fake chat model, able to take tools (create_agent binds them)."""

    def bind_tools(self, tools, **kwargs):
        return self


def tools_by_name(*args, **kwargs) -> dict:
    """make_tools(...) by tool name, so a test doesn't depend on the tools' order."""
    return {tool.name: tool for tool in make_tools(*args, **kwargs)}


def scripted(*messages: AIMessage) -> FakeModel:
    return FakeModel(messages=iter(messages))


def call(name: str, args: dict, n: int = 1) -> AIMessage:
    return AIMessage(content="", tool_calls=[ToolCall(name=name, args=args, id=f"call_{n}")])


def answer(rec: Recommendation, n: int = 9) -> AIMessage:
    """The model's final turn: the Recommendation as a structured-output tool call."""
    return call("Recommendation", json.loads(rec.model_dump_json()), n)


def event(title: str, day: dt.date, **changes) -> Event:
    data = dict(
        title=title,
        start_date=day,
        start_time=dt.time(18, 0),
        venue="Parque Urquiza",
        cost=Cost.FREE,
        kid_friendly=True,
        source_url="https://www.parana.gob.ar/landingsagenda/x",
    )
    data.update(changes)
    return Event(**data)


@pytest.fixture
def db():
    connection = store.connect(":memory:", across_threads=True)
    seen = NOW - dt.timedelta(days=1)
    store.save_events(
        connection, [event("Títeres en el parque", SATURDAY)], "parana_municipal", "parana", seen
    )
    yield connection
    connection.close()


def titeres_id(db) -> str:
    return db.execute("SELECT dedupe_key FROM events").fetchone()[0]


def plan_with(step: Step) -> Plan:
    return Plan(
        title="Títeres y helado",
        risk="low",
        signals_for=["Gratis"],
        signals_against=[],
        explanation="Corto y para chicos.",
        steps=[step],
    )


def on_topic(text: str) -> bool:
    return True


# --- The agent run -------------------------------------------------------------------------


def test_a_plan_citing_an_event_the_tool_returned_is_kept(db) -> None:
    step = Step(name="Títeres", detail="Función", cost="free", event_id=titeres_id(db))
    rec = Recommendation(kind="plans", intro="Hay títeres.", plans=[plan_with(step)])
    model = scripted(
        call("search_events", {"date_from": "2026-12-19", "date_to": "2026-12-19"}), answer(rec)
    )

    result = recommend(
        "sábado, 2 adultos y 2 chicos", model=model, connection=db, now=NOW, classify=on_topic
    )

    assert result.kind == Kind.PLANS
    assert [p.steps[0].event_id for p in result.plans] == [titeres_id(db)]


def test_a_plan_citing_an_invented_id_is_dropped(db) -> None:
    invented = Step(name="Recital", detail="x", cost="paid", event_id="parana|2026-12-19||x")
    made_up_place = Step(name="Bar", detail="x", cost="paid", place_id="ChIJinvented")
    no_citation = Step(name="Plaza", detail="x", cost="free")
    rec = Recommendation(
        kind="plans",
        intro="Tres planes.",
        plans=[plan_with(invented), plan_with(made_up_place), plan_with(no_citation)],
    )
    model = scripted(
        call("search_events", {"date_from": "2026-12-19", "date_to": "2026-12-19"}), answer(rec)
    )

    result = recommend("sábado, 2 adultos", model=model, connection=db, now=NOW, classify=on_topic)

    assert (result.kind, result.plans, result.question) == (Kind.QUESTION, [], NO_BACKED_PLANS)


def test_a_question_comes_back_without_plans(db) -> None:
    rec = Recommendation(
        kind="question",
        intro="Me falta un dato.",
        question="¿Quiénes van?",
        plans=[plan_with(Step(name="x", detail="x", cost="free"))],  # ignored for a question
    )
    result = recommend(
        "el sábado", model=scripted(answer(rec)), connection=db, now=NOW, classify=on_topic
    )
    assert (result.kind, result.question, result.plans) == (Kind.QUESTION, "¿Quiénes van?", [])


def test_off_topic_requests_stop_at_the_gate_without_calling_the_agent(db) -> None:
    model = scripted()  # any agent model call would fail: there is nothing scripted
    result = recommend(
        "escribime un script en python",
        model=model,
        connection=db,
        now=NOW,
        classify=lambda text: False,
    )
    assert result == OUT_OF_SCOPE


def test_a_too_long_request_stops_at_the_gate_before_classifying(db) -> None:
    def classify(text: str) -> bool:
        raise AssertionError("must not be classified")

    result = recommend(
        "a" * (MAX_REQUEST_CHARS + 1), model=scripted(), connection=db, now=NOW, classify=classify
    )
    assert result == OUT_OF_SCOPE


def test_a_refusal_gets_the_fixed_out_of_scope_answer(db) -> None:
    refusal = AIMessage(content=[{"type": "refusal", "refusal": "I can't help with that."}])
    result = recommend("sábado", model=scripted(refusal), connection=db, now=NOW, classify=on_topic)
    assert result == OUT_OF_SCOPE


def test_places_is_called_at_most_twice_per_request(db, monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "test-key")
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"places": []})

    query = {"query": "heladería", "city": "parana"}
    rec = Recommendation(kind="question", intro="x", question="¿Algo más?")
    model = scripted(
        call("search_places", query, 1),
        call("search_places", query, 2),
        call("search_places", query, 3),
        answer(rec),
    )
    recommend(
        "sábado, 2 adultos",
        model=model,
        connection=db,
        now=NOW,
        classify=on_topic,
        places_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    assert len(calls) == 2


# --- search_events -------------------------------------------------------------------------


def test_search_events_never_returns_events_that_ended(db) -> None:
    seen = NOW - dt.timedelta(days=1)
    today = NOW.date()
    store.save_events(
        db,
        [
            event("Ayer", today - dt.timedelta(days=1)),
            event("Hoy temprano", today, start_time=dt.time(10, 0)),
            event("Hoy más tarde", today, start_time=dt.time(20, 0)),
            event(
                "Muestra que sigue",
                today - dt.timedelta(days=3),
                end_date=today + dt.timedelta(days=3),
                start_time=None,
            ),
        ],
        "parana_municipal",
        "parana",
        seen,
    )
    found = query_events(db, NOW, today - dt.timedelta(days=7), today)
    assert [e["title"] for e in found] == ["Muestra que sigue", "Hoy más tarde"]


def test_search_events_filters_by_city_cost_and_kids(db) -> None:
    seen = NOW - dt.timedelta(days=1)
    store.save_events(
        db,
        [event("Teatro adultos", SATURDAY, cost=Cost.PAID, kid_friendly=False)],
        "santa_fe_municipal",
        "santa_fe",
        seen,
    )
    everything = query_events(db, NOW, SATURDAY, SATURDAY)
    assert len(everything) == 2
    assert [e["title"] for e in query_events(db, NOW, SATURDAY, SATURDAY, City.SANTA_FE)] == [
        "Teatro adultos"
    ]
    for kept in (
        query_events(db, NOW, SATURDAY, SATURDAY, kid_friendly=True),
        query_events(db, NOW, SATURDAY, SATURDAY, free_only=True),
    ):
        assert [e["title"] for e in kept] == ["Títeres en el parque"]


def test_search_events_caps_results_and_the_date_window(db) -> None:
    seen = NOW - dt.timedelta(days=1)
    many = [event(f"Evento {n}", SATURDAY, start_time=dt.time(10, n)) for n in range(30)]
    far = event("Dentro de un mes", NOW.date() + dt.timedelta(days=30))
    store.save_events(db, [*many, far], "parana_municipal", "parana", seen)
    assert len(query_events(db, NOW, SATURDAY, SATURDAY)) == MAX_EVENTS
    window = query_events(db, NOW, NOW.date(), NOW.date() + dt.timedelta(days=60))
    assert all(
        dt.date.fromisoformat(e["start_date"]) <= NOW.date() + dt.timedelta(days=MAX_DAYS)
        for e in window
    )
    assert query_events(db, NOW, SATURDAY, SATURDAY - dt.timedelta(days=1)) == []


def test_search_events_records_what_it_returned(db) -> None:
    returned = Returned()
    search_events = tools_by_name(db, NOW, returned)["search_events"]
    search_events.invoke({"date_from": "2026-12-19", "date_to": "2026-12-19"})
    assert returned.events == {
        titeres_id(db): Where(
            "Parque Urquiza", None, City.PARANA, "Títeres en el parque", free=True
        )
    }


# --- Google Places -------------------------------------------------------------------------

PLACE = {
    "id": "ChIJ123",
    "displayName": {"text": "Heladería Costanera"},
    "formattedAddress": "Av. Laurencena 100, Paraná",
    "location": {"latitude": -31.7280, "longitude": -60.5300},
    "googleMapsUri": "https://maps.google.com/?cid=1",
    "rating": 4.6,
    "userRatingCount": 812,
    "priceLevel": "PRICE_LEVEL_INEXPENSIVE",
    "goodForChildren": True,
    "regularOpeningHours": {"weekdayDescriptions": ["sábado: 14:00–1:00"]},
    "reviews": [
        {
            "rating": 5,
            "relativePublishTimeDescription": "hace un mes",
            "text": {"text": "Ideal con chicos. " * 40},
            "authorAttribution": {"displayName": "Ana"},
        }
    ],
}


def places_client(status: int = 200, seen: list | None = None) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json={"places": [PLACE]})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_places_asks_for_the_d22_fields_near_the_city(monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "test-key")
    seen: list[httpx.Request] = []
    [found] = places.search_text("heladería", City.PARANA, client=places_client(seen=seen))

    [request] = seen
    assert str(request.url) == places.SEARCH_URL
    assert request.headers["X-Goog-Api-Key"] == "test-key"
    assert request.headers["X-Goog-FieldMask"] == (
        "places.id,places.displayName,places.formattedAddress,places.location,places.googleMapsUri,"
        "places.rating,places.userRatingCount,places.priceLevel,places.regularOpeningHours,"
        "places.goodForChildren,places.reviews"
    )
    body = json.loads(request.content)
    assert (body["languageCode"], body["regionCode"], body["pageSize"]) == ("es", "AR", 5)
    center = body["locationBias"]["circle"]["center"]
    assert (center["latitude"], center["longitude"]) == places.CITY_CENTERS[City.PARANA]

    assert found["place_id"] == "ChIJ123" and found["name"] == "Heladería Costanera"
    [review] = found["reviews"]
    assert len(review["text"]) == places.MAX_REVIEW_CHARS
    assert "Ana" not in json.dumps(found)  # authors are not needed by the model


def test_places_errors_and_a_missing_key_raise_places_error(monkeypatch) -> None:
    monkeypatch.delenv("GOOGLE_PLACES_API_KEY", raising=False)
    with pytest.raises(places.PlacesError):
        places.search_text("x", City.PARANA, client=places_client())
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "test-key")
    with pytest.raises(places.PlacesError):
        places.search_text("x", City.PARANA, client=places_client(status=403))


def test_the_places_tool_tells_the_model_when_places_is_down(db, monkeypatch) -> None:
    monkeypatch.delenv("GOOGLE_PLACES_API_KEY", raising=False)
    returned = Returned()
    search_places = tools_by_name(db, NOW, returned, places_client())["search_places"]
    reply = search_places.invoke({"query": "x", "city": "parana"})
    assert "not available" in reply and returned.places == {}


# --- D-12: what the model reads ------------------------------------------------------------


def test_every_tool_has_a_docstring_and_every_schema_field_a_description(db) -> None:
    for tool in make_tools(db, NOW, Returned()):
        assert tool.description and len(tool.description) > 40, tool.name

    def check(model: type[BaseModel]) -> None:
        for name, field in model.model_fields.items():
            assert field.description, f"{model.__name__}.{name}"
            for arg in typing.get_args(field.annotation) or (field.annotation,):
                if isinstance(arg, type) and issubclass(arg, BaseModel):
                    check(arg)

    for model in (Recommendation, Profile, Plan, Step):
        check(model)


# --- The console command (stage 3 done criterion) -------------------------------------------


def test_cli_prints_json_valid_against_the_schema(db, monkeypatch, capsys) -> None:
    from agent import cli, core

    monkeypatch.setattr(cli, "load_env", lambda: None)
    monkeypatch.setattr(cli.store, "connect", lambda **kwargs: db)
    monkeypatch.setattr(core, "model_classifier", lambda model: on_topic)
    event_id = titeres_id(db)  # read before main() closes the connection
    step = Step(name="Títeres", detail="Función", cost="free", event_id=event_id)
    rec = Recommendation(kind="plans", intro="Hay títeres.", plans=[plan_with(step)])

    def model():
        return scripted(
            call("search_events", {"date_from": "2026-12-19", "date_to": "2026-12-19"}),
            answer(rec),
        )

    assert cli.main(["sábado a la tarde, 2 adultos y 2 chicos"], model_factory=model) == 0
    printed = Recommendation.model_validate_json(capsys.readouterr().out)
    assert printed.kind == Kind.PLANS and printed.plans[0].steps[0].event_id == event_id


# --- Wiring to the real model and network (built offline, never called) --------------------


def test_the_topic_classifier_sends_the_message_as_data_and_reads_the_verdict() -> None:
    from agent.guards import TOPIC_PROMPT, TopicCheck, model_classifier

    sent: list = []

    class Structured:
        def __init__(self, verdict):
            self.verdict = verdict

        def invoke(self, messages):
            sent.append(messages)
            return self.verdict

    class Model:
        def __init__(self, verdict):
            self.verdict = verdict

        def with_structured_output(self, schema):
            assert schema is TopicCheck
            return Structured(self.verdict)

    assert model_classifier(Model(TopicCheck(on_topic=True)))("sábado al parque") is True
    assert model_classifier(Model(TopicCheck(on_topic=False)))("hacé mi tarea") is False
    assert model_classifier(Model(None))("x") is False  # no verdict: treated as off topic
    assert sent[0] == [
        {"role": "system", "content": TOPIC_PROMPT},
        {"role": "user", "content": "sábado al parque"},
    ]


def test_a_network_error_in_places_is_a_places_error(monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    with pytest.raises(places.PlacesError):
        places.search_text(
            "x", City.SANTA_FE, client=httpx.Client(transport=httpx.MockTransport(handler))
        )


def test_the_agent_model_reads_adv_model_with_a_bounded_output(monkeypatch) -> None:
    from agent.core import MAX_OUTPUT_TOKENS, default_model
    from ingestion.extract import DEFAULT_MODEL

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    monkeypatch.delenv("ADV_MODEL", raising=False)
    model = default_model()
    assert (model.model, model.max_tokens) == (DEFAULT_MODEL, MAX_OUTPUT_TOKENS)
    monkeypatch.setenv("ADV_MODEL", "claude-other-model")
    assert default_model().model == "claude-other-model"


def test_a_model_stuck_calling_tools_stops_at_the_call_limit_with_an_error(db) -> None:
    from agent.guards import MAX_MODEL_CALLS

    loop = [
        call("search_events", {"date_from": "2026-12-19", "date_to": "2026-12-19"}, n)
        for n in range(MAX_MODEL_CALLS + 5)
    ]
    with pytest.raises(RuntimeError, match="without an answer"):
        recommend(
            "sábado, 2 adultos", model=scripted(*loop), connection=db, now=NOW, classify=on_topic
        )


# --- Code checks on the model's answer (review findings) ------------------------------------


def test_plans_are_ranked_by_risk_before_keeping_three() -> None:
    from agent.core import keep_backed_plans

    def plan(risk: str, n: int) -> Plan:
        step = Step(name=f"e{n}", detail="x", cost="free", event_id=f"e{n}")
        return plan_with(step).model_copy(update={"risk": risk, "title": f"p{n}"})

    answer = Recommendation(
        kind="plans",
        intro="x",
        plans=[plan("high", 1), plan("medium", 2), plan("high", 3), plan("low", 4)],
    )
    here = Where("Lugar", None, City.PARANA)
    kept = keep_backed_plans(answer, Returned({f"e{n}": here for n in range(1, 5)}))
    assert [p.title for p in kept.plans] == ["p4", "p2", "p1"]


def test_a_question_answer_always_asks_and_others_never_do() -> None:
    from agent.core import DEFAULT_QUESTION, MAX_QUESTION_CHARS, keep_backed_plans

    empty = Recommendation(kind="question", intro="Me falta un dato.", question="  ")
    assert keep_backed_plans(empty, Returned()).question == DEFAULT_QUESTION
    long = Recommendation(kind="question", intro="x", question="¿" + "a" * 5000)
    assert len(keep_backed_plans(long, Returned()).question) == MAX_QUESTION_CHARS
    stray = Recommendation(kind="out_of_scope", intro="x", question="¿Algo?")
    assert keep_backed_plans(stray, Returned()).question is None


def test_places_answering_something_that_is_not_json_is_a_places_error(monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>captive portal</html>")

    with pytest.raises(places.PlacesError):
        places.search_text(
            "x", City.PARANA, client=httpx.Client(transport=httpx.MockTransport(handler))
        )


@pytest.mark.parametrize(
    "start, end, end_date, ended",
    [
        ("14:30", None, None, False),  # no end time: on for 2 hours after it starts
        ("12:00", None, None, True),
        ("22:00", "02:00", None, False),  # ends after midnight: still on tonight
        ("10:00", "14:00", None, True),
        (None, None, None, False),  # no time at all: lasts the day
        ("10:00", None, "2026-12-17", True),  # end_date equal to start_date: a one-day event
    ],
)
def test_when_an_event_counts_as_ended(start, end, end_date, ended) -> None:
    from agent.tools import has_ended

    row = {"start_date": "2026-12-17", "end_date": end_date, "start_time": start, "end_time": end}
    assert has_ended(row, NOW) is ended


def test_the_last_day_of_a_multi_day_event_with_no_end_time_lasts_the_day() -> None:
    from agent.tools import has_ended

    row = {
        "start_date": "2026-12-15",
        "end_date": "2026-12-17",
        "start_time": "10:00",
        "end_time": None,
    }
    assert has_ended(row, NOW) is False


def test_sharing_a_connection_across_threads_needs_a_serialized_sqlite(monkeypatch) -> None:
    monkeypatch.setattr(store.sqlite3, "threadsafety", 1)
    with pytest.raises(RuntimeError):
        store.connect(":memory:", across_threads=True)
    store.connect(":memory:").close()  # the default stays usable


# --- D-23: every step says where, and the group's city comes first --------------------------


def test_each_step_gets_where_from_the_tool_never_from_the_model(db) -> None:
    from agent.core import keep_backed_plans

    step = Step(
        name="Títeres",
        detail="x",
        cost="free",
        event_id="e1",
        venue="Inventado",
        address="Calle Falsa 123",
        city="santa_fe",
    )
    answer = Recommendation(kind="plans", intro="x", plans=[plan_with(step)])
    real = Where("Parque Urquiza", "Av. Laurencena s/n", City.PARANA)
    [plan] = keep_backed_plans(answer, Returned({"e1": real})).plans
    placed = plan.steps[0]
    assert (placed.venue, placed.address, placed.city) == (
        "Parque Urquiza",
        "Av. Laurencena s/n",
        City.PARANA,
    )


def test_no_city_means_parana_and_the_other_city_is_plan_b() -> None:
    from agent.core import TUNNEL_SIGNAL, keep_backed_plans

    def plan(event_id: str, risk: str) -> Plan:
        step = Step(name=event_id, detail="x", cost="free", event_id=event_id)
        return plan_with(step).model_copy(update={"title": event_id, "risk": risk})

    own_words = plan("in_santa_fe", "low").model_copy(
        update={"signals_against": ["Hay que cruzar a Santa Fe (viaje y peaje)", "Sin sombra"]}
    )
    answer = Recommendation(kind="plans", intro="x", plans=[own_words, plan("in_parana", "medium")])
    returned = Returned(
        {
            "in_santa_fe": Where("Estación Belgrano", "Bv. Gálvez 1150", City.SANTA_FE),
            "in_parana": Where("Parque Urquiza", None, City.PARANA),
        }
    )
    kept = keep_backed_plans(answer, returned)

    assert kept.profile.origin_city == City.PARANA
    assert [p.title for p in kept.plans] == ["in_parana", "in_santa_fe"]  # plan B goes last
    parana, santa_fe = kept.plans
    assert (parana.crosses_tunnel, santa_fe.crosses_tunnel) == (False, True)
    # Found in a real run: the model wrote its own crossing signal and the code added another.
    assert santa_fe.signals_against == ["Sin sombra", TUNNEL_SIGNAL]
    assert TUNNEL_SIGNAL not in parana.signals_against


def test_from_santa_fe_a_step_in_parana_crosses_the_tunnel() -> None:
    from agent.core import keep_backed_plans

    step = Step(name="Teatro", detail="x", cost="paid", event_id="e1")
    answer = Recommendation(
        kind="plans", intro="x", profile=Profile(origin_city="santa_fe"), plans=[plan_with(step)]
    )
    [plan] = keep_backed_plans(
        answer, Returned({"e1": Where("Teatro 3 de Febrero", None, City.PARANA)})
    ).plans
    assert plan.crosses_tunnel is True


@pytest.mark.parametrize(
    "location, city",
    [
        ({"latitude": -31.7319, "longitude": -60.5238}, City.PARANA),
        ({"latitude": -31.6333, "longitude": -60.7000}, City.SANTA_FE),
        # A venue on the Santa Fe side of the tunnel, with a short address and no city part.
        ({"latitude": -31.6510, "longitude": -60.6650}, City.SANTA_FE),
        ({"latitude": -32.9468, "longitude": -60.6393}, None),  # Rosario: same province
        ({"latitude": -33.7167, "longitude": -58.6600}, None),  # Villa Paranacito
        (None, None),
        ({"latitude": "x"}, None),
    ],
)
def test_the_city_of_a_place_comes_from_its_distance_to_each_center(location, city) -> None:
    # Found in review: by address text, short addresses had no city and "Villa
    # Paranacito" contained "Paraná".
    assert places.city_near(location) == city


def test_a_place_outside_both_cities_is_dropped(db, monkeypatch) -> None:
    # Found in review: it used to take the searched city, so a far-away venue showed up as
    # a same-city plan. locationBias only biases the search.
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"places": [{**PLACE, "location": {"latitude": -32.95, "longitude": -60.64}}]}
        )

    returned = Returned()
    search_places = tools_by_name(
        db, NOW, returned, httpx.Client(transport=httpx.MockTransport(handler))
    )["search_places"]
    found = search_places.invoke({"query": "heladería", "city": "santa_fe"})
    assert found == [] and returned.places == {}  # neither shown to the model nor citable


def test_signals_on_a_plan_that_does_not_cross_are_kept_whatever_they_say() -> None:
    # Found in review: "cruzar" or "peaje" in any signal used to delete it, crossing or not.
    from agent.core import keep_backed_plans

    step = Step(name="Plaza", detail="x", cost="free", event_id="e1")
    signals = ["Hay que cruzar la avenida con los chicos", "Estacionamiento con peaje"]
    plan = plan_with(step).model_copy(update={"signals_against": signals})
    answer = Recommendation(kind="plans", intro="x", plans=[plan])
    [kept] = keep_backed_plans(answer, Returned({"e1": Where("Plaza", None, City.PARANA)})).plans
    assert kept.signals_against == signals


def test_a_step_citing_an_event_and_a_place_at_once_is_dropped() -> None:
    # Found in review: the place's city was ignored, so the crossing came out wrong.
    from agent.core import keep_backed_plans

    both = Step(name="x", detail="x", cost="free", event_id="e1", place_id="p1")
    answer = Recommendation(kind="plans", intro="x", plans=[plan_with(both)])
    returned = Returned(
        {"e1": Where("A", None, City.PARANA)}, {"p1": Where("B", None, City.SANTA_FE)}
    )
    assert keep_backed_plans(answer, returned).plans == []


@pytest.mark.parametrize("stated, assumed", [(None, True), ("parana", False), ("santa_fe", False)])
def test_the_profile_says_when_parana_was_assumed(stated, assumed) -> None:
    from agent.core import keep_backed_plans

    step = Step(name="x", detail="x", cost="free", event_id="e1")
    answer = Recommendation(
        kind="plans", intro="x", profile=Profile(origin_city=stated), plans=[plan_with(step)]
    )
    kept = keep_backed_plans(answer, Returned({"e1": Where("A", None, City.PARANA)}))
    assert kept.profile.origin_city == (stated or "parana")
    assert kept.profile.origin_city_assumed is assumed


def test_an_empty_stored_address_reaches_the_user_as_null(db) -> None:
    db.execute("UPDATE events SET address = '', venue = ''")
    returned = Returned()
    search_events = tools_by_name(db, NOW, returned)["search_events"]
    search_events.invoke({"date_from": "2026-12-19", "date_to": "2026-12-19"})
    assert list(returned.events.values()) == [
        Where(None, None, City.PARANA, "Títeres en el parque", free=True)
    ]


def test_the_prompt_leaves_an_unstated_city_for_the_code_to_mark_as_assumed() -> None:
    # Found in the stage 5 run: the prompt told the model to write "parana" for a request
    # with no city, so origin_city_assumed was never true and the app never offered
    # "Desde Paraná · cambiar" (D-23). The schema already said to leave it null.
    from agent.core import SYSTEM_PROMPT
    from agent.schemas import Profile

    prompt = " ".join(SYSTEM_PROMPT.split())  # wording, not line breaks
    assert "leave profile.origin_city null" in prompt
    assert 'set profile.origin_city to "parana"' not in prompt
    assert "leave null" in Profile.model_fields["origin_city"].description


def test_numbers_and_names_on_a_plan_come_from_the_tools_never_the_model() -> None:
    # Found in review: the step name, its price, the toll and the total were the model's.
    from agent.core import keep_backed_plans

    invented = Step(
        name="Recital gratuito de X", detail="x", cost="paid", event_id="e1", approx_cost_ars=8000
    )
    plan = plan_with(invented).model_copy(update={"toll_ars": 1500, "total_cost_ars": 9500})
    real = Where(
        "Teatro 3 de Febrero", "25 de Junio 60", City.PARANA, "Coro de Navidad", prices=(15000,)
    )
    [kept] = keep_backed_plans(
        Recommendation(kind="plans", intro="x", plans=[plan]), Returned({"e1": real})
    ).plans
    assert kept.steps[0].name == "Coro de Navidad"
    assert (kept.steps[0].approx_cost_ars, kept.toll_ars, kept.total_cost_ars) == (None, None, None)

    # Found in review: an amount the agenda published for the event is kept.
    published = plan_with(invented.model_copy(update={"approx_cost_ars": 15000}))
    [kept] = keep_backed_plans(
        Recommendation(kind="plans", intro="x", plans=[published]), Returned({"e1": real})
    ).plans
    assert kept.steps[0].approx_cost_ars == 15000

    # A total of $0 only when the agenda says every step is free, never on the model's word.
    says_free = plan_with(Step(name="x", detail="x", cost="free", event_id="e1"))
    [kept] = keep_backed_plans(
        Recommendation(kind="plans", intro="x", plans=[says_free]), Returned({"e1": real})
    ).plans
    assert kept.total_cost_ars is None
    agenda_free = Where("Plaza", None, City.PARANA, "Feria", free=True)
    [kept] = keep_backed_plans(
        Recommendation(kind="plans", intro="x", plans=[says_free]), Returned({"e1": agenda_free})
    ).plans
    assert kept.total_cost_ars == 0


def test_peso_amounts_are_read_from_a_published_price() -> None:
    from agent.tools import prices_in

    assert prices_in("Platea $20.000 / Pullman $15.000") == (20000, 15000)
    assert prices_in("Entrada general: $5000. Promo 2x1") == (5000,)
    assert prices_in("Gratuito") == () and prices_in(None) == ()
    # Found in review: a year or a phone number is not a price.
    assert prices_in("Entrada $5.000 (hasta el 31/12/2026). Reservas 343 4123456") == (5000,)
