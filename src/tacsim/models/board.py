"""The club board: season goals, confidence in the manager, reviews, dismissal, and the
manager's own reputation and job offers (docs/management.md section 11)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class GoalKind(StrEnum):
    PLACE = "place"  # finish the season in the top N of the region by Circuit Points
    QUALIFY = "qualify"  # reach at least one international event
    SOLVENT = "solvent"  # end the season with funds of 0 or more


@dataclass(slots=True)
class BoardGoal:
    kind: GoalKind
    target: int = 0  # the place for PLACE goals
    met: bool | None = None  # None until the season review


@dataclass(slots=True)
class BoardReview:
    season: int
    team_id: str
    goals: list[BoardGoal]
    confidence_before: int
    confidence_after: int
    fired: bool


@dataclass(slots=True)
class BoardState:
    confidence: int
    manager_reputation: int
    goals: list[BoardGoal] = field(default_factory=list[BoardGoal])
    reviews: list[BoardReview] = field(default_factory=list[BoardReview])
    qualified: bool = False  # reached an international event this season
    titles: int = 0
    fired: bool = False
    offers: list[str] = field(default_factory=list[str])  # team ids, while unemployed
    clubs: list[str] = field(default_factory=list[str])  # every club managed, in order
