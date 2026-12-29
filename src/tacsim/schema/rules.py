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


class FinanceRules(BaseModel):
    """Club finances (docs/management.md section 9). Money is in funds; months are the
    4-week wage periods."""

    model_config = STRICT_CONFIG
    league_subsidy_per_team: NonNegativeInt  # week 1, per team, at league reputation 50
    league_reputation_start: dict[
        Annotated[str, Field(pattern=r"^(NR|EA|SS|WF)$")], Annotated[int, Field(ge=0, le=100)]
    ]
    league_reputation_by_place: list[tuple[PositiveInt, NonNegativeInt]]
    league_reputation_reversion_percent: Percent  # yearly pull back toward 50
    league_reputation_min: Annotated[int, Field(ge=0, le=100)]
    league_reputation_max: Annotated[int, Field(ge=0, le=100)]
    stipend_support_bands: list[tuple[Annotated[int, Field(ge=0, le=100)], NonNegativeInt]]
    operations_base: NonNegativeInt  # per month
    operations_per_reputation: NonNegativeInt  # per month per reputation point
    debt_operations_percent: Percent  # operations cost while the club is in debt
    travel_per_international_event: NonNegativeInt
    qualification_bonus: dict[Annotated[str, Field(pattern=r"^tr_[a-z0-9_]+$")], NonNegativeInt]
    attendance_base: NonNegativeInt  # spectators at every regional series
    attendance_per_thousand_fans: NonNegativeInt  # + per 1,000 fans of both teams
    arena_capacity: PositiveInt
    attendance_noise_percent: Percent  # announced crowd varies by up to this much
    ticket_price_base_hundredths: NonNegativeInt  # 80 means 0.80 funds a ticket
    ticket_price_per_reputation_hundredths: NonNegativeInt  # x average reputation
    fans_per_reputation: NonNegativeInt  # starting fans
    fans_per_series_win: int
    fans_per_series_loss: int
    fans_by_place: list[tuple[PositiveInt, NonNegativeInt]]  # (place or better, fans)
    fans_international_percent: NonNegativeInt
    fans_monthly_decay_permille: Annotated[int, Field(ge=0, le=1000)]
    merch_per_thousand_fans: NonNegativeInt  # per month
    sponsor_slots: PositiveInt
    sponsor_value_percent: Annotated[int, Field(ge=0, le=500)]
    sponsor_offer_chance_percent: Percent  # per month, per free slot
    sponsor_offer_weeks: PositiveInt  # an offer to the manager expires after this
    request_base_percent: Percent  # chance a brand says yes at its minimum reputation
    request_per_reputation_point: NonNegativeInt  # + per point above the minimum
    request_tier_step_percent: NonNegativeInt  # - per tier above D
    request_min_percent: Percent
    request_max_percent: Percent
    request_cooldown_weeks: PositiveInt  # after a refusal, before asking that brand again
    requests_per_month: PositiveInt
    shoot_chance_percent: Percent  # per month, per sponsor
    shoot_day_percent: Annotated[int, Field(ge=0, le=500)]
    shoot_day_fatigue: NonNegativeInt
    shoot_campaign_percent: Annotated[int, Field(ge=0, le=500)]
    shoot_campaign_fatigue: NonNegativeInt
    shoot_campaign_fans: NonNegativeInt
    collection_months: PositiveInt
    collection_base: NonNegativeInt
    collection_per_thousand_fans: NonNegativeInt
    wage_budget_percent: Annotated[int, Field(ge=0, le=200)]
    wage_budget_floor: NonNegativeInt
    wage_budget_headroom_percent: Annotated[int, Field(ge=0, le=200)]  # over current wages
    transfer_budget_percent: Percent
    academy_budget: NonNegativeInt
    reserve_months_warning: NonNegativeInt
    wage_income_warning_percent: Annotated[int, Field(ge=0, le=200)]
    club_value_per_fan: NonNegativeInt
    rich_reserve_months: PositiveInt  # funds above this many months of costs are surplus
    rich_wage_headroom_percent: Annotated[int, Field(ge=0, le=300)]  # for rich clubs
    rich_transfer_percent: Percent  # share of the surplus added to the transfer budget
    rich_renewal_premium_percent: Annotated[int, Field(ge=0, le=200)]  # starters' raise
    rich_surplus_upkeep_permille: Annotated[
        int, Field(ge=0, le=1000)
    ]  # monthly scale upkeep per thousand of surplus funds

    @model_validator(mode="after")
    def _check(self) -> Self:
        _ascending_bands("finance.stipend_support_bands", self.stipend_support_bands)
        _ascending_bands("finance.fans_by_place", self.fans_by_place)
        _ascending_bands("finance.league_reputation_by_place", self.league_reputation_by_place)
        if sorted(self.league_reputation_start) != ["EA", "NR", "SS", "WF"]:
            raise ValueError("finance.league_reputation_start needs every region")
        if not self.league_reputation_min <= self.league_reputation_max:
            raise ValueError("finance: league_reputation_min must not exceed the max")
        if not self.request_min_percent <= self.request_max_percent:
            raise ValueError("finance: request_min_percent must not exceed the max")
        return self


