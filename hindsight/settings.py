"""Base class and field types for config sections."""

from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


def _whole(value: Any) -> Any:
    # pydantic's lax mode would take True as 1 and 2.0 as 2
    if isinstance(value, (bool, float)):
        raise ValueError("want a whole number")  # noqa: TRY004
    return value


Int = Annotated[int, BeforeValidator(_whole)]
