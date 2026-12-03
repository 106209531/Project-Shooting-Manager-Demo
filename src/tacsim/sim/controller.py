"""The decisions a team makes during a match, as an interface.

The engine calls a :class:`TeamController` for every choice. The AI implementation
lives in ``tacsim.ai``; a human manager's choices can implement the same protocol.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from tacsim.core.rng import Rng
from tacsim.models.catalog import AttackPlan, BuyStrategy, DefenseSetup, Side


@dataclass(frozen=True, slots=True)
class RoundView:
    """What a team knows when it makes a round decision."""

    round_number: int
    half_round_index: int  # 0 for the first round of a half (pistol round)
    side: Side
    own_score: int
    enemy_score: int
    own_average_scrip: int
    is_overtime: bool
    is_last_round_of_half: bool
    rounds_to_win: int
    #: what the enemy chose in earlier rounds of this map (oldest first)
    enemy_plans: tuple[AttackPlan, ...] = ()
    enemy_setups: tuple[DefenseSetup, ...] = ()


class TeamController(Protocol):
    def buy_strategy(self, view: RoundView) -> BuyStrategy: ...

    def attack_plan(self, view: RoundView, rng: Rng) -> AttackPlan: ...

    def defense_setup(self, view: RoundView, rng: Rng) -> DefenseSetup: ...

    def use_ultimate(self, view: RoundView, strategy: BuyStrategy) -> bool: ...
