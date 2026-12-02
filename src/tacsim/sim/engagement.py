"""One duel between two players (formulas.md section 8)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from tacsim.core.probability import clamp_probability, sigmoid
from tacsim.core.ratings import normalize
from tacsim.core.rng import Rng
from tacsim.models.catalog import Side, Stat
from tacsim.models.runtime import GameMap, Matchups, SimConfig
from tacsim.sim.modifiers import ModifierBook
from tacsim.sim.state import PlayerState


class EngagementKind(StrEnum):
    OPENING = "opening"
    MID = "mid"
    TRADE = "trade"
    POST_PLANT = "post_plant"


@dataclass(frozen=True, slots=True)
class Breakdown:
    """Logit terms for A versus B, in the documented resolution order."""

    skill: float
    agent_effects: float
    loadout: float
    map: float
    matchup: float
    condition: float
    total: float
    probability: float  # chance that A wins, after clamping


@dataclass(frozen=True, slots=True)
class Fighter:
    player: PlayerState
    side: Side
    last_alive: bool
    trading: bool = False


def skill(player: PlayerState, config: SimConfig, *, last_alive: bool) -> float:
    value = (
        config.w_aim * normalize(player.rating("aim"))
        + config.w_react * normalize(player.rating("reflexes"))
        + config.w_pos * normalize(player.rating("positioning"))
        + config.w_sense * normalize(player.rating("game_sense"))
    )
    if last_alive:
        value += config.w_clutch * normalize(player.rating("clutch"))
    return value


def condition(player: PlayerState, config: SimConfig) -> float:
    morale = (player.profile.morale - 50) / 50
    fatigue = (player.profile.fatigue - 50) / 50
    return config.w_form * player.match_form + config.w_morale * morale - config.w_fatigue * fatigue


def loadout(player: PlayerState, enemy: PlayerState, game_map: GameMap, config: SimConfig) -> float:
    weapon = player.weapon
    range_bonus = sum(
        config.map_range_bonus.get((tag, weapon.range_profile), 0.0) for tag in game_map.tags
    )
    shield = player.shield.value * (1.0 - enemy.weapon.armor_penetration)
    return weapon.strength + range_bonus + shield


def map_term(player: PlayerState, game_map: GameMap) -> float:
    agent = player.agent
    return game_map.role_affinity.get(agent.role, 0.0) + game_map.agent_affinity.get(agent.id, 0.0)


def _edges(
    fighter: Fighter,
    kind: EngagementKind,
    book: ModifierBook,
    config: SimConfig,
    activated: bool,
) -> float:
    player, side = fighter.player, fighter.side
    total = book.player(player, side, Stat.DUEL_EDGE, activated=activated)
    # Information helps every fight a little; full weight applies in the activation check.
    total += config.info_duel_weight * book.player(player, side, Stat.INFO, activated=activated)
    if kind is EngagementKind.OPENING:
        total += book.player(player, side, Stat.FIRST_CONTACT_EDGE, activated=activated)
    elif kind is EngagementKind.TRADE and fighter.trading:
        total += book.player(player, side, Stat.TRADE_EDGE, activated=activated)
        total += config.trade_base
    elif kind is EngagementKind.POST_PLANT:
        stat = Stat.POST_PLANT_EDGE if side is Side.ATTACK else Stat.RETAKE_EDGE
        total += book.player(player, side, stat, activated=activated)
    return total


def breakdown(
    a: Fighter,
    b: Fighter,
    kind: EngagementKind,
    *,
    book: ModifierBook,
    game_map: GameMap,
    matchups: Matchups,
    config: SimConfig,
    activated: bool,
) -> Breakdown:
    pa, pb = a.player, b.player
    skill_term = config.k * (
        skill(pa, config, last_alive=a.last_alive) - skill(pb, config, last_alive=b.last_alive)
    )
    agent_term = _edges(a, kind, book, config, activated) - _edges(b, kind, book, config, activated)
    loadout_term = loadout(pa, pb, game_map, config) - loadout(pb, pa, game_map, config)
    map_value = map_term(pa, game_map) - map_term(pb, game_map)
    matchup_term = matchups.duel(pa.agent.id, pb.agent.id)
    condition_term = condition(pa, config) - condition(pb, config)
    total = skill_term + agent_term + loadout_term + map_value + matchup_term + condition_term
    probability = clamp_probability(sigmoid(total), config.clamp_min, config.clamp_max)
    return Breakdown(
        skill=skill_term,
        agent_effects=agent_term,
        loadout=loadout_term,
        map=map_value,
        matchup=matchup_term,
        condition=condition_term,
        total=total,
        probability=probability,
    )


def resolve(rng: Rng, terms: Breakdown) -> bool:
    """Return True if A wins."""
    return rng.chance(terms.probability)
