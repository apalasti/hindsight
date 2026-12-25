"""Run the agent on one game move until an answer parses."""

from pydantic_ai import Agent, FunctionToolset, ModelRetry, TextOutput
from pydantic_ai.exceptions import AgentRunError
from pydantic_ai.usage import UsageLimits

from hindsight.analysis.engine import Engine
from hindsight.analysis.game import Game
from hindsight.analysis.maia import Maia
from hindsight.explain import prompt, tools
from hindsight.explain.contract import Draft, Explanation
from hindsight.explain.parse import ParseError, parse


class ExplainFailedError(Exception):
    """The model failed, or no attempt gave a parsable explanation."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


async def explain(
    agent: Agent,
    game: Game,
    ply: int,
    engine: Engine,
    maia: Maia,
    *,
    attempts: int = 4,
    max_tool_calls: int | None = None,
) -> Explanation:
    """Ask the agent about the game move at `ply` until an answer parses; raise ExplainFailedError if none does."""
    toolset = FunctionToolset(
        [
            tools.stockfish(game, ply, engine),
            tools.maia(game, ply, maia),
            tools.view_board(game, ply),
        ]
    )
    try:
        result = await agent.run(
            prompt.task(game, ply),
            instructions=prompt.instructions(),
            toolsets=[toolset],
            output_type=TextOutput(draft),
            # a failed tool call counts until that tool succeeds, also across attempts
            retries={"output": attempts - 1, "tools": attempts},
            usage_limits=UsageLimits(tool_calls_limit=max_tool_calls),
            metadata={"game": game.id, "ply": ply},
        )
    except AgentRunError as e:
        raise ExplainFailedError(errors_of(e)) from e
    return explanation_of(result.output, game, ply)


def draft(text: str) -> Draft:
    """Parse the answer, or send the parse errors back to the model."""
    try:
        return parse(text)
    except ParseError as e:
        raise ModelRetry(prompt.retry_message(e.errors)) from e


def errors_of(error: AgentRunError) -> list[str]:
    """The parse errors of the last answer if they ended the run, else the model error."""
    cause = error.__cause__
    while cause is not None:
        if isinstance(cause, ParseError):
            return cause.errors
        cause = cause.__cause__
    return [f"model: {type(error).__name__}: {error}"]


def explanation_of(draft: Draft, game: Game, ply: int) -> Explanation:
    san = game.played(ply)
    return Explanation(
        id=f"{game.id}:{ply}:{san}",
        game=game.id,
        ply=ply,
        move=san,
        side=game.mover(ply),
        sections=draft.sections,
    )
