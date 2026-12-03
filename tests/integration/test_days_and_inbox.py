"""Day-by-day play, the inbox, and pages that never scroll sideways."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest
from textual.widgets import Button, DataTable, Static, TabbedContent

from tacsim.career.inbox import classify, subject_of
from tacsim.career.persistence import career_from_data, career_to_data
from tacsim.career.season import MATCH_DAY, Career
from tacsim.models.inbox import Folder
from tacsim.save.world_io import world_to_data
from tacsim.schema.loader import DataSet, validate_data_dir
from tacsim.ui.app import TacsimApp
from tacsim.ui.hub_screen import NAV, HubScreen
from tacsim.ui.sortable_table import FitTable

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
MANAGER = "t_0012"


@pytest.fixture(scope="module")
def data() -> DataSet:
    return validate_data_dir(DATA_DIR).data


def test_seven_days_make_the_same_week(data: DataSet) -> None:
    weekly = Career(data, 4, manager_team_id=MANAGER)
    daily = Career(data, 4, manager_team_id=MANAGER)
    for _ in range(8):
        weekly.advance_week()
    for _ in range(8 * 7):
        daily.advance_day()
    assert (daily.world.week, daily.day) == (weekly.world.week, 0)
    assert world_to_data(daily.world) == world_to_data(weekly.world)


def test_match_day_and_saves_mid_week(data: DataSet) -> None:
    career = Career(data, 5, manager_team_id=MANAGER)
    first = career.circuit_rules.events[0].first_week
    while not (career.world.week == first and career.day == MATCH_DAY):
        assert not career.has_match_today()
        career.advance_day()
    assert career.has_match_today()
    loaded = career_from_data(data, career_to_data(career))
    assert (loaded.world.week, loaded.day) == (first, MATCH_DAY)
    assert [m.subject for m in loaded.inbox] == [m.subject for m in career.inbox]
    career.advance_day()  # the match is played (by the head coach, headless)
    assert career.match_log
    assert career.inbox[-1].folder in (Folder.MATCHES, Folder.FINANCES)


def test_messages_get_folders_and_subjects() -> None:
    assert classify("Signed sponsor Arclight: 9,000 per month") is Folder.FINANCES
    assert classify("Scout Nela Berg reported on Kai") is Folder.SCOUTING
    assert classify("ZPC Opening finished: you placed 3 of 12") is Folder.COMPETITIONS
    assert classify("Signed Kai (2 seasons)") is Folder.TRANSFERS
    assert subject_of("ZPC Opening: won 2-1 vs Brightwater") == "ZPC Opening"
    assert len(subject_of("x " * 80)) <= 60


async def wait_until_stopped(hub: HubScreen, pilot: Any) -> None:
    for _ in range(600):
        if not hub._playing:
            return
        await pilot.pause(0.05)
    raise AssertionError("the run did not stop")


def test_continue_stops_for_mail_and_match_day(data: DataSet) -> None:
    asyncio.run(_continue(data))


async def _continue(data: DataSet) -> None:
    app = TacsimApp(data)
    async with app.run_test(size=(160, 50)) as pilot:
        await pilot.click("#start")
        await pilot.pause()
        hub = app.screen
        assert isinstance(hub, HubScreen)
        career = hub.career
        first = career.circuit_rules.events[0].first_week
        while career.world.week < first:
            career.advance_day()
        for message in career.inbox:
            message.read = True
        hub.refresh_all()
        # continue: stops at the latest on match day, before the match is played
        for _ in range(10):
            await pilot.press("space")
            await wait_until_stopped(hub, pilot)
            if career.day == MATCH_DAY:
                break
        assert career.day == MATCH_DAY and career.has_match_today()
        assert not career.match_log
        assert "Match day" in str(hub.query_one("#message", Static).render())


def test_inbox_page(data: DataSet) -> None:
    asyncio.run(_inbox(data))


async def _inbox(data: DataSet) -> None:
    app = TacsimApp(data)
    async with app.run_test(size=(160, 50)) as pilot:
        await pilot.click("#start")
        await pilot.pause()
        hub = app.screen
        assert isinstance(hub, HubScreen)
        career = hub.career
        for _ in range(14):
            career.advance_day()
        hub.refresh_all()
        assert any(not m.read for m in career.inbox)
        hub.show_page("inbox")
        await pilot.pause()
        mail = hub.query_one("#mail_list", DataTable)
        assert mail.row_count == len(career.inbox)
        assert mail.row_count >= 1
        mail.focus()
        mail.move_cursor(row=mail.row_count - 1)
        await pilot.pause()
        key = str(mail.ordered_rows[mail.row_count - 1].key.value)
        message = next(m for m in career.inbox if str(m.id) == key)
        assert message.read
        assert message.subject in str(hub.query_one("#mail_reader", Static).render())
        hub.query_one("#mail_unread", Button).press()
        await pilot.pause()
        assert not message.read
        # a folder shows only its own messages
        folders = hub.query_one("#mail_folders", DataTable)
        row = next(
            i for i, r in enumerate(folders.ordered_rows) if r.key.value == Folder.FINANCES.value
        )
        folders.move_cursor(row=row)
        await pilot.pause()
        assert mail.row_count == sum(1 for m in career.inbox if m.folder is Folder.FINANCES)
        hub.query_one("#mail_delete", Button).press()
        await pilot.pause()
        hub.query_one("#mail_all_read", Button).press()
        await pilot.pause()
        assert all(m.read for m in career.inbox)


def test_no_page_scrolls_sideways(data: DataSet) -> None:
    asyncio.run(_widths(data))


async def _widths(data: DataSet) -> None:
    app = TacsimApp(data)
    async with app.run_test(size=(150, 45)) as pilot:
        await pilot.click("#start")
        await pilot.pause()
        hub = app.screen
        assert isinstance(hub, HubScreen)
        for _ in range(6):
            hub.career.advance_week()
        hub.refresh_all()
        tabs = {
            "finances": ("fin_overview", "fin_budgets", "fin_sponsors", "fin_brands"),
            "staff": ("staff_tab_mine", "staff_tab_market"),
            "competitions": ("comp_circuit", "comp_event"),
        }
        for page, _ in NAV:
            hub.show_page(page)
            await pilot.pause()
            panes = tabs.get(page, ("",))
            for pane in panes:
                if pane:
                    shown = [t for t in hub.query(TabbedContent) if t.display and t.region.width]
                    owner = shown[0]
                    owner.active = pane
                    await pilot.pause()
                for table in hub.query(FitTable):
                    if table.display and table.region.width:
                        assert table.max_scroll_x == 0, (page, pane, table.id)
