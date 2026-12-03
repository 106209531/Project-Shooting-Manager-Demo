# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""The Club page: the best of a club (standing, trophies, star players, staff, sponsors,
playstyle, recent form) and its squad. Any club can be opened, from the selector here or
with Enter on a team in Competitions.
"""

from __future__ import annotations

from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.widgets import Button, DataTable, Select, Static

from tacsim.career import manager
from tacsim.career.club import board_status, club_profile
from tacsim.career.season import Career
from tacsim.core.ratings import format_rating
from tacsim.management.board import mood
from tacsim.ui import strings
from tacsim.ui.player_card import player_card
from tacsim.ui.sortable_table import SortableTable

COLUMNS = ("Player", "Squad", "Role", "Age", "Average", "Potential", "Contract ends")
STYLE_BAR = 20


def _range(low_high: tuple[int, int]) -> str:
    low, high = low_high
    return format_rating(low) if low == high else f"{format_rating(low)}-{format_rating(high)}"


class OpenClub(Message):
    """Ask the hub to open a club's page (sent from other pages)."""

    def __init__(self, team_id: str) -> None:
        super().__init__()
        self.team_id = team_id


class ClubView(Horizontal):
    """Call ``refresh_view()`` after each week; ``show_team(id)`` opens a club."""

    def __init__(self, career: Career, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.career = career
        self.team_id = manager.my_team(career).id

    def compose(self) -> ComposeResult:
        world = self.career.world
        teams = sorted(world.teams.values(), key=lambda t: (t.region.value, t.name))
        with Vertical(id="club_left", classes="panel"):
            with Horizontal(classes="toolbar"):
                yield Select[str](
                    [(f"{t.region.value} | {t.name} ({t.tag})", t.id) for t in teams],
                    id="club_select",
                    value=self.team_id,
                    allow_blank=False,
                )
                yield Button(strings.CLUB_MINE, id="club_mine")
            yield Static(id="club_profile", classes="panel-body")
        with Vertical(classes="main panel"):
            yield Static(strings.CLUB_ROSTER, classes="panel-title")
            yield SortableTable(id="club_roster", cursor_type="row")
            yield Static(strings.CARD_EMPTY, id="club_card", classes="card")

    def on_mount(self) -> None:
        self.query_one("#club_roster", SortableTable).add_columns(*COLUMNS)

    def show_team(self, team_id: str) -> None:
        self.team_id = team_id
        select = self.query_one("#club_select", Select)
        if select.value != team_id:
            select.value = team_id  # refreshes through on_select_changed
        else:
            self.refresh_view()

    # ------------------------------------------------------------ refresh

    def refresh_view(self) -> None:
        self.query_one("#club_profile", Static).update(self._profile())
        self._fill_roster()

    def _profile(self) -> Text:
        career = self.career
        world = career.world
        team = world.teams[self.team_id]
        profile = club_profile(career, self.team_id)
        text = Text()
        text.append(
            strings.CLUB_HEADER.format(name=team.name, tag=team.tag) + "\n", style="bold #f0c040"
        )
        text.append(
            strings.CLUB_REGION.format(
                region=team.region.value, rep=team.reputation, fans=profile.fans
            )
            + "\n"
        )
        text.append(
            strings.CLUB_STANDING.format(
                points=profile.points,
                place=profile.place,
                teams=profile.teams,
                region=team.region.value,
            )
            + "\n"
        )
        text.append(strings.CLUB_VALUE.format(value=profile.value) + "\n")
        if self.team_id == manager.my_team(career).id:
            board = career.board
            text.append("\n" + strings.CLUB_BOARD + "\n", style="bold underline")
            filled = board.confidence * STYLE_BAR // 100
            colour = (
                "#4ade80"
                if board.confidence >= 60
                else "#facc15"
                if board.confidence >= 35
                else "#f87171"
            )
            text.append("  ")
            text.append("█" * filled, style=colour)
            text.append("░" * (STYLE_BAR - filled), style="dim")
            text.append(f" {board.confidence} ({mood(board.confidence)})\n")
            for status in board_status(career):
                mark, style = ("✓", "#4ade80") if status.on_track else ("✗", "#f87171")
                text.append(f"  {mark} ", style=style)
                text.append(status.text + "\n")
            text.append(
                strings.CLUB_MANAGER.format(
                    reputation=board.manager_reputation, titles=board.titles, clubs=len(board.clubs)
                )
                + "\n"
            )
        text.append("\n" + strings.CLUB_TROPHIES + "\n", style="bold underline")
        if profile.trophies:
            for season, event_id in profile.trophies:
                name = career.circuit_rules.event(event_id).name
                text.append(f"  {season} {name}\n", style="#f0c040")
        else:
            text.append(strings.CLUB_NO_TROPHIES + "\n", style="dim")
        text.append("\n" + strings.CLUB_SEASON + "\n", style="bold underline")
        for event_id, place, teams in profile.placements:
            name = career.circuit_rules.event(event_id).name
            text.append(f"  {name}: {place}/{teams}\n")
        text.append(
            "  "
            + strings.CLUB_RECENT.format(recent=", ".join(profile.recent) or strings.CLUB_NONE)
            + "\n"
        )
        text.append("\n" + strings.CLUB_BEST + "\n", style="bold underline")
        for player_id in profile.best:
            player = world.players[player_id]
            average = _range(manager.scouted(career, player)["average"])
            text.append(
                strings.CLUB_BEST_LINE.format(
                    handle=player.handle,
                    role=player.primary_role.value,
                    age=player.age,
                    average=average,
                )
                + "\n"
            )
        text.append(
            "\n"
            + strings.CLUB_STAFF.format(coach=profile.head_coach, analyst=profile.analyst)
            + "\n"
        )
        text.append(
            strings.CLUB_SPONSORS.format(names=", ".join(profile.sponsors) or strings.CLUB_NONE)
            + "\n"
        )
        text.append("\n" + strings.CLUB_STYLE + "\n", style="bold underline")
        for field, label in strings.CLUB_STYLE_NAMES.items():
            value = round(getattr(team, field) * 100)
            filled = value * STYLE_BAR // 100
            text.append(f"  {label:<16}")
            text.append("█" * filled, style="#6D4AFF")
            text.append("░" * (STYLE_BAR - filled), style="dim")
            text.append(f" {value}%\n")
        return text

    def _fill_roster(self) -> None:
        career = self.career
        world = career.world
        team = world.teams[self.team_id]
        table = self.query_one("#club_roster", SortableTable)
        selected = table.selected_key()
        table.clear()
        groups = (
            (team.roster, strings.TRAIN_STARTER),
            (team.bench, strings.TRAIN_BENCH),
            (team.academy, strings.TRAIN_ACADEMY),
        )
        for members, label in groups:
            for player_id in members:
                player = world.players[player_id]
                seen = manager.scouted(career, player)
                contract = player.contract
                table.add_row(
                    player.handle,
                    label,
                    player.primary_role.value,
                    str(player.age),
                    _range(seen["average"]),
                    _range(seen["potential"]),
                    str(contract.end_season) if contract else "-",
                    key=player_id,
                )
        table.resort()
        if selected is not None:
            table.move_to_key(selected)
        self._show_card(table.selected_key())

    def _show_card(self, player_id: str | None) -> None:
        card = self.query_one("#club_card", Static)
        player = self.career.world.players.get(player_id or "")
        card.update(player_card(self.career, player) if player else strings.CARD_EMPTY)

    # ------------------------------------------------------------ input

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "club_select":
            event.stop()
            self.team_id = str(event.value)
            self.refresh_view()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "club_mine":
            event.stop()
            self.show_team(manager.my_team(self.career).id)

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.data_table.id == "club_roster":
            event.stop()
            self._show_card(None if event.row_key.value is None else str(event.row_key.value))
