# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""The Competitions page: the season's events, any region's brackets and standings,
the current stage, and Circuit Points."""

from __future__ import annotations

from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import DataTable, Select, Static, TabbedContent, TabPane

from tacsim.career import manager
from tacsim.career.season import Career, EventRunner
from tacsim.competition.events import INTERNATIONAL, ExitRecord
from tacsim.competition.progress import last_series, stage_of, standings
from tacsim.management import finance as money
from tacsim.models.catalog import Region
from tacsim.models.circuit import EventDef
from tacsim.ui import strings
from tacsim.ui.club_view import OpenClub
from tacsim.ui.sortable_table import SortableTable

HIGHLIGHT = "bold #f0c040"  # the manager's team and the current event

COLUMNS: dict[str, tuple[str, ...]] = {
    "events": ("Event", "Weeks", "Progress", "Your team"),
    "cp_table": ("Place", "Team", "Circuit points", "Reputation"),
    "group_table": (
        "Pool",
        "Place",
        "Team",
        "Wins",
        "Losses",
        "Map difference",
        "Prize",
        "Status",
    ),
    "bracket": ("Round", "Team", "Score", "Team"),
}


class CompetitionsView(Vertical):
    """Read-only views of the circuit. Call ``refresh_view()`` after each week."""

    def __init__(self, career: Career, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.career = career
        self.event_id: str | None = None
        self.group: str = manager.my_team(career).region.value

    # ------------------------------------------------------------ layout

    def compose(self) -> ComposeResult:
        with Horizontal(classes="toolbar"):
            yield Static(strings.REGION_LABEL, classes="toolbar-label")
            yield Select[str](
                [(region.value, region.value) for region in Region],
                id="comp_region",
                value=self.group,
                allow_blank=False,
            )
            yield Static(id="comp_stage", classes="toolbar-info")
        with TabbedContent(id="comp_tabs"):
            with TabPane(strings.COMP_TAB_CIRCUIT, id="comp_circuit"), Vertical(classes="panel"):
                yield Static(strings.EVENTS_TITLE, classes="panel-title")
                yield SortableTable(id="events", cursor_type="row")
                yield Static(id="cp_title", classes="panel-title")
                yield SortableTable(id="cp_table", cursor_type="row")
            with TabPane(strings.COMP_TAB_EVENT, id="comp_event"), Vertical(classes="panel"):
                yield Static(id="bracket_title", classes="panel-title")
                yield SortableTable(id="group_table", cursor_type="row")
                yield Static(strings.MATCHES_TITLE, classes="panel-title")
                yield SortableTable(id="bracket", cursor_type="row")

    def on_mount(self) -> None:
        for table_id, columns in COLUMNS.items():
            self.query_one(f"#{table_id}", SortableTable).add_columns(*columns)

    # ------------------------------------------------------------ helpers

    @property
    def me(self) -> str:
        return manager.my_team(self.career).id

    def _team_text(self, team_id: str) -> Text:
        team = self.career.world.teams[team_id]
        if team_id == self.me:
            return Text(team.name, style=HIGHLIGHT)
        return Text(team.name)

    def _group_for(self, event: EventDef) -> str:
        return self.group if event.regional else INTERNATIONAL

    def state(self, event: EventDef) -> str:
        """upcoming, running, or done."""
        if event.id in self.career.circuit.placements:
            return "done"
        if any(r.event.id == event.id for r in self.career.runners):
            return "running"
        return "upcoming"

    def _runner(self, event: EventDef, group: str) -> EventRunner | None:
        return next(
            (r for r in self.career.runners if r.event.id == event.id and r.group == group),
            None,
        )

    def exit_text(self, record: ExitRecord | None) -> str:
        if record is None:
            return strings.STATUS_PENDING
        if record.won:
            return strings.STATUS_OUT_AFTER.format(label=record.label)
        return strings.STATUS_OUT_BY.format(
            label=record.label,
            opponent=self.career.world.teams[record.opponent].name,
            score=f"{record.loser_maps}-{record.winner_maps}",
        )

    def status(self, event: EventDef) -> str:
        """The manager's team in this event: still in, eliminated (where, by whom), placed."""
        career, me = self.career, self.me
        state = self.state(event)
        if state == "upcoming":
            return strings.STATUS_PENDING
        own_group = manager.my_team(career).region.value if event.regional else INTERNATIONAL
        if state == "running":
            runner = career.runner_for(event.id, me)
            if runner is None:
                return strings.STATUS_NOT_ENTERED
            if runner.still_in(me):
                for pairing in runner.pending or []:
                    if me in (pairing.a, pairing.b):
                        rival = pairing.b if pairing.a == me else pairing.a
                        return strings.STATUS_ALIVE.format(
                            label=pairing.label, opponent=career.world.teams[rival].name
                        )
                return strings.STATUS_ALIVE_WAITING
            return self.exit_text(last_series(runner.rounds, runner.history, me))
        place = career.circuit.place(event.id, own_group, me)
        if place is None:
            return strings.STATUS_NOT_ENTERED
        if place == 1:
            return strings.STATUS_CHAMPION
        teams = len(career.circuit.placements[event.id][own_group])
        text = strings.STATUS_PLACED.format(place=place, teams=teams)
        record = career.circuit.exits.get(event.id, {}).get(me)
        if record is not None:
            text += " - " + self.exit_text(record)
        return text

    def _stage_text(self, event: EventDef, runner: EventRunner | None) -> str:
        state = self.state(event)
        if state == "upcoming":
            return strings.EVENT_ROW_UPCOMING.format(first=event.first_week, last=event.last_week)
        if state == "done" or runner is None or runner.done:
            return strings.EVENT_ROW_DONE
        labels = [p.label for p in runner.pending or []]
        stage = stage_of(labels[0]) if labels else ""
        stage = stage or event.stages[0].name
        index = next((i for i, s in enumerate(event.stages) if s.name == stage), 0)
        return strings.STAGE_LINE.format(
            stage=stage,
            index=index + 1,
            stages=len(event.stages),
            played=len(runner.history),
            total=runner.estimated_rounds,
        )

    # ------------------------------------------------------------ refresh

    def refresh_view(self) -> None:
        self._fill_events()
        self._fill_cp()
        self._fill_event()

    def _fill_events(self) -> None:
        career = self.career
        table = self.query_one("#events", SortableTable)
        table.clear()
        current = career.event_at(career.world.week)
        for event in career.circuit_rules.events:
            state = self.state(event)
            runner = self._runner(event, self._group_for(event))
            if state == "running" and runner is not None:
                progress = strings.EVENT_ROW_RUNNING.format(
                    played=len(runner.history), total=runner.estimated_rounds
                )
            elif state == "done":
                progress = strings.EVENT_ROW_DONE
            else:
                progress = strings.EVENT_ROW_UPCOMING.format(
                    first=event.first_week, last=event.last_week
                )
            name = Text(event.name)
            if current is not None and current.id == event.id:
                name.stylize(HIGHLIGHT)
            table.add_row(
                name,
                f"{event.first_week}-{event.last_week}",
                progress,
                self.status(event),
                key=event.id,
            )
        table.resort()
        if self.event_id is None:
            started = [e for e in career.circuit_rules.events if self.state(e) != "upcoming"]
            chosen = current or (started[-1] if started else career.circuit_rules.events[0])
            self.event_id = chosen.id
        table.move_to_key(self.event_id)

    def _fill_cp(self) -> None:
        career = self.career
        world = career.world
        finance = career.finance
        self.query_one("#cp_title", Static).update(
            strings.CP_TITLE.format(region=self.group)
            + "  |  "
            + strings.LEAGUE_LINE.format(
                region=self.group,
                rep=finance.league_reputation.get(self.group, 50),
                subsidy=money.league_subsidy(finance, self.group, career.rules.finance),
            )
        )
        teams = sorted(
            (t for t in world.teams.values() if t.region.value == self.group),
            key=lambda t: (-career.circuit.points.get(t.id, 0), -t.reputation, t.id),
        )
        table = self.query_one("#cp_table", SortableTable)
        table.clear()
        for place, team in enumerate(teams, start=1):
            table.add_row(
                str(place),
                self._team_text(team.id),
                str(career.circuit.points.get(team.id, 0)),
                str(team.reputation),
                key=team.id,
            )
        table.resort()

    def _fill_event(self) -> None:
        career = self.career
        title = self.query_one("#bracket_title", Static)
        stage_info = self.query_one("#comp_stage", Static)
        group_table = self.query_one("#group_table", SortableTable)
        bracket = self.query_one("#bracket", SortableTable)
        group_table.clear()
        bracket.clear()
        if self.event_id is None:
            title.update(strings.BRACKET_NONE)
            stage_info.update("")
            return
        event = career.circuit_rules.event(self.event_id)
        group = self._group_for(event)
        state = self.state(event)
        runner = self._runner(event, group)
        title.update(strings.BRACKET_HEADING.format(event=event.name, group=group))
        stage_info.update(self._stage_text(event, runner))
        if state == "running" and runner is not None:
            lines = runner.lines()
            alive = {team: runner.still_in(team) for team in runner.seeded}
            place = 0
            last_pool = None
            for row in standings(lines):
                place = 1 if row.pool != last_pool else place + 1
                last_pool = row.pool
                in_text = strings.TEAM_IN if alive.get(row.team) else strings.TEAM_OUT
                group_table.add_row(
                    row.pool or event.stages[0].name,
                    str(place),
                    self._team_text(row.team),
                    str(row.wins),
                    str(row.losses),
                    f"{row.map_diff:+d}",
                    "",
                    in_text,
                    key=f"{row.pool}:{row.team}",
                )
            for index, line in enumerate(lines):
                if line.played:
                    a_won = line.winner == line.a
                    a_maps = line.winner_maps if a_won else line.loser_maps
                    b_maps = line.loser_maps if a_won else line.winner_maps
                    score = f"{a_maps}-{b_maps}"
                    a_name, b_name = self._team_text(line.a), self._team_text(line.b)
                    (a_name if a_won else b_name).stylize("bold")
                else:
                    score = strings.UPCOMING
                    a_name, b_name = self._team_text(line.a), self._team_text(line.b)
                bracket.add_row(line.label, a_name, score, b_name, key=f"s{index}")
        elif state == "done":
            order = career.circuit.placements[event.id].get(group, [])
            exits = career.circuit.exits.get(event.id, {})
            for place, team_id in enumerate(order, start=1):
                record = exits.get(team_id)
                result = strings.STATUS_CHAMPION if place == 1 else self.exit_text(record)
                split = event.prize_split
                prize = event.prize_pool * split[place - 1] // 100 if place <= len(split) else 0
                group_table.add_row(
                    strings.FINAL_STANDINGS,
                    str(place),
                    self._team_text(team_id),
                    "",
                    "",
                    "",
                    f"{prize:,}" if prize else "-",
                    result,
                    key=team_id,
                )
        else:
            group_table.add_row("", "", strings.NOT_STARTED, "", "", "", "", "", key="none")
        group_table.resort()
        bracket.resort()

    # ------------------------------------------------------------ events

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.data_table.id == "events" and event.row_key.value is not None:
            event.stop()
            if self.event_id != str(event.row_key.value):
                self.event_id = str(event.row_key.value)
                self._fill_event()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Enter on an event opens its standings; Enter on a team opens its club page."""
        if event.data_table.id == "events":
            event.stop()
            self.query_one("#comp_tabs", TabbedContent).active = "comp_event"
            return
        if event.data_table.id not in ("cp_table", "group_table"):
            return
        event.stop()
        key = str(event.row_key.value or "").split(":")[-1]
        if key in self.career.world.teams:
            self.post_message(OpenClub(key))

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "comp_region":
            event.stop()
            self.group = str(event.value)
            self.refresh_view()
