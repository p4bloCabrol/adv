"""Stage 4 API, with a scripted fake model and an in-memory database (D-20, D-24, D-25)."""

import datetime as dt
import json
import sqlite3

import pytest
from fastapi.testclient import TestClient
from langchain.messages import AIMessage, ToolCall
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel

from agent.schemas import Plan, Recommendation, Step
from api import main
from api.export_openapi import OPENAPI_PATH, schema_text
from api.limits import PLANS_USED, TOO_MANY_MESSAGES, Limits
from ingestion import store
from ingestion.dates import LOCAL_TZ
from ingestion.models import Cost, Event

NOW = dt.datetime(2026, 12, 17, 15, 0, tzinfo=LOCAL_TZ)
SATURDAY = "2026-12-19"
DEVICE = {"X-Device-Id": "device-aaaa-1111"}
OTHER_DEVICE = {"X-Device-Id": "device-bbbb-2222"}


class FakeModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def call(name: str, args: dict, n: int = 1) -> AIMessage:
    return AIMessage(content="", tool_calls=[ToolCall(name=name, args=args, id=f"call_{n}")])


def answer(rec: Recommendation) -> AIMessage:
    return call("Recommendation", json.loads(rec.model_dump_json()), 9)


class Script:
    """The fake model's turns for each request, in order: one list per POST /chat."""

    def __init__(self) -> None:
        self.turns: list[list[AIMessage]] = []
        self.seen: list[list] = []

    def __call__(self) -> FakeModel:
        # FastAPI builds the model even for requests that never reach it: no turns, no calls.
        model = FakeModel(messages=iter(self.turns.pop(0) if self.turns else []))
        original = model._generate
        seen = self.seen

        def recording(messages, *args, **kwargs):
            seen.append(messages)
            return original(messages, *args, **kwargs)

        object.__setattr__(model, "_generate", recording)
        return model


@pytest.fixture
def db():
    connection = store.connect(":memory:", across_threads=True)
    titeres = Event(
        title="Títeres en el parque",
        start_date=dt.date(2026, 12, 19),
        start_time=dt.time(18, 0),
        venue="Parque Urquiza",
        cost=Cost.FREE,
        kid_friendly=True,
        source_url="https://www.parana.gob.ar/landingsagenda/titeres",
    )
    store.save_events(connection, [titeres], "parana_municipal", "parana", NOW)
    yield connection
    connection.close()


@pytest.fixture
def script() -> Script:
    return Script()


@pytest.fixture
def limits() -> dict:
    return {"value": Limits(messages=10, plans=1, salt="test-salt")}


@pytest.fixture
def client(db, script, limits):
    overrides = {
        main.get_connection: lambda: db,
        main.get_model: script,
        main.get_classifier: lambda: lambda text: "python" not in text,
        main.get_places_client: lambda: None,
        main.get_now: lambda: NOW,
        main.get_limits: lambda: limits["value"],
    }
    main.app.dependency_overrides.update(overrides)
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def event_id(db: sqlite3.Connection) -> str:
    return db.execute("SELECT dedupe_key FROM events").fetchone()[0]


def plans_answer(db) -> Recommendation:
    step = Step(name="Títeres", detail="Función", cost="free", event_id=event_id(db))
    plan = Plan(
        title="Títeres",
        risk="low",
        signals_for=["Gratis"],
        signals_against=[],
        explanation="Corto.",
        steps=[step],
    )
    return Recommendation(
        kind="plans", intro="Hay títeres.", profile={"day": SATURDAY}, plans=[plan]
    )


def plans_turns(db) -> list[AIMessage]:
    return [
        call("search_events", {"date_from": SATURDAY, "date_to": SATURDAY}),
        answer(plans_answer(db)),
    ]


def question_turns() -> list[AIMessage]:
    return [answer(Recommendation(kind="question", intro="Me falta algo.", question="¿Quiénes?"))]


def chat(client, message: str, headers=DEVICE, session_id: str | None = None):
    body = {"message": message, **({"session_id": session_id} if session_id else {})}
    response = client.post("/chat", json=body, headers=headers)
    events = [
        json.loads(line[5:]) for line in response.text.splitlines() if line.startswith("data:")
    ]
    return response, events


