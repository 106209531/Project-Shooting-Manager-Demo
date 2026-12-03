"""Schemas for sponsors, random events, and name pools for world generation."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, Field, model_validator

from tacsim.models.catalog import Region
from tacsim.schema.types import (
    STRICT_CONFIG,
    DisplayName,
    EventId,
    NonNegativeInt,
    SnakeName,
    SponsorId,
    TournamentId,
)

# ------------------------------------------------------------------ sponsors


class SponsorTier(StrEnum):
    """Brand size, smallest to biggest (docs/management.md section 7)."""

    D = "D"
    C = "C"
    B = "B"
    A = "A"
    S = "S"


class SponsorClauseKind(StrEnum):
    PLACEMENT = "placement"  # bonus when placing at or above `threshold` in `event`
    REPUTATION = "reputation"  # bonus while reputation stays at or above `threshold`


class SponsorClauseSchema(BaseModel):
    model_config = STRICT_CONFIG

    kind: SponsorClauseKind
    threshold: Annotated[int, Field(ge=1, le=100)]
    event: TournamentId | None = None
    bonus: NonNegativeInt

    @model_validator(mode="after")
    def _check(self) -> Self:
        if (self.kind is SponsorClauseKind.PLACEMENT) != (self.event is not None):
            raise ValueError("placement clauses need an 'event'; other clauses must not have one")
        return self


class SponsorSchema(BaseModel):
    model_config = STRICT_CONFIG

    id: SponsorId
    name: DisplayName
    tier: SponsorTier
    min_reputation: Annotated[int, Field(ge=0, le=100)]
    base_per_month: NonNegativeInt
    duration_months: Annotated[int, Field(ge=1, le=36)]
    clauses: list[SponsorClauseSchema] = Field(default_factory=list[SponsorClauseSchema])


# ------------------------------------------------------------------ random events


class EventScope(StrEnum):
    PLAYER = "player"
    TEAM = "team"


class EventField(StrEnum):
    """State values that random events may read or change (milestone M7)."""

    MORALE = "morale"
    FATIGUE = "fatigue"
    FORM = "form"
    FUNDS = "funds"
    REPUTATION = "reputation"
    CHEMISTRY = "chemistry"
    AVAILABLE = "available"  # 1 = can play, 0 = cannot (injury, visa)


class Comparison(StrEnum):
    LT = "lt"
    LE = "le"
    GE = "ge"
    GT = "gt"
    EQ = "eq"


class EventConditionSchema(BaseModel):
    model_config = STRICT_CONFIG

    field: EventField
    comparison: Comparison
    value: float


class EventEffectSchema(BaseModel):
    model_config = STRICT_CONFIG

    field: EventField
    change: float
    duration_weeks: Annotated[int, Field(ge=0, le=52)] = 0  # 0 = permanent


class RandomEventSchema(BaseModel):
    model_config = STRICT_CONFIG

    id: EventId
    name: DisplayName
    scope: EventScope
    weight: Annotated[int, Field(ge=1, le=1000)]
    text_key: SnakeName
    conditions: list[EventConditionSchema] = Field(default_factory=list[EventConditionSchema])
    effects: Annotated[list[EventEffectSchema], Field(min_length=1)]


# ------------------------------------------------------------------ name pools

Syllable = Annotated[str, Field(pattern=r"^[a-z]{1,6}$")]
SyllableList = Annotated[list[Syllable], Field(min_length=3)]
Word = Annotated[str, Field(pattern=r"^[A-Z][A-Za-z]{1,15}$")]


class SyllablePoolSchema(BaseModel):
    """Names are built as start + (optional middle) + end."""

    model_config = STRICT_CONFIG

    starts: SyllableList
    middles: SyllableList
    ends: SyllableList


class RegionNamesSchema(BaseModel):
    model_config = STRICT_CONFIG

    nationalities: Annotated[
        dict[Annotated[str, Field(pattern=r"^[A-Z]{2}$")], Annotated[int, Field(ge=1)]],
        Field(min_length=1),
    ]
    given: SyllablePoolSchema
    family: SyllablePoolSchema


class TeamNamePartsSchema(BaseModel):
    model_config = STRICT_CONFIG

    prefixes: Annotated[list[Word], Field(min_length=12)]
    suffixes: Annotated[list[Word], Field(min_length=6)]


class NamePoolsSchema(BaseModel):
    model_config = STRICT_CONFIG

    version: Annotated[int, Field(ge=1)]
    regions: dict[Region, RegionNamesSchema]
    handles: SyllablePoolSchema
    team_names: TeamNamePartsSchema
    blocked_handles: list[Annotated[str, Field(pattern=r"^[a-z0-9]+$")]]
    blocked_words: list[Annotated[str, Field(pattern=r"^[a-z]+$")]]

    @model_validator(mode="after")
    def _check(self) -> Self:
        missing = [region.value for region in Region if region not in self.regions]
        if missing:
            raise ValueError(f"name pools are missing regions: {missing}")
        parts = [*self.team_names.prefixes, *self.team_names.suffixes]
        blocked = set(self.blocked_words)
        clashes = sorted(part for part in parts if part.lower() in blocked)
        if clashes:
            raise ValueError(f"team name parts use blocked words: {clashes}")
        return self
