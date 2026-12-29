# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""The weekly hub: a top bar, a side bar of pages (home, inbox, squad, transfers,
contracts, competitions), and a player card beside the player tables."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any, ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import (
    Button,
    Checkbox,
    ContentSwitcher,
    DataTable,
    Footer,
    Input,
    Select,
    Static,
)

from tacsim.ai.series import SeriesResult
from tacsim.career import manager
from tacsim.career.guide import PAGE_HINTS
from tacsim.career.persistence import save_career
from tacsim.career.season import Career, WeekSteps
from tacsim.core.ratings import format_rating
from tacsim.management.contracts import RuleViolationError, available_to_play
from tacsim.models.catalog import Region, Role
from tacsim.models.world import ContractType, PlayerRecord
from tacsim.ui import keys, strings
from tacsim.ui.club_view import ClubView, OpenClub
from tacsim.ui.competitions_view import CompetitionsView
from tacsim.ui.development_view import DevelopmentView
from tacsim.ui.finances_view import FinanceMessage, FinancesView
from tacsim.ui.guide_view import GuideView
from tacsim.ui.home_view import HomeView
from tacsim.ui.inbox_view import InboxChanged, InboxView
from tacsim.ui.job_offers import JobOffersScreen
from tacsim.ui.player_card import player_card
from tacsim.ui.schedule_view import ScheduleView, week_start
from tacsim.ui.series_screen import SeriesScreen
from tacsim.ui.sortable_table import DOWN, UP, FitTable
from tacsim.ui.staff_view import StaffMessage, StaffView
from tacsim.ui.training_view import TrainingMessage, TrainingView

MAX_DAYS = 400  # a run never plays more than this many days
DAY_DELAY = 0.02  # seconds between days, so the date visibly ticks
SEASON_OPTIONS = [(strings.SEASONS_LABEL.format(n=n), str(n)) for n in (1, 2, 3)]
MARKET_LIMIT = 200
ANY = "any"
TABLE_COLUMNS: dict[str, tuple[str, ...]] = {
    "squad": (
        "",
        "Player",
        "Role",
        "Age",
        "Average",
        "Potential",
        "Form",
        "Morale",
        "Fatigue",
    ),
    "academy": ("Prospect", "Age", "Average", "Potential", "Contract ends"),
    "market": (
        "Player",
        "Team",
        "Age",
        "Role",
        "Average",
        "Potential",
        "Asking wage",
        "Value",
    ),
    "contracts": ("Player", "Type", "Wage", "Ends", "Release clause"),
}
SORTABLE = ("squad", "academy", "market", "contracts")
CARDS = {
    "squad": "squad_card",
    "academy": "squad_card",
    "market": "market_card",
    "contracts": "contracts_card",
}
NAV = (
    ("home", strings.NAV_HOME),
    ("inbox", strings.NAV_INBOX),
    ("schedule", strings.NAV_SCHEDULE),
    ("club", strings.NAV_CLUB),
    ("squad", strings.NAV_SQUAD),
    ("training", strings.NAV_TRAINING),
    ("development", strings.NAV_DEVELOPMENT),
    ("staff", strings.NAV_STAFF),
    ("market", strings.NAV_TRANSFERS),
    ("contracts", strings.NAV_CONTRACTS),
    ("finances", strings.NAV_FINANCES),
    ("competitions", strings.NAV_COMPETITIONS),
    ("guide", strings.NAV_GUIDE),
)
PAGE_TITLES = {
    "home": strings.PAGE_HOME,
    "inbox": strings.PAGE_INBOX,
    "schedule": strings.PAGE_SCHEDULE,
    "club": strings.PAGE_CLUB,
    "squad": strings.PAGE_SQUAD,
    "training": strings.PAGE_TRAINING,
    "development": strings.PAGE_DEVELOPMENT,
    "staff": strings.PAGE_STAFF,
    "market": strings.PAGE_TRANSFERS,
    "contracts": strings.PAGE_CONTRACTS,
    "finances": strings.PAGE_FINANCES,
    "competitions": strings.PAGE_COMPETITIONS,
    "guide": strings.PAGE_GUIDE,
}
type Row = tuple[str, list[str], list[Any]]  # key, cells, sort value per column
MARKET_FREE, MARKET_PROSPECTS, MARKET_REGION, MARKET_ABROAD = MARKET_KINDS = (
    "free",
    "prospects",
    "region",
    "abroad",
)


