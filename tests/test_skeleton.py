"""Smoke test for the repo skeleton: every top-level package exists and imports."""

import importlib

import pytest

PACKAGES = ["ingestion", "agent", "api", "evals"]


@pytest.mark.parametrize("name", PACKAGES)
def test_package_imports(name: str) -> None:
    module = importlib.import_module(name)
    assert module.__doc__, f"{name} should describe what it holds"
