"""Outing memory (D-10, D-28): what this group logged after earlier outings.

The "¿Cómo les fue?" screen logs a result and a map of aspects for each outing. Here that log
becomes two things: what the outing_history tool shows the model, and the rule code applies
to every answer, so a venue where the group "se clavó" never comes back as low risk even if
the model forgets to check.
"""

from __future__ import annotations

import datetime as dt
import sqlite3
from dataclasses import dataclass, field

from agent.schemas import Aspect, Feeling, Plan, Result, Risk
from agent.tools import Returned, Where, event_where
from ingestion import store

MAX_OUTINGS = 10

# Spanish words for the log's values (agent/schemas.py), keyed by them: stored values are the
# same strings, so they look these maps up directly.
RESULTS = {Result.GREAT: "salió bárbaro", Result.OK: "zafó", Result.BAD: "nos clavamos"}
FEELINGS = {Feeling.LIKED: "me gustó", Feeling.NEUTRAL: "neutro", Feeling.HATED: "lo odié"}
# Names for the tool, and the same in a sentence ("no les gustó: la espera, el ruido").
ASPECTS = {
    Aspect.WAIT: ("Espera", "la espera"),
    Aspect.PLACE: ("Lugar", "el lugar"),
    Aspect.FOOD: ("Comida", "la comida"),
    Aspect.NOISE: ("Ruido", "el ruido"),
    Aspect.PRICE: ("Precio", "el precio"),
    Aspect.SERVICE: ("Atención", "la atención"),
    Aspect.KIDS: ("Para los chicos", "lo que había para los chicos"),
    Aspect.WEATHER: ("Clima", "el clima"),
}
NOT_THE_VENUES_FAULT = {Aspect.WEATHER}

VenueKey = tuple[str, ...]


def venue_key(
    place_id: str | None, where: Where | None, event_id: str | None = None
) -> VenueKey | None:
    """The same venue across outings: a Google place by its ID, an agenda venue by its name
    and city, so another event at the same venue counts too. An event with no venue is
    itself (a show running for weeks keeps its ID). None when nothing is known."""
    if place_id:
        return ("place", place_id)
    if where is not None and where.venue and where.city:
        # Lowercase, no accents or punctuation: "Teatro 3 de Febrero" == "teatro 3 de febrero."
        return ("venue", store.normalize(where.venue), where.city.value)
    if event_id:
        return ("event", event_id)
    return None


@dataclass(frozen=True)
class Visit:
    """The latest logged outing at one venue."""

    result: str
    hated: tuple[str, ...]  # aspects, in the screen's order, never the weather


@dataclass
class Memory:
    """A device's logged outings: as the tool shows them, and the latest visit per venue."""

    outings: list[dict] = field(default_factory=list)
    latest: dict[VenueKey, Visit] = field(default_factory=dict)

    @classmethod
    def from_history(cls, connection: sqlite3.Connection, history: list[dict]) -> Memory:
        """`history` is store.device_history: outings with their result if logged. The latest
        visit is the one whose day came last, not the plan chosen last (found in review).
        Event steps are read again from our agenda for their venue; Places steps keep only
        their place_id (D-06)."""
        memory = cls()
        by_day = sorted(
            history,
            key=lambda outing: (_outing_day(outing), outing["chosen_at"]),
            reverse=True,
        )
        # Every event of the log in one query, not one per step (found in review).
        events = store.find_events_by_id(
            connection,
            [
                step["event_id"]
                for outing in history
                if outing.get("result")
                for step in outing["steps"]
                if step["event_id"]
            ],
        )
        for outing in by_day:
            logged = outing.get("result")
            if logged is None:
                continue
            visit = Visit(
                logged["result"],
                tuple(
                    aspect
                    for aspect in ASPECTS
                    if logged["aspects"].get(aspect) == Feeling.HATED
                    and aspect not in NOT_THE_VENUES_FAULT
                ),
            )
            steps = []
            for step in outing["steps"]:
                event = events.get(step["event_id"]) if step["event_id"] else None
                where = event_where(event) if event else None
                key = venue_key(step["place_id"], where, step["event_id"])
                if key is not None:
                    memory.latest.setdefault(key, visit)  # newest first: the first one stays
                steps.append(_step_view(step, where))
            if len(memory.outings) < MAX_OUTINGS:
                memory.outings.append(
                    {
                        "day": outing["day"],
                        "result": RESULTS[logged["result"]],
                        "aspects": {
                            ASPECTS[aspect][0]: FEELINGS[feeling]
                            for aspect, feeling in logged["aspects"].items()
                            if aspect in ASPECTS and feeling in FEELINGS
                        },
                        "spend_per_person_ars": logged["spend_per_person_ars"],
                        "steps": steps,
                    }
                )
        return memory


