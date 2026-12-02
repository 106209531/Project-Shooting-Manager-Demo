"""Schema for ``data/rules.json``: management rules (docs/management.md)."""

from __future__ import annotations

from typing import Annotated, Self

from pydantic import BaseModel, Field, model_validator

from tacsim.schema.types import STRICT_CONFIG, NonNegativeInt

PositiveInt = Annotated[int, Field(gt=0)]
Percent = Annotated[int, Field(ge=0, le=100)]
AttributeName = Annotated[
    str,
    Field(
        pattern=r"^(aim|reflexes|game_sense|positioning|utility|clutch|communication|"
        r"mentality|consistency)$"
    ),
]


def _ascending_bands(name: str, bands: list[tuple[int, float]] | list[tuple[int, int]]) -> None:
    ages = [age for age, _ in bands]
    if ages != sorted(ages) or len(set(ages)) != len(ages):
        raise ValueError(f"{name}: age bands must be strictly ascending")
    if ages[-1] < 99:
        raise ValueError(f"{name}: the last band must cover every age (99)")


class AgeRules(BaseModel):
    model_config = STRICT_CONFIG
    youth_min: PositiveInt
    youth_max: PositiveInt
    pro_min: PositiveInt

    @model_validator(mode="after")
    def _check(self) -> Self:
        if not self.youth_min <= self.youth_max < self.pro_min:
            raise ValueError("need youth_min <= youth_max < pro_min")
        return self


class ContractRules(BaseModel):
    model_config = STRICT_CONFIG
    pro_min_seasons: PositiveInt
    pro_max_seasons: PositiveInt
    youth_max_seasons: PositiveInt
    youth_stipend: Annotated[list[NonNegativeInt], Field(min_length=1)]
    pre_contract_week: Annotated[int, Field(ge=1, le=52)]
    termination_min_percent: Percent
    release_clause_months: PositiveInt


class RosterRules(BaseModel):
    model_config = STRICT_CONFIG
    starters: PositiveInt
    max_substitutes: NonNegativeInt
    academy_max: NonNegativeInt


class TransferRules(BaseModel):
    model_config = STRICT_CONFIG
    max_teams_per_season: PositiveInt
    training_compensation_per_season: NonNegativeInt
    training_compensation_cap: NonNegativeInt
    training_compensation_max_age: PositiveInt
    solidarity_percent: Percent
    solidarity_age_min: PositiveInt
    solidarity_age_max: PositiveInt


class RetirementRules(BaseModel):
    model_config = STRICT_CONFIG
    age_bands: list[tuple[PositiveInt, Percent]]
    free_agent_bonus: int
    prospect_bonus: int
    low_rating_threshold: NonNegativeInt
    low_rating_bonus: int
    high_ambition_threshold: NonNegativeInt
    high_ambition_bonus: int

    @model_validator(mode="after")
    def _check(self) -> Self:
        _ascending_bands("retirement.age_bands", self.age_bands)
        return self


class YouthIntakeRules(BaseModel):
    model_config = STRICT_CONFIG
    delta_min: int
    delta_max: int
    guard_low_percent: Percent
    guard_high_percent: Annotated[int, Field(ge=100, le=200)]
    region_min_players: NonNegativeInt
    initial_prospects_per_region: NonNegativeInt
    rating_mean: Annotated[int, Field(ge=0, le=2000)]
    rating_spread: NonNegativeInt
    potential_mean: Annotated[int, Field(ge=0, le=2000)]
    potential_spread: NonNegativeInt
    wonderkid_percent: Percent
    wonderkid_min_potential: Annotated[int, Field(ge=0, le=2000)]

    @model_validator(mode="after")
    def _check(self) -> Self:
        if not self.delta_min <= 0 <= self.delta_max:
            raise ValueError("youth_intake: need delta_min <= 0 <= delta_max")
        return self


class DevelopmentRules(BaseModel):
    model_config = STRICT_CONFIG
    weekly_growth_tenths: list[tuple[PositiveInt, int]]
    headroom_full: PositiveInt
    decline_heavy: list[AttributeName]
    decline_light: list[AttributeName]
    focus_bonus_percent: Percent
    rest_growth_percent: Percent
    mastery_per_map: NonNegativeInt

    @model_validator(mode="after")
    def _check(self) -> Self:
        _ascending_bands("development.weekly_growth_tenths", self.weekly_growth_tenths)
        return self


class PotentialRules(BaseModel):
    model_config = STRICT_CONFIG
    min_maps: PositiveInt
    expectation_slope: Annotated[float, Field(ge=0.0)]
    gain_by_age: list[tuple[PositiveInt, Annotated[float, Field(ge=0.0)]]]
    per_period_cap: NonNegativeInt
    per_season_cap: NonNegativeInt
    lifetime_cap: NonNegativeInt
    freeze_age: PositiveInt
    training_drift_cap: NonNegativeInt

    @model_validator(mode="after")
    def _check(self) -> Self:
        _ascending_bands("potential.gain_by_age", self.gain_by_age)
        return self


class ConditionRules(BaseModel):
    model_config = STRICT_CONFIG
    form_rate: Annotated[float, Field(ge=0.0)]
    form_weekly_decay_percent: Percent
    morale_win: int
    morale_loss: int
    morale_min: Percent
    morale_max: Percent
    morale_rest_point: Percent
    fatigue_per_map: NonNegativeInt
    fatigue_weekly_recovery: NonNegativeInt
    fatigue_rest_recovery: NonNegativeInt


class RulesSchema(BaseModel):
    model_config = STRICT_CONFIG

    version: PositiveInt
    ages: AgeRules
    contracts: ContractRules
    roster: RosterRules
    transfers: TransferRules
    retirement: RetirementRules
    youth_intake: YouthIntakeRules
    development: DevelopmentRules
    potential: PotentialRules
    condition: ConditionRules
