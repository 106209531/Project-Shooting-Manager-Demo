# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""Textual application entry point (``uv run tacsim``): start or load a career, then
manage your team week by week."""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar

from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal
from textual.screen import Screen
from textual.theme import Theme
from textual.widgets import Button, Footer, Header, Input, Label, Static

from tacsim import __version__
from tacsim.career.persistence import load_career
from tacsim.career.season import Career
from tacsim.core.ratings import format_rating
from tacsim.schema.loader import DataSet, validate_data_dir
from tacsim.ui import strings
from tacsim.ui.hub_screen import HubScreen
from tacsim.ui.sortable_table import SortableTable

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = REPO_ROOT / "data"
SAVE_PATH = REPO_ROOT / "saves" / "career.json"

CSS = """
Screen { background: $background; }
#score, #title, #prompt { padding: 0 1; }
#message { color: $warning; padding: 0 1; height: auto; }
DataTable { height: 1fr; background: $surface; }
DataTable > .datatable--header { background: $panel; color: $accent; text-style: bold; }
#log { height: 1fr; border: round $primary; }
#controls { height: auto; }
Horizontal { height: auto; }
Select { width: 26; }
Input { width: 18; }
.lineup_name { width: 28; padding: 1 1 0 1; }
#expected { padding: 1 1 0 1; }

/* hub: top bar, side bar, pages */
#topbar { height: 3; background: #2A1F5C; border-bottom: tall $accent; }
#club { width: 1fr; height: 3; padding: 1 2; }
#page_title { width: 1fr; height: 3; padding: 1 0; text-style: bold; color: $accent;
              content-align: center middle; }
#status { width: auto; height: 3; padding: 0 2; content-align: right middle; }
#continue { height: 3; min-width: 18; margin: 0 1 0 0; }
#body { height: 1fr; }
#sidebar { width: 22; height: 1fr; background: $panel; padding: 1 0; }
.nav { width: 100%; height: 3; border: none; background: $panel; margin: 0; }
.nav:hover { background: $primary-darken-1; }
.nav.active { background: $primary; text-style: bold; }
#pages { width: 1fr; height: 1fr; padding: 0 1; }
#pages > * { height: 1fr; }
.main { width: 1fr; height: 1fr; }
.panel { border: round $primary-lighten-1; padding: 0 1; height: 1fr; }
.panel-title { text-style: bold; color: $accent; height: auto; padding: 0 0 0 0; }
.panel-body { height: auto; padding: 0 0 1 1; }
.card { width: 46; height: 1fr; border: round $accent; padding: 0 1; overflow-y: auto; }
.toolbar { height: auto; }
.toolbar-label { width: auto; padding: 1 1; }
.toolbar-info { width: 1fr; padding: 1 2; color: $accent; }
#page_home { height: 1fr; }
.home_row { height: 1fr; }
.home_row > .panel { width: 1fr; }
#page_schedule, #page_club, #page_inbox { height: 1fr; }
#mail_folders_box { width: 24; }
#mail_reader_box { width: 48; overflow-y: auto; }
DataTable { overflow-x: hidden; }
.toolbar { overflow-x: hidden; }
#sched_grid { height: auto; max-height: 28; }
#club_left { width: 52; overflow-y: auto; }
#club_roster { height: 1fr; }
#club_card { width: 1fr; height: 1fr; }
#market_count { padding: 0 1; color: $text-muted; }
#comp_tabs { height: 1fr; }
#comp_tabs TabPane { height: 1fr; padding: 0; }
#events { height: 8; }
#cp_table { height: 1fr; }
#group_table { height: 1fr; }
#fin_tabs { height: 1fr; }
#page_training { height: 1fr; }
#train_editor { width: 48; height: 1fr; overflow-y: auto; }
#dev_notes_box { width: 40; height: 1fr; overflow-y: auto; }
#staff_card { width: 1fr; height: 14; }
#page_staff, #page_development { height: 1fr; }
#train_attributes { height: auto; max-height: 11; }
#fin_tabs TabPane { height: 1fr; padding: 0; }
#staff_tabs { height: 1fr; }
#staff_tabs TabPane { height: 1fr; padding: 0; }
#fin_body, #spon_body { height: 1fr; }
#spon_right { height: 1fr; }
#brands { height: 1fr; }
#fin_right { height: 1fr; }
#ledger { height: 1fr; }
#budgets { height: 5; }
#offers { height: 1fr; }
#sponsor_table { height: 9; }
HelpScreen { align: center middle; }
#help_box { width: 70; height: auto; max-height: 90%; border: round $accent;
            background: $surface; padding: 1 2; }
