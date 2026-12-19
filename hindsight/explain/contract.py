"""The explanation contract: what the loop returns."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TextBlock(Part):
    type: Literal["text"]
    text: str


class LineMove(Part):
    san: str
    note: str | None = None
    weak: bool = False


class LineBlock(Part):
    type: Literal["line"]
    id: str
    label: str
    moves: list[LineMove] = Field(min_length=1)


Block = Annotated[TextBlock | LineBlock, Field(discriminator="type")]


class Section(Part):
    id: str
    heading: str
    blocks: list[Block] = Field(min_length=1)


class Draft(Part):
    """The part of an explanation the model writes."""

    sections: list[Section] = Field(min_length=1)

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
