"""Schedule, Club, and Home pages: the data behind them and the pages themselves."""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path

import pytest
from textual.widgets import Button, DataTable, Select, Static

from tacsim.career.club import club_profile
from tacsim.career.persistence import career_from_data, career_to_data
from tacsim.career.schedule import MATCH_DAY, ItemKind, ScheduleItem, upcoming, week_items
from tacsim.career.season import Career
from tacsim.schema.loader import DataSet, validate_data_dir
from tacsim.ui.app import TacsimApp
from tacsim.ui.club_view import ClubView
from tacsim.ui.hub_screen import HubScreen
from tacsim.ui.schedule_view import ScheduleView, week_of, week_start
from tacsim.ui.sortable_table import SortableTable

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
MANAGER = "t_0012"


@pytest.fixture(scope="module")
def data() -> DataSet:
    return validate_data_dir(DATA_DIR).data


def kinds(items: list[ScheduleItem]) -> set[ItemKind]:
    return {item.kind for item in items}


def test_weeks_map_to_calendar_days() -> None:
    assert week_start(2027, 1) == date(2027, 1, 1)
    assert week_of(date(2027, 1, 7)) == 1
    assert week_of(date(2027, 1, 8)) == 2
    assert week_of(date(2027, 12, 31)) == 52


def test_schedule_items(data: DataSet) -> None:
    career = Career(data, 1, manager_team_id=MANAGER)
    season = career.world.season
    assert {ItemKind.SUBSIDY, ItemKind.WINDOW_OPEN} <= kinds(week_items(career, season, 1))
    assert ItemKind.WAGES in kinds(week_items(career, season, 4))
    opening = career.circuit_rules.events[0]
    first = week_items(career, season, opening.first_week)
    assert ItemKind.EVENT_START in kinds(first)
    assert ItemKind.MATCH_DAY in kinds(first)  # a regional event: the club will play
    assert ItemKind.SEASON_CLOSE in kinds(week_items(career, season, 41))
    # play until the first series: the result is on the calendar, on match day
    while not career.match_log:
        career.advance_week()
    entry = career.match_log[0]
    results = [i for i in week_items(career, season, entry.week) if i.kind is ItemKind.RESULT]
    assert results and results[0].day == MATCH_DAY and results[0].team_id == entry.opponent
    assert all(week >= career.world.week for week, _ in upcoming(career, 2))
    # the match log survives a save
    loaded = career_from_data(data, career_to_data(career))
    assert loaded.match_log == career.match_log


def test_club_profile_for_any_team(data: DataSet) -> None:
    career = Career(data, 2, manager_team_id=MANAGER)
    for team_id in sorted(career.world.teams)[:6]:
        profile = club_profile(career, team_id)
        assert 1 <= profile.place <= profile.teams
        assert len(profile.best) == 3
        assert set(profile.best) <= set(career.world.teams[team_id].senior)
        assert profile.head_coach != "-"
    career.summaries[-1].champions["tr_opening:EA"] = MANAGER
    assert club_profile(career, MANAGER).trophies == ((career.world.season, "tr_opening"),)


def test_schedule_club_and_home_pages(data: DataSet) -> None:
    asyncio.run(_pages(data))


async def _pages(data: DataSet) -> None:
    app = TacsimApp(data)
    async with app.run_test(size=(180, 55)) as pilot:
        await pilot.click("#start")
        await pilot.pause()
        hub = app.screen
        assert isinstance(hub, HubScreen)
        # Home: every panel has something
        for panel in ("home_next", "home_standings", "home_todo", "home_club", "home_coming"):
            assert str(hub.query_one(f"#{panel}", Static).render()).strip()
        # Schedule: a full month, every day, and [ / ] change the month
        hub.show_page("schedule")
        await pilot.pause()
        grid = hub.query_one("#sched_grid", DataTable)
        assert grid.row_count >= 4 and len(grid.columns) == 7
        view = hub.query_one(ScheduleView)
        assert view.month == 1
        cells = " ".join(
            str(grid.get_row_at(i)[d]) for i in range(grid.row_count) for d in range(7)
        )
        assert "League subsidy" in cells and "31" in cells
        await pilot.press("right_square_bracket")
        await pilot.pause()
        assert view.month == 2
        # Club: Enter on a rival in Competitions opens their club page and squad
        hub.show_page("competitions")
        await pilot.pause()
        table = hub.query_one("#cp_table", SortableTable)
        rival_row = next(
            i
            for i, row in enumerate(table.ordered_rows)
            if row.key.value != hub.career.manager_team_id
        )
        table.focus()
        table.move_cursor(row=rival_row)
        await pilot.press("enter")
        await pilot.pause()
        club = hub.query_one(ClubView)
        assert hub._page == "club"
        assert club.team_id == table.ordered_rows[rival_row].key.value
        roster = hub.query_one("#club_roster", SortableTable)
        team = hub.career.world.teams[club.team_id]
        assert roster.row_count == len(team.senior) + len(team.academy)
        assert team.name in str(hub.query_one("#club_profile", Static).render())
        hub.query_one("#club_mine", Button).press()
        await pilot.pause()
        assert str(hub.query_one("#club_select", Select).value) == hub.career.manager_team_id
