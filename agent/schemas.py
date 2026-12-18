"""What the agent returns: a Recommendation the web app renders as cards (D-03, D-04, D-05).

Every field has a description: the model reads them through the structured-output schema
(D-12). Numbers the design shows in brackets (budget, total, toll, prices) are null when
there is no data: they are never invented. Counts (1 to 3 plans, 1 to 3 steps) and the
intro length are enforced in code (agent/core.py), not in the schema, because support for
those keywords in native structured output was not verified (same as D-21).
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from ingestion.models import City, Cost

MAX_INTRO_CHARS = 200


class Kind(StrEnum):
    PLANS = "plans"
    QUESTION = "question"
    OUT_OF_SCOPE = "out_of_scope"


# The outing log's words (D-10, D-28): here because the API logs them and the agent reads them.
class Result(StrEnum):
    """How an outing went: great (salió bárbaro), ok (zafó) or bad (nos clavamos)."""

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


class Risk(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Profile(BaseModel):
    """What the agent understood about the group. Shown as chips above the plans."""

    adults: int | None = Field(default=None, description="Number of adults, if stated.")
    kids_ages: list[int] = Field(
        default_factory=list,
        description="Age of each child, if stated. For '2 chicos' with no ages, leave empty "
        "and set kids instead.",
    )
    kids: int | None = Field(default=None, description="Number of children, if stated.")
    day: str | None = Field(
        default=None, description="The outing's date as YYYY-MM-DD, resolved from the request."
    )
    time_slot: str | None = Field(
        default=None, description="Time of day in the user's words, e.g. 'a la tarde'."
    )
    origin_city: City | None = Field(
        default=None,
        description="City the group starts from, if the request says it. If it doesn't, leave "
        "null: the code sets Paraná and marks it as assumed (D-23).",
    )
    origin_city_assumed: bool = Field(
        default=False,
        description="Filled in by the code: true when the request named no city and Paraná was "
        "assumed, so the app can show it and the user can correct it (D-23).",
    )
    transport: str | None = Field(
        default=None, description="How they move (car, bus, on foot), if stated."
    )
    budget_cap_ars: int | None = Field(
        default=None,
        description="Maximum spend in Argentine pesos for the whole group, only if the user "
        "gave a number. 'Bajo presupuesto' alone is not a number: leave null.",
    )


class Step(BaseModel):
    """One stop of a plan: an event from search_events or a venue from search_places."""

    time: str | None = Field(default=None, description="Start time as HH:MM, if known.")
    name: str = Field(description="Event title or venue name, as the tool returned it.")
    detail: str = Field(description="One short line on what they will do there.")
    cost: Cost = Field(description="Cost class: free, pay_what_you_want, paid or unknown.")
    approx_cost_ars: int | None = Field(
        default=None,
        description="Approximate cost in pesos, only if a tool gave a price. Never guessed.",
    )
    venue: str | None = Field(
        default=None, description="Filled in by the code from the tool result (D-23): leave null."
    )
    address: str | None = Field(
        default=None, description="Filled in by the code from the tool result (D-23): leave null."
    )
    city: City | None = Field(
        default=None, description="Filled in by the code from the tool result (D-23): leave null."
    )
    event_id: str | None = Field(
        default=None, description="The event_id from search_events, when the step is an event."
    )
    place_id: str | None = Field(
        default=None, description="The place_id from search_places, when the step is a venue."
    )


class Plan(BaseModel):
    """One outing: 1 to 3 steps, with the risk of it going badly (clavarse)."""

    title: str = Field(description="Short plan title in Spanish.")
    risk: Risk = Field(description="Risk of the outing going badly: low, medium or high.")
    signals_for: list[str] = Field(
        description="Short reasons that lower the risk, each traceable to a review, a venue "
        "fact or an event fact returned by a tool."
    )
    signals_against: list[str] = Field(
        description="Short reasons that raise the risk, traceable the same way."
    )
    explanation: str = Field(description="One or two sentences in Spanish on why this plan.")
    duration_minutes: int | None = Field(
        default=None, description="Approximate total duration in minutes, if it can be told."
    )
    total_cost_ars: int | None = Field(
        default=None, description="Total in pesos, only if every paid step has a price."
    )
    crosses_tunnel: bool = Field(
        default=False,
        description="Filled in by the code (D-23): true when a step is in the other city.",
    )
    toll_ars: int | None = Field(
        default=None, description="Tunnel toll in pesos, only if a tool gave it. Else null."
    )
    steps: list[Step] = Field(description="1 to 3 steps, in order.")


class Recommendation(BaseModel):
    """The whole answer: plans, a question when a key fact is missing, or out of scope."""

    kind: Kind = Field(
        description="'plans' when recommending, 'question' when the group or the day is "
        "missing, 'out_of_scope' when the request is not an outing in Paraná or Santa Fe."
    )
    intro: str = Field(
        description=f"One short sentence in Spanish for the chat bubble, at most "
        f"{MAX_INTRO_CHARS} characters."
    )
    question: str | None = Field(
        default=None, description="Only when kind is 'question': what to ask, in Spanish."
    )
    profile: Profile = Field(
        default_factory=Profile, description="What was understood about the group."
    )
    plans: list[Plan] = Field(
        default_factory=list,
        description="1 to 3 plans when kind is 'plans', ordered from lowest risk; else empty.",
    )
