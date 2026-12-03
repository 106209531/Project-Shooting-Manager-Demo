"""Mutable match state for players and teams (one map)."""

from __future__ import annotations

from dataclasses import dataclass, field

from tacsim.models.catalog import Role, Side
from tacsim.models.runtime import Agent, Lineup, PlayerProfile, Shield, Weapon
from tacsim.sim.controller import TeamController


@dataclass(slots=True)
class PlayerStats:
    kills: int = 0
    deaths: int = 0
    first_kills: int = 0
    activations: int = 0
    disarms: int = 0


@dataclass(slots=True)
class PlayerState:
    profile: PlayerProfile
    agent: Agent
    mastery: int
    match_form: float
    is_sniper: bool
    weapon: Weapon
    shield: Shield
    scrip: int = 0
    basic_charges: int = 0
    ult_points: int = 0
    alive: bool = True
    stats: PlayerStats = field(default_factory=PlayerStats)

    @property
    def id(self) -> str:
        return self.profile.id

    @property
    def handle(self) -> str:
        return self.profile.handle

    @property
    def role(self) -> Role:
        """The role being played this map (the agent's role)."""
        return self.agent.role

    def rating(self, name: str) -> int:
        return self.profile.ratings[name]

    @property
    def ult_ready(self) -> bool:
        return self.ult_points >= self.agent.ultimate.ult_points

    def gain_ult(self, points: int) -> None:
        self.ult_points = min(self.agent.ultimate.ult_points, self.ult_points + points)


@dataclass(slots=True)
class TeamState:
    lineup: Lineup
    controller: TeamController
    players: list[PlayerState]
    side: Side
    score: int = 0
    loss_streak: int = 0
    timeouts_used: int = 0
    timeout_bonus: float = 0.0  # match-form boost currently applied to every player
    timeout_rounds_left: int = 0

    @property
    def id(self) -> str:
        return self.lineup.team.id

    @property
    def tag(self) -> str:
        return self.lineup.team.tag

    def alive(self) -> list[PlayerState]:
        return [player for player in self.players if player.alive]

    def average_scrip(self) -> int:
        return sum(player.scrip for player in self.players) // len(self.players)
