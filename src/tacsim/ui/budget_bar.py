# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""A bar that splits the board's season pool between wages, transfers, and academy.

Drag either handle with the mouse, or focus the bar and use left/right (up/down picks
the handle). The total never changes: transfers take whatever wages and academy leave.
Wages and academy are monthly budgets, so they count 13 times in the season pool.
"""

from __future__ import annotations

from typing import ClassVar

from rich.text import Text
from textual import events
from textual.binding import Binding, BindingType
from textual.message import Message
from textual.widget import Widget

from tacsim.ui import strings

MONTHS = 13
ROUND_TO = 500  # monthly amounts move in steps of this
STEP_PERCENT = 1  # one key press moves a handle by this share of the pool
COLORS = ("#6D4AFF", "#F0C040", "#22C55E")  # wages, transfers, academy


class BudgetBar(Widget, can_focus=True):
    DEFAULT_CSS = """
    BudgetBar { height: 4; padding: 0 1; }
    BudgetBar:focus { background: $boost; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("left", "nudge(-1)", strings.BAR_LEFT, show=False),
        Binding("right", "nudge(1)", strings.BAR_RIGHT, show=False),
        Binding("up,down", "switch_handle", strings.BAR_SWITCH, show=False),
    ]

    class Changed(Message):
        def __init__(self, bar: BudgetBar) -> None:
            super().__init__()
            self.bar = bar

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self.pool = 0
        self.wages = 0  # monthly
        self.academy = 0  # monthly
        self.minimum = (0, 0, 0)  # wages monthly, transfers season, academy monthly
        self.active = 0  # 0: wages|transfers handle, 1: transfers|academy handle
        self._dragging: int | None = None

    # ------------------------------------------------------------ state

    def load(self, *, pool: int, wages: int, academy: int, minimum: tuple[int, int, int]) -> None:
        self.pool, self.wages, self.academy, self.minimum = pool, wages, academy, minimum
        self.refresh()

    @property
    def transfers(self) -> int:
        return self.pool - (self.wages + self.academy) * MONTHS

    def _round(self, monthly: float) -> int:
        return round(monthly / ROUND_TO) * ROUND_TO

    def _set_wages(self, monthly: float) -> None:
        low = self.minimum[0]
        high = (self.pool - self.minimum[1]) // MONTHS - self.academy
        self.wages = max(low, min(high, self._round(monthly)))

    def _set_academy(self, monthly: float) -> None:
        low = self.minimum[2]
        high = (self.pool - self.minimum[1]) // MONTHS - self.wages
        self.academy = max(low, min(high, self._round(monthly)))

    def _changed(self) -> None:
        self.refresh()
        self.post_message(self.Changed(self))

    # ------------------------------------------------------------ geometry

    @property
    def _width(self) -> int:
        return max(10, self.size.width - 2)

    def _handles(self) -> tuple[int, int]:
        if self.pool <= 0:
            return 0, self._width
        first = round(self.wages * MONTHS / self.pool * self._width)
        second = round((self.pool - self.academy * MONTHS) / self.pool * self._width)
        return first, second

    def _move_to(self, handle: int, x: int) -> None:
        amount = max(0, min(self._width, x)) / self._width * self.pool
        if handle == 0:
            self._set_wages(amount / MONTHS)
        else:
            self._set_academy((self.pool - amount) / MONTHS)
        self._changed()

    # ------------------------------------------------------------ input

    def on_mouse_down(self, event: events.MouseDown) -> None:
        handles = self._handles()
        x = event.x - 1  # padding
        nearest = min((0, 1), key=lambda h: abs(handles[h] - x))
        self.active = nearest
        self._dragging = nearest
        self.capture_mouse()
        self._move_to(nearest, x)

    def on_mouse_move(self, event: events.MouseMove) -> None:
        if self._dragging is not None:
            self._move_to(self._dragging, event.x - 1)

    def on_mouse_up(self, event: events.MouseUp) -> None:
        if self._dragging is not None:
            self._dragging = None
            self.release_mouse()

    def action_nudge(self, direction: int) -> None:
        step = self.pool * STEP_PERCENT / 100 / MONTHS
        if self.active == 0:
            self._set_wages(self.wages + direction * max(ROUND_TO, step))
        else:  # moving the right handle right shrinks the academy
            self._set_academy(self.academy - direction * max(ROUND_TO, step))
        self._changed()

    def action_switch_handle(self) -> None:
        self.active = 1 - self.active
        self.refresh()

    # ------------------------------------------------------------ drawing

    def render(self) -> Text:
        width = self._width
        first, second = self._handles()
        bar = Text()
        for x in range(width + 1):
            if x in (first, second):
                handle = 0 if x == first else 1
                style = "bold reverse #ffffff" if handle == self.active else "bold #ffffff"
                bar.append("┃", style=style)
            elif x < first:
                bar.append("█", style=COLORS[0])
            elif x < second:
                bar.append("█", style=COLORS[1])
            else:
                bar.append("█", style=COLORS[2])
        labels = Text()
        labels.append(strings.BAR_WAGES.format(amount=self.wages), style=f"bold {COLORS[0]}")
        labels.append("   ")
        labels.append(
            strings.BAR_TRANSFERS.format(amount=self.transfers), style=f"bold {COLORS[1]}"
        )
        labels.append("   ")
        labels.append(strings.BAR_ACADEMY.format(amount=self.academy), style=f"bold {COLORS[2]}")
        labels.append("   " + strings.BAR_TOTAL.format(amount=self.pool), style="dim")
        hint = Text(strings.BAR_HINT, style="dim italic")
        return Text("\n").join([bar, labels, hint])
