# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""A data table whose headers sort it: click a header for ascending order, click it
again for descending. The order is kept when the table is filled again.

Rows must be added with a ``key`` so that selection never depends on the row position:
read the selected row with ``selected_key()``. Call ``resort()`` after filling.
"""

from __future__ import annotations

import re
from typing import Any

from rich.text import Text
from textual.widgets import DataTable

NUMBER = re.compile(r"[-+]?\d+(?:\.\d+)?")
RANGE = re.compile(r"^(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)$")
UP, DOWN = " ▲", " ▼"


def sort_value(value: Any) -> tuple[int, float, str]:
    """Numbers sort as numbers (ranges by their midpoint), everything else as text."""
    text = value.plain if isinstance(value, Text) else str(value)
    cleaned = text.strip().replace(",", "").replace("%", "")
    span = RANGE.match(cleaned)
    if span:
        return 0, (float(span.group(1)) + float(span.group(2))) / 2, ""
    found = NUMBER.search(cleaned)
    if found:
        return 0, float(found.group()), ""
    return 1, 0.0, cleaned.lower()


MIN_COLUMN = 4  # a column is never cut narrower than this
SCROLLBAR = 2


def cell_width(value: Any) -> int:
    text = value if isinstance(value, Text) else Text(str(value))
    return max((Text(line).cell_len for line in text.plain.splitlines()), default=0)


class FitTable(DataTable[Any]):
    """A data table that never scrolls sideways: when the columns are wider than the
    table, the widest ones are cut (call ``fit()`` after filling; it also runs on resize)."""

    def fit(self) -> None:
        columns = list(self.columns.values())
        if not columns or self.size.width <= 0:
            return
        natural: list[int] = []
        for column in columns:
            widest = cell_width(column.label)
            for row in self.ordered_rows:
                widest = max(widest, cell_width(self.get_cell(row.key, column.key)))
            natural.append(widest)
        room = self.size.width - SCROLLBAR - 2 * self.cell_padding * len(columns)
        widths = list(natural)
        while sum(widths) > room:
            widest = max(range(len(widths)), key=lambda i: widths[i])
            if widths[widest] <= MIN_COLUMN:
                break
            widths[widest] -= 1
        for column, width, full in zip(columns, widths, natural, strict=True):
            column.auto_width = width == full
            column.width = width
        self._require_update_dimensions = True
        self.refresh(layout=True)

    def on_resize(self) -> None:
        self.fit()


class SortableTable(FitTable):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._titles: list[str] = []
        self.sorting: tuple[int, bool] | None = None  # (column, descending)

    def add_columns(self, *labels: Any) -> list[Any]:
        self._titles = [str(label) for label in labels]
        return super().add_columns(*labels)

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected) -> None:
        if event.data_table is not self:
            return
        event.stop()
        column = event.column_index
        current = self.sorting
        descending = not current[1] if current is not None and current[0] == column else False
        self.sorting = (column, descending)
        self.resort()

    def resort(self) -> None:
        """Apply the chosen order (call after filling) and mark the sorted header."""
        keys = list(self.columns)
        for index, column_key in enumerate(keys):
            arrow = ""
            if self.sorting is not None and self.sorting[0] == index:
                arrow = DOWN if self.sorting[1] else UP
            if index < len(self._titles):
                self.columns[column_key].label = Text(self._titles[index] + arrow)
        if self.sorting is None or self.sorting[0] >= len(keys) or not self.row_count:
            self.fit()
            return
        column, descending = self.sorting
        selected = self.selected_key()

        def by_value(value: Any) -> tuple[int, float, str]:
            if isinstance(value, tuple):
                value = value[0]
            return sort_value(value)

        self.sort(keys[column], key=by_value, reverse=descending)
        if selected is not None:
            self.move_to_key(selected)
        self.fit()

    def selected_key(self) -> str | None:
        """Key of the row under the cursor, or None for an empty table."""
        if not self.row_count or not 0 <= self.cursor_row < self.row_count:
            return None
        row_key = self.ordered_rows[self.cursor_row].key
        return None if row_key.value is None else str(row_key.value)

    def move_to_key(self, key: str) -> None:
        for index, row in enumerate(self.ordered_rows):
            if row.key.value == key:
                self.move_cursor(row=index)
                return
