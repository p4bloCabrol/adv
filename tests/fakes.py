"""Fakes and data shared by the tests: the scripted model (no network, no cost; D-20) and an
agenda with one event. One copy here, not one per test file (stage 6 audit)."""

import datetime as dt
import json

import httpx
from langchain.messages import AIMessage, ToolCall
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel

from agent.schemas import Plan, Recommendation, Step
from agent.tools import make_tools
from ingestion import store
from ingestion.dates import LOCAL_TZ
from ingestion.models import Cost, Event

NOW = dt.datetime(2026, 12, 17, 15, 0, tzinfo=LOCAL_TZ)  # a Thursday afternoon
SATURDAY = dt.date(2026, 12, 19)
TITERES = "Títeres en el parque"


class FakeModel(GenericFakeChatModel):
    """The official fake chat model, able to take tools (create_agent binds them)."""

    def bind_tools(self, tools, **kwargs):
        return self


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


def agenda():
    """An in-memory database with one event: Títeres en el parque, on Saturday."""
    connection = store.connect(":memory:", across_threads=True)
    store.save_events(
        connection,
        [event(TITERES, SATURDAY)],
        "parana_municipal",
        "parana",
        NOW - dt.timedelta(days=1),
    )
    return connection


def titeres_id(db) -> str:
    """By title, not "the first row": a test that adds events would get another one."""
    return db.execute("SELECT dedupe_key FROM events WHERE title = ?", (TITERES,)).fetchone()[0]


def tools_by_name(*args, **kwargs) -> dict:
    """make_tools(...) by tool name, so a test doesn't depend on the tools' order."""
    return {tool.name: tool for tool in make_tools(*args, **kwargs)}


def on_topic(text: str) -> bool:
    """A topic gate that lets everything in (D-18 is tested on its own)."""
    return True


# A Google Places (New) Text Search answer, served by a mock transport: no network, no cost.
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


# --- Plans and answers, as the model returns them -------------------------------------------


def event_step(event_id: str, city: str | None = "parana", cost: str = "free") -> Step:
    return Step(name="x", detail="x", cost=cost, event_id=event_id, city=city)


def place_step(place_id: str, city: str | None = "parana", cost: str = "paid") -> Step:
    return Step(name="x", detail="x", cost=cost, place_id=place_id, city=city)


def plan(
    *steps: Step,
    title: str = "Plan",
    risk: str = "low",
    signals_for: list[str] | None = None,
    signals_against: list[str] | None = None,
    explanation: str = "x",
    **extra,
) -> Plan:
    return Plan(
        title=title,
        risk=risk,
        signals_for=signals_for or [],
        signals_against=signals_against or [],
        explanation=explanation,
        steps=list(steps),
        **extra,
    )


def plans_answer(*plans: Plan, intro: str = "x", **profile) -> Recommendation:
    """An answer with plans and the given profile (answer() is the model's turn carrying one)."""
    return Recommendation(kind="plans", intro=intro, profile=profile, plans=list(plans))
