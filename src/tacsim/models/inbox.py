"""The manager's inbox: one message per piece of news (docs/management.md section 9)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Folder(StrEnum):
    GUIDE = "guide"  # the assistant manager's welcome letters
    MATCHES = "matches"
    COMPETITIONS = "competitions"
    TRANSFERS = "transfers"
    SCOUTING = "scouting"
    FINANCES = "finances"
    STAFF = "staff"
    DEVELOPMENT = "development"
    CLUB = "club"


@dataclass(slots=True)
class InboxMessage:
    id: int
    season: int
    week: int
    day: int
    folder: Folder
    sender: str
    subject: str
    body: str
    read: bool = False
    #: whether "Continue" stops for this message (a match result the manager just watched
    #: does not)
    stops: bool = True