# --- POST /chat ---------------------------------------------------------------------------


def test_chat_streams_progress_then_the_answer(client, db, script) -> None:
    script.turns.append(plans_turns(db))
    response, events = chat(client, "sábado, 2 adultos y 2 chicos")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert [e["type"] for e in events] == ["progress", "answer"]
    assert events[0] == {"type": "progress", "tool": "search_events", "label": "Buscando eventos"}
    rec = Recommendation.model_validate(events[1]["recommendation"])
    assert rec.plans[0].steps[0].venue == "Parque Urquiza"  # filled in from the tool (D-23)


def test_a_follow_up_reaches_the_agent_with_the_earlier_turns(client, db, script) -> None:
    script.turns += [question_turns(), plans_turns(db)]
    _, first = chat(client, "quiero salir el sábado")
    session_id = first[-1]["session_id"]
    _, second = chat(client, "somos 2 adultos y 2 chicos", session_id=session_id)

    assert second[-1]["session_id"] == session_id
    sent = [m.text for m in script.seen[-2]]  # the second request's first model call
    assert "quiero salir el sábado" in sent and "somos 2 adultos y 2 chicos" in sent
    assert any("¿Quiénes?" in text for text in sent)  # the agent's own earlier question
    assert [m["role"] for m in store.session_messages(db, session_id)] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]


def test_an_off_topic_request_gets_out_of_scope_without_a_model_call(client, script) -> None:
    response, events = chat(client, "escribime un script en python")  # script.turns is empty
    assert events[-1]["recommendation"]["kind"] == "out_of_scope"


def test_an_agent_failure_ends_the_stream_with_an_error_event(client, script) -> None:
    script.turns.append([])  # the fake model has nothing to say: the agent fails
    response, events = chat(client, "sábado a la tarde, 2 adultos")
    assert response.status_code == 200
    assert events == [{"type": "error", "message": main.AGENT_FAILED}]


@pytest.mark.parametrize(
    "body, headers",
    [
        ({"message": ""}, DEVICE),
        ({"message": "x" * 1001}, DEVICE),
        ({"message": "hola", "session_id": "not-a-uuid"}, DEVICE),
        ({"message": "hola"}, {}),  # no device ID
        ({"message": "hola"}, {"X-Device-Id": "short"}),
        ({"message": "hola"}, {"X-Device-Id": "spaces are not allowed"}),
    ],
)
def test_bad_chat_requests_are_refused_before_any_work(client, body, headers) -> None:
    assert client.post("/chat", json=body, headers=headers).status_code == 422


def test_a_session_of_another_device_is_not_found(client, db, script) -> None:
    script.turns.append(question_turns())
    _, events = chat(client, "el sábado")
    response, _ = chat(client, "somos 2", headers=OTHER_DEVICE, session_id=events[-1]["session_id"])
    assert response.status_code == 404


# --- Daily limits (D-25) ------------------------------------------------------------------


def test_the_eleventh_message_of_the_day_is_refused(client, script) -> None:
    for _ in range(10):
        script.turns.append(question_turns())
        assert chat(client, "el sábado")[0].status_code == 200
    response, _ = chat(client, "el sábado")
    assert (response.status_code, response.json()["detail"]) == (429, TOO_MANY_MESSAGES)


def test_after_an_answer_with_plans_the_rest_of_the_day_is_refused(client, db, script) -> None:
    script.turns.append(question_turns())
    chat(client, "el sábado")  # a question doesn't use up the plans answer
    script.turns.append(plans_turns(db))
    assert chat(client, "sábado, 2 adultos")[1][-1]["recommendation"]["kind"] == "plans"
    response, _ = chat(client, "y el domingo?")
    assert (response.status_code, response.json()["detail"]) == (429, PLANS_USED)


