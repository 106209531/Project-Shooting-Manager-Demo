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
