"""Schema for ``data/tournaments.json``: the ZPC circuit and its 52-week calendar.

See ``docs/competition.md``.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

from tacsim.models.catalog import CalendarPhase, EventKind, StageFormat
from tacsim.schema.types import STRICT_CONFIG, DisplayName, NonNegativeInt, TournamentId, Week

REGION_COUNT = 4
WEEKS_PER_YEAR = 52
BestOf = Literal[1, 3, 5]
WeekRange = tuple[Week, Week]


def _check_range(weeks: WeekRange) -> None:
    if weeks[0] > weeks[1]:
        raise ValueError(f"week range {list(weeks)} starts after it ends")


class CircuitInfo(BaseModel):
    model_config = STRICT_CONFIG

    code: Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
    name: DisplayName


class CalendarEntry(BaseModel):
    model_config = STRICT_CONFIG

    weeks: WeekRange
    phase: CalendarPhase
    label: DisplayName
    event: TournamentId | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        _check_range(self.weeks)
        if (self.phase is CalendarPhase.EVENT) != (self.event is not None):
            raise ValueError("'event' is required for event weeks and forbidden otherwise")
        return self


class StageSchema(BaseModel):
    model_config = STRICT_CONFIG

    name: DisplayName
    format: StageFormat
    teams: Annotated[int, Field(ge=2, le=48)]
    best_of: BestOf
    finals_best_of: BestOf | None = None
    groups: Annotated[int, Field(ge=1, le=8)] | None = None
    advance: Annotated[int, Field(ge=1)] | None = None
    byes: NonNegativeInt = 0

    @model_validator(mode="after")
    def _check(self) -> Self:
        grouped = self.format in (StageFormat.ROUND_ROBIN_GROUPS, StageFormat.GSL_GROUPS)
        if grouped and (self.groups is None or self.teams % self.groups != 0):
            raise ValueError("group stages need 'groups' that divide 'teams' evenly")
        if self.advance is not None and self.advance >= self.teams:
            raise ValueError("'advance' must be fewer than the stage's teams")
        if self.byes >= self.teams:
            raise ValueError("'byes' must be fewer than the stage's teams")
        return self


class QualificationRule(BaseModel):
    """Where an event's teams come from, per region.

    ``source`` is an earlier event id, or ``"circuit_points"`` for the best remaining
    teams by Circuit Points. ``places`` lists the qualifying placements in ``source``.
    """

    model_config = STRICT_CONFIG

    source: TournamentId | Literal["circuit_points"]
    places: Annotated[list[Annotated[int, Field(ge=1, le=12)]], Field(min_length=1)]


class PrizeSchema(BaseModel):
    model_config = STRICT_CONFIG

    pool: NonNegativeInt
    split_percent: Annotated[list[Annotated[int, Field(ge=0, le=100)]], Field(min_length=1)]

    @model_validator(mode="after")
    def _check(self) -> Self:
        if sum(self.split_percent) != 100:
            raise ValueError(f"prize split must sum to 100, got {sum(self.split_percent)}")
        if any(b > a for a, b in zip(self.split_percent, self.split_percent[1:], strict=False)):
            raise ValueError("prize split must not increase with placement")
        return self


class EventSchema(BaseModel):
    model_config = STRICT_CONFIG

    id: TournamentId
    name: DisplayName
    kind: EventKind
    weeks: WeekRange
    teams: Annotated[int, Field(ge=2, le=48)]
    stages: Annotated[list[StageSchema], Field(min_length=1)]
    qualification: list[QualificationRule] = Field(default_factory=list[QualificationRule])
    circuit_points: dict[Annotated[int, Field(ge=1, le=16)], NonNegativeInt]
    attended_points: NonNegativeInt = 0
    prize: PrizeSchema

    @model_validator(mode="after")
    def _check(self) -> Self:
        _check_range(self.weeks)
        if self.kind is EventKind.REGIONAL:
            if self.qualification:
                raise ValueError("regional events take every team in the region")
        else:
            slots = sum(len(rule.places) for rule in self.qualification)
            if slots * REGION_COUNT != self.teams:
                raise ValueError(
                    f"{slots} slots per region x {REGION_COUNT} regions != {self.teams} teams"
                )
        for stage in self.stages:
            if stage.teams > self.teams:
                raise ValueError(f"stage '{stage.name}' has more teams than the event")
        return self


class ReputationSchema(BaseModel):
    """Reputation changes from event results (docs/competition.md section 5)."""

    model_config = STRICT_CONFIG

    regional_by_place: list[int]
    regional_bottom_places: NonNegativeInt
    regional_bottom_change: int
    international_by_place: list[int]
    international_attended: int
    minimum: Annotated[int, Field(ge=0, le=100)]
    maximum: Annotated[int, Field(ge=0, le=100)]


class TournamentsSchema(BaseModel):
    model_config = STRICT_CONFIG

    version: Annotated[int, Field(ge=1)]
    circuit: CircuitInfo
    teams_per_region: Annotated[int, Field(ge=2, le=16)]
    calendar: Annotated[list[CalendarEntry], Field(min_length=1)]
    roster_locks: list[Week]
    transfer_windows: list[WeekRange]
    events: Annotated[list[EventSchema], Field(min_length=1)]
    reputation: ReputationSchema

    @model_validator(mode="after")
    def _check(self) -> Self:
        self._check_calendar()
        self._check_events()
        for window in self.transfer_windows:
            _check_range(window)
        return self

    def _check_calendar(self) -> None:
        expected_start = 1
        for entry in self.calendar:
            if entry.weeks[0] != expected_start:
                raise ValueError(
                    f"calendar gap or overlap: expected week {expected_start}, "
                    f"got {list(entry.weeks)}"
                )
            expected_start = entry.weeks[1] + 1
        if expected_start != WEEKS_PER_YEAR + 1:
            raise ValueError(f"calendar must end at week {WEEKS_PER_YEAR}")

    def _check_events(self) -> None:
        events = {event.id: event for event in self.events}
        if len(events) != len(self.events):
            raise ValueError("event ids must be unique")
        for event in self.events:
            covered = [entry.weeks for entry in self.calendar if entry.event == event.id]
            if not covered or (covered[0][0], covered[-1][1]) != event.weeks:
                raise ValueError(f"calendar weeks for {event.id} do not match its 'weeks'")
            if event.kind is EventKind.REGIONAL and event.teams != self.teams_per_region:
                raise ValueError(f"{event.id} must have {self.teams_per_region} teams per region")
            for rule in event.qualification:
                if rule.source == "circuit_points":
                    continue
                source = events.get(rule.source)
                if source is None:
                    raise ValueError(f"{event.id} qualifies from unknown event {rule.source}")
                if source.weeks[1] >= event.weeks[0]:
                    raise ValueError(f"{event.id} qualifies from {rule.source}, which ends later")
        for entry in self.calendar:
            if entry.event is not None and entry.event not in events:
                raise ValueError(f"calendar references unknown event {entry.event}")
