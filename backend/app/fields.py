"""What the owner may type into each field, for the dashboard's forms and for the owner's AI alike."""

from typing import Annotated, Literal

from pydantic import AfterValidator, Field, StringConstraints


def words(longest: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=longest)]


def _once(values: list[str]) -> list[str]:
    """Without repeating one, whatever the capital letters."""
    return list({value.lower(): value for value in reversed(values)}.values())[::-1]


def _half_hours(minutes: int) -> int:
    if minutes % 30:
        raise ValueError("Choose a multiple of 30 minutes, such as 60 or 90.")
    return minutes


Rupees = Annotated[int, Field(ge=0, le=10_000_000)]
Stock = Annotated[int, Field(ge=0, le=100_000)]
MoreStock = Annotated[int, Field(ge=-1000, le=1000)]
Minutes = Annotated[int, Field(ge=30, le=480), AfterValidator(_half_hours)]  # visits start on the half hour
Names = Annotated[list[words(60)], Field(max_length=20), AfterValidator(_once)]
Skill = Literal["ac", "geyser", "plumbing", "electrical"]
Skills = Annotated[list[Skill], Field(min_length=1), AfterValidator(_once)]
Areas = Annotated[list[words(60)], Field(min_length=1, max_length=30), AfterValidator(_once)]
