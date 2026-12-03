"""The new manager's guide: welcome letters from the assistant manager, the topics of the
Guide page, and the one-line hint each page shows the first time it is opened.

Player-facing text for the guide lives here because the career sends the letters.
"""

from __future__ import annotations

ASSISTANT = "Assistant Manager"

#: (topic id, title, text). The first ones are sent as letters when a career starts.
TOPICS: tuple[tuple[str, str, str], ...] = (
    (
        "welcome",
        "Welcome, boss",
        "Welcome to the club. The season runs day by day: press Space (Continue) and the "
        "days go by until something needs you: a new message, a match day, or a decision. "
        "N plays a single day, M plays until your next match.\n\n"
        "Pages are on the left (1-9 and 0 jump to them, Q and E step through them). Press "
        "? on any page for every shortcut, and open the Guide page whenever you need me.",
    ),
    (
        "board",
        "What the board expects",
        "The board set this season's goals: a place in the region, sometimes an "
        "international event, and no debt. Your club page shows them with a tick or a "
        "cross as the season goes. Results move the board's confidence; miss too many "
        "goals and they will let you go, but other clubs may call.",
    ),
    (
        "squad",
        "Squad and training",
        "Squad: choose your five starters. Training: give every player a plan (up to three "
        "attributes to work on, and a practice / rest / stream split you drag on a bar). "
        "Rest clears fatigue, streaming earns money and fans. Development shows the "
        "coaches' monthly report.",
    ),
    (
        "staff",
        "Your staff",
        "You have a head coach, coaches, an analyst, and a scout. Coaches speed up growth "
        "in their attribute group. The analyst writes the report on each opponent; without "
        "one you know nothing about them. On match day you can hand the decisions to your "
        "head coach (D). Hire better staff on the Staff page.",
    ),
    (
        "transfers",
        "Transfers and scouting",
        "Players at other clubs show as wide rating ranges until a scout watches them "
        "(Send scout on the Transfers page). Tick Scout negotiates to let your best "
        "negotiator talk the price down. Transfers happen only while a window is open; the "
        "Schedule shows when.",
    ),
    (
        "finances",
        "Money",
        "Finances shows the ledger, your budgets (drag the bar to move money between wages, "
        "transfers, and academy), sponsors, and the brand market where you can ask for a "
        "sponsorship. Ticket sales, prizes, streams, and sponsors pay the bills.",
    ),
    (
        "matches",
        "Match day",
        "Each series starts with the analyst's report, then the map veto, sides, and "
        "agents. Play round by round or a half at a time, call tactical timeouts when the "
        "team is struggling, or let your head coach run it.",
    ),
    (
        "glossary",
        "Words you will see",
        "ZPC: the Zenith Pro Circuit. Opening, Shot 1, Shot 2: the regional events. "
        "Premiere I and II, Sovereign: the international events. Circuit Points: placement "
        "points that seed events. Beacon: the attackers' objective. Scrip: in-round money. "
        "Form, morale, fatigue: a player's condition.",
    ),
)
LETTERS = ("welcome", "board", "squad", "staff", "transfers", "finances")

#: Shown once, the first time each page is opened (while hints are on).
PAGE_HINTS: dict[str, str] = {
    "home": "Home sums up your week. Press Space to continue day by day.",
    "inbox": "Your mail: folders on the left, messages in the middle, the open one on the right.",
    "schedule": "Every day of the month. [ and ] change the month; move over a day for details.",
    "club": "Your board's goals live, and the best of any club. Enter on a team in "
    "Competitions opens theirs.",
    "squad": "Pick your starters with Start / bench. The card on the right shows everything "
    "about the player.",
    "training": "Pick a player, choose up to three attributes, and drag the bar. Save for the "
    "whole squad at once if you like.",
    "development": "The coaches' report from the last month. No coaches, no report.",
    "staff": "Three key skills per role in the table; select someone for all ten.",
    "market": "Ratings are ranges until a scout watches the player. Click headers to sort.",
    "contracts": "Renew before week 41 or players leave as free agents.",
    "finances": "Drag the budget bar to move money; the Brand market tab finds sponsors.",
    "competitions": "Circuit standings by region; Enter on an event shows its matches.",
    "guide": "Everything your assistant has told you, any time.",
}
