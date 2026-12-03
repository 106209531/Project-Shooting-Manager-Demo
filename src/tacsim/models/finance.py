"""Club finances: sponsor brands (static) and each team's money state (mutable).

Months are the 4-week wage periods. Every amount is in funds (integers).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Category(StrEnum):
    """Ledger lines. Income is positive, expenses negative."""

    SUBSIDY = "subsidy"  # the regional league's yearly payment (week 1)
    STIPEND = "stipend"  # monthly support for small clubs
    TICKETS = "tickets"  # half the takings of every regional series
    STREAMS = "streams"  # players streaming (training plan)
    STAFF = "staff"  # staff wages and severance
    QUALIFICATION = "qualification"  # bonus for reaching an international event
    SPONSORS = "sponsors"
    SPONSOR_BONUS = "sponsor_bonus"
    SHOOTS = "shoots"  # advertising shoots
    MERCH = "merch"
    COLLECTIONS = "collections"  # international event collections
    PRIZES = "prizes"
    WAGES = "wages"
    OPERATIONS = "operations"
    TRAVEL = "travel"
    TRANSFERS = "transfers"  # fees, compensation, payouts: everything else


#: Lines that repeat every month (used for the runway estimate).
RECURRING = (
    Category.STIPEND,
    Category.SPONSORS,
    Category.MERCH,
    Category.COLLECTIONS,
    Category.WAGES,
    Category.STAFF,
    Category.OPERATIONS,
)


class Budget(StrEnum):
    WAGES = "wages"  # monthly wage bill limit
    TRANSFERS = "transfers"  # fees for the season
    ACADEMY = "academy"  # monthly youth stipends limit


class ShootKind(StrEnum):
    DAY = "day"
    CAMPAIGN = "campaign"


@dataclass(frozen=True, slots=True)
class SponsorClause:
    kind: str  # "placement" or "reputation"
    threshold: int
    event: str | None
    bonus: int


@dataclass(frozen=True, slots=True)
class SponsorDef:
    id: str
    name: str
    tier: str
    min_reputation: int
    base_per_month: int
    duration_months: int
    clauses: tuple[SponsorClause, ...]


@dataclass(slots=True)
class SponsorContract:
    sponsor_id: str
    monthly: int
    months_left: int


@dataclass(slots=True)
class SponsorOffer:
    """An offer waiting for the manager's answer."""

    sponsor_id: str
    monthly: int
    months: int
    expires: int  # absolute week (season * 52 + week)


@dataclass(slots=True)
class ShootOffer:
    sponsor_id: str
    player_id: str
    month_value: int  # one month of the sponsor's contract
    expires: int


@dataclass(slots=True)
class Collection:
    """Royalties from an international event's collection, paid monthly."""

    event_id: str
    season: int
    months_left: int


@dataclass(slots=True)
class MonthRecord:
    season: int
    week: int
    lines: dict[str, int]
    funds: int  # at the end of the month


@dataclass(slots=True)
class TeamFinance:
    fans: int
    sponsors: list[SponsorContract] = field(default_factory=list[SponsorContract])
    collections: list[Collection] = field(default_factory=list[Collection])
    month: dict[str, int] = field(default_factory=dict[str, int])  # month to date
    season: dict[str, int] = field(default_factory=dict[str, int])  # season to date
    last_season: dict[str, int] = field(default_factory=dict[str, int])
    history: list[MonthRecord] = field(default_factory=list[MonthRecord])  # last 13 months
    month_start_funds: int = 0
    wage_budget: int = 0
    transfer_budget: int = 0
    academy_budget: int = 0
    transfer_spent: int = 0
    subsidy: int = 0  # this year's league subsidy (for monthly estimates)


TIERS = ("D", "C", "B", "A", "S")


@dataclass(slots=True)
class FinanceState:
    teams: dict[str, TeamFinance]
    sponsor_offers: list[SponsorOffer] = field(default_factory=list[SponsorOffer])
    shoot_offers: list[ShootOffer] = field(default_factory=list[ShootOffer])
    #: region code -> reputation of its regional league (0-100)
    league_reputation: dict[str, int] = field(default_factory=dict[str, int])
    #: sponsor id -> absolute week before which the manager cannot ask that brand again
    request_cooldowns: dict[str, int] = field(default_factory=dict[str, int])
    requests_this_month: int = 0
