"""Property-based tests (D-20): rules that must hold for any input, not just hand-picked ones.

Hypothesis generates hundreds of inputs per test and shrinks any failure to the smallest case.
"""

import datetime as dt
import string
from urllib.parse import urlsplit

from hypothesis import assume, given
from hypothesis import strategies as st

from agent.core import keep_backed_plans
from agent.schemas import Plan, Recommendation, Step
from agent.tools import Returned, Where
from ingestion.clean import html_to_text, is_widget_link
from ingestion.dates import _WEEKDAYS, _shift_years, fix_year, year_for_weekday
from ingestion.fetch import parse_content_signals
from ingestion.models import City, Cost, Event
from ingestion.safety import has_url_tricks, is_safe_source_url
from ingestion.sources import PARANA, links_matching
from ingestion.store import dedupe_key, normalize

TODAY = dt.date(2026, 12, 15)
dates_near_today = st.dates(min_value=dt.date(2024, 1, 1), max_value=dt.date(2029, 12, 31))


def event_on(start: dt.date, end: dt.date | None, weekday) -> Event:
    return Event(
        title="Evento",
        start_date=start,
        end_date=end,
        stated_weekday=weekday,
        venue="Teatro",
        cost=Cost.UNKNOWN,
        source_url="https://x.org/e",
    )


@given(dates_near_today)
def test_year_for_weekday_finds_a_date_on_that_weekday(date: dt.date) -> None:
    weekday = _WEEKDAYS[date.weekday()]
    year = year_for_weekday(date.day, date.month, weekday, TODAY)
    if abs(date.year - TODAY.year) <= 1:
        assert year is not None
    if year is not None:
        chosen = dt.date(year, date.month, date.day)
        assert _WEEKDAYS[chosen.weekday()] == weekday
        assert abs(year - TODAY.year) <= 1
        if abs(date.year - TODAY.year) <= 1:  # the real date was a candidate: never farther
            assert abs((chosen - TODAY).days) <= abs((date - TODAY).days)


@given(dates_near_today, st.integers(min_value=0, max_value=200), st.sampled_from(_WEEKDAYS))
def test_fix_year_never_raises_and_keeps_day_month_and_length(
    start: dt.date, length: int, weekday
) -> None:
    end = start + dt.timedelta(days=length)
    fixed = fix_year(event_on(start, end, weekday), TODAY)
    assert (fixed.start_date.month, fixed.start_date.day) == (start.month, start.day)
    if fixed.start_date != start:  # moved: the new start matches the stated weekday
        assert _WEEKDAYS[fixed.start_date.weekday()] == weekday
    # The end keeps the calendar date the page states (29 February may become 28 February).
    # So the length may change by one day when the range crosses a different February:
    # hypothesis found "13 Oct - 1 Mar" is 139 days one year and 140 the next.
    end_day = (fixed.end_date.month, fixed.end_date.day)
    assert end_day == (end.month, end.day) or (end.month, end.day, end_day) == (2, 29, (2, 28))
    assert abs(length - (fixed.end_date - fixed.start_date).days) <= 1


@given(st.text())
def test_normalize_is_plain_ascii_and_idempotent(text: str) -> None:
    out = normalize(text)
    assert set(out) <= set(string.ascii_lowercase + string.digits + " ")
    assert out == out.strip() and "  " not in out
    assert normalize(out) == out


@given(st.text(alphabet="abcdefghij ", min_size=1), st.sampled_from(["", "!", " ¡", "."]))
def test_dedupe_key_ignores_case_and_punctuation(title: str, noise: str) -> None:
    assume(normalize(title))
    event = event_on(TODAY, None, None)
    a = event.model_copy(update={"title": title})
    b = event.model_copy(update={"title": f"{noise}{title.upper()}{noise}"})
    assert dedupe_key(a, "parana") == dedupe_key(b, "parana")


signal_keys = st.sampled_from(["search", "ai-input", "ai-train"])
signals = st.dictionaries(signal_keys, st.sampled_from(["yes", "no"]), min_size=1)


@given(signals, st.text(alphabet=string.printable))
def test_content_signals_round_trip_and_never_raise(wanted: dict, noise: str) -> None:
    line = "Content-Signal: " + ", ".join(f"{k}={v}" for k, v in wanted.items())
    noise_lines = "\n".join(f"# {part}" for part in noise.splitlines())
    assert parse_content_signals(f"{noise_lines}\nUser-agent: *\n{line}\n") == wanted
    parse_content_signals(noise)  # arbitrary text must not raise


@given(st.text())
def test_html_to_text_never_raises_and_has_no_blank_or_padded_lines(html: str) -> None:
    for line in html_to_text(html, "https://x.org/").splitlines():
        assert line and line == line.strip()


# --- D-21: URL checks, fed with the tricks a hostile page could try ---

HOST = "www.parana.gob.ar"
urls = st.one_of(
    st.text(),
    st.builds(
        "{}://{}/{}".format,
        st.sampled_from(["https", "http", "javascript", "data", ""]),
        st.sampled_from(
            [HOST, "evil.example", f"{HOST}.evil.example", f"evil.example\\@{HOST}", f"u@{HOST}"]
        ),
        st.text(),
    ),
)


