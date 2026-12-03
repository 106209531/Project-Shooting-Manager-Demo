# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""Shown after a dismissal: the clubs that want the manager. Choosing one continues the
career there (same save)."""

from __future__ import annotations

from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from tacsim.career.season import Career
from tacsim.core.ratings import format_rating
from tacsim.ui import strings
from tacsim.ui.sortable_table import SortableTable

COLUMNS = ("Club", "Region", "Reputation", "Place", "Starters average", "Funds")


class JobOffersScreen(ModalScreen[str]):
    """Returns the id of the chosen club."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("enter", "accept", strings.JOB_ACCEPT, show=True),
    ]
    DEFAULT_CSS = """
    JobOffersScreen { align: center middle; }
    #job_box {
        width: 110; height: auto; max-height: 30;
        border: thick $accent; background: $panel; padding: 1 2;
    }
    #job_table { height: auto; max-height: 10; }
    """

    def __init__(self, career: Career) -> None:
        super().__init__()
        self.career = career

    def compose(self) -> ComposeResult:
        with Vertical(id="job_box"):
            yield Static(strings.JOB_TITLE, classes="panel-title")
            yield Static(id="job_text", classes="panel-body")
            yield SortableTable(id="job_table", cursor_type="row")
            with Horizontal(classes="toolbar"):
                yield Button(strings.JOB_ACCEPT, id="job_accept", variant="success")

    def on_mount(self) -> None:
        career = self.career
        world = career.world
        board = career.board
        self.query_one("#job_text", Static).update(
            Text(
                strings.JOB_TEXT.format(
                    reputation=board.manager_reputation, clubs=len(board.clubs), titles=board.titles
                )
            )
        )
        table = self.query_one("#job_table", SortableTable)
        table.add_columns(*COLUMNS)
        for team_id in board.offers:
            team = world.teams[team_id]
            starters = [world.players[p].average for p in team.roster]
            average = sum(starters) // len(starters) if starters else 0
            table.add_row(
                team.name,
                team.region.value,
                str(team.reputation),
                str(career.standings(team_id)),
                format_rating(average),
                f"{team.funds:,}",
                key=team_id,
            )
        table.resort()
        table.focus()

    def action_accept(self) -> None:
        team_id = self.query_one("#job_table", SortableTable).selected_key()
        if team_id is not None:
            self.dismiss(team_id)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "job_accept":
            event.stop()
            self.action_accept()
