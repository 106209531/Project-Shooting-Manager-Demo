"""Runtime copy of data/rules.json (docs/management.md). Field names match the file."""

from __future__ import annotations

from collections.abc import Mapping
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


@dataclass(frozen=True, slots=True)
class TrainingPreset:
    name: str
    attributes: tuple[str, ...]
    practice: int
    rest: int
    stream: int


@dataclass(frozen=True, slots=True)
class TrainingRules:
    default_practice: int
    default_rest: int
    default_stream: int
    max_focus_attributes: int
    focus_bonus_percent: int
    unfocused_growth_percent: int
    practice_fatigue_per_10: int
    rest_morale_threshold: int
    stream_income_base: int
    stream_income_per_thousand_fans: int
    stream_fans_per_point: int
    presets: tuple[TrainingPreset, ...]


@dataclass(frozen=True, slots=True)
class StaffRules:
    slots: Mapping[str, int]
    start_roles: Mapping[str, int]
    free_pool: int
    yearly_newcomers: int
    age_min: int
    age_max: int
    retire_age: int
    main_skill_base: int
    main_skill_per_reputation_percent: int
    free_main_skill_mean: int
    skill_stddev: int
    other_skill_gap: int
    wage_base: int
    wage_per_point: int
    severance_months: int
    hire_reserve_months: int
    coach_bonus_at_100: int
    assistant_percent: int
    coach_bonus_cap: int
    scout_weeks: int
    scout_noise: int
    base_knowledge: int
    unknown_width: int
    analyst_knowledge_percent: int
    analyst_habit_noise_at_0: int
    analyst_condition_noise_at_0: int
    negotiation_markup_per_point_hundredths: int
    negotiation_noise_percent: int
    negotiation_fail_below: int
    negotiation_fail_per_point_hundredths: int
    talks_blocked_weeks: int
    veto_noise_per_point: int
    lineup_noise_per_point: int
    tactics_sharpness_per_point: int
    feedback_memory_rounds: int
    timeout_after_losses_at_0: int
    timeout_feedback_step: int
    ai_upgrade_gap: int


@dataclass(frozen=True, slots=True)
class EventRules:
    team_chance_percent: int
    player_reputation_fans: int
    chemistry_morale_percent: int
    team_reputation_min: int
    team_reputation_max: int


@dataclass(frozen=True, slots=True)
class BoardRules:
    start_confidence: int
    start_manager_reputation: int
    place_goal_by_rank: tuple[tuple[int, int], ...]
    place_goal_slack: int
    qualify_goal_min_reputation: int
    goal_weight: int
    event_points_per_place: int
    event_change_cap: int
    title_bonus: int
    qualified_bonus: int
    debt_monthly_penalty: int
    confidence_reversion_percent: int
    fire_threshold: int
    emergency_threshold: int
    bankrupt_limit: int
    budget_bonus_confidence: int
    budget_bonus_percent: int
    budget_cut_confidence: int
    budget_cut_percent: int
    reputation_per_goal: int
    reputation_per_title: int
    reputation_fired: int
    offers: int
    offer_reputation_margin: int
    new_club_confidence: int


@dataclass(frozen=True, slots=True)
class FinanceRules:
    league_subsidy_per_team: int
    league_reputation_start: Mapping[str, int]
    league_reputation_by_place: tuple[tuple[int, int], ...]
    league_reputation_reversion_percent: int
    league_reputation_min: int
    league_reputation_max: int
    stipend_support_bands: tuple[tuple[int, int], ...]
    operations_base: int
    operations_per_reputation: int
    debt_operations_percent: int
    travel_per_international_event: int
    qualification_bonus: Mapping[str, int]
    attendance_base: int
    attendance_per_thousand_fans: int
    arena_capacity: int
    attendance_noise_percent: int
    ticket_price_base_hundredths: int
    ticket_price_per_reputation_hundredths: int
    fans_per_reputation: int
    fans_per_series_win: int
    fans_per_series_loss: int
    fans_by_place: tuple[tuple[int, int], ...]
    fans_international_percent: int
    fans_monthly_decay_permille: int
    merch_per_thousand_fans: int
    sponsor_slots: int
    sponsor_value_percent: int
    sponsor_offer_chance_percent: int
    sponsor_offer_weeks: int
    request_base_percent: int
    request_per_reputation_point: int
    request_tier_step_percent: int
    request_min_percent: int
    request_max_percent: int
    request_cooldown_weeks: int
    requests_per_month: int
    shoot_chance_percent: int
    shoot_day_percent: int
    shoot_day_fatigue: int
    shoot_campaign_percent: int
    shoot_campaign_fatigue: int
    shoot_campaign_fans: int
    collection_months: int
    collection_base: int
    collection_per_thousand_fans: int
    wage_budget_percent: int
    wage_budget_floor: int
    wage_budget_headroom_percent: int
    transfer_budget_percent: int
    academy_budget: int
    reserve_months_warning: int
    wage_income_warning_percent: int
    club_value_per_fan: int
    rich_reserve_months: int
    rich_wage_headroom_percent: int
    rich_transfer_percent: int
    rich_renewal_premium_percent: int
    rich_surplus_upkeep_permille: int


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
    training: TrainingRules
    finance: FinanceRules
    staff: StaffRules
    events: EventRules
    board: BoardRules
