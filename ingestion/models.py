"""The Event schema that the LLM extracts from agenda pages (D-08).

Field descriptions are part of the prompt: the model reads them (D-12).
"""

from __future__ import annotations

import datetime as dt
from enum import StrEnum

from pydantic import BaseModel, Field


class City(StrEnum):
    PARANA = "parana"
    SANTA_FE = "santa_fe"


class Cost(StrEnum):
    FREE = "free"
    PAY_WHAT_YOU_WANT = "pay_what_you_want"
    PAID = "paid"
    UNKNOWN = "unknown"


class Weekday(StrEnum):
    MONDAY = "monday"
    TUESDAY = "tuesday"
    WEDNESDAY = "wednesday"
    THURSDAY = "thursday"
    FRIDAY = "friday"
    SATURDAY = "saturday"
    SUNDAY = "sunday"


class Event(BaseModel):
    """One event as published by a municipal agenda."""

    title: str = Field(
        description=(
            "Event title exactly as published, without the venue. Keep any part after '|' "
            "(e.g. 'Río abajo | Muestra'): the same title must come out the same on every page."
        )
    )
    start_date: dt.date = Field(
        description=(
            "First day of the event. If the page gives no year, use the year from the "
            "instructions; the code checks it against the stated weekday."
        )
    )
    end_date: dt.date | None = Field(
        default=None,
        description="Last day, only for events that run across several days (exhibitions, fairs).",
    )
    stated_weekday: Weekday | None = Field(
        default=None,
        description=(
            "Weekday written next to the start date on the page "
            "(e.g. 'Jueves' -> thursday), or null."
        ),
    )
    start_time: dt.time | None = Field(
        default=None,
        description=(
            "Start time in 24h format. Null if the event lasts all day or no time is given."
        ),
    )
    end_time: dt.time | None = Field(default=None, description="End time in 24h format, if given.")
    all_day: bool = Field(
        default=False, description="True if the page says the event lasts all day ('Todo el día')."
    )
    venue: str = Field(
        description=(
            "Venue name as the page gives it, e.g. 'Teatro 3 de Febrero'. Empty string if the "
            "page names no venue: never guess it from the title or the description."
        )
    )
    address: str | None = Field(default=None, description="Street address, if the page gives one.")
    cost: Cost = Field(
        description=(
            "'free' for 'Gratuito', 'gratis', 'entrada libre'; 'pay_what_you_want' for "
            "'a la gorra' or 'a voluntad'; 'paid' when there is a price or 'Arancelado'; "
            "'unknown' when the page says nothing about cost."
        )
    )
    price_text: str | None = Field(
        default=None,
        description="Price as written on the page (e.g. 'Entradas $15.000'), or null.",
    )
    kid_friendly: bool | None = Field(
        default=None,
        description=(
            "True only if the page says it is for children or families; false if it says "
            "it is for adults (+18); null if it says nothing."
        ),
    )
    category: str | None = Field(
        default=None, description="Category as published (e.g. 'Cultura', 'Feria'), or null."
    )
    source_url: str = Field(
        description="Absolute URL of this event's own page, taken from the links in the text."
    )


class ExtractedEvents(BaseModel):
    """Everything the model found on one page. Empty list if the page lists no events."""

    events: list[Event] = Field(description="Every event on the page, in order of appearance.")