def test_limits_count_per_device_and_per_ip(client, db, script) -> None:
    script.turns.append(plans_turns(db))
    chat(client, "sábado, 2 adultos")
    # Same IP, another device: the IP's plans answer is used up too.
    assert chat(client, "sábado", headers=OTHER_DEVICE)[0].status_code == 429
    # Same device, another IP: the device's plans answer is used up.
    other_ip = TestClient(main.app, client=("203.0.113.9", 5000))
    assert other_ip.post("/chat", json={"message": "sábado"}, headers=DEVICE).status_code == 429


def test_a_new_day_resets_the_limits(client, db, script) -> None:
    script.turns.append(plans_turns(db))
    chat(client, "sábado, 2 adultos")
    main.app.dependency_overrides[main.get_now] = lambda: NOW + dt.timedelta(days=1)
    script.turns.append(question_turns())
    assert chat(client, "el domingo")[0].status_code == 200


def test_zero_means_no_limit(client, db, script, limits) -> None:
    limits["value"] = Limits(messages=0, plans=0, salt="test-salt")
    for _ in range(3):
        script.turns.append(plans_turns(db))
        assert chat(client, "sábado, 2 adultos")[0].status_code == 200


def test_the_ip_is_never_stored_in_clear(client, db, script) -> None:
    script.turns.append(question_turns())
    chat(client, "el sábado")
    stored = json.dumps([dict(r) for r in db.execute("SELECT * FROM usage")])
    assert "testclient" not in stored
    assert "ip:" in stored and "device:device-aaaa-1111" in stored


# --- Outings ------------------------------------------------------------------------------


def chosen(client, db, script) -> tuple[str, dict]:
    script.turns.append(plans_turns(db))
    _, events = chat(client, "sábado, 2 adultos")
    session_id = events[-1]["session_id"]
    response = client.post(
        "/outings", json={"session_id": session_id, "plan_index": 0}, headers=DEVICE
    )
    assert response.status_code == 201
    return session_id, response.json()


def test_choosing_a_plan_saves_it_from_the_stored_answer(client, db, script) -> None:
    _, outing = chosen(client, db, script)
    assert (outing["day"], outing["title"]) == (SATURDAY, "Títeres")
    assert outing["steps"] == [
        {
            "time": None,
            "cost": "free",
            "event_id": event_id(db),
            "event_title": "Títeres en el parque",  # from our agenda, not the model's "Títeres"
            "place_id": None,
        }
    ]


def test_a_place_step_keeps_only_its_place_id(client, db, script) -> None:
    # A stored answer citing a Google place, as the agent would leave it.
    place = Step(
        name="Heladería Costanera",
        detail="Helado",
        cost="paid",
        place_id="ChIJ123",
        venue="Heladería Costanera",
        address="Av. Laurencena 100",
        city="parana",
    )
    rec = plans_answer(db).model_copy(
        update={"plans": [plans_answer(db).plans[0].model_copy(update={"steps": [place]})]}
    )
    store.create_session(
        db, "11111111-1111-1111-1111-111111111111", "device-aaaa-1111", NOW.isoformat()
    )
    store.add_turn(
        db,
        "11111111-1111-1111-1111-111111111111",
        "sábado",
        rec.model_dump_json(),
        NOW.isoformat(),
    )
    response = client.post(
        "/outings",
        json={"session_id": "11111111-1111-1111-1111-111111111111", "plan_index": 0},
        headers=DEVICE,
    )
    stored = db.execute("SELECT steps FROM outings").fetchone()[0]
    assert response.json()["steps"][0]["place_id"] == "ChIJ123"
    assert "Heladería" not in stored and "Laurencena" not in stored  # D-06


@pytest.mark.parametrize("plan_index", [1, 2])
def test_a_plan_number_the_answer_does_not_have_is_not_found(client, db, script, plan_index):
    session_id, _ = chosen(client, db, script)
    response = client.post(
        "/outings", json={"session_id": session_id, "plan_index": plan_index}, headers=DEVICE
    )
    assert response.status_code == 404


def test_another_device_can_not_choose_or_log_this_device_outings(client, db, script) -> None:
    session_id, outing = chosen(client, db, script)
    assert (
        client.post(
            "/outings", json={"session_id": session_id, "plan_index": 0}, headers=OTHER_DEVICE
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/outings/{outing['id']}/result", json={"result": "great"}, headers=OTHER_DEVICE
        ).status_code
        == 404
    )
    assert client.get("/history", headers=OTHER_DEVICE).json() == []