@given(urls)
def test_a_safe_source_url_is_always_plain_https_on_the_source_host(url: str) -> None:
    if is_safe_source_url(url, HOST):  # never raises, whatever the text
        parts = urlsplit(url)
        assert (parts.scheme, parts.hostname) == ("https", HOST)
        assert not has_url_tricks(url)


@given(st.lists(urls, max_size=5))
def test_links_matching_only_returns_plain_https_links_on_the_same_host(hrefs: list[str]) -> None:
    html = "".join(f'<a href="{href}">x</a>' for href in hrefs)
    for url in links_matching(html, f"https://{HOST}/agenda", PARANA.detail_pattern):
        parts = urlsplit(url)
        assert (parts.scheme, parts.hostname) == ("https", HOST)
        assert not has_url_tricks(url)
        assert PARANA.detail_pattern.search(url)


@given(st.text(alphabet=string.ascii_lowercase, min_size=1, max_size=10))
def test_widget_links_match_by_host_not_by_substring(label: str) -> None:
    assert is_widget_link(f"https://{label}.facebook.com/share")
    assert not is_widget_link(f"https://{label}facebook.com.example/entradas")


@given(st.dates(), st.integers(min_value=-5, max_value=5))
def test_shift_years_keeps_month_and_day_except_29_february(date: dt.date, years: int) -> None:
    assume(dt.MINYEAR <= date.year + years <= dt.MAXYEAR)
    shifted = _shift_years(date, years)
    assert (shifted.year, shifted.month) == (date.year + years, date.month)
    if (date.month, date.day) == (2, 29):
        assert shifted.day in (28, 29)
    else:
        assert shifted.day == date.day


# --- Stage 3: plans that survive the agent's code checks ---


ids = st.sampled_from(["e1", "e2", "e3", None])
place_ids = st.sampled_from(["p1", "p2", None])
steps = st.builds(
    Step,
    name=st.just("x"),
    detail=st.just("x"),
    cost=st.just("free"),
    event_id=ids,
    place_id=place_ids,
)
plans = st.builds(
    Plan,
    title=st.just("x"),
    risk=st.just("low"),
    signals_for=st.just([]),
    signals_against=st.just([]),
    explanation=st.just("x"),
    steps=st.lists(steps, max_size=5),
)


wheres = st.builds(
    Where,
    venue=st.just("Lugar"),
    address=st.just("Calle 1"),
    city=st.sampled_from([City.PARANA, City.SANTA_FE]),
)


@given(
    st.lists(plans, max_size=6),
    st.dictionaries(st.sampled_from(["e1", "e2"]), wheres),
    st.dictionaries(st.sampled_from(["p1"]), wheres),
    st.text(max_size=400),
)
def test_kept_plans_only_cite_returned_ids_and_respect_counts(
    candidates: list, events: dict, places_returned: dict, intro: str
) -> None:
    answer = Recommendation(kind="plans", intro=intro or "x", plans=candidates)
    kept = keep_backed_plans(answer, Returned(events, places_returned))
    assert len(kept.plans) <= 3 and len(kept.intro) <= 200
    order = [
        (plan.crosses_tunnel, ["low", "medium", "high"].index(plan.risk)) for plan in kept.plans
    ]
    assert order == sorted(order)  # the group's city first (D-23), then by risk
    for plan in kept.plans:
        assert 1 <= len(plan.steps) <= 3
        cities = set()
        for step in plan.steps:
            assert step.event_id is not None or step.place_id is not None
            assert step.event_id is None or step.event_id in events
            assert step.place_id is None or step.place_id in places_returned
            where = events.get(step.event_id) or places_returned[step.place_id]
            assert (step.venue, step.address, step.city) == (where.venue, where.address, where.city)
            cities.add(step.city)
        assert plan.crosses_tunnel == (cities != {kept.profile.origin_city})


# --- The extraction eval's place matching (D-23) ---

venue_words = st.lists(
    st.sampled_from(["teatro", "centro", "cultural", "museo", "sala", "3", "de"]),
    min_size=1,
    max_size=6,
)


@given(venue_words, st.text(alphabet="ÁÉÍáéí .,|", max_size=5), st.text(max_size=20))
def test_a_venue_matches_itself_in_any_case_or_accents_and_inside_a_longer_name(
    words: list, noise: str, prefix: str
) -> None:
    from evals.extraction import same_place

    venue = " ".join(words)
    want = {"venue": venue, "address": "Racedo 250"}
    got = {"venue": f"{prefix} {venue.upper()} {noise}", "address": "RACEDO 250, Paraná"}
    assert same_place(want, got)


@given(st.text(max_size=30), st.text(max_size=30))
def test_addresses_match_on_the_street_whatever_follows_the_first_comma(
    after_a: str, after_b: str
) -> None:
    from evals.extraction import same_place

    venue = {"venue": None}
    assert same_place(
        {**venue, "address": f"Racedo 250, {after_a}"},
        {**venue, "address": f"Racedo 250, {after_b}"},
    )
    assert not same_place({**venue, "address": "Racedo 250"}, {**venue, "address": "Racedo 2500"})


