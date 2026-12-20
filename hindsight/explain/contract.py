"""The explanation contract: the Draft the model answers with, and the Explanation built from it."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


Md = Annotated[
    str,
    Field(
        description=(
            "Markdown text. "
            "[label](move:SAN,SAN,...) links to the move at the end of that path of SAN moves from the position before the move explained. "
            "[label](move:@game:PLY) links to a move of the game; PLY 0 is White's first move. "
            "[label](sq:e4) links to a square of the board."
        )
    ),
]


class TextBlock(Part):
    """Prose for the reader."""

    type: Literal["text"]
    text: Md


class LineMove(Part):
    san: str = Field(description="The move in SAN.")


class LineBlock(Part):
    """A sequence of moves that the reader can play through on the board."""

    type: Literal["line"]
    id: str = Field(
        description="A name for the line, unique among the lines of the explanation."
    )
    label: str = Field(description="The name of the line that the reader sees.")
    moves: list[LineMove] = Field(
        min_length=1,
        description="The moves in order, from the position before the move explained.",
    )


Block = Annotated[TextBlock | LineBlock, Field(discriminator="type")]


class Section(Part):
    """One part of the explanation: a heading and the blocks under it."""

    id: str = Field(description="A name for the section, unique in the explanation.")
    heading: Md
    blocks: list[Block] = Field(
        min_length=1, description="What the section says, in reading order."
    )


class Draft(Part):
    """An explanation of one move of a chess game."""

    sections: list[Section] = Field(
        min_length=1, description="The parts of the explanation, in reading order."
    )

    @model_validator(mode="after")
    def unique_ids(self) -> Draft:
        sections = [s.id for s in self.sections]
        lines = [
            b.id for s in self.sections for b in s.blocks if isinstance(b, LineBlock)
        ]
        for what, ids in (("section", sections), ("line", lines)):
            twice = sorted({i for i in ids if ids.count(i) > 1})
            if twice:
                raise ValueError(
                    f"{what} ids must be unique in the explanation; repeated: {', '.join(twice)}"
                )
        return self


class By(Part):
    model: str
    engine: str
    depth: int


class Explanation(Draft):
    """One move in one position, explained."""

    v: Literal[1] = 1
    id: str
    game: str
    ply: int
    move: str
    side: Literal["player", "opponent"]
    by: By

    def dump(self) -> dict:
        """The contract JSON shape, in the contract's field order."""
        order = ("v", "id", "game", "ply", "move", "side", "sections", "by")
        data = self.model_dump(mode="json", exclude_unset=True)
        data["v"] = self.v
        return {k: data[k] for k in order}
