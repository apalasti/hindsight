"""The system prompt, the task text and the fix message for the model."""

import asyncio

import chess

from hindsight.explain.config import Config
from hindsight.explain.engine import Engine, Line, score_text
from hindsight.explain.facts import Facts, facts
from hindsight.explain.game import Game
from hindsight.explain.loop import Prompter

VOICE = """Voice:
- The reader is the Player: {audience}. Call them "you". Call the opponent by colour ("White" or "Black"). The task says which colour the Player had and who made the move explained.
- Plain English, short sentences, one idea each."""

FORMAT = """Output: exactly one JSON object and nothing else:
{{"sections": [Section, ...]}}
Section = {{"id": unique id, "heading": Md, "blocks": [Block, ...]}}
Block = {{"type": "text", "text": Md}} | {{"type": "line", "id": unique id, "label": text, "moves": [{{"san": SAN, "note": Md}}, ...]}}
Section ids are unique, and line ids are unique across the whole answer. "note" is optional.
A line starts from the explanation's position: its first move is made there (the move explained or another move for the side to move). Write each SAN exactly: "x" only on captures, "+" only on check, "#" only on mate.
{{"san": SAN, "weak": true}} marks a move you know is bad.
Stockfish checks every line move, for both sides, except a move marked weak and the moves at the start of a line that follow the game. A checked move that gives away too many win points (the limit is in the task) is an error.

Md is text that may hold links. Code checks every link:
- [label](move:SAN,SAN,...) is a path of moves from the explanation's position (BEFORE the move explained); the last SAN is the move meant. Example: [8.Bxg5](move:g5,Bxg5) is the reply Bxg5 after ...g5.
- [label](move:@game:PLY) is a move of the game; PLY is a number (0 = White's first move).
- [label](sq:e4) is a square; the label may be a phrase ("the c4 bishop").

Tools (both take a path of SAN moves from the explanation's position; [] = the position itself):
- engine_line(path): Stockfish's top {top_lines} lines at the end of the path.
- board_facts(path): material, attacked, undefended and pinned pieces, kings, checks and captures at the end of the path.
An illegal path returns an error with the legal moves."""


def numbered(board: chess.Board, san: str) -> str:
    """SAN of a move at board with its move number: 8.Bg3 or 7...b5."""
    return f"{board.fullmove_number}{'.' if board.turn == chess.WHITE else '...'}{san}"


def ascii_board(board: chess.Board) -> str:
    rows = []
    for rank in range(7, -1, -1):
        cells = (
            p.symbol() if (p := board.piece_at(chess.square(f, rank))) else "."
            for f in range(8)
        )
        rows.append(f"{rank + 1} " + " ".join(cells))
    rows.append("  a b c d e f g h   (upper case = White)")
    return "\n".join(rows)


def clock(seconds: float | None) -> str:
    if seconds is None:
        return "unknown"
    minutes, rest = divmod(seconds, 60)
    return f"{int(minutes)}:{rest:04.1f}"


def line_text(board: chess.Board, line: Line, plies: int) -> str:
    moves = [chess.Move.from_uci(u) for u in line.uci[:plies]]
    return f"{score_text(line)}: {board.variation_san(moves)}"


def render_facts(facts: Facts) -> str:
    """Facts as text."""
    rows = [f"{facts.turn.title()} to move."]
    if facts.checkmate:
        rows.append(f"{facts.turn.title()} is checkmated.")
    white, black = facts.material.get("white", 0), facts.material.get("black", 0)
    lead = (
        "level"
        if white == black
        else f"{'White' if white > black else 'Black'} is {abs(white - black)} ahead"
    )
    rows.append(f"Material: White {white}, Black {black} ({lead}).")
    rows.append("Attacked pieces (attackers are enemy pieces, defenders own pieces):")
    attacked = [p for p in facts.pieces if p.attackers]
    for p in attacked:
        bits = [f"attacked by {', '.join(p.attackers)}"]
        bits.append(
            f"defended by {', '.join(p.defenders)}" if p.defenders else "UNDEFENDED"
        )
        if p.piece in facts.pinned:
            bits.append("PINNED to its king")
        rows.append(f"  {p.color} {p.piece}: {'; '.join(bits)}")
    if not attacked:
        rows.append("  none")

    for color in ("white", "black"):
        idle = [
            p.piece
            for p in facts.pieces
            if p.color == color and not p.attackers and not p.defenders
        ]
        rows.append(
            f"Undefended {color} pieces not under attack: {', '.join(idle) or 'none'}"
        )
    other_pins = [p for p in facts.pinned if p not in {q.piece for q in attacked}]
    if other_pins:
        rows.append(f"Also pinned to their king: {', '.join(other_pins)}")
    rows.append("Kings:")
    for k in facts.kings:
        bits = [f"safe flight squares: {', '.join(k.flight_squares) or 'none'}"]
        if k.in_check:
            bits.insert(0, "IN CHECK")
        if k.attacked_neighbours:
            bits.append(
                f"enemy attacks squares next to it: {', '.join(k.attacked_neighbours)}"
            )
        rows.append(f"  {k.color} king on {k.square}: {'; '.join(bits)}")

    side = facts.turn.title()
    rows.append(f"{side} checks: {', '.join(facts.checks) or 'none'}")
    rows.append(f"{side} captures: {', '.join(facts.captures) or 'none'}")
    return "\n".join(rows)


