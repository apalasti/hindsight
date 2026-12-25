from pathlib import Path

from hindsight.agent import LlmSettings
from hindsight.analysis.engine import EngineSettings
from hindsight.config import Config


def make_config(
    player: str | None = "palastiandras",
    games: Path = Path("data/games"),
    engine: EngineSettings | None = None,
) -> Config:
    return Config(
        player=player,
        games=games,
        engine=engine or EngineSettings(),
        llm=LlmSettings(model="test-model", base_url="http://127.0.0.1:9/v1"),
    )
