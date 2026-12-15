import datetime as dt

from ingestion.dates import fix_year, year_for_weekday
from ingestion.models import Cost, Event, Weekday

TODAY = dt.date(2026, 12, 14)  # a Monday


def event(start: dt.date, weekday: Weekday | None, end: dt.date | None = None) -> Event:
    return Event(
        title="Concierto",
        start_date=start,
        end_date=end,
        stated_weekday=weekday,
        venue="Teatro",
        cost=Cost.UNKNOWN,
        source_url="https://example.org/e",
    )


def test_a_past_date_this_year_stays_this_year() -> None:
    # "Jueves 10 de diciembre" already happened, but it is 2026, not 2027.
    assert year_for_weekday(10, 12, Weekday.THURSDAY, TODAY) == 2026


def test_a_january_date_seen_in_december_is_next_year() -> None:
    assert dt.date(2027, 1, 8).weekday() == 4  # Friday
    assert year_for_weekday(8, 1, Weekday.FRIDAY, TODAY) == 2027


def test_a_weekday_that_matches_no_year_returns_none() -> None:
    assert dt.date(2026, 12, 10).weekday() == 3  # Thursday in 2026
    assert year_for_weekday(10, 12, Weekday.SUNDAY, TODAY) is None


def test_fix_year_corrects_a_wrong_year_from_the_model() -> None:
    fixed = fix_year(event(dt.date(2027, 12, 10), Weekday.THURSDAY), TODAY)
    assert fixed.start_date == dt.date(2026, 12, 10)


def test_fix_year_moves_the_end_date_with_the_start() -> None:
    fixed = fix_year(event(dt.date(2026, 1, 8), Weekday.FRIDAY, end=dt.date(2026, 1, 10)), TODAY)
    assert (fixed.start_date, fixed.end_date) == (dt.date(2027, 1, 8), dt.date(2027, 1, 10))


def test_fix_year_leaves_consistent_or_weekdayless_dates_alone() -> None:
    right = event(dt.date(2026, 12, 10), Weekday.THURSDAY)
    assert fix_year(right, TODAY) == right
    no_weekday = event(dt.date(2027, 12, 10), None)
    assert fix_year(no_weekday, TODAY) == no_weekday


def test_fix_year_survives_an_end_date_on_29_february() -> None:
    # Found in code review: moving 2028-02-29 back one year raised ValueError and
    # stopped the whole source.
    assert dt.date(2026, 12, 10).weekday() == 3  # Thursday
    moved = fix_year(
        event(dt.date(2027, 12, 10), Weekday.THURSDAY, end=dt.date(2028, 2, 29)), TODAY
    )
    assert (moved.start_date, moved.end_date) == (dt.date(2026, 12, 10), dt.date(2027, 2, 28))


def test_29_february_is_found_when_last_year_had_none() -> None:
    # Killed mutant: skipping a non-leap year must not stop the search for the next years.
    assert year_for_weekday(29, 2, Weekday.TUESDAY, dt.date(2027, 3, 1)) == 2028