def engine_lines(engine: Engine, board: chess.Board, config: Config) -> list[str]:
    """Stockfish's top lines at a board as text rows."""
    if board.is_game_over():
        return [f"  The game is over here ({board.result()})."]
    lines = engine.lines(board, config.top_lines)
    return [f"  {line_text(board, line, config.line_plies)}" for line in lines]


def header(game: Game, ply: int, reply: str | None) -> str:
    board = game.board(ply)
    san = game.played(ply)
    label = game.move_label(ply)
    color = game.color(ply).title()
    other = "Black" if color == "White" else "White"
    side = game.mover(ply)
    you = color if side == "player" else other
    who = "you" if side == "player" else color

    rows = [
        f"You (the Player) had {you}; the opponent had {'Black' if you == 'White' else 'White'}."
    ]
    last = (
        f" ({'you' if side == 'opponent' else other} just played {game.move_label(ply - 1)})"
        if ply
        else ""
    )
    rows.append(f"Position before {label}{last}; {color} to move. This is PLY {ply}.")
    rows += [f"FEN: {board.fen()}", ascii_board(board)]
    rows.append(
        f"Clocks: {color} {clock(game.clocks(ply))} after this move; {other} {clock(game.clocks(ply - 1)) if ply else 'unknown'} after its previous move."
    )
    rows.append(
        f"Move to explain: {label}, played by {who} ({color if side == 'player' else 'the opponent'}) in the game."
    )

    if reply is not None:
        after = game.play(ply, [san])
        rows.append(
            f"Link example: the reply {reply} to the move is [{numbered(after, reply)}](move:{san},{reply})."
        )
    return "\n".join(rows)


def task_text(game: Game, engine: Engine, ply: int, config: Config) -> str:
    """Header, facts and Stockfish's lines at the position, the move's drop, and the replies to it."""
    board = game.board(ply)
    san = game.played(ply)
    label = game.move_label(ply)
    color = game.color(ply).title()
    other = "Black" if color == "White" else "White"
    n = config.top_lines

    # The same MultiPV width as the shown lines, so the top choice is the first shown line.
    judgement = engine.judge(board, board.parse_san(san), n)
    after = game.play(ply, [san])
    replies = [] if after.is_game_over() else engine.lines(after, n)
    reply = replies[0].san[0] if replies else None
    rows = [
        header(game, ply, reply),
        "",
        "Board facts in this position (before the move):",
        render_facts(facts(board)),
        "",
        f"Stockfish's top {n} lines here (depth {config.depth}, score from White's view):",
        *engine_lines(engine, board, config),
        f"Compared with Stockfish's top choice {numbered(board, judgement.best)}, {label} gives away {judgement.drop} win points.",
        "",
    ]
    if after.is_game_over():
        rows.append("The game is over after this move.")
    else:
        rows.append(f"Stockfish's top {n} replies for {other} after {label}:")
        rows += [f"  {line_text(after, line, config.line_plies)}" for line in replies]

    rows += [
        "",
        "For any other position (after the move, after another move, along a line), call board_facts and engine_line with the path to it.",
        f"A checked line move that gives away more than {config.tol:g} win points is an error. Use at most {config.tool_calls_limit} tool calls.",
        "Write the JSON.",
    ]
    return "\n".join(rows)


class ExplainPrompter(Prompter):
    """Prompts for explaining the move at one ply of a game."""

    def __init__(self, game: Game, engine: Engine, ply: int, config: Config) -> None:
        self.game = game
        self.engine = engine
        self.ply = ply
        self.config = config

    async def system(self) -> str:
        """Voice, output format and tools."""
        voice = VOICE.format(audience=self.config.audience)
        form = FORMAT.format(top_lines=self.config.top_lines)
        return f"You write a chess explanation of one move of a game, as JSON.\n\n{voice}\n\n{form}"

    async def task(self) -> str:
        """Header, facts and Stockfish's lines at the position, the move's drop, and the replies to it."""
        return await asyncio.to_thread(
            task_text, self.game, self.engine, self.ply, self.config
        )

    async def fix(self, errors: list[str]) -> str:
        """Message that sends every check error back to the model."""
        return (
            "Code checks found these problems in your answer:\n- "
            + "\n- ".join(errors)
            + "\n\n"
            "Use engine_line and board_facts to check the positions the errors are about. "
            "Fix every problem: correct a false fact, or rewrite the clause so it no longer states it. "
            "Then return the whole corrected JSON object, and nothing else."
        )
