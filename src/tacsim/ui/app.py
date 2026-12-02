"""Textual application entry point (``uv run tacsim``).

M0 only shows a placeholder screen. Screens for squad, calendar, and matches come
with later milestones; they render event lists produced by the logic layers.
"""

from __future__ import annotations

from typing import ClassVar

from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.widgets import Footer, Header, Static

from tacsim import __version__

_WELCOME = (
    "ZPC Manager (working title)\n\n"
    f"Version {__version__} - milestone M0 (foundations).\n"
    "The match engine arrives in M2. Press q to quit."
)


class TacsimApp(App[None]):
    TITLE = "Tacsim"
    SUB_TITLE = "Esports management simulation"
    BINDINGS: ClassVar[list[BindingType]] = [Binding("q", "quit", "Quit")]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(_WELCOME, id="welcome")
        yield Footer()


def main() -> None:
    TacsimApp().run()
