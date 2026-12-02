"""Mutable world state for a career: players, teams, contracts (docs/management.md).

Ratings are integer hundredths. A season is identified by its calendar year; every
contract ends at that season's close (week 41).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from tacsim.models.catalog import Region, Role, Trait

CORE_ATTRIBUTES = (
    "aim",
    "reflexes",
    "game_sense",
    "positioning",
    "utility",
    "clutch",
    "communication",
    "mentality",
    "consistency",
)


class ContractType(StrEnum):
    YOUTH = "youth"
    PRO = "pro"


class TrainingFocus(StrEnum):
    BALANCED = "balanced"
    MECHANICS = "mechanics"
    TACTICS = "tactics"
    TEAMWORK = "teamwork"
    REST = "rest"


#: Attributes that each training focus improves faster.
FOCUS_ATTRIBUTES: dict[TrainingFocus, tuple[str, ...]] = {
    TrainingFocus.BALANCED: (),
    TrainingFocus.MECHANICS: ("aim", "reflexes", "clutch"),
    TrainingFocus.TACTICS: ("game_sense", "positioning", "utility"),
    TrainingFocus.TEAMWORK: ("communication", "mentality", "consistency"),
    TrainingFocus.REST: (),
}


@dataclass(slots=True)
class Contract:
    type: ContractType
    team_id: str
    wage: int  # funds per month
    start_season: int
    end_season: int  # expires at week 41 of this season
    release_clause: int | None = None


@dataclass(slots=True)
class Stint:
    """A season a player spent at a team, with their age (for compensation)."""

    season: int
    team_id: str
    age: int


@dataclass(slots=True)
class PlayerRecord:
    id: str
    handle: str
    name: str
    nationality: str
    region: Region
    primary_role: Role
    secondary_role: Role | None
    age: int
    ratings: dict[str, int]
    hidden: dict[str, int]
    start_potential: int
    mastery: dict[str, int]
    traits: tuple[Trait, ...] = ()
    form: float = 0.0
    morale: int = 60
    fatigue: int = 0
    contract: Contract | None = None
    retired: bool = False
    last_move_window: str | None = None
    move_seasons: list[int] = field(default_factory=list[int])  # season of each team change
    history: list[Stint] = field(default_factory=list[Stint])
    potential_change_season: int = 0
    period_maps: int = 0
    period_rating_total: float = 0.0
    season_maps: int = 0

    @property
    def potential(self) -> int:
        return self.hidden["potential"]

    @potential.setter
    def potential(self, value: int) -> None:
        self.hidden["potential"] = value

    @property
    def average(self) -> int:
        """Average core rating in hundredths (rounded down)."""
        return sum(self.ratings[name] for name in CORE_ATTRIBUTES) // len(CORE_ATTRIBUTES)

    @property
    def team_id(self) -> str | None:
        return self.contract.team_id if self.contract else None


@dataclass(slots=True)
class TeamRecord:
    id: str
    name: str
    tag: str
    region: Region
    reputation: int
    funds: int
    roster: list[str]  # starters, in lineup order
    bench: list[str]
    academy: list[str] = field(default_factory=list[str])
    aggression: float = 0.5
    tempo: float = 0.5
    utility_reliance: float = 0.5
    training_focus: TrainingFocus = TrainingFocus.BALANCED

    @property
    def senior(self) -> list[str]:
        return [*self.roster, *self.bench]


@dataclass(slots=True)
class WorldState:
    seed: int
    season: int
    week: int
    players: dict[str, PlayerRecord]
    teams: dict[str, TeamRecord]
    starting_pool: int
    next_player_number: int
    news: list[str] = field(default_factory=list[str])

    def active_players(self) -> list[PlayerRecord]:
        return [self.players[key] for key in sorted(self.players) if not self.players[key].retired]

    def player(self, player_id: str) -> PlayerRecord:
        return self.players[player_id]

    def team(self, team_id: str) -> TeamRecord:
        return self.teams[team_id]
