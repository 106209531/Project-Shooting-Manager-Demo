"""Closed enumerations shared by data files and the engine.

The stat catalog mirrors ``docs/formulas.md`` section 7. Adding a stat means updating
that document, this module, and the tests.
"""

from __future__ import annotations

from enum import StrEnum


class Region(StrEnum):
    NORTHERN_REACH = "NR"
    EASTERN_ARCHIPELAGO = "EA"
    SOUTHERN_SPRAWL = "SS"
    WESTERN_FEDERATION = "WF"


class Role(StrEnum):
    VANGUARD = "vanguard"
    WARDEN = "warden"
    SEEKER = "seeker"
    ANCHOR = "anchor"


class AbilityType(StrEnum):
    BASIC = "basic"
    SIGNATURE = "signature"
    ULTIMATE = "ultimate"


class Phase(StrEnum):
    PRE_ROUND = "pre_round"
    ENGAGEMENT = "engagement"
    EXECUTE = "execute"
    POST_PLANT = "post_plant"
    RETAKE = "retake"


class Target(StrEnum):
    SELF = "self"
    TEAM = "team"
    ENEMY = "enemy"


class Op(StrEnum):
    ADD = "add"
    MUL = "mul"


class StatUnit(StrEnum):
    LOGIT = "logit"
    SECONDS = "seconds"
    MULTIPLIER = "multiplier"


class Stat(StrEnum):
    DUEL_EDGE = "duel_edge"
    FIRST_CONTACT_EDGE = "first_contact_edge"
    TRADE_EDGE = "trade_edge"
    POST_PLANT_EDGE = "post_plant_edge"
    RETAKE_EDGE = "retake_edge"
    INFO = "info"
    EXECUTE_EDGE = "execute_edge"
    HOLD_EDGE = "hold_edge"
    DISARM_EDGE = "disarm_edge"
    TRADE_CHANCE = "trade_chance"
    TIME_DELAY = "time_delay"
    ABILITY_COST = "ability_cost"
    ULT_GAIN = "ult_gain"


STAT_UNITS: dict[Stat, StatUnit] = {
    Stat.DUEL_EDGE: StatUnit.LOGIT,
    Stat.FIRST_CONTACT_EDGE: StatUnit.LOGIT,
    Stat.TRADE_EDGE: StatUnit.LOGIT,
    Stat.POST_PLANT_EDGE: StatUnit.LOGIT,
    Stat.RETAKE_EDGE: StatUnit.LOGIT,
    Stat.INFO: StatUnit.LOGIT,
    Stat.EXECUTE_EDGE: StatUnit.LOGIT,
    Stat.HOLD_EDGE: StatUnit.LOGIT,
    Stat.DISARM_EDGE: StatUnit.LOGIT,
    Stat.TRADE_CHANCE: StatUnit.LOGIT,
    Stat.TIME_DELAY: StatUnit.SECONDS,
    Stat.ABILITY_COST: StatUnit.MULTIPLIER,
    Stat.ULT_GAIN: StatUnit.MULTIPLIER,
}

#: Which operation each stat unit allows (formulas.md section 7, "Operations").
ALLOWED_OPS: dict[StatUnit, Op] = {
    StatUnit.LOGIT: Op.ADD,
    StatUnit.SECONDS: Op.ADD,
    StatUnit.MULTIPLIER: Op.MUL,
}


class MapTag(StrEnum):
    TIGHT = "tight"
    OPEN = "open"
    VERTICAL = "vertical"
    LONG_RANGE = "long_range"


class Trait(StrEnum):
    """Player personality and playstyle tags."""

    ENTRY_FRAGGER = "entry_fragger"
    CLUTCH_MASTER = "clutch_master"
    TILT_PRONE = "tilt_prone"
    LEADER = "leader"
    LURKER = "lurker"
    SUPPORT_PLAYER = "support_player"
    BIG_GAME = "big_game"
    STREAKY = "streaky"
    MENTOR = "mentor"
    FLEX = "flex"


class WeaponClass(StrEnum):
    SIDEARM = "sidearm"
    SMG = "smg"
    SHOTGUN = "shotgun"
    RIFLE = "rifle"
    SNIPER = "sniper"
    MACHINE_GUN = "machine_gun"


class RangeProfile(StrEnum):
    CLOSE = "close"
    MID = "mid"
    LONG = "long"


class EventKind(StrEnum):
    """Tournament tiers in the ZPC circuit (docs/competition.md)."""

    REGIONAL = "regional"
    INTERNATIONAL = "international"
    WORLD = "world"


class StageFormat(StrEnum):
    DOUBLE_ELIMINATION = "double_elimination"
    ROUND_ROBIN_GROUPS = "round_robin_groups"
    SWISS = "swiss"
    GSL_GROUPS = "gsl_groups"


class Side(StrEnum):
    ATTACK = "attack"
    DEFENSE = "defense"

    @property
    def other(self) -> Side:
        return Side.DEFENSE if self is Side.ATTACK else Side.ATTACK


class AttackPlan(StrEnum):
    RUSH = "rush"
    DEFAULT = "default"
    SPLIT = "split"
    SLOW = "slow"
    FAKE = "fake"


class DefenseSetup(StrEnum):
    STACK = "stack"
    BALANCED = "balanced"
    AGGRESSIVE = "aggressive"
    RETAKE = "retake"


class BuyStrategy(StrEnum):
    PISTOL = "pistol"
    ECO = "eco"
    HALF = "half"
    FORCE = "force"
    FULL = "full"


class CalendarPhase(StrEnum):
    PRESEASON = "preseason"
    EVENT = "event"
    TRAVEL = "travel"
    TRANSFER_WINDOW = "transfer_window"
    SEASON_CLOSE = "season_close"
    OFFSEASON = "offseason"
