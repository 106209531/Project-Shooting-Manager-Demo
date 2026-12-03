# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""The Development hub: the coaches' monthly report on every player's growth and decline
compared with the month before, by attribute group (control, judgment, mental).

The report needs at least one coach; without coaches nobody writes it.
"""

from __future__ import annotations

from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Static

from tacsim.career import manager
from tacsim.career.season import Career
from tacsim.management import staff as crew
from tacsim.models.staff import ATTRIBUTE_GROUPS, GROUP_SKILL, StaffRole
from tacsim.ui import strings
from tacsim.ui.sortable_table import SortableTable

COLUMNS = (
    "Player",
    "Control",
    "Judgment",
    "Mental",
    "Average",
    "Potential",
    "This month",
    "Trend",
)
NOTES = 3  # improvers and decliners the coaches mention


def _delta(value: int) -> Text:
    style = "#4ade80" if value > 0 else "#f87171" if value < 0 else "dim"
    return Text(f"{value / 100:+.2f}", style=style, justify="right")


def _trend(value: int) -> Text:
    if value >= 5:
        return Text(strings.DEV_UP, style="bold #4ade80")
    if value <= -5:
        return Text(strings.DEV_DOWN, style="bold #f87171")
    return Text(strings.DEV_FLAT, style="dim")


class DevelopmentView(Horizontal):
    """Call ``refresh_view()`` after each week."""

    def __init__(self, career: Career, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.career = career

    def compose(self) -> ComposeResult:
        with Vertical(classes="main panel"):
            yield Static(id="dev_title", classes="panel-title")
            yield SortableTable(id="dev_table", cursor_type="row")
        with Vertical(id="dev_notes_box", classes="panel"):
            yield Static(strings.DEV_NOTES, classes="panel-title")
            yield Static(id="dev_notes", classes="panel-body")

    def on_mount(self) -> None:
        self.query_one("#dev_table", SortableTable).add_columns(*COLUMNS)

    def refresh_view(self) -> None:
        career = self.career
        world = career.world
        team = manager.my_team(career)
        staff = career.staff
        table = self.query_one("#dev_table", SortableTable)
        table.clear()
        coaches = staff.in_role(team.id, StaffRole.COACH)
        title = self.query_one("#dev_title", Static)
        notes = self.query_one("#dev_notes", Static)
        if not coaches:
            title.update(strings.DEV_NO_COACHES)
            notes.update(strings.DEV_NO_COACHES)
            return
        title.update(strings.DEV_TITLE.format(label=staff.report_label or strings.DEV_FIRST_MONTH))
        members = [*team.senior, *team.academy]
        so_far = {
            line.player_id: line.average
            for line in crew.development_lines(staff.snapshot, world, members)
        }
        squad = {pid: strings.TRAIN_STARTER for pid in team.roster}
        squad.update({pid: strings.TRAIN_BENCH for pid in team.bench})
        squad.update({pid: strings.TRAIN_ACADEMY for pid in team.academy})
        lines = [line for line in staff.report if line.player_id in squad]
        for line in lines:
            player = world.players[line.player_id]
            table.add_row(
                player.handle,
                _delta(line.groups["control"]),
                _delta(line.groups["judgment"]),
                _delta(line.groups["mental"]),
                _delta(line.average),
                _delta(line.potential),
                _delta(so_far.get(line.player_id, 0)),
                _trend(line.average),
                key=line.player_id,
            )
        table.resort()
        notes.update(self._notes(lines, coaches))

    def _notes(self, lines: list[Any], coaches: list[Any]) -> Text:
        """Each coach comments on the players who moved most in their own group."""
        world = self.career.world
        text = Text()
        if not lines:
            text.append(strings.DEV_WAITING)
            return text
        for coach in coaches:
            group = max(GROUP_SKILL, key=lambda g, c=coach: (c.skills[GROUP_SKILL[g]], g))
            ranked = sorted(lines, key=lambda line, g=group: (-line.groups[g], line.player_id))
            text.append(
                strings.DEV_COACH.format(name=coach.name, group=strings.GROUP_NAMES[group]) + "\n",
                style="bold",
            )
            for line in ranked[:NOTES]:
                if line.groups[group] <= 0:
                    break
                best = max(ATTRIBUTE_GROUPS[group], key=lambda a, ln=line: (ln.attributes[a], a))
                text.append(
                    strings.DEV_IMPROVED.format(
                        player=world.players[line.player_id].handle,
                        change=line.groups[group] / 100,
                        attribute=strings.ATTRIBUTE_NAMES[best],
                        best=line.attributes[best] / 100,
                    )
                    + "\n",
                    style="#4ade80",
                )
            for line in reversed(ranked[-NOTES:]):
                if line.groups[group] >= 0:
                    break
                worst = min(ATTRIBUTE_GROUPS[group], key=lambda a, ln=line: (ln.attributes[a], a))
                text.append(
                    strings.DEV_DECLINED.format(
                        player=world.players[line.player_id].handle,
                        change=line.groups[group] / 100,
                        attribute=strings.ATTRIBUTE_NAMES[worst],
                        worst=line.attributes[worst] / 100,
                    )
                    + "\n",
                    style="#f87171",
                )
            text.append("\n")
        return text
