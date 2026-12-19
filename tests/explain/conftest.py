import os

import pytest


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in list(os.environ):
        if name.startswith("HINDSIGHT_EXPLAIN_") or name == "OLLAMA_API_KEY":
            monkeypatch.delenv(name)
