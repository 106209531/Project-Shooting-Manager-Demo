"""Turning career news into inbox messages: which folder, who sends it, and a subject.

Most news lines are short sentences written by the career loop; the folder and sender
are chosen from their wording, and the subject is the line's first clause.
"""

from __future__ import annotations

from tacsim.models.inbox import Folder

#: (folder, words that put a line in it), checked in this order
RULES: tuple[tuple[Folder, tuple[str, ...]], ...] = (
    (Folder.SCOUTING, ("scout ", "reported on", "talks with", "talks collapsed")),
    (Folder.DEVELOPMENT, ("coaches' report", "training", "improved", "declined")),
    (Folder.STAFF, ("staff", "hired ", "head coach", "analyst")),
    (
        Folder.FINANCES,
        (
            "sponsor",
            "subsidy",
            "wage",
            "budget",
            "shoot",
            "attendance",
            "ticket",
            "funds",
            "fans",
            "collection",
            "month closed",
            "finance",
        ),
    ),
    (
        Folder.TRANSFERS,
        ("signed", "bought", "released", "contract", "renewed", "promoted", "prospect", "bid"),
    ),
    (Folder.MATCHES, (": won ", ": lost ", " vs ")),
    (Folder.COMPETITIONS, ("qualified", "finished", "zpc", "placed", "circuit")),
)

SENDERS: dict[Folder, str] = {
    Folder.GUIDE: "Assistant Manager",
    Folder.MATCHES: "Match Officials",
    Folder.COMPETITIONS: "ZPC Competition Office",
    Folder.TRANSFERS: "Head of Recruitment",
    Folder.SCOUTING: "Scouting Department",
    Folder.FINANCES: "Finance Director",
    Folder.STAFF: "Staff Office",
    Folder.DEVELOPMENT: "Coaching Staff",
    Folder.CLUB: "Club Board",
}
SUBJECT_LENGTH = 60
FOLDER_HINTS: dict[Folder, str] = {
    Folder.GUIDE: "The Guide page has every letter.",
    Folder.MATCHES: "Match details are on the Competitions page.",
    Folder.COMPETITIONS: "Standings and brackets are on the Competitions page.",
    Folder.TRANSFERS: "See the Transfers and Contracts pages.",
    Folder.SCOUTING: "See the Transfers page.",
    Folder.FINANCES: "See the Finances page.",
    Folder.STAFF: "See the Staff page.",
    Folder.DEVELOPMENT: "See the Development and Training pages.",
    Folder.CLUB: "",
}


def classify(text: str) -> Folder:
    lowered = text.lower()
    for folder, words in RULES:
        if any(word in lowered for word in words):
            return folder
    return Folder.CLUB


def subject_of(text: str) -> str:
    """The first clause of a news line, short enough for the message list."""
    head = text.split(": ", maxsplit=1)[0] if ": " in text[:SUBJECT_LENGTH] else text
    if " " not in head:  # "Finance: ..." says too little on its own
        head = text
    head = head.split(" (")[0]
    if len(head) > SUBJECT_LENGTH:
        head = head[: SUBJECT_LENGTH - 1].rstrip() + "…"
    return head
