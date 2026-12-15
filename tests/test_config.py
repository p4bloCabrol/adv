import os

from ingestion.config import load_env


def test_load_env_reads_values_and_never_overrides_the_environment(tmp_path, monkeypatch) -> None:
    env = tmp_path / ".env"
    env.write_text(
        "# a comment\n"
        "ADV_TEST_PLAIN=haiku\n"
        'ADV_TEST_QUOTED="with spaces"\n'
        "ADV_TEST_EMPTY=\n"
        "not a setting\n"
        "ADV_TEST_SET=from-file\n",
        encoding="utf-8",
    )
    for key in ("ADV_TEST_PLAIN", "ADV_TEST_QUOTED", "ADV_TEST_EMPTY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("ADV_TEST_SET", "from-environment")

    load_env(env)

    assert os.environ["ADV_TEST_PLAIN"] == "haiku"
    assert os.environ["ADV_TEST_QUOTED"] == "with spaces"
    assert "ADV_TEST_EMPTY" not in os.environ  # empty values leave the variable unset
    assert os.environ["ADV_TEST_SET"] == "from-environment"


def test_load_env_without_a_file_does_nothing(tmp_path) -> None:
    load_env(tmp_path / "missing.env")
