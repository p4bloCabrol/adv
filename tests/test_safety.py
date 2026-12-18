"""D-21: what the model returns is untrusted, because it read text from websites."""

import datetime as dt

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ingestion.models import Cost, Event
from ingestion.safety import MAX_LENGTHS, cap_lengths, is_safe_source_url, safe_events
from ingestion.sources import PARANA, links_matching

HOST = "www.parana.gob.ar"


def event(**changes) -> Event:
    data = dict(
        title="Concierto",
        start_date=dt.date(2026, 12, 18),
        venue="Teatro",
        cost=Cost.FREE,
        source_url="https://www.parana.gob.ar/landingsagenda/concierto",
    )
    data.update(changes)
    return Event(**data)


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(document.cookie)",
        "https://evil.example/landingsagenda/concierto",
        "https://www.parana.gob.ar.evil.example/x",
        "http://www.parana.gob.ar/landingsagenda/concierto",
        "data:text/html,<script>alert(1)</script>",
        "//evil.example/x",
        "https://[broken",
        "https://evil.example\\@www.parana.gob.ar/x",  # browsers open evil.example
        "https://user@www.parana.gob.ar/x",
        "https://www.parana.gob.ar/x y",
        "https://www.parana.gob.ar/\tx",
        "https://www.parana.gob.ar:8443/landingsagenda/x",  # another service (found in review)
        "https://www.parana.gob.ar:99999/x",  # not a port at all
    ],
)
def test_unsafe_source_urls_are_rejected(url: str) -> None:
    kept, rejected = safe_events([event(source_url=url)], HOST)
    assert (kept, rejected) == ([], 1)


def test_a_safe_event_is_kept() -> None:
    kept, rejected = safe_events([event()], HOST)
    assert (len(kept), rejected) == (1, 0)


def test_long_text_fields_are_capped() -> None:
    capped = cap_lengths(event(title="A" * 50_000, venue="B" * 10_000, price_text="C" * 5000))
    for field in ("title", "venue", "price_text"):
        assert len(getattr(capped, field)) == MAX_LENGTHS[field]
    assert capped.title.endswith("…")


@given(st.text())
def test_is_safe_source_url_never_raises(url: str) -> None:
    is_safe_source_url(url, HOST)


@given(st.text(max_size=2000), st.text(max_size=2000))
def test_capped_fields_never_exceed_their_limit(title: str, venue: str) -> None:
    capped = cap_lengths(event(title=title or "x", venue=venue or "x"))
    assert len(capped.title) <= MAX_LENGTHS["title"]
    assert len(capped.venue) <= MAX_LENGTHS["venue"]


def test_links_to_other_sites_with_a_matching_path_are_never_followed() -> None:
    html = (
        '<a href="https://evil.example/landingsagenda/trampa">x</a>'
        '<a href="http://www.parana.gob.ar/landingsagenda/sin-https">y</a>'
        '<a href="/landingsagenda/real">z</a>'
    )
    found = links_matching(html, "https://www.parana.gob.ar/agenda", PARANA.detail_pattern)
    assert found == ["https://www.parana.gob.ar/landingsagenda/real"]


def test_a_link_to_another_port_is_never_followed() -> None:
    # Found in the stage 6 audit: links_matching had its own copy of the check, without the port.
    html = '<a href="https://www.parana.gob.ar:8443/landingsagenda/otro">x</a>'
    assert links_matching(html, "https://www.parana.gob.ar/agenda", PARANA.detail_pattern) == []


def test_links_with_parser_tricks_are_never_followed() -> None:
    # Found in code review: "\\@" makes Python and browsers disagree on the host.
    html = '<a href="https://evil.example\\@www.parana.gob.ar/landingsagenda/x">x</a>'
    assert links_matching(html, "https://www.parana.gob.ar/agenda", PARANA.detail_pattern) == []


def test_one_unsafe_event_does_not_hide_the_rest() -> None:
    events = [
        event(source_url="https://evil.example/a"),
        event(source_url="https://evil.example/b"),
        event(title="Xmas", source_url="https://www.parana.gob.ar/landingsagenda/Xmas"),
    ]
    kept, rejected = safe_events(events, HOST)
    assert ([e.title for e in kept], rejected) == (["Xmas"], 2)


def test_source_url_length_limit_is_inclusive() -> None:
    base = "https://www.parana.gob.ar/landingsagenda/"
    at_limit = base + "a" * (MAX_LENGTHS["source_url"] - len(base))
    assert safe_events([event(source_url=at_limit)], HOST)[1] == 0
    assert safe_events([event(source_url=at_limit + "a")], HOST)[1] == 1


def test_a_field_exactly_at_its_limit_is_left_whole() -> None:
    title = "A" * MAX_LENGTHS["title"]
    assert cap_lengths(event(title=title)).title == title


def test_the_default_https_port_written_out_is_still_safe() -> None:
    kept, rejected = safe_events([event(source_url="https://www.parana.gob.ar:443/x")], HOST)
    assert (len(kept), rejected) == (1, 0)
