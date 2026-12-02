"""AI decisions for a match: agent selection, buys, tactics, ultimates.

Policies follow GDD section 6 (proposals adopted for M2, see docs/decisions.md).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from tacsim.core.rng import Rng
from tacsim.models.catalog import AttackPlan, BuyStrategy, DefenseSetup, Role
from tacsim.models.runtime import Agent, GameMap, Lineup, SimConfig, TeamProfile
from tacsim.sim.controller import RoundView

UNFAMILIAR_SCORE = 500
SNIPER_ROLES = (Role.ANCHOR, Role.SEEKER)


def choose_lineup(team: TeamProfile, agents: Mapping[str, Agent], game_map: GameMap) -> Lineup:
    """Give each starter a distinct agent, preferring high mastery and map fit."""

    def score(player_id: str, agent_id: str) -> int:
        player = next(item for item in team.players if item.id == player_id)
        mastery = player.mastery.get(agent_id, UNFAMILIAR_SCORE)
        fit = round(game_map.agent_affinity.get(agent_id, 0.0) * 1000)
        return mastery + fit

    candidates = sorted(
        (
            (score(player.id, agent_id), player.id, agent_id)
            for player in team.players
            for agent_id in sorted(agents)
            if agent_id in player.mastery
        ),
        key=lambda item: (-item[0], item[1], item[2]),
    )
    assigned: dict[str, str] = {}
    taken: set[str] = set()
    for _, player_id, agent_id in candidates:
        if player_id not in assigned and agent_id not in taken:
            assigned[player_id] = agent_id
            taken.add(agent_id)

    for player in team.players:
        if player.id in assigned:
            continue
        free = [agent_id for agent_id in sorted(agents) if agent_id not in taken]
        preferred = [agent_id for agent_id in free if agents[agent_id].role is player.primary_role]
        choice = (preferred or free)[0]
        assigned[player.id] = choice
        taken.add(choice)

    snipers = [
        player for player in team.players if agents[assigned[player.id]].role in SNIPER_ROLES
    ]
    sniper = max(snipers, key=lambda item: (item.ratings["aim"], item.id), default=None)
    return Lineup(team=team, agents=assigned, sniper_id=sniper.id if sniper else None)


def random_lineup(team: TeamProfile, agents: Mapping[str, Agent], rng: Rng) -> Lineup:
    """Distinct agents assigned at random. Used to measure agent strength without the
    bias of strong teams preferring certain agents."""
    pool = sorted(agents)
    rng.shuffle(pool)
    assigned = {player.id: pool[index] for index, player in enumerate(team.players)}
    snipers = [p for p in team.players if agents[assigned[p.id]].role in SNIPER_ROLES]
    sniper = max(snipers, key=lambda item: (item.ratings["aim"], item.id), default=None)
    return Lineup(team=team, agents=assigned, sniper_id=sniper.id if sniper else None)


@dataclass(frozen=True, slots=True)
class AiController:
    team: TeamProfile
    config: SimConfig

    def buy_strategy(self, view: RoundView) -> BuyStrategy:
        if view.is_overtime:
            return BuyStrategy.FULL
        if view.half_round_index == 0:
            return BuyStrategy.PISTOL
        if view.own_average_scrip >= self.config.full_threshold:
            return BuyStrategy.FULL
        enemy_match_point = view.enemy_score == view.rounds_to_win - 1
        if view.is_last_round_of_half or enemy_match_point:
            return BuyStrategy.FORCE
        if view.own_average_scrip < self.config.eco_threshold:
            return BuyStrategy.ECO
        return BuyStrategy.HALF

    def attack_plan(self, view: RoundView, rng: Rng) -> AttackPlan:
        team = self.team
        weights = {
            AttackPlan.RUSH: 10 + round(team.aggression * 40 + team.tempo * 30),
            AttackPlan.DEFAULT: 50,
            AttackPlan.SPLIT: 30,
            AttackPlan.SLOW: 10 + round((1 - team.tempo) * 50),
            AttackPlan.FAKE: 10 + round(team.utility_reliance * 30),
        }
        plans = list(AttackPlan)
        return plans[rng.weighted_index([weights[plan] for plan in plans])]

    def defense_setup(self, view: RoundView, rng: Rng) -> DefenseSetup:
        team = self.team
        weights = {
            DefenseSetup.STACK: 15 + round((1 - team.aggression) * 30),
            DefenseSetup.BALANCED: 50,
            DefenseSetup.AGGRESSIVE: 10 + round(team.aggression * 50),
            DefenseSetup.RETAKE: 10 + round(team.utility_reliance * 30),
        }
        setups = list(DefenseSetup)
        return setups[rng.weighted_index([weights[setup] for setup in setups])]

    def use_ultimate(self, view: RoundView, strategy: BuyStrategy) -> bool:
        if view.is_overtime:
            return True
        if self.config.ult_on_full_buy and strategy is BuyStrategy.FULL:
            return True
        return view.enemy_score - view.own_score >= self.config.ult_when_trailing_by
