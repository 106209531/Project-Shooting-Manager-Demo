# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""Keyboard shortcuts: one table per screen, used both for the bindings and for the help
overlay (``?``), so the two can never disagree."""

from __future__ import annotations

from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Static

from tacsim.ui import strings
from tacsim.ui.sortable_table import SortableTable

#: (key, action, help text, shown in the footer)
type KeySpec = tuple[str, str, str, bool]

HUB_KEYS: tuple[KeySpec, ...] = (
    ("space", "continue", strings.KEY_CONTINUE, True),
    ("n", "next_day", strings.NEXT_DAY, False),
    ("m", "continue_to_match", strings.KEY_TO_MATCH, True),
    ("q", "cycle_page(-1)", strings.KEY_PREVIOUS_PAGE, False),
    ("e", "cycle_page(1)", strings.KEY_NEXT_PAGE, False),
    ("left_square_bracket", "cycle_tab(-1)", strings.KEY_PREVIOUS_TAB, False),
    ("right_square_bracket", "cycle_tab(1)", strings.KEY_NEXT_TAB, False),
    ("escape", "back", strings.KEY_BACK, False),
    ("ctrl+s", "save", strings.SAVE, True),
    ("question_mark", "help", strings.KEY_HELP, True),
    ("ctrl+q", "app.quit", strings.KEY_QUIT, True),
)

SERIES_KEYS: tuple[KeySpec, ...] = (
    ("space", "advance", strings.KEY_ADVANCE, True),
    ("h", "play_half", strings.PLAY_HALF, True),
    ("end,x", "sim_end", strings.SIM_TO_END, True),
    ("t", "timeout", strings.KEY_TIMEOUT, True),
    ("o", "report", strings.REPORT_KEY, True),
    ("d", "delegate", strings.KEY_DELEGATE, True),
    ("m", "toggle_mode", strings.KEY_TOGGLE_MODE, False),
    ("question_mark", "help", strings.KEY_HELP, True),
)

#: Keys handled by widgets themselves, listed in the help for completeness.
COMMON_KEYS: tuple[tuple[str, str], ...] = (
    ("1-9, 0", strings.KEY_PAGES),
    ("enter", strings.KEY_ENTER),
    ("tab / shift+tab", strings.KEY_FOCUS),
    ("click a column header", strings.KEY_SORT),
)


def bindings(specs: tuple[KeySpec, ...]) -> list[BindingType]:
    return [Binding(key, action, text, show=show) for key, action, text, show in specs]


def _pretty(key: str) -> str:
    names = {
        "left_square_bracket": "[",
        "right_square_bracket": "]",
        "question_mark": "?",
        "escape": "esc",
        "end,x": "end / x",
    }
    return names.get(key, key)


class HelpScreen(ModalScreen[None]):
    """The list of shortcuts for the screen that opened it."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape,question_mark,enter", "close", strings.KEY_BACK)
    ]

    def __init__(self, title: str, specs: tuple[KeySpec, ...], *, common: bool) -> None:
        super().__init__()
        self.title_text = title
        self.specs = specs
        self.common = common

    def compose(self) -> ComposeResult:
        with Vertical(id="help_box"):
            yield Static(self.title_text, classes="panel-title")
            yield SortableTable(id="help_table", cursor_type="none", show_cursor=False)
            yield Static(strings.KEY_HELP_CLOSE, classes="toolbar-info")

    def on_mount(self) -> None:
        table = self.query_one("#help_table", SortableTable)
        table.add_columns(strings.KEY_COLUMN, strings.KEY_ACTION_COLUMN)
        for index, (key, _, text, _) in enumerate(self.specs):
            table.add_row(_pretty(key), text, key=f"k{index}")
        if self.common:
            for index, (key, text) in enumerate(COMMON_KEYS):
                table.add_row(key, text, key=f"c{index}")

    def action_close(self) -> None:
        self.dismiss(None)
