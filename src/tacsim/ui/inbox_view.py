# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""The Inbox page, laid out like a desktop mail client: folders on the left, the message
list in the middle (unread in bold), and the reading pane on the right.

Opening a message marks it read. Messages can be marked unread or deleted.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.coordinate import Coordinate
from textual.message import Message
from textual.widgets import Button, DataTable, Static

from tacsim.career import manager
from tacsim.career.season import Career
from tacsim.models.inbox import Folder, InboxMessage
from tacsim.ui import strings
from tacsim.ui.schedule_view import week_start
from tacsim.ui.sortable_table import FitTable, SortableTable

ALL, UNREAD = "all", "unread"
COLUMNS = ("", "From", "Subject", "Received")
ACTIONS = ("mail_unread", "mail_delete", "mail_all_read")
DATE = "%a %d %b"


def received(career: Career, message: InboxMessage) -> str:
    day = week_start(message.season, message.week) + timedelta(days=message.day)
    return day.strftime(DATE)


class InboxChanged(Message):
    """Unread counts changed (the hub updates its top bar)."""


class InboxView(Horizontal):
    """Call ``refresh_view()`` after each day."""

    def __init__(self, career: Career, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.career = career
        self.folder = ALL
        self._open: int | None = None

    def compose(self) -> ComposeResult:
        with Vertical(id="mail_folders_box", classes="panel"):
            yield Static(strings.MAIL_FOLDERS, classes="panel-title")
            yield FitTable(id="mail_folders", cursor_type="row", show_header=False)
        with Vertical(classes="main panel"):
            yield Static(id="mail_list_title", classes="panel-title")
            yield SortableTable(id="mail_list", cursor_type="row")
            with Horizontal(classes="toolbar"):
                yield Button(strings.MAIL_UNREAD, id="mail_unread")
                yield Button(strings.MAIL_DELETE, id="mail_delete", variant="error")
                yield Button(strings.MAIL_ALL_READ, id="mail_all_read")
        with Vertical(id="mail_reader_box", classes="panel"):
            yield Static(id="mail_reader", classes="panel-body")

    def on_mount(self) -> None:
        self.query_one("#mail_folders", FitTable).add_columns(strings.MAIL_FOLDERS, "")
        self.query_one("#mail_list", SortableTable).add_columns(*COLUMNS)

    # ------------------------------------------------------------ refresh

    def _in_folder(self, message: InboxMessage) -> bool:
        if self.folder == ALL:
            return True
        if self.folder == UNREAD:
            return not message.read
        return message.folder.value == self.folder

    def refresh_view(self) -> None:
        self._fill_folders()
        self._fill_list()
        self._show(self._open, mark=False)

    def _fill_folders(self) -> None:
        inbox = self.career.inbox
        table = self.query_one("#mail_folders", FitTable)
        selected = self.folder
        table.clear()
        unread_total = sum(1 for m in inbox if not m.read)
        rows = [
            (ALL, strings.MAIL_ALL, unread_total),
            (UNREAD, strings.MAIL_UNREAD_FOLDER, unread_total),
        ]
        for folder in Folder:
            count = sum(1 for m in inbox if m.folder is folder and not m.read)
            rows.append((folder.value, strings.MAIL_FOLDER_NAMES[folder.value], count))
        for key, name, count in rows:
            style = "bold" if count else ""
            table.add_row(
                Text(name, style=style),
                Text(str(count) if count else "", style="bold #f0c040"),
                key=key,
            )
        for index, row in enumerate(table.ordered_rows):
            if row.key.value == selected:
                table.move_cursor(row=index)
        table.fit()

    def _fill_list(self) -> None:
        career = self.career
        table = self.query_one("#mail_list", SortableTable)
        selected = table.selected_key()
        table.clear()
        shown = [m for m in reversed(career.inbox) if self._in_folder(m)]
        for message in shown:
            style = "bold" if not message.read else ""
            table.add_row(
                Text("●" if not message.read else " ", style="#60a5fa"),
                Text(message.sender, style=style),
                Text(message.subject, style=style),
                Text(received(career, message), style=style),
                key=str(message.id),
            )
        table.resort()
        if selected is not None:
            table.move_to_key(selected)
        name = (
            strings.MAIL_ALL
            if self.folder == ALL
            else strings.MAIL_UNREAD_FOLDER
            if self.folder == UNREAD
            else strings.MAIL_FOLDER_NAMES[self.folder]
        )
        self.query_one("#mail_list_title", Static).update(
            strings.MAIL_LIST_TITLE.format(folder=name, count=len(shown))
        )

    def _message(self, message_id: int | None) -> InboxMessage | None:
        return next((m for m in self.career.inbox if m.id == message_id), None)

    def _show(self, message_id: int | None, *, mark: bool = True) -> None:
        reader = self.query_one("#mail_reader", Static)
        message = self._message(message_id)
        if message is None:
            self._open = None
            reader.update(strings.MAIL_EMPTY)
            return
        self._open = message.id
        career = self.career
        team = manager.my_team(career)
        text = Text()
        text.append(message.subject + "\n", style="bold #f0c040")
        text.append(strings.MAIL_FROM.format(sender=message.sender) + "\n")
        text.append(strings.MAIL_TO.format(team=team.name) + "\n", style="dim")
        text.append(
            strings.MAIL_DATE.format(date=received(career, message), week=message.week) + "\n",
            style="dim",
        )
        text.append(
            strings.MAIL_FOLDER.format(folder=strings.MAIL_FOLDER_NAMES[message.folder.value])
            + "\n",
            style="dim",
        )
        text.append("─" * 30 + "\n", style="dim")
        text.append(message.body)
        reader.update(text)
        if mark and not message.read:
            message.read = True
            self._fill_folders()
            self._restyle(message)
            self.post_message(InboxChanged())

    def _restyle(self, message: InboxMessage) -> None:
        """Show a message as read in the list without refilling it."""
        table = self.query_one("#mail_list", SortableTable)
        key = str(message.id)
        for index, row in enumerate(table.ordered_rows):
            if row.key.value == key:
                table.update_cell_at(Coordinate(index, 0), Text(" "))
                for column, value in ((1, message.sender), (2, message.subject)):
                    table.update_cell_at(Coordinate(index, column), Text(value))
                table.update_cell_at(Coordinate(index, 3), Text(received(self.career, message)))

    # ------------------------------------------------------------ input

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        table_id = event.data_table.id
        if table_id not in ("mail_folders", "mail_list"):
            return
        event.stop()
        key = None if event.row_key.value is None else str(event.row_key.value)
        if key is None:
            return
        if table_id == "mail_folders":
            if key != self.folder:
                self.folder = key
                self._fill_list()
                table = self.query_one("#mail_list", SortableTable)
                chosen = table.selected_key()
                self._show(int(chosen) if chosen else None)
            return
        if key != self.query_one("#mail_list", SortableTable).selected_key():
            return  # a stale event from refilling the list: the cursor has moved on
        if int(key) == self._open:
            return  # the list was refilled under the open message: leave it as it is
        # Read only when the manager is moving through the list themselves (not when
        # the list is refilled while another page or a button has the focus).
        self._show(int(key), mark=self.display and event.data_table.has_focus)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button = event.button.id or ""
        if button not in ACTIONS:
            return
        event.stop()
        inbox = self.career.inbox
        if button == "mail_all_read":
            for message in inbox:
                message.read = True
        else:
            message = self._message(self._open)
            if message is None:
                return
            if button == "mail_unread":
                message.read = False
            else:
                inbox.remove(message)
                self._open = None
        self.refresh_view()
        self.post_message(InboxChanged())
