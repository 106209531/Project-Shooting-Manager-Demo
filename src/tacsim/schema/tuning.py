"""Schema for ``data/tuning.json``: every balance constant and ruleset number.

Defaults are not set here on purpose: the data file is the single source of values.
See ``docs/formulas.md`` for the meaning of each field.
"""

from __future__ import annotations

import math
from typing import Annotated, Self

from pydantic import BaseModel, Field, model_validator

from tacsim.models.catalog import (
    AttackPlan,
    DefenseSetup,
    MapTag,
    RangeProfile,
    Role,
    Trait,
)
from tacsim.schema.types import STRICT_CONFIG, NonNegativeInt, PositiveFloat, Probability

PositiveInt = Annotated[int, Field(gt=0)]
Seconds = Annotated[float, Field(ge=0.0, le=100.0)]
SecondsRange = tuple[Seconds, Seconds]
RoleWeights = dict[Role, Annotated[int, Field(ge=1, le=1000)]]


def _check_seconds(name: str, value: SecondsRange) -> None:
    if value[0] > value[1]:
        raise ValueError(f"{name}: range {list(value)} starts after it ends")


def _check_roles(name: str, weights: RoleWeights) -> None:
    missing = [role.value for role in Role if role not in weights]
    if missing:
        raise ValueError(f"{name}: role_weights is missing {missing}")


class ProbabilityTuning(BaseModel):
    model_config = STRICT_CONFIG

    clamp_min: Probability
    clamp_max: Probability
    max_stat_total: PositiveFloat

    @model_validator(mode="after")
    def _check(self) -> Self:
        if not self.clamp_min < self.clamp_max:
            raise ValueError("clamp_min must be below clamp_max")
        return self


class SkillWeights(BaseModel):
    model_config = STRICT_CONFIG

    aim: Probability
    reflexes: Probability
    positioning: Probability
    game_sense: Probability

    @model_validator(mode="after")
    def _check_sum(self) -> Self:
        total = self.aim + self.reflexes + self.positioning + self.game_sense
        if not math.isclose(total, 1.0, abs_tol=1e-9):
            raise ValueError(f"skill weights must sum to 1, got {total}")
        return self


class EngagementTuning(BaseModel):
    model_config = STRICT_CONFIG

    k: PositiveFloat
    skill_weights: SkillWeights
    clutch_weight: Annotated[float, Field(ge=0.0)]
    trade_base: float
    info_duel_weight: Annotated[float, Field(ge=0.0)]


class ConditionTuning(BaseModel):
    model_config = STRICT_CONFIG

    form_weight: Annotated[float, Field(ge=0.0)]
    morale_weight: Annotated[float, Field(ge=0.0)]
    fatigue_weight: Annotated[float, Field(ge=0.0)]
    sigma_form: Annotated[float, Field(ge=0.0)]


class EffectScalingTuning(BaseModel):
    model_config = STRICT_CONFIG

    mastery_base: Annotated[float, Field(ge=0.0)]
    mastery_span: Annotated[float, Field(ge=0.0)]
    utility_base: Annotated[float, Field(ge=0.0)]
    utility_span: Annotated[float, Field(ge=0.0)]


class EconomyTuning(BaseModel):
    model_config = STRICT_CONFIG

    half_start: NonNegativeInt
    round_win: NonNegativeInt
    loss_streak: Annotated[list[NonNegativeInt], Field(min_length=1)]
    kill: NonNegativeInt
    beacon_activation: NonNegativeInt
    cap: PositiveInt
    overtime_scrip: NonNegativeInt

    @model_validator(mode="after")
    def _check(self) -> Self:
        if any(b < a for a, b in zip(self.loss_streak, self.loss_streak[1:], strict=False)):
            raise ValueError("loss_streak values must not decrease")
        if max(self.half_start, self.overtime_scrip, self.round_win) > self.cap:
            raise ValueError("no single payout may exceed the scrip cap")
        return self


class RoundTuning(BaseModel):
    model_config = STRICT_CONFIG

    round_clock_s: PositiveFloat
    plant_s: PositiveFloat
    beacon_timer_s: PositiveFloat
    disarm_s: PositiveFloat
    disarm_checkpoint_s: PositiveFloat

    @model_validator(mode="after")
    def _check(self) -> Self:
        if not self.disarm_checkpoint_s < self.disarm_s < self.beacon_timer_s:
            raise ValueError("need disarm_checkpoint_s < disarm_s < beacon_timer_s")
        return self


class MatchTuning(BaseModel):
    model_config = STRICT_CONFIG

    rounds_to_win: PositiveInt
    half_length: PositiveInt
    overtime_lead: PositiveInt
    max_overtime_rounds_guard: PositiveInt
    tactical_timeouts: NonNegativeInt
    overtime_timeouts: NonNegativeInt
    timeout_form_per_loss: Annotated[float, Field(ge=0.0)]
    timeout_max_losses: PositiveInt
    timeout_rounds: PositiveInt

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.half_length != self.rounds_to_win - 1:
            raise ValueError("half_length must equal rounds_to_win - 1")
        return self


