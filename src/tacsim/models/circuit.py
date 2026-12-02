"""Runtime copy of the ZPC circuit (data/tournaments.json, docs/competition.md)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from tacsim.models.catalog import EventKind, StageFormat

CIRCUIT_POINTS_SOURCE = "circuit_points"


@dataclass(frozen=True, slots=True)
class StageDef:
    name: str
    format: StageFormat
    teams: int
    best_of: int
    finals_best_of: int
    groups: int
    advance: int
    byes: int


@dataclass(frozen=True, slots=True)
class QualificationDef:
    source: str  # an earlier event id, or CIRCUIT_POINTS_SOURCE
    places: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class EventDef:
    id: str
    name: str
    kind: EventKind
    first_week: int
    last_week: int
    teams: int
    stages: tuple[StageDef, ...]
    qualification: tuple[QualificationDef, ...]
    circuit_points: Mapping[int, int]
    attended_points: int
    prize_pool: int
    prize_split: tuple[int, ...]

    @property
    def regional(self) -> bool:
        return self.kind is EventKind.REGIONAL


@dataclass(frozen=True, slots=True)
class ReputationRules:
    regional_by_place: tuple[int, ...]
    regional_bottom_places: int
    regional_bottom_change: int
    international_by_place: tuple[int, ...]
    international_attended: int
    minimum: int
    maximum: int


@dataclass(frozen=True, slots=True)
class Circuit:
    code: str
    name: str
    events: tuple[EventDef, ...]  # in calendar order
    teams_per_region: int
    reputation: ReputationRules

    def event(self, event_id: str) -> EventDef:
        return next(event for event in self.events if event.id == event_id)
