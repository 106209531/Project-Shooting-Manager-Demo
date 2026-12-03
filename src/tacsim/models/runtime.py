"""Immutable runtime data used by the simulation.

These are plain dataclasses built from validated data files by ``tacsim.schema.convert``.
The simulation never sees Pydantic models. Ratings are integer hundredths and times
are integer tenths of a second.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from tacsim.models.catalog import (
    AbilityType,
    AttackPlan,
    DefenseSetup,
    MapTag,
    Op,
    Phase,
    RangeProfile,
    Role,
    Stat,
    Target,
    Trait,
    WeaponClass,
)

# ----------------------------------------------------------------- content


@dataclass(frozen=True, slots=True)
class Effect:
    stat: Stat
    op: Op
    value: float


@dataclass(frozen=True, slots=True)
class Ability:
    id: str
    type: AbilityType
    phase: Phase
    target: Target
    effects: tuple[Effect, ...]
    cost: int = 0
    max_charges: int = 0
    free_charges: int = 0
    ult_points: int = 0


@dataclass(frozen=True, slots=True)
class Agent:
    id: str
    name: str
    role: Role
    basic: Ability
    signature: Ability
    ultimate: Ability


@dataclass(frozen=True, slots=True)
class GameMap:
    id: str
    name: str
    attacker_bias: float
    tags: tuple[MapTag, ...]
    role_affinity: Mapping[Role, float]
    agent_affinity: Mapping[str, float]


@dataclass(frozen=True, slots=True)
class Weapon:
    id: str
    name: str
    weapon_class: WeaponClass
    price: int
    strength: float
    range_profile: RangeProfile
    armor_penetration: float
    default: bool = False


@dataclass(frozen=True, slots=True)
class Shield:
    id: str
    name: str
    cost: int
    value: float


@dataclass(frozen=True, slots=True)
class Armory:
    """Weapons sorted by price (then id) and shields sorted by cost."""

    weapons: tuple[Weapon, ...]
    shields: tuple[Shield, ...]

    @property
    def default_weapon(self) -> Weapon:
        return next(weapon for weapon in self.weapons if weapon.default)

    @property
    def no_shield(self) -> Shield:
        return self.shields[0]


@dataclass(frozen=True, slots=True)
class Synergy:
    agents: tuple[str, ...]
    stat: Stat
    value: float


@dataclass(frozen=True, slots=True)
class Matchups:
    pairs: Mapping[tuple[str, str], float]
    synergies: tuple[Synergy, ...]

    def duel(self, agent: str, opponent: str) -> float:
        """matchup(A, B) = pair(A vs B) - pair(B vs A); see formulas.md section 8."""
        return self.pairs.get((agent, opponent), 0.0) - self.pairs.get((opponent, agent), 0.0)


# ----------------------------------------------------------------- people


@dataclass(frozen=True, slots=True)
class PlayerProfile:
    id: str
    handle: str
    primary_role: Role
    ratings: Mapping[str, int]
    mastery: Mapping[str, int]
    traits: tuple[Trait, ...] = ()
    morale: int = 70
    fatigue: int = 0
    form: float = 0.0


@dataclass(frozen=True, slots=True)
class TeamProfile:
    id: str
    name: str
    tag: str
    players: tuple[PlayerProfile, ...]
    aggression: float = 0.5
    tempo: float = 0.5
    utility_reliance: float = 0.5


@dataclass(frozen=True, slots=True)
class Lineup:
    """Five players with their agents for one map."""

    team: TeamProfile
    agents: Mapping[str, str]
    sniper_id: str | None = None


# ----------------------------------------------------------------- tuning


@dataclass(frozen=True, slots=True)
class AttackPlanConfig:
    opening_time: tuple[int, int]
    engagement_time: tuple[int, int]
    role_weights: Mapping[Role, int]
    first_contact_edge: float
    info: float


@dataclass(frozen=True, slots=True)
class DefenseSetupConfig:
    role_weights: Mapping[Role, int]
    hold_edge: float
    info: float


@dataclass(frozen=True, slots=True)
class SimConfig:
    """Every number the match engine reads (from data/tuning.json)."""

    # probability
    clamp_min: float
    clamp_max: float
    max_stat_total: float
    # engagement
    k: float
    w_aim: float
    w_react: float
    w_pos: float
    w_sense: float
    w_clutch: float
    trade_base: float
    info_duel_weight: float
    # condition
    w_form: float
    w_morale: float
    w_fatigue: float
    sigma_form: float
    # effect scaling
    mastery_base: float
    mastery_span: float
    utility_base: float
    utility_span: float
    # economy
    half_start: int
    round_win: int
    loss_streak: tuple[int, ...]
    kill_reward: int
    activation_reward: int
    scrip_cap: int
    overtime_scrip: int
    # round clock (tenths of a second)
    round_clock: int
    plant_time: int
    beacon_timer: int
    disarm_time: int
    disarm_checkpoint: int
    # match
    rounds_to_win: int
    half_length: int
    overtime_lead: int
    overtime_guard: int
    tactical_timeouts: int  # per team per map in regulation
    overtime_timeouts: int  # extra per team once overtime starts
    timeout_form_per_loss: float  # match-form boost per round of the current losing streak
    timeout_max_losses: int  # losing streak that gives the full boost
    timeout_rounds: int  # rounds the boost lasts
    # carry-over
    shield_keep_chance: float
    pickup_chance: float
    # ultimates
    ult_per_kill: int
    ult_per_death: int
    ult_per_activation: int
    ult_per_disarm: int
    ult_per_orb: int
    orbs_per_map: int
    orb_capture_chance: float
    ult_on_full_buy: bool
    ult_when_trailing_by: int
    # round flow
    activation_base: float
    man_advantage: float
    trade_base_chance: float
    communication_weight: float
    trade_time: tuple[int, int]
    post_plant_time: tuple[int, int]
    disarm_base: float
    checkpoint_chance: float
    retake_delay: tuple[int, int]
    post_plant_base_edge: float
    defender_hold_duel_edge: float
    bias_duel_weight: float
    tactic_duel_weight: float
    opening_trait_percent: Mapping[Trait, int]
    # tactics
    attack_plans: Mapping[AttackPlan, AttackPlanConfig]
    defense_setups: Mapping[DefenseSetup, DefenseSetupConfig]
    tactic_matrix: Mapping[tuple[AttackPlan, DefenseSetup], float]
    # loadout and buying
    map_range_bonus: Mapping[tuple[MapTag, RangeProfile], float]
    full_threshold: int
    eco_threshold: int
    half_budget: int
    eco_budget: int


@dataclass(frozen=True, slots=True)
class GameContent:
    """Everything static a match needs, bundled for convenience."""

    config: SimConfig
    agents: Mapping[str, Agent]
    maps: Mapping[str, GameMap]
    armory: Armory
    matchups: Matchups