class CarryOverTuning(BaseModel):
    model_config = STRICT_CONFIG

    shield_keep_chance: Probability
    pickup_chance: Probability


class UltimateTuning(BaseModel):
    model_config = STRICT_CONFIG

    per_kill: NonNegativeInt
    per_death: NonNegativeInt
    per_activation: NonNegativeInt
    per_disarm: NonNegativeInt
    per_orb: NonNegativeInt
    orbs_per_map: NonNegativeInt
    orb_capture_chance: Probability


class AttackPlanTuning(BaseModel):
    model_config = STRICT_CONFIG

    opening_time_s: SecondsRange
    engagement_time_s: SecondsRange
    role_weights: RoleWeights
    first_contact_edge: float
    info: float

    @model_validator(mode="after")
    def _check(self) -> Self:
        _check_seconds("opening_time_s", self.opening_time_s)
        _check_seconds("engagement_time_s", self.engagement_time_s)
        _check_roles("attack plan", self.role_weights)
        return self


class DefenseSetupTuning(BaseModel):
    model_config = STRICT_CONFIG

    role_weights: RoleWeights
    hold_edge: float
    info: float

    @model_validator(mode="after")
    def _check(self) -> Self:
        _check_roles("defense setup", self.role_weights)
        return self


class TacticsTuning(BaseModel):
    model_config = STRICT_CONFIG

    attack: dict[AttackPlan, AttackPlanTuning]
    defense: dict[DefenseSetup, DefenseSetupTuning]
    matrix: dict[AttackPlan, dict[DefenseSetup, float]]

    @model_validator(mode="after")
    def _check(self) -> Self:
        for plan in AttackPlan:
            if plan not in self.attack or plan not in self.matrix:
                raise ValueError(f"tactics: attack plan '{plan}' is not fully defined")
            missing = [setup.value for setup in DefenseSetup if setup not in self.matrix[plan]]
            if missing:
                raise ValueError(f"tactics.matrix.{plan}: missing setups {missing}")
        for setup in DefenseSetup:
            if setup not in self.defense:
                raise ValueError(f"tactics: defense setup '{setup}' is not defined")
        return self


class RoundFlowTuning(BaseModel):
    model_config = STRICT_CONFIG

    activation_base: float
    man_advantage: float
    trade_base_chance: float
    communication_weight: float
    trade_time_s: SecondsRange
    post_plant_time_s: SecondsRange
    disarm_base: float
    checkpoint_chance: Probability
    retake_delay_s: SecondsRange
    post_plant_base_edge: float
    defender_hold_duel_edge: float
    bias_duel_weight: Annotated[float, Field(ge=0.0)]
    tactic_duel_weight: Annotated[float, Field(ge=0.0)]  # tactic matrix also in pre fights
    opening_trait_percent: dict[Trait, Annotated[int, Field(ge=1, le=500)]]

    @model_validator(mode="after")
    def _check(self) -> Self:
        _check_seconds("trade_time_s", self.trade_time_s)
        _check_seconds("post_plant_time_s", self.post_plant_time_s)
        _check_seconds("retake_delay_s", self.retake_delay_s)
        return self


class LoadoutTuning(BaseModel):
    model_config = STRICT_CONFIG

    map_range_bonus: dict[MapTag, dict[RangeProfile, float]]


class BuyTuning(BaseModel):
    model_config = STRICT_CONFIG

    full_threshold: NonNegativeInt
    eco_threshold: NonNegativeInt
    half_budget: NonNegativeInt
    eco_budget: NonNegativeInt

    @model_validator(mode="after")
    def _check(self) -> Self:
        if not self.eco_threshold < self.full_threshold:
            raise ValueError("buy.eco_threshold must be below buy.full_threshold")
        return self


class UltimatePolicyTuning(BaseModel):
    model_config = STRICT_CONFIG

    use_on_full_buy: bool
    use_when_trailing_by: PositiveInt


class TuningSchema(BaseModel):
    model_config = STRICT_CONFIG

    version: PositiveInt
    probability: ProbabilityTuning
    engagement: EngagementTuning
    condition: ConditionTuning
    effect_scaling: EffectScalingTuning
    economy: EconomyTuning
    round: RoundTuning
    match: MatchTuning
    carry_over: CarryOverTuning
    ultimate: UltimateTuning
    ultimate_policy: UltimatePolicyTuning
    round_flow: RoundFlowTuning
    tactics: TacticsTuning
    loadout: LoadoutTuning
    buy: BuyTuning