class TrainingPreset(BaseModel):
    model_config = STRICT_CONFIG
    name: Annotated[str, Field(pattern=r"^[a-z_]+$")]
    attributes: list[AttributeName]
    practice: Percent
    rest: Percent
    stream: Percent

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.practice + self.rest + self.stream != 100:
            raise ValueError(f"training preset {self.name}: shares must add up to 100")
        if len(set(self.attributes)) != len(self.attributes):
            raise ValueError(f"training preset {self.name}: repeated attribute")
        return self


class TrainingRules(BaseModel):
    model_config = STRICT_CONFIG
    default_practice: Percent
    default_rest: Percent
    default_stream: Percent
    max_focus_attributes: PositiveInt
    focus_bonus_percent: Annotated[int, Field(ge=0, le=500)]  # extra growth, chosen attributes
    unfocused_growth_percent: Percent  # growth of the others while some are chosen
    practice_fatigue_per_10: NonNegativeInt  # weekly fatigue per 10 practice above default
    rest_morale_threshold: Percent  # rest share that gives +1 morale a week
    stream_income_base: NonNegativeInt  # weekly, per player at 100% stream
    stream_income_per_thousand_fans: NonNegativeInt
    stream_fans_per_point: NonNegativeInt  # weekly fans per stream point per player
    presets: list[TrainingPreset]

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.default_practice + self.default_rest + self.default_stream != 100:
            raise ValueError("training: default shares must add up to 100")
        if self.default_practice == 0 or self.default_rest == 0:
            raise ValueError("training: default practice and rest must be above 0")
        names = [preset.name for preset in self.presets]
        if not names or len(set(names)) != len(names):
            raise ValueError("training: presets need unique names")
        for preset in self.presets:
            if len(preset.attributes) > self.max_focus_attributes:
                raise ValueError(f"training preset {preset.name}: too many attributes")
        return self


RoleName = Annotated[str, Field(pattern=r"^(head_coach|coach|analyst|scout)$")]


