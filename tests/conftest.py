"""Shared pytest setup."""

import pytest
from hypothesis import settings

# Our property tests check logic, not speed. Hypothesis' default 200 ms per-example deadline
# made one run fail under coverage (slower first run), and CI runners are slower still.
settings.register_profile("adv", deadline=None)
settings.load_profile("adv")


@pytest.fixture(autouse=True)
def isolated_raw_dir(tmp_path, monkeypatch):
    """No test may write visit markers into the real data/raw: that would make today's real
    pass skip the site (D-14). Found in code review."""
    from ingestion import run

    monkeypatch.setattr(run, "RAW_DIR", tmp_path / "raw")


@pytest.fixture
def db():
    """An agenda with one event, Títeres en el parque (tests/fakes.py)."""
    from tests.fakes import agenda

    connection = agenda()
    yield connection
    connection.close()
