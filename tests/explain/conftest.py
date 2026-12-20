import json
import os
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    for name in list(os.environ):
        if name.startswith("HINDSIGHT_") or name == "OLLAMA_API_KEY":
            monkeypatch.delenv(name)
    path = tmp_path / "hindsight.json"
    path.write_text(json.dumps({"llm": {"model": "m", "base_url": "http://x/v1"}}))
    monkeypatch.setenv("HINDSIGHT_CONFIG", str(path))
