# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""The Schedule page: a month calendar with every day.

A season is a calendar year: week 1 starts on 1 January, so each week of the career is
seven real days (the last week also takes 31 December). Event days are shaded, the
current week is highlighted, and each day lists what happens on it.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Static

from tacsim.career.schedule import ItemKind, ScheduleItem, event_of_week, week_items
from tacsim.career.season import Career
from tacsim.management.windows import WEEKS
from tacsim.ui import strings

DAY_COLUMNS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
CELL_LINES = 4
CELL_WIDTH = 16
MIN_CELL_WIDTH = 8
ITEM_STYLES = {
    ItemKind.RESULT: "bold",
    ItemKind.MATCH: "bold #f0c040",
    ItemKind.MATCH_DAY: "#f0c040",
    ItemKind.EVENT_START: "bold #60a5fa",
    ItemKind.EVENT_END: "#60a5fa",
    ItemKind.WINDOW_OPEN: "#4ade80",
    ItemKind.WINDOW_CLOSE: "#f87171",
    ItemKind.WAGES: "#c084fc",
}
EVENT_DAY = "on #1e2a44"
TODAY_WEEK = "on #3b2f5c"


def week_of(day: date) -> int:
    """The career week a calendar day belongs to (31 December is in week 52)."""
    return min(WEEKS, (day.timetuple().tm_yday - 1) // 7 + 1)


def week_start(season: int, week: int) -> date:
    return date(season, 1, 1) + timedelta(days=7 * (week - 1))


def item_day(season: int, week: int, item: ScheduleItem) -> date:
    return week_start(season, week) + timedelta(days=item.day)


def describe(career: Career, item: ScheduleItem) -> str:
    """One short line for a schedule item."""
    world = career.world
    tag = world.teams[item.team_id].tag if item.team_id else ""
    event = career.circuit_rules.event(item.event_id).name if item.event_id else ""
    if item.kind is ItemKind.RESULT:
        verdict = strings.SCHED_WIN if item.won else strings.SCHED_LOSS
        return strings.SCHED_RESULT.format(verdict=verdict, score=item.score, tag=tag)
    if item.kind is ItemKind.MATCH:
        return strings.SCHED_MATCH.format(tag=tag)
    if item.kind in (ItemKind.EVENT_START, ItemKind.EVENT_END):
        label = strings.SCHED_KINDS[item.kind.value]
        return label.format(event=event.removeprefix("ZPC "))
    return strings.SCHED_KINDS[item.kind.value]


class ScheduleView(Vertical):
    """Call ``refresh_view()`` after each week; ``shift(±1)`` changes the month."""

    def __init__(self, career: Career, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.career = career
        self.month = week_start(career.world.season, career.world.week).month
        self._season = career.world.season

    def compose(self) -> ComposeResult:
        with Horizontal(classes="toolbar"):
            yield Button(strings.SCHED_PREVIOUS, id="sched_prev")
            yield Static(id="sched_month", classes="toolbar-info")
            yield Button(strings.SCHED_TODAY, id="sched_today")
            yield Button(strings.SCHED_NEXT, id="sched_next")
        yield DataTable(id="sched_grid", cursor_type="cell", zebra_stripes=False)
        yield Static(id="sched_legend", classes="panel-body")
        yield Static(id="sched_day", classes="panel-body")

    def on_mount(self) -> None:
        grid = self.query_one("#sched_grid", DataTable)
        for name in DAY_COLUMNS:
            grid.add_column(name, width=CELL_WIDTH)

    def on_resize(self) -> None:
        self._size_columns()

    def _size_columns(self) -> None:
        """Seven equal day columns that fill the page."""
        if self.size.width <= 0:
            return
        grid = self.query_one("#sched_grid", DataTable)
        width = max(
            MIN_CELL_WIDTH, (self.size.width - 2 - 2 * len(DAY_COLUMNS)) // len(DAY_COLUMNS)
        )
        for column in grid.columns.values():
            column.width = width
            column.auto_width = False
        grid._require_update_dimensions = True  # Textual has no public hook for this
        grid.refresh(layout=True)

    def shift(self, step: int) -> None:
        self.month = (self.month - 1 + step) % 12 + 1
        self.refresh_view()

    def show_today(self) -> None:
        world = self.career.world
        self.month = week_start(world.season, world.week).month
        self.refresh_view()

    # ------------------------------------------------------------ refresh

    def refresh_view(self) -> None:
        career = self.career
        world = career.world
        if self._season != world.season:  # a new season starts in January
            self._season = world.season
            self.month = week_start(world.season, world.week).month
        season = world.season
        title = strings.SCHED_TITLE.format(month=calendar.month_name[self.month], season=season)
        self.query_one("#sched_month", Static).update(Text(title, style="bold"))
        grid = self.query_one("#sched_grid", DataTable)
        grid.clear()
        self._size_columns()
        days = calendar.Calendar(firstweekday=0).monthdatescalendar(season, self.month)
        items: dict[date, list[ScheduleItem]] = {}
        for week in sorted({week_of(d) for row in days for d in row if d.year == season}):
            for item in week_items(career, season, week):
                items.setdefault(item_day(season, week, item), []).append(item)
        today = week_start(season, world.week)
        for index, row in enumerate(days):
            cells = [self._cell(day, items.get(day, []), today) for day in row]
            grid.add_row(*cells, height=CELL_LINES, key=f"w{index}")
        self.query_one("#sched_legend", Static).update(self._legend())
        self._show_day(today if today.month == self.month else None, items)

    def _cell(self, day: date, items: list[ScheduleItem], today: date) -> Text:
        career = self.career
        season = career.world.season
        if day.month != self.month or day.year != season:
            return Text(str(day.day), style="dim")
        week = week_of(day)
        background = ""
        if today <= day < today + timedelta(days=7):
            background = TODAY_WEEK
        elif event_of_week(career, week) is not None:
            background = EVENT_DAY
        text = Text(f"{day.day:>2}", style=f"bold {background}".strip())
        event = event_of_week(career, week)
        if event is not None and not items:
            text.append("\n" + event.name.removeprefix("ZPC "), style=f"dim {background}".strip())
        for item in items[: CELL_LINES - 1]:
            style = ITEM_STYLES.get(item.kind, "")
            text.append("\n" + describe(career, item), style=f"{style} {background}".strip())
        if background:
            text.stylize(background)
        return text

    def _legend(self) -> Text:
        legend = Text(strings.SCHED_LEGEND_TITLE + " ", style="bold")
        legend.append(strings.SCHED_LEGEND_TODAY, style=TODAY_WEEK)
        legend.append("  ")
        legend.append(strings.SCHED_LEGEND_EVENT, style=EVENT_DAY)
        legend.append("  ")
        legend.append(strings.SCHED_LEGEND_MATCH, style=ITEM_STYLES[ItemKind.MATCH])
        legend.append("  ")
        legend.append(strings.SCHED_LEGEND_WINDOW, style=ITEM_STYLES[ItemKind.WINDOW_OPEN])
        return legend

    def _show_day(self, day: date | None, items: dict[date, list[ScheduleItem]]) -> None:
        box = self.query_one("#sched_day", Static)
        if day is None:
            box.update(strings.SCHED_PICK_DAY)
            return
        career = self.career
        week = week_of(day)
        text = Text(
            strings.SCHED_DAY_TITLE.format(day=day.strftime("%A %d %B %Y"), week=week) + "\n",
            style="bold",
        )
        event = event_of_week(career, week)
        if event is not None:
            text.append(strings.SCHED_DURING.format(event=event.name) + "\n")
        for item in items.get(day, []):
            text.append("  " + describe(career, item) + "\n", style=ITEM_STYLES.get(item.kind, ""))
        if not items.get(day) and event is None:
            text.append(strings.SCHED_NOTHING)
        box.update(text)

    # ------------------------------------------------------------ input

    def on_data_table_cell_highlighted(self, event: DataTable.CellHighlighted) -> None:
        if event.data_table.id != "sched_grid":
            return
        event.stop()
        season = self.career.world.season
        days = calendar.Calendar(firstweekday=0).monthdatescalendar(season, self.month)
        row, column = event.coordinate.row, event.coordinate.column
        if not (0 <= row < len(days)):
            return
        day = days[row][column]
        if day.month != self.month:
            self._show_day(None, {})
            return
        items: dict[date, list[ScheduleItem]] = {}
        week = week_of(day)
        for item in week_items(self.career, season, week):
            items.setdefault(item_day(season, week, item), []).append(item)
        self._show_day(day, items)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button = event.button.id
        if button == "sched_prev":
            event.stop()
            self.shift(-1)
        elif button == "sched_next":
            event.stop()
            self.shift(1)
        elif button == "sched_today":
            event.stop()
            self.show_today()
