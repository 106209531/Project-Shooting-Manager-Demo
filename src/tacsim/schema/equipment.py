"""Schemas for weapons, shields, and agent matchups (docs/formulas.md sections 5 and 8)."""

from __future__ import annotations

from typing import Annotated, Self

from pydantic import BaseModel, Field, model_validator

from tacsim.models.catalog import ALLOWED_OPS, STAT_UNITS, Op, RangeProfile, Stat, WeaponClass
from tacsim.schema.types import (
    STRICT_CONFIG,
    AgentId,
    DisplayName,
    NonNegativeInt,
    ShieldId,
    UnitInterval,
    WeaponId,
)

#: A logit modifier for equipment and matchups; kept small on purpose.
LogitValue = Annotated[float, Field(ge=-2.0, le=2.0)]

#: Price range per weapon class, in Scrip (docs/formulas.md section 5).
CLASS_PRICE_RANGES: dict[WeaponClass, tuple[int, int]] = {
    WeaponClass.SIDEARM: (0, 800),
    WeaponClass.SMG: (1100, 1600),
    WeaponClass.SHOTGUN: (850, 1850),
    WeaponClass.RIFLE: (2050, 2900),
    WeaponClass.SNIPER: (950, 4700),
    WeaponClass.MACHINE_GUN: (1600, 3200),
}


class WeaponSchema(BaseModel):
    model_config = STRICT_CONFIG

    id: WeaponId
    name: DisplayName
    weapon_class: WeaponClass
    price: NonNegativeInt
    strength: LogitValue
    range_profile: RangeProfile
    armor_penetration: UnitInterval
    default: bool = False

    @model_validator(mode="after")
    def _check(self) -> Self:
        low, high = CLASS_PRICE_RANGES[self.weapon_class]
        if not low <= self.price <= high:
            raise ValueError(f"a {self.weapon_class} costs {low} to {high} scrip, got {self.price}")
        if self.default and (self.weapon_class is not WeaponClass.SIDEARM or self.price != 0):
            raise ValueError("the default weapon must be a free sidearm")
        return self


class ShieldSchema(BaseModel):
    model_config = STRICT_CONFIG

    id: ShieldId
    name: DisplayName
    cost: NonNegativeInt
    protection: NonNegativeInt
    value: Annotated[float, Field(ge=0.0, le=1.0)]
    regenerates: bool = False


class MatchupPairSchema(BaseModel):
    """``agent`` gets ``value`` (logit) in duels against ``opponent``."""

    model_config = STRICT_CONFIG

    agent: AgentId
    opponent: AgentId
    value: LogitValue
    reason: Annotated[str, Field(min_length=1, max_length=120)]

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.agent == self.opponent:
            raise ValueError("an agent cannot have a matchup against itself")
        return self


class SynergySchema(BaseModel):
    """A bonus to a team stat when all listed agents are in the same composition."""

    model_config = STRICT_CONFIG

    agents: Annotated[list[AgentId], Field(min_length=2, max_length=3)]
    stat: Stat
    value: LogitValue
    reason: Annotated[str, Field(min_length=1, max_length=120)]

    @model_validator(mode="after")
    def _check(self) -> Self:
        if len(set(self.agents)) != len(self.agents):
            raise ValueError("synergy agents must be distinct")
        if ALLOWED_OPS[STAT_UNITS[self.stat]] is not Op.ADD:
            raise ValueError(f"synergies can only use additive stats, not '{self.stat}'")
        return self


class AgentMatchupsSchema(BaseModel):
    model_config = STRICT_CONFIG

    pairs: list[MatchupPairSchema]
    synergies: list[SynergySchema]

    @model_validator(mode="after")
    def _check(self) -> Self:
        keys = [(pair.agent, pair.opponent) for pair in self.pairs]
        if len(set(keys)) != len(keys):
            raise ValueError("each (agent, opponent) pair may appear only once")
        return self
