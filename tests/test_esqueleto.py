"""Smoke test for the repo skeleton: every top-level package exists and imports."""

import importlib

import pytest

PAQUETES = ["ingesta", "agente", "api", "evals"]


@pytest.mark.parametrize("nombre", PAQUETES)
def test_paquete_importa(nombre: str) -> None:
    modulo = importlib.import_module(nombre)
    assert modulo.__doc__, f"{nombre} should describe what it holds"
