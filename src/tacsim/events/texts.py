"""Inbox letters for random events, by the event's ``text_key`` (player-facing text).

Each entry is (sender, subject, body). ``{player}`` and ``{team}`` are filled in; ``{weeks}``
is the longest duration among the event's effects.
"""

from __future__ import annotations

EVENT_TEXTS: dict[str, tuple[str, str, str]] = {
    "event_wrist_strain": (
        "Medical Team",
        "{player} has a wrist strain",
        "{player} reported pain in the wrist after heavy practice. They are out for "
        "{weeks} week(s). Lighter training would help avoid this (Training page).",
    ),
    "event_visa_delay": (
        "Team Manager",
        "Visa delay for {player}",
        "{player}'s travel papers are held up. They cannot play for {weeks} week(s).",
    ),
    "event_burnout": (
        "Medical Team",
        "{player} is burning out",
        "{player} is exhausted: morale and form have dropped. Give them more rest "
        "on the Training page.",
    ),
    "event_locker_room_conflict": (
        "Head Coach",
        "Tension in the squad",
        "The players argued after practice and the mood in {team} has dropped.",
    ),
    "event_viral_clip": (
        "Media Officer",
        "{player} went viral",
        "A clip of {player} is everywhere online. Fans love it and so does {player}.",
    ),
    "event_surprise_sponsor_offer": (
        "Finance Director",
        "A surprise payment from a partner",
        "A partner was impressed by {team} and paid a one-off bonus.",
    ),
    "event_rival_poaching_attempt": (
        "Head of Recruitment",
        "A rival club is tempting {player}",
        "Another club has been talking to {player}, who is unsettled by it.",
    ),
    "event_team_retreat": (
        "Head Coach",
        "Team retreat",
        "{team} spent a few days away together. The players are rested and closer.",
    ),
}
FALLBACK = ("Club Board", "{player}{team}", "Something happened at {team}.")


def letter(text_key: str, *, player: str, team: str, weeks: int) -> tuple[str, str, str]:
    sender, subject, body = EVENT_TEXTS.get(text_key, FALLBACK)
    fill = {"player": player, "team": team, "weeks": weeks}
    return sender, subject.format(**fill), body.format(**fill)
