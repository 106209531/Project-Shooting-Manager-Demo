"""Schema for ``data/tuning.json``: every balance constant and ruleset number.

Defaults are not set here on purpose: the data file is the single source of values.
See ``docs/formulas.md`` for the meaning of each field.
"""

from __future__ import annotations

import math
from typing import Annotated, Self

from pydantic import BaseModel, Field, model_validator

from tacsim.schema.types import STRICT_CONFIG, NonNegativeInt, PositiveFloat, Probability

PositiveInt = Annotated[int, Field(gt=0)]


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