def _outing_day(outing: dict) -> str:
    """The outing's day as YYYY-MM-DD: the plan's day if it is a real date (the model writes
    it), else the day it was chosen (found in review: "sábado" sorted above every date)."""
    try:
        return dt.date.fromisoformat(outing["day"] or "").isoformat()
    except ValueError:
        return outing["chosen_at"][:10]


def note(memory: Memory, key: VenueKey | None) -> str | None:
    """The latest visit to a venue in a few words, for the search results the model reads:
    "nos clavamos: la espera", "salió bárbaro", "zafó". None if the group never logged it."""
    visit = memory.latest.get(key) if key is not None else None
    if visit is None:
        return None
    hated = _hated_text(visit)
    return RESULTS[visit.result] + (f": {hated}" if hated and visit.result != Result.GREAT else "")


def _hated_text(visit: Visit) -> str:
    """What they hated, in a sentence: "la espera, el ruido"; empty if nothing."""
    return ", ".join(ASPECTS[aspect][1] for aspect in visit.hated)


def _step_view(step: dict, where: Where | None) -> dict:
    """A step as the tool shows it: our own agenda data, or only the Google place's ID."""
    if step["place_id"]:
        return {"place_id": step["place_id"]}
    return {
        "event_title": step.get("event_title"),
        "venue": where.venue if where else None,
        "city": where.city.value if where and where.city else None,
    }


def is_about_earlier_outings(signal: str) -> bool:
    """The model's own words about a past visit ("En la última visita la espera fue un
    problema"): the code says it once, from the log (found running it with the real model)."""
    text = store.normalize(signal)
    return (
        "ultima vez" in text
        or "ultima visita" in text
        or "ultima salida" in text
        or ("anterior" in text and ("salida" in text or "visita" in text))
    )


def recall(plan: Plan, memory: Memory, returned: Returned) -> Plan:
    """The plan with what the group logged at its venues (D-28): "nos clavamos" makes it at
    least medium risk; every outcome worth saying becomes a signal. Once the log speaks for
    a venue of the plan, the model's own signals about earlier outings give way to it.
    Never lowers a risk."""
    risk = plan.risk
    added_for: list[str] = []
    added_against: list[str] = []
    seen: set[VenueKey] = set()
    for step in plan.steps:
        where = returned.events.get(step.event_id or "") or returned.places.get(step.place_id or "")
        key = venue_key(step.place_id, where, step.event_id)
        if key is None or key in seen or key not in memory.latest:
            continue
        seen.add(key)
        visit = memory.latest[key]
        name = (where.venue if step.event_id and where and where.venue else None) or step.name
        hated = _hated_text(visit)
        if visit.result == Result.BAD:
            if risk == Risk.LOW:
                risk = Risk.MEDIUM
            added_against.append(
                f"La última vez se clavaron en {name}" + (f": {hated}" if hated else "")
            )
        elif visit.result == Result.GREAT:
            added_for.append(f"La última vez les fue bárbaro en {name}")
        elif hated:
            added_against.append(f"La última vez en {name} no les gustó: {hated}")
    if not seen:
        return plan
    # The model's version first goes, then the log's is added: so a model sentence equal to
    # the log's can't take the log's with it (found in review).
    signals_for = [s for s in plan.signals_for if not is_about_earlier_outings(s)] + added_for
    signals_against = [
        s for s in plan.signals_against if not is_about_earlier_outings(s)
    ] + added_against
    return plan.model_copy(
        update={"risk": risk, "signals_for": signals_for, "signals_against": signals_against}
    )
