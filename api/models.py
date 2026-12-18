"""Request, response and SSE event models of the API (D-12, D-24).

Every field has a description: FastAPI turns them into the OpenAPI docs at /docs and /redoc.
"""

from __future__ import annotations

import datetime as dt
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from agent.guards import MAX_REQUEST_CHARS
from agent.schemas import Recommendation
from ingestion.models import Cost

DEVICE_ID_PATTERN = r"^[A-Za-z0-9-]{8,64}$"
SESSION_ID_PATTERN = r"^[0-9a-f-]{36}$"


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=MAX_REQUEST_CHARS,
        description="What the outing is like, in the user's words (Spanish).",
    )
    session_id: str | None = Field(
        default=None,
        pattern=SESSION_ID_PATTERN,
        description="The session_id from an earlier answer, to continue that conversation. "
        "Leave empty to start a new one.",
    )


class ProgressEvent(BaseModel):
    """Sent while the agent works: one per tool call."""

    type: Literal["progress"] = "progress"
    tool: str = Field(description="The tool the agent called, e.g. search_events.")
    label: str = Field(description="What to show the user meanwhile, in Spanish.")


class AnswerEvent(BaseModel):
    """The last event of a successful request."""

    type: Literal["answer"] = "answer"
    session_id: str = Field(description="Send it back with the next message of this chat.")
    recommendation: Recommendation = Field(description="Plans, a question, or out of scope.")


class ErrorEvent(BaseModel):
    """The last event when the agent could not answer."""

    type: Literal["error"] = "error"
    message: str = Field(description="A fixed message in Spanish to show the user.")


ChatEvent = Annotated[ProgressEvent | AnswerEvent | ErrorEvent, Field(discriminator="type")]


class OutingRequest(BaseModel):
    session_id: str = Field(
        pattern=SESSION_ID_PATTERN, description="The chat where the plan was offered."
    )
    plan_index: int = Field(
        ge=0, le=2, description="Which plan of the latest answer: 0 is the first (lowest risk)."
    )


class OutingStep(BaseModel):
    time: str | None = Field(description="Start time as HH:MM, if known.")
    cost: Cost = Field(description="free, pay_what_you_want, paid or unknown.")
    event_id: str | None = Field(description="The event, when the step is an event.")
    event_title: str | None = Field(description="The event's title, from our own agenda data.")
    place_id: str | None = Field(
        description="The Google place, when the step is a venue. Nothing else from Google is "
        "stored (D-06): fetch details on demand."
    )


class Outing(BaseModel):
    id: str = Field(description="The outing's ID, for logging how it went.")
    day: str | None = Field(description="The outing's date as YYYY-MM-DD, if known.")
    title: str = Field(description="The plan's title.")
    steps: list[OutingStep] = Field(description="The plan's steps, in order.")


class Result(StrEnum):
    GREAT = "great"  # Salió bárbaro
    OK = "ok"  # Zafó
    BAD = "bad"  # Nos clavamos


class Aspect(StrEnum):
    """What the "¿Cómo les fue?" map rates (D-28)."""

    WAIT = "wait"  # Espera
    PLACE = "place"  # Lugar
    FOOD = "food"  # Comida
    NOISE = "noise"  # Ruido
    PRICE = "price"  # Precio
    SERVICE = "service"  # Atención
    KIDS = "kids"  # Para los chicos
    WEATHER = "weather"  # Clima: logged, never counted against a venue


class Feeling(StrEnum):
    LIKED = "liked"  # Me gustó
    NEUTRAL = "neutral"  # Neutro
    HATED = "hated"  # Lo odié


class ResultRequest(BaseModel):
    result: Result = Field(description="great (salió bárbaro), ok (zafó) or bad (nos clavamos).")
    aspects: dict[Aspect, Feeling] = Field(
        default_factory=dict,
        description="How each aspect went (liked, neutral or hated); blank ones are left out.",
    )
    spend_per_person_ars: int | None = Field(
        default=None, ge=0, le=10_000_000, description="Actual spend per person, in pesos."
    )


class LoggedResult(BaseModel):
    result: Result = Field(description="How it went.")
    aspects: dict[Aspect, Feeling] = Field(description="How each aspect went.")
    spend_per_person_ars: int | None = Field(description="Actual spend per person, in pesos.")
    logged_at: dt.datetime = Field(description="When it was logged.")


class HistoryEntry(Outing):
    chosen_at: dt.datetime = Field(description="When the plan was chosen.")
    result: LoggedResult | None = Field(description="How it went, once logged.")


class ErrorMessage(BaseModel):
    detail: str = Field(description="What went wrong, in Spanish when the user should see it.")