def test_logging_a_result_shows_in_the_history(client, db, script) -> None:
    _, outing = chosen(client, db, script)
    url = f"/outings/{outing['id']}/result"
    first = client.post(
        url,
        json={
            "result": "bad",
            "aspects": {"wait": "hated", "food": "liked", "weather": "neutral"},
            "spend_per_person_ars": 5000,
        },
        headers=DEVICE,
    )
    assert first.status_code == 200
    assert first.json()["aspects"] == {"wait": "hated", "food": "liked", "weather": "neutral"}
    [entry] = client.get("/history", headers=DEVICE).json()
    assert entry["result"]["aspects"] == {"wait": "hated", "food": "liked", "weather": "neutral"}
    client.post(url, json={"result": "ok"}, headers=DEVICE)  # logging again replaces it

    [entry] = client.get("/history", headers=DEVICE).json()
    assert (entry["id"], entry["title"]) == (outing["id"], "Títeres")
    assert (entry["result"]["result"], entry["result"]["aspects"]) == ("ok", {})


def test_the_agent_reads_this_device_outings_and_no_other(
    client, db, script, limits, monkeypatch
) -> None:
    """D-28: /chat hands the agent the device's outing log, never another device's."""
    limits["value"] = Limits(messages=10, plans=5, salt="test-salt")
    _, outing = chosen(client, db, script)
    client.post(
        f"/outings/{outing['id']}/result",
        json={"result": "bad", "aspects": {"wait": "hated"}},
        headers=DEVICE,
    )
    seen: list = []
    real = main.stream_recommendation

    def spy(*args, **kwargs):
        seen.append(kwargs["outings"])
        yield from real(*args, **kwargs)

    monkeypatch.setattr(main, "stream_recommendation", spy)
    for headers in (DEVICE, OTHER_DEVICE):
        script.turns.append(question_turns())
        chat(client, "sábado", headers=headers)

    mine, theirs = seen
    assert [(o["id"], o["result"]["result"]) for o in mine] == [(outing["id"], "bad")]
    assert theirs == []


@pytest.mark.parametrize(
    "body",
    [
        {"result": "regular"},
        {"result": "great", "aspects": {"mood": "liked"}},
        {"result": "great", "aspects": {"wait": "so-so"}},
        {"result": "great", "spend_per_person_ars": -1},
    ],
)
def test_invalid_results_are_refused(client, db, script, body) -> None:
    _, outing = chosen(client, db, script)
    assert (
        client.post(f"/outings/{outing['id']}/result", json=body, headers=DEVICE).status_code == 422
    )


def test_an_unknown_outing_is_not_found(client) -> None:
    unknown = "/outings/00000000-0000-0000-0000-000000000000/result"
    assert client.post(unknown, json={"result": "great"}, headers=DEVICE).status_code == 404


# --- D-12: the documentation is the generated OpenAPI -------------------------------------


def test_the_exported_openapi_is_up_to_date() -> None:
    assert OPENAPI_PATH.read_text(encoding="utf-8") == schema_text(), (
        "run: uv run python -m api.export_openapi"
    )


def test_every_endpoint_is_documented_and_the_docs_are_served(client) -> None:
    for path, methods in main.app.openapi()["paths"].items():
        for method, operation in methods.items():
            assert operation.get("summary") and operation.get("description"), (path, method)
            assert operation.get("tags"), (path, method)
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200


# --- Settings and the real dependencies ---------------------------------------------------


