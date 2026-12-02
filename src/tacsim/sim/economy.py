"""Scrip payouts and per-player buying (formulas.md sections 4 and 5)."""

from __future__ import annotations

from dataclasses import dataclass

from tacsim.models.catalog import BuyStrategy, WeaponClass
from tacsim.models.runtime import Armory, SimConfig, Weapon
from tacsim.sim.state import PlayerState, TeamState

HEAVY_SHIELD_RESERVE = 1000
LIGHT_SHIELD_RESERVE = 400
ALWAYS_SKIPPED = (WeaponClass.SHOTGUN, WeaponClass.MACHINE_GUN)


@dataclass(frozen=True, slots=True)
class Purchase:
    player_id: str
    spent: int
    weapon_id: str
    shield_id: str
    charges_bought: int


def add_scrip(player: PlayerState, amount: int, config: SimConfig) -> None:
    player.scrip = max(0, min(config.scrip_cap, player.scrip + amount))


def loss_bonus(streak: int, config: SimConfig) -> int:
    """Payout for a loss when ``streak`` earlier consecutive losses happened (0-based)."""
    return config.loss_streak[min(streak, len(config.loss_streak) - 1)]


def pay_round(winner: TeamState, loser: TeamState, config: SimConfig) -> None:
    for player in winner.players:
        add_scrip(player, config.round_win, config)
    payout = loss_bonus(loser.loss_streak, config)
    for player in loser.players:
        add_scrip(player, payout, config)
    winner.loss_streak = 0
    loser.loss_streak += 1


def _budget(player: PlayerState, strategy: BuyStrategy, config: SimConfig) -> int:
    if strategy is BuyStrategy.ECO:
        return min(player.scrip, config.eco_budget)
    if strategy is BuyStrategy.HALF:
        return min(player.scrip, config.half_budget)
    return player.scrip


def _reserve(strategy: BuyStrategy) -> int:
    if strategy is BuyStrategy.FULL:
        return HEAVY_SHIELD_RESERVE
    if strategy in (BuyStrategy.FORCE, BuyStrategy.HALF, BuyStrategy.PISTOL):
        return LIGHT_SHIELD_RESERVE
    return 0


def _allowed(weapon: Weapon, player: PlayerState, strategy: BuyStrategy) -> bool:
    if weapon.weapon_class in ALWAYS_SKIPPED:
        return False
    if weapon.weapon_class is WeaponClass.SNIPER:
        return player.is_sniper and strategy is BuyStrategy.FULL
    if strategy is BuyStrategy.PISTOL:
        return weapon.weapon_class is WeaponClass.SIDEARM
    return True


def buy(player: PlayerState, strategy: BuyStrategy, armory: Armory, config: SimConfig) -> Purchase:
    """Spend scrip on a weapon, then a shield, then skill charges. Deterministic."""
    budget = _budget(player, strategy, config)
    spent = 0

    if strategy is not BuyStrategy.ECO:
        limit = budget - _reserve(strategy)
        if limit < 0 or strategy is BuyStrategy.PISTOL:
            limit = budget - min(budget, LIGHT_SHIELD_RESERVE)
        best = player.weapon
        for weapon in armory.weapons:
            affordable = weapon.price <= limit and _allowed(weapon, player, strategy)
            if affordable and weapon.strength > best.strength:
                best = weapon
        if best is not player.weapon:
            player.weapon = best
            spent += best.price

        for shield in reversed(armory.shields):
            if shield.cost <= budget - spent and shield.value > player.shield.value:
                player.shield = shield
                spent += shield.cost
                break

    basic = player.agent.basic
    bought = 0
    while player.basic_charges < basic.max_charges and basic.cost <= budget - spent:
        player.basic_charges += 1
        spent += basic.cost
        bought += 1

    player.scrip -= spent
    return Purchase(player.id, spent, player.weapon.id, player.shield.id, bought)
