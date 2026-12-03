"""A controller for the human manager's team.

Two ways to play, switchable between any two rounds:
- **Per round:** set ``next_round`` orders before each round (buy, plan or setup, ultimates).
- **Per half:** set a ``HalfPlan`` once; every round without explicit orders follows it.

The manager may also **delegate** to their head coach (``delegated``): the coach then
makes every decision (docs/management.md section 8.2). Nothing is ever decided by the
plain AI: buys and ultimates left on "standard" follow the standard economy rules, and
a tactic left unset falls back to the default plan or the balanced setup.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from tacsim.ai.head_coach import HeadCoachController
from tacsim.ai.match_ai import AiController
from tacsim.core.rng import Rng
from tacsim.models.catalog import AttackPlan, BuyStrategy, DefenseSetup
from tacsim.sim.controller import RoundView


class BuyPolicy(StrEnum):
    AUTO = "auto"  # the standard economy rules (shown as "standard")
    SAVE = "save"  # eco unless the team can afford a full buy
    FORCE = "force"  # spend everything every round


class UltimatePolicy(StrEnum):
    AUTO = "auto"  # the standard rules (shown as "standard")
    ALWAYS = "always"  # use ultimates as soon as they are ready
    SAVE = "save"  # only when 2+ rounds behind or in overtime


@dataclass(slots=True)
class HalfPlan:
    attack_plan: AttackPlan | None = None
    defense_setup: DefenseSetup | None = None
    buy: BuyPolicy = BuyPolicy.AUTO
    ultimates: UltimatePolicy = UltimatePolicy.AUTO


@dataclass(slots=True)
class RoundOrders:
    buy: BuyStrategy | None = None
    attack_plan: AttackPlan | None = None
    defense_setup: DefenseSetup | None = None
    use_ultimates: bool | None = None


@dataclass(slots=True)
class ManualController:
    standard: AiController  # the standard buy and ultimate rules
    coach: HeadCoachController | None = None
    delegated: bool = False
    half_plan: HalfPlan = field(default_factory=HalfPlan)
    next_round: RoundOrders | None = None

    @property
    def coach_in_charge(self) -> bool:
        return self.delegated and self.coach is not None

    def buy_strategy(self, view: RoundView) -> BuyStrategy:
        if self.coach is not None and self.coach_in_charge:
            return self.coach.buy_strategy(view)
        if self.next_round is not None and self.next_round.buy is not None:
            return self.next_round.buy
        standard = self.standard.buy_strategy(view)
        if standard in (BuyStrategy.PISTOL, BuyStrategy.FULL) or view.is_overtime:
            return standard
        if self.half_plan.buy is BuyPolicy.FORCE:
            return BuyStrategy.FORCE
        if self.half_plan.buy is BuyPolicy.SAVE:
            return BuyStrategy.ECO
        return standard

    def attack_plan(self, view: RoundView, rng: Rng) -> AttackPlan:
        # Always draw once so the random stream is the same whatever the manager picks.
        source = self.coach or self.standard
        coached = source.attack_plan(view, rng)
        if self.coach_in_charge:
            return coached
        if self.next_round is not None and self.next_round.attack_plan is not None:
            return self.next_round.attack_plan
        return self.half_plan.attack_plan or AttackPlan.DEFAULT

    def defense_setup(self, view: RoundView, rng: Rng) -> DefenseSetup:
        source = self.coach or self.standard
        coached = source.defense_setup(view, rng)
        if self.coach_in_charge:
            return coached
        if self.next_round is not None and self.next_round.defense_setup is not None:
            return self.next_round.defense_setup
        return self.half_plan.defense_setup or DefenseSetup.BALANCED

    def use_ultimate(self, view: RoundView, strategy: BuyStrategy) -> bool:
        if self.coach is not None and self.coach_in_charge:
            return self.coach.use_ultimate(view, strategy)
        if self.next_round is not None and self.next_round.use_ultimates is not None:
            return self.next_round.use_ultimates
        policy = self.half_plan.ultimates
        if policy is UltimatePolicy.ALWAYS:
            return True
        if policy is UltimatePolicy.SAVE:
            behind = view.enemy_score - view.own_score >= 2
            return behind or view.is_overtime
        return self.standard.use_ultimate(view, strategy)