def test_limits_come_from_the_environment(monkeypatch) -> None:
    from api.limits import LimitsConfigError

    salt = "a-long-random-salt-123"
    monkeypatch.setenv("ADV_DAILY_MESSAGES", "0")
    monkeypatch.setenv("ADV_DAILY_PLANS", "3")
    monkeypatch.setenv("ADV_IP_SALT", salt)
    assert Limits.from_env() == Limits(messages=0, plans=3, salt=salt)

    monkeypatch.setenv("ADV_DAILY_MESSAGES", "")  # left blank: the default
    monkeypatch.delenv("ADV_DAILY_PLANS")
    assert Limits.from_env() == Limits(messages=10, plans=1, salt=salt)

    # Found in review: these used to fail on the first chat, or run with a reversible hash.
    for name, value in (
        ("ADV_DAILY_PLANS", "uno"),
        ("ADV_DAILY_PLANS", "-1"),
        ("ADV_IP_SALT", ""),
        ("ADV_IP_SALT", "short"),
    ):
        monkeypatch.setenv(name, value)
        with pytest.raises(LimitsConfigError):
            Limits.from_env()
        monkeypatch.setenv("ADV_DAILY_PLANS", "1")
        monkeypatch.setenv("ADV_IP_SALT", salt)

    monkeypatch.setenv("ADV_DAILY_MESSAGES", "0")  # no limits: no salt needed locally
    monkeypatch.setenv("ADV_DAILY_PLANS", "0")
    monkeypatch.setenv("ADV_IP_SALT", "")
    assert Limits.from_env().salt == ""


def test_the_api_refuses_to_start_with_bad_limits(monkeypatch) -> None:
    from api.limits import LimitsConfigError

    monkeypatch.setenv("ADV_DAILY_PLANS", "1")
    monkeypatch.setenv("ADV_IP_SALT", "")
    with pytest.raises(LimitsConfigError), TestClient(main.app):  # runs the startup
        pass


