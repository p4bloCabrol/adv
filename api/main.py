"""The API between the web app and the agent (stage 4, D-24).

Run locally: `uv run uvicorn api.main:app --reload`. Docs at /docs and /redoc, always on
(D-12): the web app and the README link to them.
"""

from __future__ import annotations

import datetime as dt
import logging
import sqlite3
import tomllib
import uuid
from collections.abc import Callable, Iterable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Path, Request
from fastapi.sse import EventSourceResponse

from agent.core import default_model, earlier_answers, stream_recommendation
from agent.schemas import Kind, Plan, Recommendation
from api.limits import PLANS_USED, Limits
from api.models import (
    DEVICE_ID_PATTERN,
    SESSION_ID_PATTERN,
    AnswerEvent,
    ChatEvent,
    ChatRequest,
    ErrorEvent,
    ErrorMessage,
    HistoryEntry,
    LoggedResult,
    Outing,
    OutingRequest,
    OutingStep,
    ProgressEvent,
    ResultRequest,
)
from ingestion import store
from ingestion.config import REPO_ROOT, load_env
from ingestion.dates import LOCAL_TZ

log = logging.getLogger("api")
load_env()

HISTORY_TURNS = 6  # earlier turns the agent sees: enough for a question and its answer
PROGRESS_LABELS = {
    "search_events": "Buscando eventos",
    "search_places": "Buscando lugares",
    "outing_history": "Revisando salidas anteriores",
}
AGENT_FAILED = "No pude armar la respuesta. Probá de nuevo en un rato."
NOT_FOUND_SESSION = "No encontré esa conversación."
NOT_FOUND_PLAN = "No hay un plan con ese número en esta conversación."
NOT_FOUND_OUTING = "No encontré esa salida."


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Read the limits once: a bad setting stops the API here, not on the first chat (D-25)."""
    app.state.limits = Limits.from_env()
    store.connect().close()  # the schema and any migration, once; requests just open it
    yield


app = FastAPI(
    lifespan=lifespan,
    title="¿A dónde vamos? API",
    version=tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ],
    description=(
        "Outing plans in Paraná and Santa Fe, ranked by the risk of the outing going badly. "
        "Every request carries an `X-Device-Id` header: a random ID the web app keeps on the "
        "device. It groups a person's chats, outings and daily limit; it is not authentication."
    ),
)


# --- Dependencies (tests replace them with fakes) ---


def get_connection() -> Iterator[sqlite3.Connection]:
    """One connection per request, closed after the response is sent (scope="request").

    Not one for the whole app: a connection has a single transaction, so one request's
    rollback could undo another's writes (found in review). Within a request it is shared
    with the agent's tools, which run in a thread pool.
    """
    connection = store.open_database(across_threads=True)
    try:
        yield connection
    finally:
        connection.close()


def get_model():
    return default_model()


def get_classifier() -> Callable[[str], bool] | None:
    """None: the topic gate asks the agent's own model (D-18)."""
    return None


def get_places_client() -> httpx.Client | None:
    """None: Places gets a fresh client per call."""
    return None


def get_now() -> dt.datetime:
    return dt.datetime.now(LOCAL_TZ)


def get_limits(request: Request) -> Limits:
    if getattr(request.app.state, "limits", None) is None:
        request.app.state.limits = Limits.from_env()
    return request.app.state.limits


DeviceId = Annotated[
    str,
    Header(
        alias="X-Device-Id",
        pattern=DEVICE_ID_PATTERN,
        description="A random ID the web app keeps on the device (8 to 64 letters, digits, -).",
    ),
]
Connection = Annotated[sqlite3.Connection, Depends(get_connection, scope="request")]
Now = Annotated[dt.datetime, Depends(get_now)]


# --- POST /chat ---


@dataclass(frozen=True)
class ChatContext:
    session_id: str
    history: list[dict]
    who: tuple[str, str]
    day: str
    device_id: str


def admit_chat(
    body: ChatRequest,
    request: Request,
    device_id: DeviceId,
    connection: Connection,
    now: Now,
    limits: Annotated[Limits, Depends(get_limits)],
) -> ChatContext:
    """Checks that must answer with a plain error before the stream starts."""
    if body.session_id is not None and store.session_device(connection, body.session_id) != (
        device_id
    ):
        raise HTTPException(404, NOT_FOUND_SESSION)
    who = limits.who(device_id, request.client.host if request.client else "unknown")
    day = now.date().isoformat()
    if reason := limits.admit(connection, who, day):
        raise HTTPException(429, reason)
    session_id = body.session_id or str(uuid.uuid4())
    if body.session_id is None:
        store.create_session(connection, session_id, device_id, now.isoformat())
    history = complete_turns(store.session_messages(connection, session_id))[-HISTORY_TURNS:]
    return ChatContext(session_id, history, who, day, device_id)


