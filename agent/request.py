"""What the request itself says about the city and the day, read by code.

The model fills these into the profile, but the stage 7 eval caught it leaving them empty for
"Sábado a la tarde, 2 adultos, salimos desde Paraná" (and Pablo saw the same in use): the app
then showed the city as assumed and the plan had no day. Code fills in only what the model left
empty, and only when the request is unambiguous.
"""

from __future__ import annotations

import datetime as dt
import re

from ingestion.models import City
from ingestion.store import normalize

# Monday first, as datetime.weekday(); without accents, as normalize() leaves them.
WEEKDAYS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
CITY_NAMES = {City.PARANA: r"\bparana\b", City.SANTA_FE: r"\bsanta fe\b"}
# Words that say where the group is ("desde Paraná", "somos de Santa Fe"), not where it goes
# ("vamos a Santa Fe") nor a place named after the city ("la costanera de Paraná").
ORIGIN_CUES = r"\b(?:desde|somos de|salimos de|vivimos en|estamos en|en)\s+(?:la ciudad de\s+)?"


def cities_named(text: str) -> set[City]:
    """Every city a text names, anywhere ("Feria en Paraná" -> {PARANA})."""
    plain = normalize(text)
    return {city for city, pattern in CITY_NAMES.items() if re.search(pattern, plain)}


def city_in_request(text: str) -> City | None:
    """The group's city, when the request says where they are ("desde Paraná", "somos de Santa
    Fe", "en Paraná"); None if it says none or both. A city named any other way ("vamos a Santa
    Fe", "la costanera de Paraná") is not where the group is (found in review)."""
    plain = normalize(text)
    named = [
        city for city, pattern in CITY_NAMES.items() if re.search(ORIGIN_CUES + pattern[2:], plain)
    ]
    return named[0] if len(named) == 1 else None


def day_in_request(text: str, now: dt.datetime) -> dt.date | None:
    """The one day the request names: "hoy", "mañana", "pasado mañana" or a weekday (the next
    one; today counts). None if it names none, or more than one."""
    plain = normalize(text)
    today = now.date()
    days: set[dt.date] = set()
    if re.search(r"\bhoy\b", plain):
        days.add(today)
    if re.search(r"\bpasado manana\b", plain):
        days.add(today + dt.timedelta(days=2))
    # "mañana" is tomorrow, except the morning: "a la mañana", "de mañana", "esta mañana".
    elif re.search(r"(?<!\bla )(?<!\bde )(?<!\besta )\bmanana\b", plain):
        days.add(today + dt.timedelta(days=1))
    for index, name in enumerate(WEEKDAYS):
        if re.search(rf"\b{name}\b", plain):
            days.add(today + dt.timedelta(days=(index - today.weekday()) % 7))
    return days.pop() if len(days) == 1 else None
