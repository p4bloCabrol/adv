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


def test_load_env_reads_the_repo_env_file_by_default(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("ingestion.config.REPO_ROOT", tmp_path)
    (tmp_path / ".env").write_text("ADV_TEST_DEFAULT=yes\n", encoding="utf-8")
    monkeypatch.delenv("ADV_TEST_DEFAULT", raising=False)

    load_env()

    assert os.environ["ADV_TEST_DEFAULT"] == "yes"


def test_load_env_parsing_edge_cases(tmp_path, monkeypatch) -> None:
    env = tmp_path / ".env"
    env.write_text(
        "# ADV_TEST_COMMENTED=1\n"
        "ADV_TEST_URL=https://x.example/?a=b\n"
        "ADV_TEST_SINGLE='Xavier'\n"
        'ADV_TEST_DOUBLE="X marks X"\n',
        encoding="utf-8",
    )
    keys = ("# ADV_TEST_COMMENTED", "ADV_TEST_URL", "ADV_TEST_SINGLE", "ADV_TEST_DOUBLE")
    for key in keys:
        monkeypatch.delenv(key, raising=False)

    load_env(env)

    assert "# ADV_TEST_COMMENTED" not in os.environ  # a commented-out setting stays off
    assert os.environ["ADV_TEST_URL"] == "https://x.example/?a=b"  # only the first "=" splits
    assert os.environ["ADV_TEST_SINGLE"] == "Xavier"
    assert os.environ["ADV_TEST_DOUBLE"] == "X marks X"