@dataclass
class PlansHold:
    """Today's answer with plans, taken by a /chat stream while it runs (D-25)."""

    held: bool = False
    delivered: bool = False


def hold_for_request(
    context: Annotated[ChatContext, Depends(admit_chat)],
    connection: Connection,
    limits: Annotated[Limits, Depends(get_limits)],
) -> Iterator[PlansHold]:
    """Gives the plans slot back when the request ends without plans.

    A request-scoped dependency, not the stream's own `finally`: FastAPI doesn't close the
    stream when the client leaves, so that `finally` ran later, on a closed connection,
    and the slot was lost for the day (found in review). This teardown runs after the
    response in every case, before the connection it depends on is closed.
    """
    hold = PlansHold()
    try:
        yield hold
    finally:
        if hold.held and not hold.delivered:
            limits.release_plans(connection, context.who, context.day)


def complete_turns(messages: list[dict]) -> list[dict]:
    """Only user messages with their answer, in pairs: a request that failed left its user
    message alone (before this fix), and a window must not start on an answer whose
    question was cut off (found in review)."""
    pairs = []
    for previous, message in zip(messages, messages[1:], strict=False):
        if previous["role"] == "user" and message["role"] == "assistant":
            pairs += [previous, message]
    return pairs


@app.post(
    "/chat",
    response_class=EventSourceResponse,
    tags=["chat"],
    summary="Ask for outing plans",
    description=(
        "Streams Server-Sent Events. Each `data:` line is one JSON object with a `type`:\n\n"
        "- `progress` (`ProgressEvent`): the agent called a tool; show `label` meanwhile.\n"
        "- `answer` (`AnswerEvent`): the last event; holds the `Recommendation` (plans, a "
        "question, or out of scope) and the `session_id` to send with the next message.\n"
        "- `error` (`ErrorEvent`): the last event when the agent could not answer.\n\n"
        "Limits per person and day (D-25): a few messages and one answer with plans; past "
        "them the request gets 429 before any event is sent. Two requests from the same "
        "person running at once can't both get plans: the second ends with an `error` "
        "event saying today's search is used."
    ),
    responses={
        404: {"model": ErrorMessage, "description": "The session_id is not this device's."},
        429: {"model": ErrorMessage, "description": "Today's limit is used up (D-25)."},
    },
)
def chat(
    body: ChatRequest,
    context: Annotated[ChatContext, Depends(admit_chat)],
    hold: Annotated[PlansHold, Depends(hold_for_request, scope="request")],
    connection: Connection,
    now: Now,
    limits: Annotated[Limits, Depends(get_limits)],
    model: Annotated[object, Depends(get_model)],
    classify: Annotated[Callable[[str], bool] | None, Depends(get_classifier)],
    places_client: Annotated[httpx.Client | None, Depends(get_places_client)],
) -> Iterable[ChatEvent]:
    answer: Recommendation | None = None
    try:
        # The plans slot is taken once the stream runs, so a request that never starts
        # can't keep it; hold_for_request gives it back unless plans went out.
        hold.held = limits.hold_plans(connection, context.who, context.day)
        if not hold.held:
            yield ErrorEvent(message=PLANS_USED)
            return
        for kind, value in stream_recommendation(
            body.message,
            model=model,
            connection=connection,
            now=now,
            history=context.history,
            classify=classify,
            places_client=places_client,
            # How this device's earlier outings went (D-28): the agent reads, code enforces.
            outings=store.device_history(connection, context.device_id),
        ):
            if kind == "progress":
                yield ProgressEvent(tool=value, label=PROGRESS_LABELS.get(value, "Pensando"))
            else:
                answer = value
        # The question and its answer are stored together, only once there is an answer:
        # a failed request leaves no lone user message in the history (found in review).
        store.add_turn(
            connection,
            context.session_id,
            body.message,
            for_storage(answer).model_dump_json(),
            now.isoformat(),
        )
        hold.delivered = answer.kind == Kind.PLANS and bool(answer.plans)
        yield AnswerEvent(session_id=context.session_id, recommendation=answer)
    except Exception:  # the user gets a fixed message; the log keeps the cause
        log.exception("the agent failed on session %s", context.session_id)
        hold.delivered = False
        yield ErrorEvent(message=AGENT_FAILED)


