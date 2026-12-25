"""Explain one move, then chat about it: python -m hindsight.explain PGN MOVE [--config PATH]."""

import argparse
import asyncio
import logging
from collections.abc import AsyncIterable, Awaitable, Callable
from typing import Any, override

from dotenv import load_dotenv
from pydantic_ai import Agent, RunContext
from pydantic_ai.capabilities import AbstractCapability, ProcessEventStream
from pydantic_ai.exceptions import AgentRunError, ModelRetry
from pydantic_ai.messages import (
    AgentStreamEvent,
    FunctionToolCallEvent,
    PartDeltaEvent,
    PartEndEvent,
    PartStartEvent,
    ThinkingPart,
    ThinkingPartDelta,
)
from rich.console import Console
from rich.markdown import Markdown
from rich.text import Text

from hindsight.agent import make_agent
from hindsight.analysis.engine import Engine
from hindsight.analysis.game import Game
from hindsight.analysis.maia import Maia
from hindsight.config import Config, ConfigError
from hindsight.explain import prompt
from hindsight.explain.run import draft, errors_of, explainer
from hindsight.traces import trace_file

log = logging.getLogger("hindsight.explain")


class RetryStreamedAnswers(AbstractCapability[object]):
    """Lets a bad answer through the check of to_cli's stream, which ends the turn, so that the agent's own check retries it."""

    @override
    async def wrap_output_process(
        self,
        ctx: RunContext[object],
        *,
        output_context: Any,
        output: Any,
        handler: Callable[[Any], Awaitable[Any]],
    ) -> Any:
        try:
            return await handler(output)
        # the stream's check raises ModelRetry, the agent's own check ToolRetryError
        except ModelRetry:
            if ctx.partial_output:
                raise
            return output


async def show_steps(
    _ctx: RunContext[object], events: AsyncIterable[AgentStreamEvent]
) -> None:
    """Print the model's thinking, line by line, and its tool calls."""
    console = Console()
    pending = ""
    async for event in events:
        match event:
            case (
                PartStartEvent(part=ThinkingPart(content=str(text)))
                | PartDeltaEvent(delta=ThinkingPartDelta(content_delta=str(text)))
            ):
                *lines, pending = (pending + text).split("\n")
                for line in lines:
                    console.print(Text(line, style="dim italic"))
            case PartEndEvent(part=ThinkingPart()):
                if pending:
                    console.print(Text(pending, style="dim italic"))
                pending = ""
            case FunctionToolCallEvent(part=call):
                console.print(Text(f"> {call.tool_name} {call.args_as_json_str()}"))


def shown(text: str) -> str:
    """The parsed answer as a Markdown block of JSON."""
    return f"```json\n{draft(text).model_dump_json(indent=2)}\n```"


async def chat(agent: Agent[object, str], game: Game, ply: int) -> None:
    """Explain the move, then take questions about it."""
    result = await agent.run(prompt.task(game, ply))
    Console().print(Markdown(result.output))
    await agent.to_cli(
        prog_name=game.move_label(ply), message_history=result.all_messages()
    )


def main(argv: list[str] | None = None) -> int:
    """Run the chat and return the exit code."""
    parser = argparse.ArgumentParser(
        prog="python -m hindsight.explain",
        description="Explain one move of a game, then chat about it.",
    )
    parser.add_argument("pgn", help="PGN file")
    parser.add_argument(
        "move", help="7 = the Player's 7th move, 7. = White's 7th, 7... = Black's 7th"
    )
    parser.add_argument(
        "--config",
        help="JSON config file (else env HINDSIGHT_CONFIG, else config/hindsight.json)",
    )
    args = parser.parse_args(argv)

    try:
        config = Config.load(args.config)
    except ConfigError as e:
        log.error("config: %s", e)
        return 2
    try:
        game = Game.from_pgn(args.pgn, player=config.player)
        ply = game.ply_of(args.move, config.player)
        game.mover(ply)
    except (OSError, ValueError) as e:
        log.error("input: %s", e)
        return 2
    with (
        Engine(config.engine) as engine,
        trace_file(config.traces, game, ply) as provider,
    ):
        try:
            agent = make_agent(config.llm, provider)
        except ValueError as e:
            log.error("%s", e)
            return 2
        chatter = explainer(
            agent,
            game,
            ply,
            engine,
            Maia(),
            shown,
            capabilities=[RetryStreamedAnswers(), ProcessEventStream(show_steps)],
        )
        try:
            asyncio.run(chat(chatter, game, ply))
        except AgentRunError as e:
            log.error("no explanation; errors:")
            for error in errors_of(e):
                log.error("  %s", error)
            return 1
    return 0


if __name__ == "__main__":
    load_dotenv()
    logging.basicConfig(level=logging.WARNING)
    raise SystemExit(main())