#help_table { height: auto; max-height: 30; }
"""


#: A dark navy and violet look with a gold accent, in the style of PC management games.
THEME = Theme(
    name="zpc",
    primary="#6D4AFF",
    secondary="#3B3561",
    accent="#F0C040",
    warning="#F59E0B",
    error="#EF4444",
    success="#22C55E",
    foreground="#E8E6F0",
    background="#12101C",
    surface="#1B1828",
    panel="#262138",
    dark=True,
)


class StartScreen(Screen[None]):
    BINDINGS: ClassVar[list[BindingType]] = [Binding("q", "app.quit", "Quit")]

    def __init__(self, data: DataSet) -> None:
        super().__init__()
        self.data = data

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(f"{strings.GAME_TITLE} {__version__} - {strings.START_HEADING}", id="title")
        with Horizontal():
            yield Label(strings.SEED_LABEL)
            yield Input(value="1", id="seed")
            yield Button(strings.START_BUTTON, id="start", variant="primary")
            yield Button(strings.LOAD_BUTTON, id="load")
        yield SortableTable(id="teams", cursor_type="row")
        yield Static(id="message")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#teams", SortableTable)
        table.add_columns("Tag", "Team", "Region", "Reputation", "Starter rating")
        players = {player.id: player for player in self.data.players}
        teams = sorted(self.data.teams, key=lambda t: (t.region.value, -t.reputation, t.id))
        for team in teams:
            ratings = [
                sum(players[pid].attributes.model_dump().values()) / 9 for pid in team.roster
            ]
            average = round(sum(ratings) / len(ratings) * 100)
            table.add_row(
                team.tag,
                team.name,
                team.region.value,
                str(team.reputation),
                format_rating(average),
                key=team.id,
            )

    def _open(self, career: Career) -> None:
        self.app.switch_screen(HubScreen(career, SAVE_PATH))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        message = self.query_one("#message", Static)
        if event.button.id == "start":
            team_id = self.query_one("#teams", SortableTable).selected_key()
            if team_id is None:
                message.update(strings.NO_TEAM_SELECTED)
                return
            seed_text = self.query_one("#seed", Input).value.strip()
            seed = int(seed_text) if seed_text.isdigit() else 1
            self._open(Career(self.data, seed, manager_team_id=team_id))
        elif event.button.id == "load":
            if not SAVE_PATH.is_file():
                message.update(strings.NO_SAVE_FOUND.format(path=SAVE_PATH))
                return
            self._open(load_career(self.data, SAVE_PATH))


class TacsimApp(App[None]):
    ENABLE_COMMAND_PALETTE = False
    TITLE = strings.GAME_TITLE
    SUB_TITLE = strings.SUBTITLE
    CSS = CSS

    def __init__(self, data: DataSet | None = None) -> None:
        super().__init__()
        if data is None:
            report = validate_data_dir(DATA_DIR)
            if not report.ok:
                raise SystemExit("data is invalid:\n" + "\n".join(report.errors))
            data = report.data
        self.data = data

    def on_mount(self) -> None:
        self.register_theme(THEME)
        self.theme = THEME.name
        self.push_screen(StartScreen(self.data))

    def compose(self) -> ComposeResult:
        yield from ()


def main() -> None:
    TacsimApp().run()
