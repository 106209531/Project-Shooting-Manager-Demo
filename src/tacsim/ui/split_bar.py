# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""A bar that splits 100 points between practice, rest, and stream.

Drag either handle with the mouse, or focus the bar and use left/right (up/down picks
the handle). The three shares always add up to 100.
"""

from __future__ import annotations

from typing import ClassVar

from rich.text import Text
from textual import events
from textual.binding import Binding, BindingType
from textual.message import Message
from textual.widget import Widget

from tacsim.ui import strings

TOTAL = 100
DRAG_STEP = 5  # dragging snaps to multiples of this
KEY_STEP = 5
COLORS = ("#6D4AFF", "#22C55E", "#F0C040")  # practice, rest, stream


class SplitBar(Widget, can_focus=True):
    DEFAULT_CSS = """
    SplitBar { height: 4; padding: 0 1; }
    SplitBar:focus { background: $boost; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("left", "nudge(-1)", strings.BAR_LEFT, show=False),
        Binding("right", "nudge(1)", strings.BAR_RIGHT, show=False),
        Binding("up,down", "switch_handle", strings.BAR_SWITCH, show=False),
    ]

    class Changed(Message):
        def __init__(self, bar: SplitBar) -> None:
            super().__init__()
            self.bar = bar

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self.first = 75  # practice ends here
        self.second = 100  # rest ends here; stream fills the rest
        self.active = 0
        self._dragging: int | None = None

    # ------------------------------------------------------------ state

    def load(self, *, practice: int, rest: int) -> None:
        self.first = max(0, min(TOTAL, practice))
        self.second = max(self.first, min(TOTAL, practice + rest))
        self.refresh()

    @property
    def practice(self) -> int:
        return self.first

    @property
    def rest(self) -> int:
        return self.second - self.first

    @property
    def stream(self) -> int:
        return TOTAL - self.second

    def _set(self, handle: int, value: int) -> None:
        if handle == 0:
            self.first = max(0, min(self.second, value))
        else:
            self.second = max(self.first, min(TOTAL, value))
        self.refresh()
        self.post_message(self.Changed(self))

    # ------------------------------------------------------------ geometry

    @property
    def _width(self) -> int:
        return max(10, self.size.width - 2)

    def _x(self, value: int) -> int:
        return round(value / TOTAL * self._width)

    def _value(self, x: int) -> int:
        raw = max(0, min(self._width, x)) / self._width * TOTAL
        return round(raw / DRAG_STEP) * DRAG_STEP

    # ------------------------------------------------------------ input

    def on_mouse_down(self, event: events.MouseDown) -> None:
        x = event.x - 1  # padding
        positions = (self._x(self.first), self._x(self.second))
        if positions[0] == positions[1]:  # stacked handles: pick by direction later
            nearest = 0 if x < positions[0] else 1
        else:
            nearest = min((0, 1), key=lambda h: abs(positions[h] - x))
        self.active = nearest
        self._dragging = nearest
        self.capture_mouse()
        self._set(nearest, self._value(x))

    def on_mouse_move(self, event: events.MouseMove) -> None:
        if self._dragging is not None:
            self._set(self._dragging, self._value(event.x - 1))

    def on_mouse_up(self, event: events.MouseUp) -> None:
        if self._dragging is not None:
            self._dragging = None
            self.release_mouse()

    def action_nudge(self, direction: int) -> None:
        current = self.first if self.active == 0 else self.second
        self._set(self.active, current + direction * KEY_STEP)

    def action_switch_handle(self) -> None:
        self.active = 1 - self.active
        self.refresh()

    # ------------------------------------------------------------ drawing

    def render(self) -> Text:
        width = self._width
        first, second = self._x(self.first), self._x(self.second)
        bar = Text()
        for x in range(width + 1):
            if x in (first, second):
                handle = 0 if x == first else 1
                if first == second:
                    handle = self.active
                style = "bold reverse #ffffff" if handle == self.active else "bold #ffffff"
                bar.append("┃", style=style)
            elif x < first:
                bar.append("█", style=COLORS[0])
            elif x < second:
                bar.append("█", style=COLORS[1])
            else:
                bar.append("█", style=COLORS[2])
        labels = Text()
        for index, (label, value) in enumerate(
            (
                (strings.TRAIN_PRACTICE, self.practice),
                (strings.TRAIN_REST, self.rest),
                (strings.TRAIN_STREAM, self.stream),
            )
        ):
            if index:
                labels.append("   ")
            labels.append(f"{label} {value}%", style=f"bold {COLORS[index]}")
        hint = Text(strings.TRAIN_BAR_HINT, style="dim italic")
        return Text("\n").join([bar, labels, hint])