def _range(low_high: tuple[int, int]) -> str:
    low, high = low_high
    if low == high:
        return format_rating(low)
    return f"{format_rating(low)}-{format_rating(high)}"


def _mid(low_high: tuple[int, int]) -> int:
    """Sort scouted ranges by their midpoint (what the manager can see)."""
    return (low_high[0] + low_high[1]) // 2


def _number(text: str) -> float | None:
    try:
        return float(text.strip().replace(",", ""))
    except ValueError:
        return None


class HubScreen(Screen[None]):
    BINDINGS: ClassVar[list[BindingType]] = [
        *keys.bindings(keys.HUB_KEYS),
        *(
            Binding(str(index % 10), f"page('{page}')", label, show=False)
            for index, (page, label) in enumerate(NAV, start=1)
        ),
    ]

    def __init__(self, career: Career, save_path: Path) -> None:
        super().__init__()
        self.career = career
        self.save_path = save_path
        self._steps: WeekSteps | None = None
        self._page = "home"
        self._history: list[str] = []
        self._playing = False  # days are being played
        self._halt_requested = False  # the manager asked to stop
        self._run_mode = "continue"  # "continue", "day", or "match"
        self._days_left = 0
        self._first_new = 0  # first inbox message id of the day being played
        self._played_series = False
        self._rows: dict[str, list[str]] = {}
        self._last_message = ""
        self._sort: dict[str, tuple[int, bool]] = {}  # table -> (column, descending)
        self._columns: dict[str, list[Any]] = {}

    # ------------------------------------------------------------ layout

    def compose(self) -> ComposeResult:
        with Horizontal(id="topbar"):
            yield Static(id="club")
            yield Static(id="page_title")
            yield Static(id="status")
            yield Button(strings.CONTINUE, id="continue", variant="success")
        with Horizontal(id="body"):
            with Vertical(id="sidebar"):
                for page, label in NAV:
                    yield Button(label, id=f"nav_{page}", classes="nav")
            with ContentSwitcher(id="pages", initial="page_home"):
                yield HomeView(self.career, id="page_home")
                yield ScheduleView(self.career, id="page_schedule")
                yield ClubView(self.career, id="page_club")
                yield InboxView(self.career, id="page_inbox")
                with Horizontal(id="page_squad"):
                    with Vertical(classes="main"):
                        yield FitTable(id="squad", cursor_type="row")
                        with Horizontal(classes="toolbar"):
                            yield Button(strings.TOGGLE_STARTER, id="toggle_starter")
                        yield Static(strings.ACADEMY_TITLE, classes="panel-title")
                        yield FitTable(id="academy", cursor_type="row")
                        with Horizontal(classes="toolbar"):
                            yield Input(placeholder=strings.WAGE_PLACEHOLDER, id="promote_wage")
                            yield Select[str](
                                SEASON_OPTIONS, id="promote_seasons", value="2", allow_blank=False
                            )
                            yield Button(strings.PROMOTE, id="promote")
                    yield Static(strings.CARD_EMPTY, id="squad_card", classes="card")
                with Horizontal(id="page_market"):
                    with Vertical(classes="main"):
                        with Horizontal(classes="toolbar"):
                            yield Select[str](
                                [
                                    (strings.MARKET_FREE, MARKET_FREE),
                                    (strings.MARKET_PROSPECTS, MARKET_PROSPECTS),
                                    (strings.MARKET_REGION, MARKET_REGION),
                                    (strings.MARKET_ABROAD, MARKET_ABROAD),
                                ],
                                id="market_kind",
                                value=MARKET_FREE,
                                allow_blank=False,
                            )
                            yield Input(placeholder=strings.SEARCH_PLACEHOLDER, id="f_search")
                            yield Select[str](
                                [(strings.ROLE_ANY, ANY)]
                                + [(r.value.title(), r.value) for r in Role],
                                id="f_role",
                                value=ANY,
                                allow_blank=False,
                            )
                        with Horizontal(classes="toolbar"):
                            yield Input(placeholder=strings.MAX_AGE_PLACEHOLDER, id="f_max_age")
                            yield Input(placeholder=strings.MIN_AVG_PLACEHOLDER, id="f_min_avg")
                            yield Input(placeholder=strings.MAX_WAGE_PLACEHOLDER, id="f_max_wage")
                            yield Button(strings.CLEAR_FILTERS, id="f_clear")
                        yield Static(id="market_count")
                        yield FitTable(id="market", cursor_type="row")
                        with Horizontal(classes="toolbar"):
                            yield Input(placeholder=strings.WAGE_PLACEHOLDER, id="market_wage")
                            yield Input(placeholder=strings.FEE_PLACEHOLDER, id="market_fee")
                            yield Select[str](
                                SEASON_OPTIONS, id="market_seasons", value="2", allow_blank=False
                            )
                        with Horizontal(classes="toolbar"):
                            yield Button(strings.SIGN, id="sign", variant="primary")
                            yield Button(strings.SIGN_YOUTH, id="sign_youth")
                            yield Button(strings.BID, id="bid", variant="warning")
                        with Horizontal(classes="toolbar"):
                            yield Checkbox(strings.SCOUT_NEGOTIATES, id="scout_negotiates")
                            yield Button(strings.SEND_SCOUT, id="send_scout")
                    yield Static(strings.CARD_EMPTY, id="market_card", classes="card")
                with Horizontal(id="page_contracts"):
                    with Vertical(classes="main"):
                        yield FitTable(id="contracts", cursor_type="row")
                        with Horizontal(classes="toolbar"):
                            yield Input(placeholder=strings.WAGE_PLACEHOLDER, id="renew_wage")
                            yield Select[str](
                                SEASON_OPTIONS, id="renew_seasons", value="2", allow_blank=False
                            )
                            yield Button(strings.RENEW, id="renew", variant="primary")
                            yield Button(strings.RELEASE, id="release", variant="error")
                    yield Static(strings.CARD_EMPTY, id="contracts_card", classes="card")
                yield TrainingView(self.career, id="page_training")
                yield DevelopmentView(self.career, id="page_development")
                yield StaffView(self.career, id="page_staff")
                yield FinancesView(self.career, id="page_finances")
                yield CompetitionsView(self.career, id="page_competitions")
                yield GuideView(self.career, id="page_guide")
        yield Static(id="message")
        yield Footer()

    def on_mount(self) -> None:
        for table_id, columns in TABLE_COLUMNS.items():
            table = self.query_one(f"#{table_id}", DataTable)
            self._columns[table_id] = list(table.add_columns(*columns))
        self.show_page("home")
        self.refresh_all()
        if self.career.board.fired:
            self._offer_jobs()

    # ------------------------------------------------------------ refresh

    def _message(self, text: str) -> None:
        self._last_message = text
        self.query_one("#message", Static).update(text)

    def refresh_top(self) -> None:
        world = self.career.world
        team = manager.my_team(self.career)
        self.query_one("#club", Static).update(
            Text.assemble((team.name, "bold"), f"  ({team.tag}, {team.region.value})")
        )
        today = week_start(world.season, world.week) + timedelta(days=self.career.day)
        unread = sum(1 for m in self.career.inbox if not m.read)
        self.query_one("#status", Static).update(
            strings.TOP_DATE.format(date=today.strftime("%a %d %b %Y"), week=world.week)
            + (strings.TOP_UNREAD.format(count=unread) if unread else "")
            + "\n"
            + strings.TOP_MONEY.format(funds=team.funds, rep=team.reputation)
        )

    def refresh_all(self) -> None:
        self.refresh_top()
        self.query_one(InboxView).refresh_view()
        self._fill_squad()
        self._fill_market()
        self._fill_contracts()
        self._fill_circuit()
        self.query_one(FinancesView).refresh_view()
        self.query_one(TrainingView).refresh_view()
        self.query_one(DevelopmentView).refresh_view()
        self.query_one(StaffView).refresh_view()
        self.query_one(ScheduleView).refresh_view()
        self.query_one(ClubView).refresh_view()
        self.query_one(GuideView).refresh_view()
        self._fill_home()
        for table_id in CARDS:
            self._show_card(table_id)

    def _fill(self, table_id: str, rows: list[Row], *, limit: int | None = None) -> None:
        """Fill a table, sorted by the column the manager clicked (if any)."""
        table = self.query_one(f"#{table_id}", DataTable)
        if table_id in self._sort:
            column, descending = self._sort[table_id]
            rows = sorted(rows, key=lambda row: row[2][column], reverse=descending)
        if limit is not None:
            rows = rows[:limit]
        table.clear()
        self._rows[table_id] = []
        for key, cells, _ in rows:
            table.add_row(*cells, key=key)
            self._rows[table_id].append(key)
        if isinstance(table, FitTable):
            table.fit()

    def _sort_labels(self, table_id: str) -> None:
        table = self.query_one(f"#{table_id}", DataTable)
        sort = self._sort.get(table_id)
        for index, (key, title) in enumerate(
            zip(self._columns[table_id], TABLE_COLUMNS[table_id], strict=True)
        ):
            arrow = ""
            if sort is not None and sort[0] == index:
                arrow = DOWN if sort[1] else UP
            table.columns[key].label = Text(title + arrow)
        if isinstance(table, FitTable):
            table.fit()

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected) -> None:
        """Click a header to sort; click it again to reverse the order."""
        table_id = event.data_table.id or ""
        if table_id not in SORTABLE:
            return
        current = self._sort.get(table_id)
        column = event.column_index
        descending = not current[1] if current is not None and current[0] == column else False
        self._sort[table_id] = (column, descending)
        self._sort_labels(table_id)
        self.refresh_all()

    def _selected(self, table_id: str) -> str | None:
        table = self.query_one(f"#{table_id}", DataTable)
        keys = self._rows.get(table_id, [])
        if not keys or table.cursor_row < 0 or table.cursor_row >= len(keys):
            return None
        return keys[table.cursor_row]

    def _fill_squad(self) -> None:
        career = self.career
        world = career.world
        team = manager.my_team(career)
        rows: list[Row] = []
        for pid in team.senior:
            p = world.players[pid]
            seen = manager.scouted(career, p)
            starter = pid in team.roster
            rows.append(
                (
                    pid,
                    [
                        "*" if pid in team.roster else "",
                        p.handle,
                        p.primary_role.value,
                        str(p.age),
                        _range(seen["average"]),
                        _range(seen["potential"]),
                        f"{p.form:+.2f}",
                        str(p.morale),
                        str(p.fatigue),
                    ],
                    [
                        0 if starter else 1,
                        p.handle.lower(),
                        p.primary_role.value,
                        p.age,
                        _mid(seen["average"]),
                        _mid(seen["potential"]),
                        p.form,
                        p.morale,
                        p.fatigue,
                    ],
                )
            )
        self._fill("squad", rows)
        academy: list[Row] = []
        for pid in team.academy:
            p = world.players[pid]
            seen = manager.scouted(career, p)
            end = p.contract.end_season if p.contract else 0
            academy.append(
                (
                    pid,
                    [
                        p.handle,
                        str(p.age),
                        _range(seen["average"]),
                        _range(seen["potential"]),
                        str(end) if end else "-",
                    ],
                    [p.handle.lower(), p.age, _mid(seen["average"]), _mid(seen["potential"]), end],
                )
            )
        self._fill("academy", academy)

    def _market_players(self) -> list[PlayerRecord]:
        career = self.career
        world, rules = career.world, career.rules
        team = manager.my_team(career)
        kind = str(self.query_one("#market_kind", Select).value)
        players = world.active_players()
        if kind == MARKET_FREE:
            chosen = [p for p in players if p.contract is None and p.age >= rules.ages.pro_min]
        elif kind == MARKET_PROSPECTS:
            chosen = [p for p in players if p.contract is None and p.age < rules.ages.pro_min]
        elif kind == MARKET_REGION:
            chosen = [
                p
                for p in players
                if p.contract is not None
                and p.contract.team_id != team.id
                and world.teams[p.contract.team_id].region is team.region
                and p.contract.type is ContractType.PRO
            ]
        else:
            chosen = [
                p
                for p in players
                if p.contract is not None
                and p.contract.team_id != team.id
                and world.teams[p.contract.team_id].region is not team.region
                and p.contract.type is ContractType.PRO
            ]
        return sorted(chosen, key=lambda p: (-p.average, p.id))

    def _text(self, widget_id: str) -> str:
        return self.query_one(f"#{widget_id}", Input).value.strip()

    def _passes_filters(self, p: PlayerRecord, seen: dict[str, tuple[int, int]]) -> bool:
        search = self._text("f_search").lower()
        if search and search not in p.handle.lower() and search not in p.name.lower():
            return False
        role = str(self.query_one("#f_role", Select).value)
        if role not in (ANY, p.primary_role.value):
            return False
        max_age = _number(self._text("f_max_age"))
        if max_age is not None and p.age > max_age:
            return False
        min_avg = _number(self._text("f_min_avg"))
        if min_avg is not None and seen["average"][1] < round(min_avg * 100):
            return False
        max_wage = _number(self._text("f_max_wage"))
        return max_wage is None or manager.suggested_wage(self.career, p) <= max_wage

    def _fill_market(self) -> None:
        career = self.career
        world = career.world
        rows: list[Row] = []
        players = self._market_players()
        for p in players:
            seen = manager.scouted(career, p)
            if not self._passes_filters(p, seen):
                continue
            team_name = world.teams[p.team_id].tag if p.team_id else "-"
            worth = manager.valuation(p) if p.contract else -1
            value = f"{worth:,}" if p.contract else "-"
            wage = manager.suggested_wage(self.career, p)
            rows.append(
                (
                    p.id,
                    [
                        p.handle,
                        team_name,
                        str(p.age),
                        p.primary_role.value,
                        _range(seen["average"]),
                        _range(seen["potential"]),
                        f"{wage:,}",
                        value,
                    ],
                    [
                        p.handle.lower(),
                        team_name,
                        p.age,
                        p.primary_role.value,
                        _mid(seen["average"]),
                        _mid(seen["potential"]),
                        wage,
                        worth,
                    ],
                )
            )
        self._fill("market", rows, limit=MARKET_LIMIT)
        self.query_one("#market_count", Static).update(
            strings.MARKET_COUNT.format(shown=min(len(rows), MARKET_LIMIT), total=len(players))
        )

    def _fill_contracts(self) -> None:
        career = self.career
        world = career.world
        team = manager.my_team(career)
        rows: list[Row] = []
        for pid in [*team.senior, *team.academy]:
            p = world.players[pid]
            contract = p.contract
            if contract is None:
                continue
            clause = f"{contract.release_clause:,}" if contract.release_clause else "-"
            rows.append(
                (
                    pid,
                    [
                        p.handle,
                        contract.type.value,
                        f"{contract.wage:,}",
                        str(contract.end_season),
                        clause,
                    ],
                    [
                        p.handle.lower(),
                        contract.type.value,
                        contract.wage,
                        contract.end_season,
                        contract.release_clause or 0,
                    ],
                )
            )
        self._fill("contracts", rows)

    def _fill_circuit(self) -> None:
        self.query_one(CompetitionsView).refresh_view()

    def _fill_home(self) -> None:
        self.query_one(HomeView).refresh_view()

    def _show_card(self, table_id: str) -> None:
        card_id = CARDS.get(table_id)
        if card_id is None:
            return
        pid = self._selected(table_id)
        card = self.query_one(f"#{card_id}", Static)
        if pid is None:
            card.update(strings.CARD_EMPTY)
        else:
            card.update(player_card(self.career, self.career.world.players[pid]))

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        self._show_card(event.data_table.id or "")

    # ------------------------------------------------------------ navigation

    def show_page(self, page: str, *, remember: bool = True) -> None:
        if remember and page != self._page:
            self._history.append(self._page)
        self._page = page
        self.query_one("#pages", ContentSwitcher).current = f"page_{page}"
        for button in self.query(".nav"):
            button.set_class(button.id == f"nav_{page}", "active")
        self.query_one("#page_title", Static).update(PAGE_TITLES[page])
        career = self.career
        if career.hints and page not in career.seen_hints and page in PAGE_HINTS:
            career.seen_hints.add(page)
            self._message(strings.HINT.format(text=PAGE_HINTS[page]))

    # ------------------------------------------------------------ week flow

    def action_continue(self) -> None:
        """Space: play day after day until something needs the manager (or stop if running)."""
        if self._playing:
            self._halt_requested = True
            return
        self._run("continue")

    def action_next_day(self) -> None:
        if not self._playing:
            self._run("day")

    def action_continue_to_match(self) -> None:
        """Play day after day until the manager's next series."""
        if not self._playing:
            self._run("match")

    def _run(self, mode: str) -> None:
        self._run_mode = mode
        self._halt_requested = False
        self._days_left = MAX_DAYS
        self._playing = True
        self._next_day()

    def _next_day(self) -> None:
        self._first_new = self.career.next_message_id
        self._played_series = False
        self._steps = self.career.day_steps()
        self._resume(None, first=True)

    def _resume(self, result: SeriesResult | None, *, first: bool = False) -> None:
        assert self._steps is not None
        try:
            task = next(self._steps) if first else self._steps.send(result)  # type: ignore[arg-type]
        except StopIteration:
            self._steps = None
            self._day_done()
            return
        self._played_series = True
        self.app.push_screen(SeriesScreen(self.career, task), self._after_series)

    def _after_series(self, result: SeriesResult | None) -> None:
        assert result is not None
        self._resume(result)

    def _stop_reason(self) -> str | None:
        """Why the run stops after this day, or None to keep going."""
        career = self.career
        new = [m for m in career.inbox if m.id >= self._first_new and m.stops]
        self._days_left -= 1
        if career.board.fired:
            return strings.STOP_FIRED
        if self._halt_requested:
            return strings.STOP_HALTED
        if self._played_series:
            return strings.STOP_MATCH
        if self._run_mode == "day":
            return strings.STOP_DAY
        if self._days_left <= 0:
            return strings.STOP_LIMIT.format(days=MAX_DAYS)
        if self._run_mode == "continue":
            if new:
                return strings.STOP_INBOX.format(count=len(new), subject=new[-1].subject)
            if career.has_match_today():
                return strings.STOP_MATCH_DAY
        return None

    def _day_done(self) -> None:
        reason = self._stop_reason()
        if reason is None:
            self.refresh_top()
            self.set_timer(DAY_DELAY, self._next_day)
            return
        self._playing = False
        self.refresh_all()
        self._message(reason)
        if self.career.board.fired:
            self._offer_jobs()

    def _offer_jobs(self) -> None:
        self.app.push_screen(JobOffersScreen(self.career), self._job_chosen)

    def _job_chosen(self, team_id: str | None) -> None:
        if team_id is None:
            return
        self.career.accept_job(team_id)
        self.query_one(ClubView).show_team(team_id)
        self.refresh_all()
        self.show_page("home")
        self._message(strings.JOB_TAKEN.format(name=self.career.world.teams[team_id].name))

    def on_finance_message(self, message: FinanceMessage) -> None:
        self._message(message.text)
        self._fill_home()
        self.refresh_top()

    def on_inbox_changed(self, message: InboxChanged) -> None:
        self.refresh_top()
        self._fill_home()

    def on_staff_message(self, message: StaffMessage) -> None:
        self._message(message.text)
        self.refresh_top()
        self._fill_home()
        self.query_one(TrainingView).refresh_view()
        self.query_one(DevelopmentView).refresh_view()

    def on_training_message(self, message: TrainingMessage) -> None:
        self._message(message.text)
        self._fill_squad()

    def action_page(self, page: str) -> None:
        self.show_page(page)

    def action_cycle_page(self, step: int) -> None:
        pages = [page for page, _ in NAV]
        self.show_page(pages[(pages.index(self._page) + step) % len(pages)])

    def action_back(self) -> None:
        if self._history:
            self.show_page(self._history.pop(), remember=False)

    def on_open_club(self, message: OpenClub) -> None:
        self.query_one(ClubView).show_team(message.team_id)
        self.show_page("club")

    def action_cycle_tab(self, step: int) -> None:
        """Step through the page's main selector (market list, competitions region,
        schedule month)."""
        if self._page == "schedule":
            self.query_one(ScheduleView).shift(step)
            return
        choices = {
            "market": (
                "#market_kind",
                [MARKET_FREE, MARKET_PROSPECTS, MARKET_REGION, MARKET_ABROAD],
            ),
            "competitions": ("#comp_region", [region.value for region in Region]),
        }.get(self._page)
        if choices is None:
            return
        selector, values = choices
        select = self.query_one(selector, Select)
        current = str(select.value)
        if current in values:
            select.value = values[(values.index(current) + step) % len(values)]

    def action_help(self) -> None:
        self.app.push_screen(
            keys.HelpScreen(strings.KEY_HELP_TITLE_HUB, keys.HUB_KEYS, common=True)
        )

    def action_save(self) -> None:
        try:
            save_career(self.career, self.save_path)
        except OSError as error:
            self._message(strings.SAVE_FAILED.format(path=self.save_path, error=error))
            return
        self._message(strings.SAVED.format(path=self.save_path))

    # ------------------------------------------------------------ actions

    def _int(self, widget_id: str, default: int) -> int:
        text = self.query_one(f"#{widget_id}", Input).value.strip().replace(",", "")
        if not text:
            return default
        if not text.isdigit():
            raise RuleViolationError(strings.INVALID_NUMBER)
        return int(text)

    def _seasons(self, widget_id: str) -> int:
        return int(str(self.query_one(f"#{widget_id}", Select).value))

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id in ("market_kind", "f_role"):
            self._fill_market()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id and event.input.id.startswith("f_"):
            self._fill_market()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        career = self.career
        world = career.world
        button = event.button.id
        if button and button.startswith("nav_"):
            self.show_page(button.removeprefix("nav_"))
            return
        if button == "continue":
            self.action_continue()
            return
        try:
            if button == "toggle_starter":
                pid = self._selected("squad")
                if pid is None:
                    raise RuleViolationError(strings.NOTHING_SELECTED)
                team = manager.my_team(career)
                starters = list(team.roster)
                if pid in starters:
                    starters.remove(pid)
                    # pick the best available bench player first, then fallback by rating
                    bench = sorted(
                        team.bench,
                        key=lambda p: (
                            not available_to_play(world.players[p], career.rules),
                            -world.players[p].average,
                            p,
                        ),
                    )
                    starters += bench[:1]
                else:
                    weakest = min(starters, key=lambda p: world.players[p].average)
                    starters[starters.index(weakest)] = pid
                manager.set_starters(career, starters)
            elif button == "f_clear":
                for widget_id in ("f_search", "f_max_age", "f_min_avg", "f_max_wage"):
                    self.query_one(f"#{widget_id}", Input).value = ""
                self.query_one("#f_role", Select).value = ANY
                self._fill_market()
                return
            elif button == "send_scout":
                self._send_scout()
                return
            elif button in ("promote", "sign", "sign_youth", "bid", "renew", "release"):
                self._player_action(button)
            else:
                return
        except (RuleViolationError, ValueError) as error:
            self._message(str(error))
            return
        self.refresh_all()
        if button == "toggle_starter":
            self._message(strings.DONE)

    def _scout_negotiates(self) -> bool:
        return self.query_one("#scout_negotiates", Checkbox).value

    def _send_scout(self) -> None:
        career = self.career
        pid = self._selected("market")
        if pid is None:
            raise RuleViolationError(strings.NOTHING_SELECTED)
        scout = manager.idle_scout(career)
        if scout is None:
            raise RuleViolationError(strings.NO_IDLE_SCOUT)
        manager.send_scout(career, scout.id, pid)
        self.query_one(StaffView).refresh_view()
        self._message(
            strings.SCOUT_SENT.format(
                scout=scout.name,
                player=career.world.players[pid].handle,
                weeks=career.rules.staff.scout_weeks,
            )
        )

    def _player_action(self, button: str | None) -> None:
        career = self.career
        world = career.world
        table = {"promote": "academy", "renew": "contracts", "release": "contracts"}.get(
            button or "", "market"
        )
        pid = self._selected(table)
        if pid is None:
            raise RuleViolationError(strings.NOTHING_SELECTED)
        player = world.players[pid]
        default_wage = manager.suggested_wage(career, player)
        if button == "promote":
            manager.promote(
                career,
                pid,
                wage=self._int("promote_wage", default_wage),
                seasons=self._seasons("promote_seasons"),
            )
        elif button == "sign" and self._scout_negotiates():
            deal = manager.sign_via_scout(
                career,
                pid,
                max_wage=self._int("market_wage", default_wage),
                seasons=self._seasons("market_seasons"),
            )
            self._message(deal.reason)
            return
        elif button == "sign":
            manager.sign_free_agent(
                career,
                pid,
                wage=self._int("market_wage", default_wage),
                seasons=self._seasons("market_seasons"),
            )
        elif button == "sign_youth":
            manager.sign_prospect(career, pid, seasons=1)
        elif button == "bid":
            fee = self._int("market_fee", manager.valuation(player) if player.contract else 0)
            bid = manager.bid_via_scout if self._scout_negotiates() else None
            if bid is not None:
                outcome = bid(
                    career,
                    pid,
                    max_fee=fee,
                    wage=self._int("market_wage", default_wage),
                    seasons=self._seasons("market_seasons"),
                )
                self._message(f"{player.handle}: {outcome.reason}")
                return
            outcome = manager.bid_for_player(
                career,
                pid,
                fee=fee,
                wage=self._int("market_wage", default_wage),
                seasons=self._seasons("market_seasons"),
            )
            self._message(f"{player.handle}: {outcome.reason}")
            return
        elif button == "renew":
            manager.renew_player(
                career,
                pid,
                wage=self._int("renew_wage", default_wage),
                seasons=self._seasons("renew_seasons"),
            )
        elif button == "release":
            manager.release_player(career, pid)
        self._message(strings.DONE)
