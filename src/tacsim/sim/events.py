"""Structured match events. ``tacsim.ui`` turns them into text; logic never prints."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from tacsim.models.catalog import AttackPlan, BuyStrategy, DefenseSetup, Side
from tacsim.sim.engagement import Breakdown, EngagementKind


class RoundEndReason(StrEnum):
    ELIMINATION = "elimination"
    TIME = "time"
    DETONATION = "detonation"
    DISARM = "disarm"


@dataclass(frozen=True, slots=True)
class RoundStarted:
    number: int
    attack_team: str
    defense_team: str
    attack_strategy: BuyStrategy
    defense_strategy: BuyStrategy
    attack_plan: AttackPlan
    defense_setup: DefenseSetup


@dataclass(frozen=True, slots=True)
class HalfStarted:
    number: int  # 1, 2, or 3+ for overtime rounds
    overtime: bool


@dataclass(frozen=True, slots=True)
class TimeoutCalled:
    number: int  # the round about to be played
    team: str
    form_bonus: float  # added to each player's match form
    rounds: int  # how many rounds the boost lasts
    remaining: int  # timeouts the team has left on this map


@dataclass(frozen=True, slots=True)
class OrbCollected:
    elapsed: int
    player: str


@dataclass(frozen=True, slots=True)
class UltimateUsed:
    elapsed: int
    player: str
    agent: str
    ability: str


@dataclass(frozen=True, slots=True)
class Kill:
    elapsed: int
    kind: EngagementKind
    killer: str
    victim: str
    weapon: str
    win_probability: float  # the killer's chance to win this duel
    breakdown: Breakdown  # from the killer's point of view


@dataclass(frozen=True, slots=True)
class BeaconActivated:
    elapsed: int
    player: str


@dataclass(frozen=True, slots=True)
class DisarmAttempt:
    elapsed: int
    player: str
    contested: bool
    success: bool
    reached_checkpoint: bool


@dataclass(frozen=True, slots=True)
class RoundEnded:
    number: int
    winner_team: str
    winner_side: Side
    reason: RoundEndReason
    home_score: int
    away_score: int


@dataclass(frozen=True, slots=True)
class MatchEnded:
    winner_team: str
    home_score: int
    away_score: int
    overtime_rounds: int
    mvp: str


type MatchEvent = (
    HalfStarted
    | TimeoutCalled
    | RoundStarted
    | OrbCollected
    | UltimateUsed
    | Kill
    | BeaconActivated
    | DisarmAttempt
    | RoundEnded
    | MatchEnded
)
