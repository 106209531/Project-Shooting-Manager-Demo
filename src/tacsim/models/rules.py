"""Runtime copy of data/rules.json (docs/management.md). Field names match the file."""

from __future__ import annotations

from dataclasses import dataclass


def band_value[T](bands: tuple[tuple[int, T], ...], age: int) -> T:
    """Return the value of the first band whose upper age bound is >= ``age``."""
    for upper, value in bands:
        if age <= upper:
            return value
    return bands[-1][1]


@dataclass(frozen=True, slots=True)
class AgeRules:
    youth_min: int
    youth_max: int
    pro_min: int


@dataclass(frozen=True, slots=True)
class ContractRules:
    pro_min_seasons: int
    pro_max_seasons: int
    youth_max_seasons: int
    youth_stipend: tuple[int, ...]
    pre_contract_week: int
    termination_min_percent: int
    release_clause_months: int


@dataclass(frozen=True, slots=True)
class RosterRules:
    starters: int
    max_substitutes: int
    academy_max: int

    @property
    def senior_max(self) -> int:
        return self.starters + self.max_substitutes


@dataclass(frozen=True, slots=True)
class TransferRules:
    max_teams_per_season: int
    training_compensation_per_season: int
    training_compensation_cap: int
    training_compensation_max_age: int
    solidarity_percent: int
    solidarity_age_min: int
    solidarity_age_max: int


@dataclass(frozen=True, slots=True)
class RetirementRules:
    age_bands: tuple[tuple[int, int], ...]
    free_agent_bonus: int
    prospect_bonus: int
    low_rating_threshold: int
    low_rating_bonus: int
    high_ambition_threshold: int
    high_ambition_bonus: int


@dataclass(frozen=True, slots=True)
class YouthIntakeRules:
    delta_min: int
    delta_max: int
    guard_low_percent: int
    guard_high_percent: int
    region_min_players: int
    initial_prospects_per_region: int
    rating_mean: int
    rating_spread: int
    potential_mean: int
    potential_spread: int
    wonderkid_percent: int
    wonderkid_min_potential: int


@dataclass(frozen=True, slots=True)
class DevelopmentRules:
    weekly_growth_tenths: tuple[tuple[int, int], ...]
    headroom_full: int
    decline_heavy: tuple[str, ...]
    decline_light: tuple[str, ...]
    focus_bonus_percent: int
    rest_growth_percent: int
    mastery_per_map: int


@dataclass(frozen=True, slots=True)
class PotentialRules:
    min_maps: int
    expectation_slope: float
    gain_by_age: tuple[tuple[int, float], ...]
    per_period_cap: int
    per_season_cap: int
    lifetime_cap: int
    freeze_age: int
    training_drift_cap: int


@dataclass(frozen=True, slots=True)
class ConditionRules:
    form_rate: float
    form_weekly_decay_percent: int
    morale_win: int
    morale_loss: int
    morale_min: int
    morale_max: int
    morale_rest_point: int
    fatigue_per_map: int
    fatigue_weekly_recovery: int
    fatigue_rest_recovery: int


@dataclass(frozen=True, slots=True)
class Rules:
    ages: AgeRules
    contracts: ContractRules
    roster: RosterRules
    transfers: TransferRules
    retirement: RetirementRules
    youth_intake: YouthIntakeRules
    development: DevelopmentRules
    potential: PotentialRules
    condition: ConditionRules
