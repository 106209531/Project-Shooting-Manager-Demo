"""Reusable annotated field types for data-file schemas."""

from __future__ import annotations

from typing import Annotated

from pydantic import AfterValidator, ConfigDict, Field

from tacsim.core.ids import IdPrefix, id_pattern
from tacsim.core.ratings import parse_rating, to_float

#: Shared config: unknown fields are errors and loaded data is immutable.
STRICT_CONFIG = ConfigDict(extra="forbid", frozen=True, strict=True)


def _check_rating(value: float) -> float:
    # parse_rating enforces range and at most 2 decimals; the float is returned
    # unchanged so the file representation stays as written.
    return to_float(parse_rating(value))


RatingValue = Annotated[
    float,
    Field(ge=0.0, le=20.0, description="Rating from 0.00 to 20.00 with at most 2 decimals"),
    AfterValidator(_check_rating),
]

Probability = Annotated[float, Field(ge=0.0, le=1.0)]
UnitInterval = Annotated[float, Field(ge=0.0, le=1.0)]
NonNegativeInt = Annotated[int, Field(ge=0)]
PositiveFloat = Annotated[float, Field(gt=0.0)]
SnakeName = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]

PlayerId = Annotated[str, Field(pattern=id_pattern(IdPrefix.PLAYER))]
TeamId = Annotated[str, Field(pattern=id_pattern(IdPrefix.TEAM))]
AgentId = Annotated[str, Field(pattern=id_pattern(IdPrefix.AGENT))]
MapId = Annotated[str, Field(pattern=id_pattern(IdPrefix.MAP))]
WeaponId = Annotated[str, Field(pattern=id_pattern(IdPrefix.WEAPON))]
ShieldId = Annotated[str, Field(pattern=id_pattern(IdPrefix.SHIELD))]
TournamentId = Annotated[str, Field(pattern=id_pattern(IdPrefix.TOURNAMENT))]
SponsorId = Annotated[str, Field(pattern=id_pattern(IdPrefix.SPONSOR))]
EventId = Annotated[str, Field(pattern=id_pattern(IdPrefix.EVENT))]
DisplayName = Annotated[str, Field(min_length=1, max_length=48)]
Week = Annotated[int, Field(ge=1, le=52)]
