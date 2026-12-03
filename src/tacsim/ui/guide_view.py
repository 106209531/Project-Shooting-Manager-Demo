# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""The Guide page: the assistant manager's notes on every part of the game, a list of
shortcuts, and the switch for first-visit page hints."""

from __future__ import annotations

from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Static

from tacsim.career.guide import ASSISTANT, TOPICS
from tacsim.career.season import Career
from tacsim.ui import keys, strings
from tacsim.ui.sortable_table import FitTable


class GuideView(Horizontal):
    """Call ``refresh_view()`` after each day."""

    def __init__(self, career: Career, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.career = career
        self.topic = TOPICS[0][0]

    def compose(self) -> ComposeResult:
        with Vertical(id="guide_topics_box", classes="panel"):
            yield Static(strings.GUIDE_TOPICS, classes="panel-title")
            yield FitTable(id="guide_topics", cursor_type="row", show_header=False)
            yield Button("", id="guide_hints")
        with Vertical(classes="main panel"):
            yield Static(id="guide_text", classes="panel-body")

    def on_mount(self) -> None:
        table = self.query_one("#guide_topics", FitTable)
        table.add_columns(strings.GUIDE_TOPICS)
        for topic, title, _ in TOPICS:
            table.add_row(title, key=topic)
        table.add_row(strings.GUIDE_KEYS, key="keys")

    def refresh_view(self) -> None:
        self.query_one("#guide_hints", Button).label = (
            strings.GUIDE_HINTS_ON if self.career.hints else strings.GUIDE_HINTS_OFF
        )
        self._show(self.topic)

    def _show(self, topic: str) -> None:
        self.topic = topic
        text = Text()
        if topic == "keys":
            text.append(strings.GUIDE_KEYS + "\n\n", style="bold #f0c040")
            for key, _, label, _ in keys.HUB_KEYS:
                text.append(f"{keys.pretty(key):<16}", style="bold")
                text.append(label + "\n")
            for key, label in keys.COMMON_KEYS:
                text.append(f"{key:<16}", style="bold")
                text.append(label + "\n")
        else:
            for name, title, body in TOPICS:
                if name == topic:
                    text.append(title + "\n", style="bold #f0c040")
                    text.append(strings.GUIDE_FROM.format(sender=ASSISTANT) + "\n\n", style="dim")
                    text.append(body)
        self.query_one("#guide_text", Static).update(text)

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.data_table.id == "guide_topics" and event.row_key.value is not None:
            event.stop()
            self._show(str(event.row_key.value))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "guide_hints":
            event.stop()
            self.career.hints = not self.career.hints
            self.refresh_view()
