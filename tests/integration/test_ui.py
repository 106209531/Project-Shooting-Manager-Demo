"""Headless UI tests with Textual's pilot."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, cast

import pytest
from textual.app import App
from textual.widgets import (
    Button,
    DataTable,
    Input,
    RichLog,
    Select,
    SelectionList,
    Static,
    TabbedContent,
)

from tacsim.ai.series import SeriesResult
from tacsim.career import manager
from tacsim.career.season import Career, SeriesTask
from tacsim.management import finance as money
from tacsim.management.contracts import RuleViolationError, sign_pro
from tacsim.models.catalog import Region
from tacsim.models.staff import StaffRole
from tacsim.schema.loader import DataSet, validate_data_dir
from tacsim.sim.match import MatchRunner
from tacsim.ui import paths, strings
from tacsim.ui.app import StartScreen, TacsimApp
from tacsim.ui.budget_bar import BudgetBar
from tacsim.ui.hub_screen import HubScreen
from tacsim.ui.keys import HelpScreen
from tacsim.ui.series_screen import SeriesScreen
from tacsim.ui.sortable_table import FitTable, SortableTable, sort_value
from tacsim.ui.split_bar import SplitBar

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture(scope="module")
def data() -> DataSet:
    return validate_data_dir(DATA_DIR).data


def test_start_career_and_advance_a_week(data: DataSet) -> None:
    asyncio.run(_start_and_advance(data))


async def _start_and_advance(data: DataSet) -> None:
    app = TacsimApp(data)
    async with app.run_test(size=(160, 50)) as pilot:
        assert isinstance(app.screen, StartScreen)
        assert app.screen.query_one("#teams", DataTable).row_count == 48
        await pilot.click("#start")
        await pilot.pause()
        assert isinstance(app.screen, HubScreen)
        hub = app.screen
        assert hub.career.manager_team_id is not None
        status = str(hub.query_one("#status", Static).render())
        assert "Week 1" in status and "Fri 01 Jan" in status
        # n plays one day
        await pilot.press("n")
        await wait_until_stopped(hub, pilot)
        assert (hub.career.world.week, hub.career.day) == (1, 1)
        assert "Sat 02 Jan" in str(hub.query_one("#status", Static).render())
        assert any(not m.read for m in hub.career.inbox)  # the league subsidy letter
        # space continues day by day and stops for new mail or a match day
        await pilot.press("space")
        await wait_until_stopped(hub, pilot)
        assert (hub.career.world.week, hub.career.day) > (1, 1)
        message = str(hub.query_one("#message", Static).render())
        assert "inbox" in message or "Match" in message


async def wait_until_stopped(hub: HubScreen, pilot: Any) -> None:
    """Let the day-by-day run finish (it ticks on timers)."""
    for _ in range(400):
        if not hub._playing:
            return
        await pilot.pause(0.05)
    raise AssertionError("the run did not stop")


def first_manager_series(data: DataSet) -> tuple[Career, SeriesTask]:
    for team_id in ("t_0012", "t_0011", "t_0010"):  # low seeds play in Opening round 1
        career = Career(data, 3, manager_team_id=team_id)
        for _ in range(8):
            steps = career.week_steps()
            try:
                task = next(steps)
            except StopIteration:
                continue
            return career, task
    raise AssertionError("no manager series found")


class SeriesApp(App[None]):
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, career: Career, task: SeriesTask) -> None:
        super().__init__()
        self.career = career
        self.task_ = task
        self.result: SeriesResult | None = None

    def on_mount(self) -> None:
        self.push_screen(SeriesScreen(self.career, self.task_), self._done)

    def _done(self, result: SeriesResult | None) -> None:
        self.result = result


def test_play_a_series_per_round_and_per_half(data: DataSet) -> None:
    asyncio.run(_play_series(data))


async def _play_series(data: DataSet) -> None:
    career, task = first_manager_series(data)
    app = SeriesApp(career, task)
    async with app.run_test(size=(160, 50)) as pilot:
        screen = app.screen
        assert isinstance(screen, SeriesScreen)
        while not screen.series.veto_done:  # the manager makes every veto choice
            screen.query_one("#veto_confirm", Button).press()
            await pilot.pause()
        maps = 0
        while app.result is None:
            if screen.match is None:
                # swap the agents of the first two players
                first = screen.query_one("#agent_0", Select)
                second = screen.query_one("#agent_1", Select)
                first.value, second.value = second.value, first.value
                await pilot.pause()
                picks = screen._picks()
                screen.query_one("#start_map", Button).press()
                await pilot.pause()
                maps += 1
                match = cast(MatchRunner | None, screen.match)  # pyright narrowed it to None
                assert match is not None
                mine = match.team(screen.manager)
                assert {p.id: p.agent.id for p in mine.players} == picks
                # one round in per-round mode, then a timeout, then per-half for a half
                screen.query_one("#play_round", Button).press()
                await pilot.pause()
                left = match.timeouts_left(screen.manager)
                screen.query_one("#timeout", Button).press()
                await pilot.pause()
                assert match.timeouts_left(screen.manager) == left - 1
                screen.query_one("#mode", Select).value = "half"
                await pilot.pause()
                if screen.match is not None and not screen.match.done:
                    screen.query_one("#play_half", Button).press()
                    await pilot.pause()
                if screen.match is not None and not screen.match.done:
                    screen.query_one("#sim_end", Button).press()
                    await pilot.pause()
            screen.query_one("#next", Button).press()
            await pilot.pause()
        assert app.result is not None
        assert app.result.winner_maps == task.best_of // 2 + 1
        assert len(app.result.maps) == maps
        assert strings.SERIES_TITLE.split(":")[0] == "{event}"


def test_delegate_a_series_to_the_head_coach(data: DataSet) -> None:
    asyncio.run(_delegate(data))


async def _delegate(data: DataSet) -> None:
    career, task = first_manager_series(data)
    assert career.staff.head_coach(career.manager_team_id or "") is not None
    app = SeriesApp(career, task)
    async with app.run_test(size=(160, 50)) as pilot:
        screen = app.screen
        assert isinstance(screen, SeriesScreen)
        screen.query_one("#delegate", Button).press()
        await pilot.pause()
        log = ""
        while app.result is None:
            for _ in range(60):  # the head coach's picks are fast-forwarded, not skipped
                if screen.match is not None or screen.series.done:
                    break
                await pilot.pause(0.2)
            if screen.match is not None and not screen.match.done:
                assert screen.query_one("#coach_play_row").display
                screen.query_one("#c_round", Button).press()
                await pilot.pause()
                screen.query_one("#sim_end", Button).press()
                await pilot.pause()
            log = " ".join(str(line) for line in screen.query_one("#log", RichLog).lines)
            screen.query_one("#next", Button).press()
            await pilot.pause()
        assert "Head coach" in log
        assert app.result.winner_maps == task.best_of // 2 + 1


def test_market_filters_and_sorting(data: DataSet) -> None:
    asyncio.run(_market(data))


async def _market(data: DataSet) -> None:
    app = TacsimApp(data)
    async with app.run_test(size=(160, 50)) as pilot:
        await pilot.click("#start")
        await pilot.pause()
        hub = app.screen
        assert isinstance(hub, HubScreen)
        hub.query_one("#nav_market", Button).press()
        await pilot.pause()
        table = hub.query_one("#market", DataTable)
        total = table.row_count
        assert total > 0
        # sort by age: first click ascending, second click descending
        ages_column = 2
        hub.post_message(
            DataTable.HeaderSelected(
                table,
                table.ordered_columns[ages_column].key,
                ages_column,
                label=table.ordered_columns[ages_column].label,
            )
        )
        await pilot.pause()
        ages = [int(table.get_row_at(i)[ages_column]) for i in range(table.row_count)]
        assert ages == sorted(ages)
        hub.post_message(
            DataTable.HeaderSelected(
                table,
                table.ordered_columns[ages_column].key,
                ages_column,
                label=table.ordered_columns[ages_column].label,
            )
        )
        await pilot.pause()
        ages = [int(table.get_row_at(i)[ages_column]) for i in range(table.row_count)]
        assert ages == sorted(ages, reverse=True)
        # filter by maximum age
        limit = sorted(ages)[len(ages) // 2]
        hub.query_one("#f_max_age", Input).value = str(limit)
        await pilot.pause()
        ages = [int(table.get_row_at(i)[ages_column]) for i in range(table.row_count)]
        assert ages and max(ages) <= limit and table.row_count < total
        hub.query_one("#f_clear", Button).press()
        await pilot.pause()
        assert table.row_count == total


def test_circuit_tab_shows_event_progress(data: DataSet) -> None:
    asyncio.run(_circuit(data))


async def _circuit(data: DataSet) -> None:
    app = TacsimApp(data)
    async with app.run_test(size=(160, 50)) as pilot:
        await pilot.click("#start")
        await pilot.pause()
        hub = app.screen
        assert isinstance(hub, HubScreen)
        career = hub.career
        for _ in range(12):  # into the first event, played by the AI for the manager
            career.advance_week()
            if career.runners:
                break
        assert career.runners
        hub.refresh_all()
        await pilot.pause()
        events = hub.query_one("#events", DataTable)
        assert events.row_count == len(career.circuit_rules.events)
        bracket = hub.query_one("#bracket", DataTable)
        assert bracket.row_count > 0
        title = str(hub.query_one("#bracket_title", Static).render())
        assert career.circuit_rules.events[0].name in title
        assert hub.query_one("#group_table", DataTable).row_count > 0
        # another region's bracket and Circuit Points
        mine = career.world.teams[career.manager_team_id or ""].region
        other = next(r for r in Region if r is not mine)
        hub.query_one("#nav_competitions", Button).press()
        hub.query_one("#comp_region", Select).value = other.value
        await pilot.pause()
        title = str(hub.query_one("#bracket_title", Static).render())
        assert other.value in title
        cp = hub.query_one("#cp_table", DataTable)
        names = {str(cp.get_row_at(i)[1]) for i in range(cp.row_count)}
        assert names == {t.name for t in career.world.teams.values() if t.region is other}
        bracket = hub.query_one("#bracket", DataTable)
        assert bracket.row_count > 0
        teams = {str(bracket.get_row_at(i)[1]) for i in range(bracket.row_count)}
        assert teams <= names


def test_shortcuts_and_finances_page(data: DataSet) -> None:
    asyncio.run(_shortcuts(data))


async def _shortcuts(data: DataSet) -> None:
    app = TacsimApp(data)
    async with app.run_test(size=(170, 50)) as pilot:
        await pilot.click("#start")
        await pilot.pause()
        hub = app.screen
        assert isinstance(hub, HubScreen)
        hub.query_one("#squad", DataTable).focus()
        # e / q step through the side bar, escape goes back
        await pilot.press("e")
        assert hub._page == "inbox"
        await pilot.press("e", "e")
        assert hub._page == "club"
        await pilot.press("escape")
        assert hub._page == "schedule"
        # [ and ] step through the market lists
        hub.show_page("market")
        hub.query_one("#market", DataTable).focus()
        await pilot.press("right_square_bracket")
        await pilot.pause()
        assert str(hub.query_one("#market_kind", Select).value) == "prospects"
        # ? opens the shortcut list, escape closes it
        await pilot.press("question_mark")
        await pilot.pause()
        assert isinstance(app.screen, HelpScreen)
        assert app.screen.query_one("#help_table", DataTable).row_count > 5
        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is hub
        # space continues to the next week
        await pilot.press("space")
        await wait_until_stopped(hub, pilot)
        assert (hub.career.world.week, hub.career.day) > (1, 0)
        # finances page: ledger, budgets, and the budget bar (total stays the same)
        hub.show_page("finances")
        await pilot.pause()
        assert hub.query_one("#budgets", DataTable).row_count == 3
        team_id = hub.career.manager_team_id or ""
        finance = hub.career.finance.teams[team_id]
        pool = money.budget_pool(finance)
        wages = finance.wage_budget
        bar = hub.query_one(BudgetBar)
        bar.focus()
        await pilot.pause()
        await pilot.press("right", "right")
        await pilot.pause()
        hub.query_one("#budget_apply", Button).press()
        await pilot.pause()
        assert finance.wage_budget > wages
        assert money.budget_pool(finance) == pool
        # sponsor market: every tier is listed and a request uses one of the monthly asks
        hub.query_one("#fin_tabs", TabbedContent).active = "fin_sponsors"
        await pilot.pause()
        assert hub.query_one("#brands", DataTable).row_count == len(hub.career.sponsors)
        active = {c.sponsor_id for c in finance.sponsors}
        brands = hub.query_one("#brands", SortableTable)
        row = next(i for i, r in enumerate(brands.ordered_rows) if r.key.value not in active)
        hub.query_one("#brands", DataTable).move_cursor(row=row)
        hub.query_one("#brand_request", Button).press()
        await pilot.pause()
        assert hub.career.finance.requests_this_month == 1


def test_training_page(data: DataSet) -> None:
    asyncio.run(_training(data))


async def _training(data: DataSet) -> None:
    app = TacsimApp(data)
    async with app.run_test(size=(170, 50)) as pilot:
        await pilot.click("#start")
        await pilot.pause()
        hub = app.screen
        assert isinstance(hub, HubScreen)
        hub.show_page("training")
        await pilot.pause()
        team = manager.my_team(hub.career)
        table = hub.query_one("#train_table", DataTable)
        assert table.row_count == len(team.senior) + len(team.academy)
        player_id = hub.query_one("#train_table", SortableTable).selected_key()
        assert player_id is not None
        # choose two attributes; a fourth pick is refused
        choices = hub.query_one("#train_attributes", SelectionList)
        for name in ("aim", "clutch", "utility", "mentality"):
            choices.select(name)
            await pilot.pause()
        assert len(choices.selected) == 3
        # move practice down two steps with the keyboard: the shares still add up to 100
        bar = hub.query_one(SplitBar)
        bar.focus()
        await pilot.press("left", "left")
        await pilot.pause()
        assert bar.practice + bar.rest + bar.stream == 100
        assert bar.rest > hub.career.rules.training.default_rest
        hub.query_one("#train_apply", Button).press()
        await pilot.pause()
        plan = manager.training_plan(hub.career, player_id)
        assert plan.practice == bar.practice and len(plan.attributes) == 3
        # a preset for the whole squad
        hub.query_one("#train_preset", Select).value = "content"
        await pilot.pause()
        hub.query_one("#train_apply_all", Button).press()
        await pilot.pause()
        assert all(
            manager.training_plan(hub.career, pid).stream > 0
            for pid in [*team.senior, *team.academy]
        )


def test_staff_and_development_pages(data: DataSet) -> None:
    asyncio.run(_staff(data))


async def _staff(data: DataSet) -> None:
    app = TacsimApp(data)
    async with app.run_test(size=(170, 50)) as pilot:
        await pilot.click("#start")
        await pilot.pause()
        hub = app.screen
        assert isinstance(hub, HubScreen)
        career = hub.career
        team = manager.my_team(career)
        hub.show_page("staff")
        await pilot.pause()
        assert hub.query_one("#staff_mine", DataTable).row_count == len(
            career.staff.team_staff(team.id)
        )
        # hire a coach from the market
        hub.query_one("#staff_filter", Select).value = "coach"
        await pilot.pause()
        hub.query_one("#staff_hire", Button).press()
        await pilot.pause()
        assert len(career.staff.in_role(team.id, StaffRole.COACH)) == 3
        # send a scout from the transfers page
        hub.show_page("market")
        await pilot.pause()
        hub.query_one("#send_scout", Button).press()
        await pilot.pause()
        assert len(career.staff.missions) == 1
        # the development hub shows the coaches' report after the first month
        for _ in range(4):
            career.advance_week()
        hub.refresh_all()
        hub.show_page("development")
        await pilot.pause()
        assert hub.query_one("#dev_table", DataTable).row_count == len(career.staff.report) > 0


def test_every_table_sorts_by_header(data: DataSet) -> None:
    asyncio.run(_sorting(data))


async def _sorting(data: DataSet) -> None:
    app = TacsimApp(data)
    async with app.run_test(size=(170, 50)) as pilot:
        await pilot.click("#start")
        await pilot.pause()
        hub = app.screen
        assert isinstance(hub, HubScreen)
        hub.show_page("staff")
        await pilot.pause()
        table = hub.query_one("#staff_market", SortableTable)
        age_column = 2
        for descending in (False, True):
            table.post_message(
                DataTable.HeaderSelected(
                    table,
                    table.ordered_columns[age_column].key,
                    age_column,
                    label=table.ordered_columns[age_column].label,
                )
            )
            await pilot.pause()
            ages = [int(str(table.get_row_at(i)[age_column])) for i in range(table.row_count)]
            assert ages == sorted(ages, reverse=descending)
        assert str(table.ordered_columns[age_column].label).endswith("▼")
        # the order survives a refill, and selection follows the row, not the position
        selected = table.selected_key()
        hub.refresh_all()
        await pilot.pause()
        ages = [int(str(table.get_row_at(i)[age_column])) for i in range(table.row_count)]
        assert ages == sorted(ages, reverse=True)
        assert table.selected_key() == selected
        # full skill names, three per role, and the card lists all ten
        assert "Key skill 1" in str(table.ordered_columns[4].label)
        cell = str(table.get_row_at(0)[4])
        assert any(name in cell for name in strings.STAFF_SKILL_NAMES.values())
        card = str(hub.query_one("#staff_card", Static).render())
        assert all(name in card for name in strings.STAFF_SKILL_NAMES.values())


def test_sort_values() -> None:
    assert sort_value("1,234") < sort_value("2,000")
    assert sort_value("12.30-14.20") == (0, 13.25, "")
    assert sort_value("-0.05") < sort_value("+0.12")
    assert sort_value("Veto/Pick 57") == (0, 57.0, "")
    assert sort_value("45%") == (0, 45.0, "")
    assert sort_value("abc") > sort_value("99")


def test_start_screen_handles_bad_save_and_invalid_seed(
    data: DataSet, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asyncio.run(_start_errors(data, tmp_path, monkeypatch))


async def _start_errors(data: DataSet, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bad_save = tmp_path / "career.json"
    bad_save.write_text("{corrupt", encoding="utf-8")
    monkeypatch.setattr(paths, "save_to_load", lambda: bad_save)
    app = TacsimApp(data)
    async with app.run_test(size=(160, 50)) as pilot:
        assert isinstance(app.screen, StartScreen)
        await pilot.click("#load")
        await pilot.pause()
        assert isinstance(app.screen, StartScreen)
        assert "Could not load" in str(app.screen.query_one("#message", Static).render())

        app.screen.query_one("#seed", Input).value = "abc"
        await pilot.click("#start")
        await pilot.pause()
        assert isinstance(app.screen, StartScreen)
        assert strings.INVALID_SEED in str(app.screen.query_one("#message", Static).render())


def test_market_abroad_and_starter_toggle_and_number_validation(data: DataSet) -> None:
    asyncio.run(_market_and_squad_fixes(data))


async def _market_and_squad_fixes(data: DataSet) -> None:
    app = TacsimApp(data)
    async with app.run_test(size=(170, 50)) as pilot:
        await pilot.click("#start")
        await pilot.pause()
        hub = app.screen
        assert isinstance(hub, HubScreen)
        career = hub.career
        team = manager.my_team(career)

        # Own foreign-origin player must never appear in Players abroad.
        own_starter = career.world.players[team.roster[0]]
        other_region = next(r for r in Region if r is not team.region)
        own_starter.region = other_region
        hub.show_page("market")
        hub.query_one("#market_kind", Select).value = "abroad"
        await pilot.pause()
        market_table = hub.query_one("#market", DataTable)
        listed_keys = {str(row.key.value) for row in market_table.ordered_rows}
        assert own_starter.id not in listed_keys
        for pid in listed_keys:
            contract = career.world.players[pid].contract
            assert contract is not None
            assert contract.team_id != team.id
            assert career.world.teams[contract.team_id].region is not team.region

        # Bidding on own player raises RuleViolationError cleanly.
        with pytest.raises(RuleViolationError, match="already on your team"):
            manager.bid_for_player(career, own_starter.id, fee=1_000_000, wage=5000, seasons=1)

        # Invalid non-numeric wage shows an error message instead of defaulting silently.
        hub.query_one("#market_wage", Input).value = "-50"
        hub.query_one("#sign", Button).press()
        await pilot.pause()
        assert strings.INVALID_NUMBER in str(hub.query_one("#message", Static).render())

        # toggle_starter prefers a healthy available bench player over an injured one.
        injured_bench = team.bench[0]
        healthy_bench = next(
            p.id
            for p in career.world.active_players()
            if p.contract is None and p.age >= career.rules.ages.pro_min
        )
        sign_pro(
            career.world,
            healthy_bench,
            team.id,
            wage=2000,
            seasons=1,
            calendar=career.calendar,
            rules=career.rules,
        )
        career.world.players[injured_bench].unavailable_weeks = 2
        for attr in career.world.players[injured_bench].ratings:
            career.world.players[injured_bench].ratings[attr] = 1900
        for attr in career.world.players[healthy_bench].ratings:
            career.world.players[healthy_bench].ratings[attr] = 1000
        hub.refresh_all()
        hub.show_page("squad")
        squad_table = hub.query_one("#squad", FitTable)
        starter_row = next(
            i for i, row in enumerate(squad_table.ordered_rows) if str(row.key.value) in team.roster
        )
        squad_table.move_cursor(row=starter_row)
        await pilot.pause()
        hub.query_one("#toggle_starter", Button).press()
        await pilot.pause()
        assert healthy_bench in team.roster
        assert injured_bench in team.bench
