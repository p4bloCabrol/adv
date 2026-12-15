"""Date fixes that must not be left to the model.

Paraná publishes dates without a year ("Jueves 10 de diciembre"). The model proposes a date;
this module checks it against the stated weekday and picks the right year (D-14).
"""

from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

from ingestion.models import Event, Weekday

LOCAL_TZ = ZoneInfo("America/Argentina/Cordoba")
_WEEKDAYS = list(Weekday)


def today_local() -> dt.date:
    return dt.datetime.now(LOCAL_TZ).date()


def year_for_weekday(day: int, month: int, weekday: Weekday, today: dt.date) -> int | None:
    """The year, among last, this and next, where day/month falls on `weekday`.

    If more than one year matches, the date closest to today wins. Returns None if none
    matches (the page or the model got the weekday wrong).
    """
    candidates = []
    for year in (today.year - 1, today.year, today.year + 1):
        try:
            date = dt.date(year, month, day)
        except ValueError:  # 29 February in a non-leap year
            continue
        if _WEEKDAYS[date.weekday()] == weekday:
            candidates.append(date)
    if not candidates:
        return None
    return min(candidates, key=lambda d: abs((d - today).days)).year


def fix_year(event: Event, today: dt.date) -> Event:
    """Correct start_date's year when it contradicts the weekday the page states."""
    if event.stated_weekday is None:
        return event
    start = event.start_date
    if _WEEKDAYS[start.weekday()] == event.stated_weekday:
        return event
    year = year_for_weekday(start.day, start.month, event.stated_weekday, today)
    if year is None:
        return event
    shift = year - start.year
    end = _shift_years(event.end_date, shift) if event.end_date else None
    return event.model_copy(update={"start_date": start.replace(year=year), "end_date": end})


def _shift_years(date: dt.date, years: int) -> dt.date:
    """Move a date by whole years; 29 February becomes 28 February in a non-leap year."""
    try:
        return date.replace(year=date.year + years)
    except ValueError:
        return date.replace(year=date.year + years, day=28)
