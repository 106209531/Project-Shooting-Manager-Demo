"""What happens in each week of the manager's season, day by day, for the Schedule and
Home pages.

The career moves a week at a time; the schedule places each item on a day of that week
(0 is its first day, 6 its last) so the UI can lay weeks out on a calendar. Series are
shown on the sixth day, the match day.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from tacsim.career.opponent import next_opponent
from tacsim.career.season import (
    CONTRACT_DECISION_WEEK,
    CONTRACT_NOTICE_WEEK,
    FIRST_DAY,
    INTAKE_WEEK,
    LAST_DAY,
    MATCH_DAY,
    WAGE_INTERVAL,
    Career,
)
from tacsim.management.windows import SEASON_CLOSE_WEEK, WEEKS
from tacsim.models.circuit import EventDef


class ItemKind(StrEnum):
    EVENT_START = "event_start"
    EVENT_END = "event_end"
    MATCH = "match"  # a known opponent
    MATCH_DAY = "match_day"  # a likely match, opponent not known yet
    RESULT = "result"
    WINDOW_OPEN = "window_open"
    WINDOW_CLOSE = "window_close"
    WAGES = "wages"
    SUBSIDY = "subsidy"
    CONTRACT_NOTICE = "contract_notice"
    CONTRACTS = "contracts"
    SEASON_CLOSE = "season_close"
    INTAKE = "intake"
    SEASON_END = "season_end"


@dataclass(frozen=True, slots=True)
class ScheduleItem:
    kind: ItemKind
    day: int  # 0 = first day of the career week ... 6 = last day
    event_id: str = ""
    team_id: str = ""  # opponent for matches and results
    won: bool = False
    score: str = ""


def event_of_week(career: Career, week: int) -> EventDef | None:
    return career.event_at(week)


def _plays_in(career: Career, event: EventDef, season: int, week: int) -> bool:
    """Whether the manager's team can still play in ``event`` that week."""
    team_id = career.manager_team_id or ""
    world = career.world
    if season != world.season or week < world.week:
        return False
    runner = career.runner_for(event.id, team_id)
    if runner is not None:
        return runner.still_in(team_id)
    # an event that has not started yet: every club plays its regional events
    return world.week < event.first_week and event.regional


def week_items(career: Career, season: int, week: int) -> list[ScheduleItem]:
    """Everything on the manager's calendar in ``week`` of ``season``, by day."""
    world = career.world
    items: list[ScheduleItem] = []
    event = event_of_week(career, week)
    if event is not None:
        if week == event.first_week:
            items.append(ScheduleItem(ItemKind.EVENT_START, FIRST_DAY, event_id=event.id))
        if week == event.last_week:
            items.append(ScheduleItem(ItemKind.EVENT_END, LAST_DAY, event_id=event.id))
    results = [m for m in career.match_log if m.season == season and m.week == week]
    for entry in results:
        items.append(
            ScheduleItem(
                ItemKind.RESULT,
                MATCH_DAY,
                event_id=entry.event_id,
                team_id=entry.opponent,
                won=entry.won,
                score=entry.score,
            )
        )
    if event is not None and not results and _plays_in(career, event, season, week):
        opponent = next_opponent(career) if week == world.week else None
        if opponent is not None:
            items.append(
                ScheduleItem(ItemKind.MATCH, MATCH_DAY, event_id=event.id, team_id=opponent)
            )
        else:
            items.append(ScheduleItem(ItemKind.MATCH_DAY, MATCH_DAY, event_id=event.id))
    calendar = career.calendar
    if calendar.is_open(season, week):
        if week == 1 or not calendar.is_open(season, week - 1):
            items.append(ScheduleItem(ItemKind.WINDOW_OPEN, FIRST_DAY))
        if week == WEEKS or not calendar.is_open(season, week + 1):
            items.append(ScheduleItem(ItemKind.WINDOW_CLOSE, LAST_DAY))
    if week == 1:
        items.append(ScheduleItem(ItemKind.SUBSIDY, FIRST_DAY))
    if week % WAGE_INTERVAL == 0:
        items.append(ScheduleItem(ItemKind.WAGES, LAST_DAY))
    fixed = {
        CONTRACT_NOTICE_WEEK: (ItemKind.CONTRACT_NOTICE, FIRST_DAY),
        CONTRACT_DECISION_WEEK: (ItemKind.CONTRACTS, LAST_DAY),
        SEASON_CLOSE_WEEK: (ItemKind.SEASON_CLOSE, LAST_DAY),
        INTAKE_WEEK: (ItemKind.INTAKE, FIRST_DAY),
        WEEKS: (ItemKind.SEASON_END, LAST_DAY),
    }
    if week in fixed:
        kind, day = fixed[week]
        items.append(ScheduleItem(kind, day))
    return sorted(items, key=lambda item: (item.day, item.kind.value))


def upcoming(career: Career, weeks: int) -> list[tuple[int, ScheduleItem]]:
    """(week, item) for the current week and the next ``weeks - 1``, this season only."""
    world = career.world
    found: list[tuple[int, ScheduleItem]] = []
    for week in range(world.week, min(WEEKS, world.week + weeks - 1) + 1):
        found.extend((week, item) for item in week_items(career, world.season, week))
    return found