class StaffRules(BaseModel):
    model_config = STRICT_CONFIG
    slots: dict[RoleName, NonNegativeInt]  # most staff a club may have in each role
    start_roles: dict[RoleName, NonNegativeInt]  # staff every club starts with
    free_pool: NonNegativeInt  # staff without a club at the start
    yearly_newcomers: NonNegativeInt  # new free staff each season
    age_min: PositiveInt
    age_max: PositiveInt
    retire_age: PositiveInt
    main_skill_base: Percent  # mean of a club's staff in their role, plus...
    main_skill_per_reputation_percent: Percent  # ...this share of the club's reputation
    free_main_skill_mean: Percent
    skill_stddev: NonNegativeInt
    other_skill_gap: NonNegativeInt  # skills outside the role are this much lower
    wage_base: NonNegativeInt  # per month
    wage_per_point: NonNegativeInt  # per month per point of role rating
    severance_months: NonNegativeInt  # paid when the club releases a staff member
    hire_reserve_months: NonNegativeInt  # funds must cover this many months of the wage
    coach_bonus_at_100: Percent  # extra growth in a group from a coach with skill 100
    assistant_percent: Percent  # each further coach adds this share of their bonus
    coach_bonus_cap: Percent
    scout_weeks: PositiveInt  # length of a scouting mission
    scout_noise: Percent  # knowledge from a mission varies by up to this much
    base_knowledge: Percent  # knowledge of unscouted players (0 = ±5.00 ranges)
    unknown_width: PositiveInt  # range width in hundredths at knowledge 0
    analyst_knowledge_percent: Percent  # opponent knowledge = power analysis x this
    analyst_habit_noise_at_0: Percent  # error in reported habits at power analysis 0
    analyst_condition_noise_at_0: Percent  # error in reported form/morale/fatigue
    negotiation_markup_per_point_hundredths: NonNegativeInt  # (50 - skill) x this
    negotiation_noise_percent: Percent
    negotiation_fail_below: Percent  # talks can collapse below this negotiation skill
    negotiation_fail_per_point_hundredths: NonNegativeInt
    talks_blocked_weeks: NonNegativeInt
    veto_noise_per_point: NonNegativeInt  # extra veto noise per missing veto/pick point
    lineup_noise_per_point: NonNegativeInt  # agent pick noise per missing veto/pick point
    tactics_sharpness_per_point: NonNegativeInt  # how strongly tactics follow the best plan
    feedback_memory_rounds: PositiveInt  # rounds of the opponent the head coach reads
    timeout_after_losses_at_0: PositiveInt  # losses in a row before a delegated timeout
    timeout_feedback_step: PositiveInt  # one loss fewer per this many feedback points
    ai_upgrade_gap: NonNegativeInt  # rich AI clubs replace staff this much worse than a free one

    @model_validator(mode="after")
    def _check(self) -> Self:
        roles = ["analyst", "coach", "head_coach", "scout"]
        if sorted(self.slots) != roles or sorted(self.start_roles) != roles:
            raise ValueError("staff: slots and start_roles need every role")
        for role, count in self.start_roles.items():
            if count > self.slots[role]:
                raise ValueError(f"staff: start_roles.{role} exceeds its slots")
        if not self.age_min <= self.age_max < self.retire_age:
            raise ValueError("staff: need age_min <= age_max < retire_age")
        return self


class EventRules(BaseModel):
    model_config = STRICT_CONFIG
    team_chance_percent: Percent  # chance per team per week that something happens
    player_reputation_fans: NonNegativeInt  # club fans per point of a player's reputation
    chemistry_morale_percent: Percent  # team chemistry changes morale by this share
    team_reputation_min: Annotated[int, Field(ge=0, le=100)]
    team_reputation_max: Annotated[int, Field(ge=0, le=100)]


class BoardRules(BaseModel):
    model_config = STRICT_CONFIG
    start_confidence: Percent
    start_manager_reputation: Percent
    place_goal_by_rank: list[tuple[PositiveInt, PositiveInt]]  # (reputation rank or better, place)
    place_goal_slack: NonNegativeInt  # places of slack below the expected place
    qualify_goal_min_reputation: Percent  # clubs this big must reach an international event
    goal_weight: NonNegativeInt  # confidence won or lost per goal at the season review
    event_points_per_place: NonNegativeInt  # per place above or below the expected place
    event_change_cap: NonNegativeInt
    title_bonus: NonNegativeInt
    qualified_bonus: NonNegativeInt
    debt_monthly_penalty: NonNegativeInt
    confidence_reversion_percent: Percent  # pull back toward the start at each season start
    fire_threshold: Percent  # at the season review
    emergency_threshold: Percent  # any time
    bankrupt_limit: int  # funds below this at a month close mean dismissal
    budget_bonus_confidence: Percent
    budget_bonus_percent: Percent
    budget_cut_confidence: Percent
    budget_cut_percent: Percent
    reputation_per_goal: NonNegativeInt
    reputation_per_title: NonNegativeInt
    reputation_fired: int
    offers: PositiveInt
    offer_reputation_margin: NonNegativeInt  # clubs up to this much above the manager
    new_club_confidence: Percent

    @model_validator(mode="after")
    def _check(self) -> Self:
        ranks = [rank for rank, _ in self.place_goal_by_rank]
        if ranks != sorted(ranks) or ranks[-1] < 12:
            raise ValueError("board.place_goal_by_rank must ascend and cover rank 12")
        if self.emergency_threshold > self.fire_threshold:
            raise ValueError("board: emergency_threshold must not exceed fire_threshold")
        return self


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
    training: TrainingRules
    finance: FinanceRules
    staff: StaffRules
    events: EventRules
    board: BoardRules