# --- Stage 4: the daily limit (D-25) ---


@given(st.lists(st.booleans(), max_size=25), st.integers(0, 4), st.integers(0, 2))
def test_never_more_admitted_than_the_limits_allow(gets_plans: list, messages: int, plans: int):
    from api.limits import Limits
    from ingestion import store

    limits = Limits(messages=messages, plans=plans, salt="x")
    connection = store.connect(":memory:")
    who = limits.who("device-aaaa-1111", "198.51.100.7")
    admitted = plans_given = 0
    for with_plans in gets_plans:  # each request is answered with plans or not
        if limits.admit(connection, who, "2026-12-17") is None:
            admitted += 1
            if not limits.hold_plans(connection, who, "2026-12-17"):  # the stream starts
                continue
            if with_plans:  # the held slot is used
                plans_given += 1
            else:  # a question or out of scope gives the slot back
                limits.release_plans(connection, who, "2026-12-17")
    connection.close()
    if messages:
        assert admitted <= messages
    if plans:
        assert plans_given <= plans


# --- Stage 6: outing memory (D-28) ---


@given(
    st.sampled_from(["low", "medium", "high"]),
    st.sampled_from(["great", "ok", "bad"]),
    st.lists(st.sampled_from(["wait", "noise", "weather", "food", "kids"]), max_size=5),
    # Signals that can't be about earlier outings: those give way to the log (D-28).
    st.lists(st.text(alphabet="bcdfgh xyz", min_size=1, max_size=10), max_size=3),
)
def test_memory_never_lowers_a_risk_or_drops_a_signal(risk, result, hated, signals):
    from agent.memory import Memory, Visit, recall
    from agent.schemas import Risk
    from tests.fakes import place_step
    from tests.fakes import plan as plan_of

    plan = plan_of(place_step("ChIJ1"), risk=risk, signals_for=signals, signals_against=signals)
    returned = Returned()
    returned.places["ChIJ1"] = Where("Bar", "Calle 1", City.PARANA, "Bar")
    memory = Memory(latest={("place", "ChIJ1"): Visit(result, tuple(dict.fromkeys(hated)))})

    after = recall(plan, memory, returned)

    order = [Risk.LOW, Risk.MEDIUM, Risk.HIGH]
    assert order.index(after.risk) >= order.index(plan.risk)
    if result == "bad":
        assert after.risk != Risk.LOW
    assert after.signals_for[: len(signals)] == signals
    assert after.signals_against[: len(signals)] == signals
    assert len(after.signals_for) + len(after.signals_against) <= 2 * len(signals) + 1


@given(
    st.one_of(st.none(), st.text(max_size=20), dates_near_today.map(dt.date.isoformat)),
    dates_near_today,
)
def test_an_outing_day_is_always_a_date_whatever_the_model_wrote(day, chosen):
    from agent.memory import _outing_day

    result = _outing_day({"day": day, "chosen_at": f"{chosen.isoformat()}T20:00:00"})
    parsed = dt.date.fromisoformat(result)  # always a real date
    try:
        assert parsed == dt.date.fromisoformat(day or "")
    except ValueError:
        assert parsed == chosen  # not a date: the day the plan was chosen


@given(st.text(max_size=60), dates_near_today)
def test_a_day_read_from_the_request_is_never_in_the_past_nor_over_a_week_away(text, today):
    from agent.request import day_in_request

    now = dt.datetime.combine(today, dt.time(15, 0))
    day = day_in_request(text, now)
    assert day is None or today <= day <= today + dt.timedelta(days=7)


@given(
    st.sampled_from(["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]),
    dates_near_today,
)
def test_a_weekday_in_the_request_is_that_weekday(name, today):
    from agent.request import WEEKDAYS, day_in_request

    day = day_in_request(f"el {name} a la tarde", dt.datetime.combine(today, dt.time(15, 0)))
    assert day is not None and WEEKDAYS[day.weekday()] == name.replace("é", "e").replace("á", "a")


@given(st.text(max_size=60))
def test_a_city_read_from_the_request_is_one_the_text_names(text):
    from agent.request import cities_named, city_in_request

    found = city_in_request(text)
    assert found is None or found in cities_named(text)


# Noise that can spell neither a cue ("en", "desde"...) nor a city: no e, n, a, p, r, s, t, f.
noise = st.text(alphabet="bcdghjkmoquvwxyz ,.¡!", max_size=30)


@given(
    noise,
    noise,
    st.sampled_from(["desde", "somos de", "en", "salimos de"]),
    st.sampled_from(["Paraná", "PARANA", "parana", "Santa Fe", "santa fe"]),
)
def test_the_city_said_inside_any_text_is_found(before, after, cue, city):
    from agent.request import city_in_request

    said = city_in_request(f"{before} {cue} {city} {after}")
    assert said is not None
    assert said.value == ("parana" if "ar" in city.lower() else "santa_fe")
