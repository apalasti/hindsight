"""The feedback endpoint's data: one comment appended to a game folder."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, StringConstraints


class FeedbackIn(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    ply: int | None
    explanation: str | None


def append_feedback(folder: Path, body: FeedbackIn) -> None:
    """Append one line to feedback.jsonl."""
    record = {
        "at": datetime.now(UTC).isoformat(),
        "text": body.text,
        "ply": body.ply,
        "explanation": body.explanation,
    }
    with (folder / "feedback.jsonl").open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")
