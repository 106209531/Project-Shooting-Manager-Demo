"""Schemas for content files: agents, maps, players, teams.

Field names and ranges follow README "Data Schemas" and ``docs/formulas.md``.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

from tacsim.models.catalog import (
    ALLOWED_OPS,
    STAT_UNITS,
    AbilityType,
    MapTag,
    Op,
    Phase,
    Region,
    Role,
    Stat,
    Target,
    Trait,
)
from tacsim.schema.types import (
    STRICT_CONFIG,
    AgentId,
    MapId,
    NonNegativeInt,
    PlayerId,
    Probability,
    RatingValue,
    SnakeName,
    TeamId,
    UnitInterval,
)

# ------------------------------------------------------------------ agents


class EffectSchema(BaseModel):
    model_config = STRICT_CONFIG

    stat: Stat
    op: Op
    value: float

    @model_validator(mode="after")
    def _check_op(self) -> Self:
        unit = STAT_UNITS[self.stat]
        if ALLOWED_OPS[unit] is not self.op:
            raise ValueError(
                f"stat '{self.stat}' ({unit} units) only allows op '{ALLOWED_OPS[unit]}'"
            )
        if self.op is Op.MUL and self.value <= 0:
            raise ValueError("a 'mul' effect needs a positive value")
        return self


class AbilitySchema(BaseModel):
    model_config = STRICT_CONFIG

    id: SnakeName
    type: AbilityType
    phase: Phase
    target: Target
    effects: Annotated[list[EffectSchema], Field(min_length=1)]
    cost: NonNegativeInt | None = None
    max_charges: Annotated[int, Field(ge=1, le=4)] | None = None
    free_charges_per_round: Annotated[int, Field(ge=1, le=2)] | None = None
    ult_points: Annotated[int, Field(ge=1, le=12)] | None = None

    @model_validator(mode="after")
    def _check_slot_fields(self) -> Self:
        bought = (self.cost is not None, self.max_charges is not None)
        if self.type is AbilityType.BASIC:
            if bought != (True, True):
                raise ValueError("a basic skill needs 'cost' and 'max_charges'")
            if self.free_charges_per_round is not None or self.ult_points is not None:
                raise ValueError("a basic skill cannot have free charges or ult_points")
        elif self.type is AbilityType.SIGNATURE:
            if self.free_charges_per_round is None:
                raise ValueError("a signature skill needs 'free_charges_per_round'")
            if bought not in ((True, True), (False, False)):
                raise ValueError("extra signature charges need both 'cost' and 'max_charges'")
            if self.ult_points is not None:
                raise ValueError("a signature skill cannot have ult_points")
        else:
            if self.ult_points is None:
                raise ValueError("an ultimate needs 'ult_points'")
            if bought != (False, False) or self.free_charges_per_round is not None:
                raise ValueError("an ultimate cannot be bought or have free charges")
        return self


class AgentSchema(BaseModel):
    """An agent: exactly 2 skills (one basic, one signature) and 1 ultimate."""

    model_config = STRICT_CONFIG

    id: AgentId
    name: Annotated[str, Field(min_length=1, max_length=32)]
    role: Role
    abilities: Annotated[list[AbilitySchema], Field(min_length=3, max_length=3)]

    @model_validator(mode="after")
    def _check_kit(self) -> Self:
        types = sorted(ability.type.value for ability in self.abilities)
        expected = sorted(member.value for member in AbilityType)
        if types != expected:
            raise ValueError("an agent needs exactly one basic, one signature, and one ultimate")
        ability_ids = [ability.id for ability in self.abilities]
        if len(set(ability_ids)) != len(ability_ids):
            raise ValueError("ability ids must be unique within an agent")
        return self


# ------------------------------------------------------------------ maps


class SiteProfileSchema(BaseModel):
    model_config = STRICT_CONFIG

    id: Literal["A", "B", "C"]
    openness: UnitInterval
    retake_difficulty: UnitInterval


class MapSchema(BaseModel):
    model_config = STRICT_CONFIG

    id: MapId
    name: Annotated[str, Field(min_length=1, max_length=32)]
    sites: Literal[2, 3]
    attacker_bias: Annotated[float, Field(ge=0.40, le=0.60)]
    tags: list[MapTag]
    role_affinity: dict[Role, float]
    agent_affinity: dict[AgentId, float] = Field(default_factory=dict[str, float])
    site_profiles: list[SiteProfileSchema]

    @model_validator(mode="after")
    def _check_map(self) -> Self:
        if len(set(self.tags)) != len(self.tags):
            raise ValueError("map tags must be unique")
        missing = [role.value for role in Role if role not in self.role_affinity]
        if missing:
            raise ValueError(f"role_affinity is missing roles: {missing}")
        site_ids = [site.id for site in self.site_profiles]
        expected = ["A", "B", "C"][: self.sites]
        if site_ids != expected:
            raise ValueError(f"site_profiles must be {expected} in order, got {site_ids}")
        return self


# ------------------------------------------------------------------ players


class AttributesSchema(BaseModel):
    model_config = STRICT_CONFIG

    aim: RatingValue
    reflexes: RatingValue
    game_sense: RatingValue
    positioning: RatingValue
    utility: RatingValue
    clutch: RatingValue
    communication: RatingValue
    mentality: RatingValue
    consistency: RatingValue


class HiddenAttributesSchema(BaseModel):
    model_config = STRICT_CONFIG

    potential: RatingValue
    injury_proneness: RatingValue
    professionalism: RatingValue
    ambition: RatingValue
    loyalty: RatingValue


class AgentMasterySchema(BaseModel):
    model_config = STRICT_CONFIG

    agent_id: AgentId
    mastery: RatingValue


class ContractSchema(BaseModel):
    model_config = STRICT_CONFIG

    team_id: TeamId
    wage: NonNegativeInt
    start: dt.date
    end: dt.date
    release_clause: NonNegativeInt | None = None

    @model_validator(mode="after")
    def _check_dates(self) -> Self:
        if self.end <= self.start:
            raise ValueError("contract end must be after start")
        return self


class PlayerSchema(BaseModel):
    model_config = STRICT_CONFIG

    id: PlayerId
    handle: Annotated[str, Field(min_length=1, max_length=24)]
    name: Annotated[str, Field(min_length=1, max_length=64)]
    age: Annotated[int, Field(ge=15, le=45)]
    nationality: Annotated[str, Field(pattern=r"^[A-Z]{2}$")]
    region: Region
    primary_role: Role
    secondary_role: Role | None = None
    attributes: AttributesSchema
    hidden: HiddenAttributesSchema
    agent_pool: Annotated[list[AgentMasterySchema], Field(min_length=1)]
    traits: list[Trait] = Field(default_factory=list[Trait])
    contract: ContractSchema | None = None

    @model_validator(mode="after")
    def _check_player(self) -> Self:
        agent_ids = [entry.agent_id for entry in self.agent_pool]
        if len(set(agent_ids)) != len(agent_ids):
            raise ValueError("agent_pool must not repeat an agent")
        if self.secondary_role is self.primary_role:
            raise ValueError("secondary_role must differ from primary_role")
        if len(set(self.traits)) != len(self.traits):
            raise ValueError("traits must not repeat")
        return self


# ------------------------------------------------------------------ teams


class PlaystyleSchema(BaseModel):
    model_config = STRICT_CONFIG

    aggression: Probability
    tempo: Probability
    utility_reliance: Probability


class TeamSchema(BaseModel):
    model_config = STRICT_CONFIG

    id: TeamId
    name: Annotated[str, Field(min_length=1, max_length=48)]
    tag: Annotated[str, Field(pattern=r"^[A-Z0-9]{2,4}$")]
    region: Region
    reputation: Annotated[int, Field(ge=0, le=100)]
    budget: int
    roster: Annotated[list[PlayerId], Field(min_length=5, max_length=5)]
    bench: Annotated[list[PlayerId], Field(max_length=4)] = Field(default_factory=list[str])
    playstyle: PlaystyleSchema

    @model_validator(mode="after")
    def _check_team(self) -> Self:
        everyone = [*self.roster, *self.bench]
        if len(set(everyone)) != len(everyone):
            raise ValueError("a player appears twice in roster/bench")
        return self
