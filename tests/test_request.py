"""What code reads from the request when the model leaves it out (found by the stage 7 eval)."""

import datetime as dt

import pytest

from agent.core import keep_backed_plans
from agent.request import city_in_request, day_in_request
from agent.schemas import Kind, Plan, Recommendation, Step
from agent.tools import Returned, Where
from ingestion.models import City
from tests.fakes import NOW  # Thursday 2026-12-17, 15:00


@pytest.mark.parametrize(
    ("text", "city"),
    [
        ("Sábado a la tarde, 2 adultos, salimos desde Paraná", City.PARANA),
        ("somos de SANTA FE, el domingo", City.SANTA_FE),
        ("en parana", City.PARANA),
        ("Sábado, 2 adultos", None),
        ("De Santa Fe a Paraná el sábado", None),  # both: where do they start?
        ("Villa Paranacito el sábado", None),  # not Paraná
        ("somos de Santa Fe y vamos a Paraná", City.SANTA_FE),  # where they are, not where they go
        ("un paseo por la costanera de Paraná", None),  # a place, not where they are (review)
        ("vamos a Santa Fe el sábado", None),
    ],
)
def test_the_one_city_the_request_names(text, city) -> None:
    assert city_in_request(text) == city


@pytest.mark.parametrize(
    ("text", "day"),
    [
        ("hoy a la tarde", dt.date(2026, 12, 17)),
        ("Mañana con los chicos", dt.date(2026, 12, 18)),
        ("pasado mañana", dt.date(2026, 12, 19)),
        ("El sábado a la tarde", dt.date(2026, 12, 19)),
        ("el jueves", dt.date(2026, 12, 17)),  # today counts
        ("el miércoles", dt.date(2026, 12, 23)),
        ("el sábado a la mañana", dt.date(2026, 12, 19)),  # the morning, not tomorrow
        ("el sábado de mañana", dt.date(2026, 12, 19)),  # found in review
        ("esta mañana", None),
        ("sábado o domingo", None),  # two days
        ("2 adultos", None),
    ],
)
def test_the_one_day_the_request_names(text, day) -> None:
    assert day_in_request(text, NOW) == day


def answer(*plans: Plan, **profile) -> Recommendation:
    return Recommendation(kind="plans", intro="x", profile=profile, plans=list(plans))


def plan(*steps: Step) -> Plan:
    return Plan(
        title="x",
        risk="low",
        signals_for=[],
        signals_against=[],
        explanation="x",
        steps=list(steps),
    )


def returned() -> Returned:
    found = Returned()
    found.events["jazz"] = Where("Teatro", None, City.PARANA, "Jazz", prices=(12000,))
    found.events["feria"] = Where("Plaza", None, City.PARANA, "Feria", free=True)
    found.places["cafe"] = Where("Café", "Calle 1", City.PARANA, "Café")
    return found


JAZZ = Step(name="x", detail="x", cost="paid", event_id="jazz")
FERIA = Step(name="x", detail="x", cost="free", event_id="feria")
CAFE = Step(name="x", detail="x", cost="paid", place_id="cafe")


def test_city_and_day_the_model_left_empty_come_from_the_request() -> None:
    """The real case: "salimos desde Paraná" showed "Desde Paraná · cambiar"."""
    kept = keep_backed_plans(
        answer(plan(FERIA)), returned(), None, ["Sábado a la tarde, salimos desde Paraná"], NOW
    )
    assert (kept.profile.origin_city, kept.profile.origin_city_assumed) == (City.PARANA, False)
    assert kept.profile.day == "2026-12-19"


def test_the_users_words_win_for_the_city_and_the_models_day_is_kept() -> None:
    kept = keep_backed_plans(
        answer(plan(FERIA), origin_city="santa_fe", day="2026-12-20"),
        returned(),
        None,
        ["el sábado desde Paraná"],
        NOW,
    )
    assert (kept.profile.origin_city, kept.profile.day) == (City.PARANA, "2026-12-20")


@pytest.mark.parametrize("guess", ["parana", "santa_fe"])
def test_a_city_nobody_said_is_parana_assumed_whatever_the_model_wrote(guess) -> None:
    """Found by the eval and in review: the model writes a city nobody said (D-23)."""
    kept = keep_backed_plans(
        answer(plan(FERIA), origin_city=guess), returned(), None, ["Sábado, 2 adultos"], NOW
    )
    assert (kept.profile.origin_city, kept.profile.origin_city_assumed) == (City.PARANA, True)


def test_a_follow_up_keeps_the_city_and_day_said_earlier_in_the_chat() -> None:
    kept = keep_backed_plans(
        answer(plan(FERIA)),
        returned(),
        None,
        ["¿y algo más tranqui?", "somos de Santa Fe, el sábado"],
        NOW,
    )
    assert (kept.profile.origin_city, kept.profile.origin_city_assumed) == (City.SANTA_FE, False)
    assert kept.profile.day == "2026-12-19"


def test_a_plan_over_the_groups_budget_is_dropped() -> None:
    """Found by the eval: $12.000 a ticket for 2 people under a $16.000 cap."""
    kept = keep_backed_plans(
        answer(plan(JAZZ), plan(FERIA, CAFE), adults=2, budget_cap_ars=16000), returned()
    )
    assert [p.steps[0].event_id for p in kept.plans] == ["feria"]  # the café's price is unknown
    one = keep_backed_plans(answer(plan(JAZZ), adults=1, budget_cap_ars=16000), returned())
    assert one.plans  # one ticket fits


def test_free_drops_a_priced_event_even_if_the_model_called_it_free() -> None:
    """Found in review: the model's cost label alone let a $12.000 ticket pass as free."""
    labeled_free = Step(name="x", detail="x", cost="free", event_id="jazz")
    kept = keep_backed_plans(answer(plan(labeled_free), plan(FERIA), budget_cap_ars=0), returned())
    assert [p.steps[0].event_id for p in kept.plans] == ["feria"]


def test_free_means_no_paid_step_and_nothing_left_becomes_a_question() -> None:
    free = keep_backed_plans(
        answer(plan(FERIA), plan(FERIA, CAFE), adults=2, budget_cap_ars=0), returned()
    )
    assert [len(p.steps) for p in free.plans] == [1]
    nothing = keep_backed_plans(answer(plan(JAZZ), budget_cap_ars=0), returned())
    assert nothing.kind == Kind.QUESTION