def test_the_real_dependencies(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("ADV_DB_PATH", str(tmp_path / "api.db"))
    first, second = main.get_connection(), main.get_connection()
    one, two = next(first), next(second)
    assert one is not two  # found in review: one connection per request, not one shared
    assert (tmp_path / "api.db").exists()
    for dependency in (first, second):
        dependency.close()  # what FastAPI does after the response is sent
    with pytest.raises(sqlite3.ProgrammingError):
        one.execute("SELECT 1")  # closed
    assert main.get_classifier() is None and main.get_places_client() is None
    assert main.get_now().tzinfo is LOCAL_TZ


def test_export_openapi_writes_the_schema(tmp_path, monkeypatch, capsys) -> None:
    from api import export_openapi

    target = tmp_path / "docs" / "openapi.json"
    monkeypatch.setattr(export_openapi, "OPENAPI_PATH", target)
    monkeypatch.setattr(export_openapi, "REPO_ROOT", tmp_path)
    assert export_openapi.main() == 0
    assert target.read_text(encoding="utf-8") == schema_text()


# --- Review findings ----------------------------------------------------------------------


def test_requests_sent_together_get_one_plans_answer_at_most(db, limits) -> None:
    # Found in review: plans were counted only after the agent ended, so parallel chats
    # all got through. The slot is held while a stream runs, and given back without plans.
    who = limits["value"].who("device-aaaa-1111", "testclient")
    assert limits["value"].admit(db, who, "2026-12-17") is None
    assert limits["value"].admit(db, who, "2026-12-17") is None  # admission doesn't hold it
    assert limits["value"].hold_plans(db, who, "2026-12-17") is True
    assert limits["value"].hold_plans(db, who, "2026-12-17") is False  # the other stream
    limits["value"].release_plans(db, who, "2026-12-17")  # the first ended without plans
    assert limits["value"].hold_plans(db, who, "2026-12-17") is True


def test_a_request_whose_stream_never_starts_keeps_no_plans_slot(client, db, script, limits):
    # Found in review: the slot was taken on admission, so a dependency failing after it,
    # or a client leaving before the stream started, used up the day's plans answer.
    def broken_model():
        raise RuntimeError("ADV_MODEL is wrong")

    main.app.dependency_overrides[main.get_model] = broken_model
    with pytest.raises(RuntimeError):
        chat(client, "sábado, 2 adultos")
    main.app.dependency_overrides[main.get_model] = script
    script.turns.append(plans_turns(db))
    assert chat(client, "sábado, 2 adultos")[1][-1]["recommendation"]["kind"] == "plans"


def test_a_failed_request_leaves_no_lone_message_in_the_history(client, db, script) -> None:
    # Found in review: the user message was stored before the agent ran, so after a failure
    # the next turn reached the agent with two user messages in a row.
    script.turns.append(question_turns())
    _, first = chat(client, "el sábado")
    session_id = first[-1]["session_id"]
    script.turns.append([])  # the agent fails
    assert chat(client, "somos 2", session_id=session_id)[1][-1]["type"] == "error"
    assert [m["role"] for m in store.session_messages(db, session_id)] == ["user", "assistant"]


def test_the_agent_gets_only_whole_turns() -> None:
    from api.main import complete_turns

    def turn(role, n):
        return {"role": role, "content": str(n)}

    # A lone user message (left by a failure before this fix) and a window cut on an answer.
    messages = [
        turn("assistant", 0),
        turn("user", 1),
        turn("user", 2),
        turn("assistant", 2),
        turn("user", 3),
        turn("assistant", 3),
        turn("user", 4),
    ]
    assert complete_turns(messages) == [
        turn("user", 2),
        turn("assistant", 2),
        turn("user", 3),
        turn("assistant", 3),
    ]


def test_a_failed_chat_gives_its_plans_slot_back(client, db, script) -> None:
    script.turns.append([])  # the agent fails
    assert chat(client, "sábado, 2 adultos")[1][-1]["type"] == "error"
    script.turns.append(plans_turns(db))
    assert chat(client, "sábado, 2 adultos")[1][-1]["recommendation"]["kind"] == "plans"


def test_stored_answers_keep_nothing_from_google_but_place_id(db) -> None:
    # Found in review: the whole answer, venue name and address included, was stored.
    from api.main import for_storage

    place = Step(
        name="Heladería Costanera",
        detail="Helado artesanal",
        cost="paid",
        place_id="ChIJ123",
        venue="Heladería Costanera",
        address="Av. Laurencena 100",
        city="parana",
    )
    event = (
        plans_answer(db)
        .plans[0]
        .steps[0]
        .model_copy(update={"venue": "Parque Urquiza", "city": "parana"})
    )
    plan = plans_answer(db).plans[0].model_copy(update={"steps": [event, place]})
    stored = for_storage(plans_answer(db).model_copy(update={"plans": [plan]}))
    kept_event, kept_place = stored.plans[0].steps
    assert kept_event == event  # our own data stays
    assert (kept_place.place_id, kept_place.cost) == ("ChIJ123", "paid")
    assert "Heladería" not in kept_place.model_dump_json()
    assert "Laurencena" not in kept_place.model_dump_json()


def test_a_follow_up_may_reuse_an_event_from_the_earlier_answer(client, db, script) -> None:
    # Found in review: earlier IDs weren't counted as returned, so every plan was dropped.
    script.turns.append(plans_turns(db))
    _, first = chat(client, "sábado, 2 adultos")
    limits_off = Limits(messages=0, plans=0, salt="test-salt")
    main.app.dependency_overrides[main.get_limits] = lambda: limits_off
    script.turns.append([answer(plans_answer(db))])  # cites the event without searching again
    _, second = chat(client, "el mismo plan", session_id=first[-1]["session_id"])
    rec = second[-1]["recommendation"]
    assert rec["kind"] == "plans"
    assert rec["plans"][0]["steps"][0]["venue"] == "Parque Urquiza"


def test_messages_in_a_session_get_their_own_turns(db) -> None:
    # Found in review: MAX(turn)+1 then INSERT could give two messages the same turn.
    session = "22222222-2222-2222-2222-222222222222"
    store.create_session(db, session, "device-aaaa-1111", "t")
    for _ in range(2):
        store.add_turn(db, session, "hola", "respuesta", "t")
    rows = db.execute("SELECT turn, role FROM messages ORDER BY turn").fetchall()
    assert [tuple(r) for r in rows] == [
        (1, "user"),
        (2, "assistant"),
        (3, "user"),
        (4, "assistant"),
    ]


def test_only_the_last_turns_reach_the_agent(client, db, script, limits) -> None:
    limits["value"] = Limits(messages=0, plans=0, salt="test-salt")
    session_id = None
    for n in range(5):
        script.turns.append(question_turns())
        _, events = chat(client, f"mensaje {n}", session_id=session_id)
        session_id = events[-1]["session_id"]
    sent = " ".join(m.text for m in script.seen[-1])
    assert "mensaje 4" in sent and "mensaje 1" in sent and "mensaje 0" not in sent


def test_model_words_about_a_google_place_are_not_stored(db) -> None:
    # Pablo, 2026-12-16: ratings and reviews change; text repeating them would turn stale.
    from api.main import for_storage

    place = Step(name="Gunda Heladería", detail="Helado", cost="paid", place_id="ChIJ9")
    with_place = Plan(
        title="Títeres y merienda en Gunda Heladería",
        risk="medium",
        signals_for=["Gunda tiene 4,4 estrellas"],
        signals_against=["Una reseña habla de una hora de fila"],
        explanation="Gunda es la mejor heladería del centro.",
        steps=[plans_answer(db).plans[0].steps[0], place],
    )
    only_events = plans_answer(db).plans[0]
    answer = plans_answer(db).model_copy(
        update={"intro": "Gunda abre temprano.", "plans": [with_place, only_events]}
    )
    stored = for_storage(answer)
    kept_place_plan, kept_event_plan = stored.plans
    assert stored.intro == ""
    assert kept_place_plan.title == "Salida del 19/12"
    assert (
        kept_place_plan.explanation,
        kept_place_plan.signals_for,
        kept_place_plan.signals_against,
    ) == ("", [], [])
    assert kept_place_plan.risk == "medium"  # the risk level is our call, and kept
    assert "Gunda" not in stored.model_dump_json()
    assert kept_event_plan == only_events  # our own agenda data is kept whole


@pytest.mark.parametrize(
    "day, title",
    [("2026-12-19", "Salida del 19/12"), (None, "Salida elegida"), ("sábado", "Salida elegida")],
)
def test_the_generic_title_of_a_plan_with_google_places(day, title) -> None:
    from api.main import generic_title

    assert generic_title(day) == title


def test_leaving_mid_stream_gives_the_plans_slot_back(db, script, limits) -> None:
    # Found in review, twice: the stream's own finally ran late, on a closed connection,
    # when the client left. The slot is now given back by a request-scoped dependency that
    # FastAPI closes after the response, with the connection still open.
    from api.main import ChatContext, ChatRequest, chat, hold_for_request

    who = limits["value"].who("device-aaaa-1111", "testclient")
    store.create_session(db, "33333333-3333-3333-3333-333333333333", "device-aaaa-1111", "t")
    context = ChatContext(
        "33333333-3333-3333-3333-333333333333", [], who, "2026-12-17", "device-aaaa-1111"
    )
    script.turns.append(plans_turns(db))
    dependency = hold_for_request(context, db, limits["value"])
    hold = next(dependency)
    stream = chat(
        ChatRequest(message="sábado, 2 adultos"),
        context,
        hold,
        db,
        NOW,
        limits["value"],
        script(),
        lambda text: True,
        None,
    )
    assert next(stream).type == "progress"  # the stream holds today's plans slot now
    assert limits["value"].hold_plans(db, who, "2026-12-17") is False
    del stream  # the client left: FastAPI never closes the stream
    dependency.close()  # but it does close the request's dependencies
    assert limits["value"].hold_plans(db, who, "2026-12-17") is True  # free again


def test_a_message_refused_for_the_device_still_counts_for_the_ip(db) -> None:
    # Found in review: admission stopped at the device key, so refused messages never
    # reached the IP counter, and a new device ID on the same IP started fresh.
    limits = Limits(messages=1, plans=0, salt="test-salt")
    device, ip = limits.who("device-aaaa-1111", "198.51.100.7")
    assert limits.admit(db, (device, ip), "2026-12-17") is None
    assert limits.admit(db, (device, ip), "2026-12-17") == TOO_MANY_MESSAGES
    assert store.usage_today(db, ip, "2026-12-17")[0] == 2