def for_storage(answer: Recommendation) -> Recommendation:
    """The answer as it may be kept (D-06, D-24). Google content is never stored, and the
    model's own words about a Google place aren't either: they repeat ratings and reviews
    that change over time, so they'd turn stale. A plan with a Places step keeps only its
    steps' place_id, time and cost, its risk, and a generic title; an answer with any Places
    step loses its intro. Plans made only of our own agenda events are kept whole."""
    plans = [_plan_for_storage(plan, answer.profile.day) for plan in answer.plans]
    uses_places = any(step.place_id for plan in answer.plans for step in plan.steps)
    return answer.model_copy(update={"plans": plans, "intro": "" if uses_places else answer.intro})


def _plan_for_storage(plan: Plan, day: str | None) -> Plan:
    if not any(step.place_id for step in plan.steps):
        return plan
    steps = [
        step.model_copy(
            update={"name": "", "detail": "", "venue": None, "address": None, "city": None}
        )
        if step.place_id
        else step
        for step in plan.steps
    ]
    return plan.model_copy(
        update={
            "title": generic_title(day),
            "explanation": "",
            "signals_for": [],
            "signals_against": [],
            "steps": steps,
        }
    )


def generic_title(day: str | None) -> str:
    """'Salida del 19/12' for a plan whose own title may name a Google place."""
    if not day:
        return "Salida elegida"
    try:
        date = dt.date.fromisoformat(day)
    except ValueError:
        return "Salida elegida"
    return f"Salida del {date.day}/{date.month}"


# --- Outings ---


@app.post(
    "/outings",
    status_code=201,
    tags=["outings"],
    summary='Choose a plan ("Vamos con este plan")',
    description=(
        "Saves one plan of the latest answer in a chat as an outing, so how it went can be "
        "logged later. The plan comes from the stored answer, never from the request. From "
        "Google only `place_id` is stored (D-06)."
    ),
    responses={404: {"model": ErrorMessage, "description": "No such chat or plan."}},
)
def choose_plan(
    body: OutingRequest, device_id: DeviceId, connection: Connection, now: Now
) -> Outing:
    if store.session_device(connection, body.session_id) != device_id:
        raise HTTPException(404, NOT_FOUND_SESSION)
    # The latest answer only, the one on screen: if it can't be read, there is no plan to
    # choose, rather than one from an earlier answer (found in the stage 6 audit review).
    messages = store.session_messages(connection, body.session_id)
    assistant = [m for m in messages if m["role"] == "assistant"]
    latest = earlier_answers(assistant[-1:])
    plans = latest[0].plans if latest else []
    if body.plan_index >= len(plans):
        raise HTTPException(404, NOT_FOUND_PLAN)
    plan = plans[body.plan_index]
    # Titles from our own agenda, never the model's wording; all in one query.
    events = store.find_events_by_id(connection, [s.event_id for s in plan.steps if s.event_id])
    steps = [
        OutingStep(
            time=step.time,
            cost=step.cost,
            event_id=step.event_id,
            event_title=events[step.event_id]["title"] if step.event_id in events else None,
            place_id=step.place_id,
        )
        for step in plan.steps
    ]
    outing = Outing(id=str(uuid.uuid4()), day=latest[0].profile.day, title=plan.title, steps=steps)
    store.save_outing(
        connection,
        outing.id,
        device_id,
        body.session_id,
        outing.day,
        outing.title,
        [step.model_dump(mode="json") for step in steps],
        now.isoformat(),
    )
    return outing


@app.post(
    "/outings/{outing_id}/result",
    tags=["outings"],
    summary='Log how an outing went ("¿Cómo les fue?")',
    description="Logging again replaces the earlier result (D-10).",
    responses={404: {"model": ErrorMessage, "description": "No such outing on this device."}},
)
def log_result(
    outing_id: Annotated[str, Path(pattern=SESSION_ID_PATTERN, description="The outing's ID.")],
    body: ResultRequest,
    device_id: DeviceId,
    connection: Connection,
    now: Now,
) -> LoggedResult:
    if store.outing_device(connection, outing_id) != device_id:
        raise HTTPException(404, NOT_FOUND_OUTING)
    store.save_result(
        connection,
        outing_id,
        body.result.value,
        {aspect.value: feeling.value for aspect, feeling in body.aspects.items()},
        body.spend_per_person_ars,
        now.isoformat(),
    )
    return LoggedResult(
        result=body.result,
        aspects=body.aspects,
        spend_per_person_ars=body.spend_per_person_ars,
        logged_at=now,
    )


@app.get(
    "/history",
    tags=["outings"],
    summary="Past outings",
    description="This device's outings, newest first, each with its result once logged.",
)
def history(device_id: DeviceId, connection: Connection) -> list[HistoryEntry]:
    return [HistoryEntry(**entry) for entry in store.device_history(connection, device_id)]
